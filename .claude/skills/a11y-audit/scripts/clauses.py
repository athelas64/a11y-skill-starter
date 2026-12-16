# -*- coding: utf-8 -*-
"""EN 301 549 v3.2.1 clause catalogue and per-clause report.

    python clauses.py report [--object web|mobile|documents|software] [--drafts drafts]
                             [--conditions video=no,voice=no,authoring=no,conversion=no,biometrics=no,
                                           features=no,documents=yes,support=yes] [--md out.md]

The catalogue holds every clause of chapters 4–13 (titles from the standard's table of contents), whether it
belongs to Annex A Table A.1 (web content) / A.2 (mobile applications) — the WAD presumption of conformity — and
the WCAG criterion it mirrors (9.x.y.z / 10.x.y.z / 11.x.y.z ↔ x.y.z). Under the EAA the harmonised standard is
still being finalised; v3.2.1 and the same tables serve as the technical reference meanwhile.

The report lists each applicable clause as: failed (a draft cites it, or cites the WCAG criterion it mirrors),
no failure found (tested, nothing found — not a conformance claim), not applicable (its condition is false; the
condition is named), or not tested. Conditions describe the product: does it play video, offer two-way voice,
act as an authoring tool, convert content (e.g. stamps PDFs), use biometrics, document accessibility features,
offer downloadable documents, have support services.
"""
import glob, json, os, re, sys

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
CAT = os.path.join(HERE, '..', 'references', 'en301549-v3.2.1.json')
NUM = re.compile(r'^(\d{1,2}(?:\.\d+){0,5})\s+(.+)$')
CONDITIONS = {   # clause prefix → (condition key, human text)
    '5.2': ('features', 'the ICT has documented accessibility features'),
    '5.3': ('biometrics', 'the ICT uses biological characteristics (biometrics)'),
    '5.4': ('conversion', 'the ICT converts information or communication (e.g. stamps or converts documents)'),
    '6.': ('voice', 'the ICT offers two-way voice communication'),
    '7.': ('video', 'the ICT displays or plays video with sound'),
    '10.': ('documents', 'non-web documents are offered (downloads, generated PDFs, e-mails)'),
    '11.8': ('authoring', 'the ICT is an authoring tool (users create web content or documents)'),
    '12.1': ('documentation', 'product documentation is provided'),
    '12.2': ('support', 'support services are provided'),
}


def wcag_of(cid):
    m = re.match(r'^(9|10|11)\.(\d)\.(\d)\.(\d{1,2})(?:\.\d)?$', cid)
    return f'{m.group(2)}.{m.group(3)}.{m.group(4)}' if m else None



def cited(drafts_dir):
    """criteria and clauses cited in draft titles: '1.3.1; 4.1.2 …' or '11.7 (…) …' or '10.1.3.1 (…)'"""
    out = {}
    for f in glob.glob(os.path.join(drafts_dir, '[0-9]*.md')):
        src = open(f, encoding='utf-8').read()
        m = re.search(r'(?m)^title:\s*(.+)$', src)
        cls = (re.search(r'(?m)^class:\s*(\S+)', src) or [None, 'failure'])[1]
        if not m or cls != 'failure':
            continue
        head = re.match(r'^([\d.;\s]+)', m.group(1))
        for c in re.findall(r'\d+(?:\.\d+)+', head.group(1) if head else ''):
            out.setdefault(c, []).append(os.path.basename(f)[:-3])
    return out


def report(args):
    cat = json.load(open(CAT, encoding='utf-8'))['clauses']
    opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
    obj = opt('--object', 'web')
    conds = dict(kv.split('=') for kv in (opt('--conditions', '') or '').split(',') if '=' in kv)
    c = cited(opt('--drafts', 'drafts'))
    pick = {'web': lambda r: r['wad_web'], 'mobile': lambda r: r['wad_mobile'],
            'documents': lambda r: r['id'].startswith('10.') and r['wad_web'],
            'software': lambda r: r['id'].split('.')[0] in ('5', '6', '7', '11', '12')}[obj]
    rows = []
    for r in (x for x in cat if x['leaf'] and pick(x)):
        hits = c.get(r['id'], []) + (c.get(r.get('wcag'), []) if r.get('wcag') and (obj != 'documents' or r['id'].startswith('10.')) and r['id'].startswith({'web': '9.', 'mobile': '11.', 'documents': '10.', 'software': '11.'}[obj]) else [])
        cond = r.get('condition')
        if hits:
            st = 'failed'
        elif cond and conds.get(cond, '') == 'no':
            st = 'not applicable'
        elif r['id'].startswith(('9.', '10.', '11.')) and r.get('wcag') and (not cond or conds.get(cond) == 'yes'):
            st = 'no failure found'
        else:
            st = 'not tested' if not cond or conds.get(cond) == 'yes' else 'condition unknown'
        rows.append((r['id'], r['title'], st, ', '.join(sorted(set(hits))), r.get('condition_text', '') if st in ('not applicable', 'condition unknown') else ''))
    lines = ['| Klauzula | Názov (EN) | Stav | Zistenia | Podmienka |', '|---|---|---|---|---|']
    lines += [f'| {a} | {b} | {s} | {h} | {cn} |' for a, b, s, h, cn in rows]
    tally = {}
    for _, _, s, _, _ in rows:
        tally[s] = tally.get(s, 0) + 1
    print(f'{obj}: {len(rows)} applicable clauses — ' + ', '.join(f'{k} {v}' for k, v in tally.items()))
    md = opt('--md')
    if md:
        open(md, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    else:
        print('\n'.join(lines[:2] + [l for l in lines[2:] if '| failed |' in l or '| condition unknown |' in l][:60]))


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    build(a[1]) if a[0] == 'build' else report(a[1:])
