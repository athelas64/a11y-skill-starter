# -*- coding: utf-8 -*-
"""PDF/UA-1 machine checks with veraPDF (the PDF Association's reference validator; Matterhorn Protocol failure
conditions that a machine can decide). Complements pdfcheck.py; meaning (reading order, quality of alt text) still
needs a human — PAC's screen-reader preview or NVDA.

    python verapdf.py <pdf> [<pdf> …] [--flavour ua1|ua2|wtpdf] [--json out.json]

veraPDF lives in <skill>/tools/verapdf (portable; `bash <skill>/scripts/setup_verapdf.sh` installs it there, Java
needed). Output per file: compliant yes/no and every failed rule — ISO 14289-1 clause and test number, how often, the
rule's description — with the EN 301 549 clause it usually belongs to (10.1.3.1 structure, 10.1.1.1 alternatives,
10.4.1.2 forms, 10.3.1.1 language). A file that was tagged before the product touched it (e.g. stamped or given form
fields) and fails afterwards points at the product — compare with the input file.
"""
import json, os, subprocess, sys, tempfile

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
VERA = os.path.join(HERE, '..', 'tools', 'verapdf', 'verapdf.bat' if os.name == 'nt' else 'verapdf')
EN = [('7.1', '10.1.3.1 (structure) — untagged content, metadata, title'), ('7.2', '10.1.3.1 / 10.3.1.1 (structure, language)'),
      ('7.3', '10.1.1.1 (text alternatives for figures)'), ('7.4', '10.1.3.1 (headings)'), ('7.5', '10.1.3.1 (tables)'),
      ('7.6', '10.1.3.1 (lists)'), ('7.9', '10.1.3.1 (notes, references)'), ('7.18', '10.4.1.2 (form fields: name, role, value)'),
      ('7.21', '10.1.3.1 / 10.1.4.x (fonts: embedding, Unicode mapping — text extraction for assistive technology)')]


def run(pdf, flavour):
    if not os.path.exists(VERA):
        raise SystemExit(f'veraPDF not found at {VERA} — run: bash {os.path.join(HERE, "setup_verapdf.sh")}')
    with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as t:
        out = t.name
    cmd = ([VERA] if os.name != 'nt' else ['cmd', '/c', VERA]) + ['--flavour', flavour, '--format', 'json', pdf]
    with open(out, 'w', encoding='utf-8') as f:
        subprocess.run(cmd, stdout=f, stderr=subprocess.DEVNULL)
    d = json.load(open(out, encoding='utf-8')); os.unlink(out)
    res = []
    for j in d.get('report', {}).get('jobs', []):
        vr = j.get('validationResult'); vr = vr[0] if isinstance(vr, list) else (vr or {})
        det = vr.get('details', {})
        rules = [{'clause': r.get('clause'), 'test': r.get('testNumber'), 'failed': r.get('failedChecks'), 'description': r.get('description'),
                  'en301549': next((e for c, e in EN if (r.get('clause') or '') == c or (r.get('clause') or '').startswith(c + '.')), '')} for r in det.get('ruleSummaries', [])]
        res.append({'file': pdf, 'compliant': vr.get('compliant'), 'profile': vr.get('profileName'), 'failed_rules': rules})
    return res


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    flavour = a[a.index('--flavour') + 1] if '--flavour' in a else 'ua1'
    files = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] not in ('--flavour', '--json'))]
    allres = []
    for f in files:
        for r in run(os.path.abspath(f), flavour):
            allres.append(r)
            print(f"\n== {f}: {'compliant' if r['compliant'] else 'NOT compliant'} ({r['profile']})")
            for x in r['failed_rules']:
                print(f"  {x['clause']}-{x['test']} ×{x['failed']}  {(x['description'] or '')[:120]}")
                if x['en301549']: print(f"      → EN 301 549 {x['en301549']}")
    if '--json' in a:
        json.dump(allres, open(a[a.index('--json') + 1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
