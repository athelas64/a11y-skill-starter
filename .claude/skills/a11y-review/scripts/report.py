# -*- coding: utf-8 -*-
"""Audit report from the brief and the drafts: Markdown, and DOCX through pandoc.

    python report.py [--out out/report] [--docx] [--reference-doc template.docx] [--clauses-conditions …]

Run in the audit folder. Reads audit.yaml (title, language, publish_classes.report, output template:<path>, NVDA,
agents), drafts/NN-key.md (house structure), and whatever site-wide results exist: notes/statement-claims.md or
statement.json, reports/_sitemap.json, reports/_links.json, the EN 301 549 clause table (a11y-audit clauses.py,
conditions from --clauses-conditions or the brief's extras), notes/final-review-*.md. Findings are grouped by class
(violations first), then by the brief's groups, then by severity. Screenshots are linked from shots/<key>/.
DOCX: pandoc --reference-doc (the brief's `template:<path>` .docx if given) — the template supplies styles, not
structure. Headings follow the brief's language (sk, en).
"""
import glob, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from audit_common import bn, drafts, load_config  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
SEV = ['kritická', 'vysoká', 'stredná', 'nízka']
T = {
    'sk': {'title': 'Správa o audite prístupnosti', 'meta': 'Údaje o audite', 'summary': 'Zhrnutie', 'findings': 'Zistenia',
           'cls': {'failure': 'Porušenia požiadaviek', 'best-practice': 'Odporúčania nad rámec požiadaviek', 'functional': 'Funkčné chyby', 'other-legal': 'Iné právne oblasti'},
           'site': 'Porušenie sa týka celého webového sídla.', 'crit': 'Kritérium', 'sev': 'Závažnosť', 'shots': 'Snímky obrazovky',
           'clauses': 'Príloha A — požiadavky STN EN 301 549', 'statement': 'Príloha B — vyhlásenie o prístupnosti', 'ways': 'Príloha C — vyhľadávanie, mapa sídla a odkazy',
           'method': 'Metodika', 'count': 'Počet', 'total': 'spolu', 'optional': 'Oprava je voliteľná, ale dôrazne odporúčaná.', 'review': 'Záverečná kontrola',
           'nvda_on': 'Test s čítačom obrazovky NVDA', 'nvda_off': 'Test s čítačom obrazovky nebol súčasťou auditu.'},
    'en': {'title': 'Accessibility audit report', 'meta': 'Audit details', 'summary': 'Summary', 'findings': 'Findings',
           'cls': {'failure': 'Non-conformities', 'best-practice': 'Recommendations beyond the requirements', 'functional': 'Functional defects', 'other-legal': 'Other legal areas'},
           'site': 'The issue affects the whole website.', 'crit': 'Criterion', 'sev': 'Severity', 'shots': 'Screenshots',
           'clauses': 'Annex A — EN 301 549 requirements', 'statement': 'Annex B — accessibility statement', 'ways': 'Annex C — search, sitemap and links',
           'method': 'Methodology', 'count': 'Count', 'total': 'total', 'optional': 'The fix is optional but highly recommended.', 'review': 'Final review',
           'nvda_on': 'Screen reader test with NVDA', 'nvda_off': 'A screen reader test was not part of the audit.'},
}


def main():
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    cfg = load_config(); brief = cfg.get('brief') or {}
    lang = brief.get('language', 'sk') if brief.get('language') in T else 'sk'
    L = T[lang]
    allowed = (brief.get('publish_classes') or {}).get('report', list(L['cls']))
    groups = cfg.get('groups') or []
    items = []
    for p in drafts():
        meta, body = bn.parse_draft(p)
        cls = meta.get('class', 'failure')
        if cls not in allowed:
            continue
        sev = meta.get('severity', 'nízka')
        items.append((list(L['cls']).index(cls) if cls in L['cls'] else 9, groups.index(meta.get('group')) if meta.get('group') in groups else 99,
                      SEV.index(sev) if sev in SEV else 9, meta, body, cls))
    items.sort(key=lambda x: x[:3])
    out = [f"# {L['title']} — {cfg.get('title') or brief.get('title') or ''}", '']
    meta_rows = cfg.get('metadata') or []
    fill = cfg.get('fill') or {}
    if meta_rows:
        out += [f"## {L['meta']}", '', '| | |', '|---|---|']
        for k, v in meta_rows:
            v = re.sub(r'\{\{(\w+)\}\}', lambda m: str(fill.get(m.group(1), m.group(0))), str(v))
            out.append(f'| {k} | {v} |')
        out.append('')
    # summary: class × severity
    out += [f"## {L['summary']}", '', '| | ' + ' | '.join(SEV) + f" | {L['total']} |", '|---' * (len(SEV) + 2) + '|']
    for cls, label in L['cls'].items():
        row = [sum(1 for x in items if x[5] == cls and x[3].get('severity') == s) for s in SEV]
        if sum(row):
            out.append(f'| {label} | ' + ' | '.join(str(n) for n in row) + f' | {sum(row)} |')
    out.append('')
    # findings
    out += [f"## {L['findings']}", '']
    n, last_cls, last_group = 0, None, None
    for _, _, _, meta, body, cls in items:
        if cls != last_cls:
            out += [f"### {L['cls'].get(cls, cls)}", '']; last_cls, last_group = cls, None
        if meta.get('group') and meta.get('group') != last_group:
            out += [f"#### {meta['group']}", '']; last_group = meta['group']
        n += 1
        title = meta['title']
        crit = (re.match(r'^([\d.;\s]+|\d+(?:\.\d+)+ \([^)]*\))', title) or [None, ''])[0] if re.match(r'^\d', title) else ''
        name = title[len(crit):].strip() if crit else title
        out += [f'##### {n}. {name}', '']
        out.append(f"*{meta['url']}*" if meta.get('url') else f"*{bn.site_sentence(meta, lang)}*")
        out += ['', f"**{L['crit']}:** {crit.strip() or '—'}  ", f"**{L['sev']}:** {meta.get('severity', '—')}", '']
        b = re.sub(r'(?m)^## ', '###### ', body.strip())
        if meta.get('remark') == 'optional' and L['optional'] not in b:
            b += f"\n\n*{L['optional']}*"
        out += [b, '']
        shots = sorted(glob.glob(os.path.join('shots', meta.get('shots', '') or '-', '*.png')))
        if shots:
            out += [f"*{L['shots']}:*", ''] + [f'![{os.path.basename(s)}]({s.replace(os.sep, "/")})' for s in shots] + ['']
    # annexes
    cond = opt('--clauses-conditions')
    if cond is not None or os.path.exists(os.path.join(HERE, '..', '..', 'a11y-audit', 'scripts', 'clauses.py')):
        tmp = os.path.join('out', '_clauses.md')
        os.makedirs('out', exist_ok=True)
        r = subprocess.run([sys.executable, os.path.join(HERE, '..', '..', 'a11y-audit', 'scripts', 'clauses.py'), 'report', '--object', brief.get('object', 'web') if brief.get('object') in ('web', 'mobile', 'documents', 'software') else 'web',
                            '--drafts', 'drafts', '--conditions', cond or '', '--md', tmp], capture_output=True, text=True, encoding='utf-8')
        if os.path.exists(tmp):
            out += [f"## {L['clauses']}", '', r.stdout.strip(), '', open(tmp, encoding='utf-8').read(), '']
    st = next((p for p in ('notes/statement-claims.md',) if os.path.exists(p)), None)
    if st or os.path.exists('statement.json'):
        out += [f"## {L['statement']}", '']
        if os.path.exists('statement.json'):
            s = json.load(open('statement.json', encoding='utf-8'))
            out += [f"- URL: {s.get('statement') or '—'}", f"- stav / status: {s.get('claimed_status') or '—'}; posledná kontrola / last review: {s.get('last_review') or '—'}"]
            out += [f"- {c['detail']} ({c['cls']})" for c in s.get('candidates', [])]
        if st:
            out += ['', open(st, encoding='utf-8').read()]
        out.append('')
    ways = [(p, json.load(open(p, encoding='utf-8'))) for p in ('reports/_sitemap.json', 'reports/_links.json') if os.path.exists(p)]
    if ways:
        out += [f"## {L['ways']}", '']
        for p, d in ways:
            for c in d.get('candidates', []) + d.get('problems', [])[:30]:
                out.append(f"- {c.get('check')}: {c.get('detail')} ({c.get('cls')})")
        out.append('')
    # methodology
    out += [f"## {L['method']}", '']
    method = next((v for k, v in meta_rows if re.match(r'Spôsob testovania|Method', k)), None)
    if method:
        out += [method, '']
    nv = brief.get('nvda') or {}
    if nv.get('enabled') and glob.glob('reports/nvda/*'):
        out.append(f"{L['nvda_on']}: {nv.get('mode')}, {', '.join(nv.get('browsers', []))}; model: {(brief.get('agents') or {}).get('nvda_driver', '—')}.")
    else:
        out.append(L['nvda_off'])
    fr = sorted(glob.glob('notes/final-review-*.md'))
    if fr:
        out += ['', f"{L['review']}: {os.path.basename(fr[-1])} (model {(brief.get('agents') or {}).get('final_review', '—')})."]
    base = opt('--out', os.path.join('out', f'report-{lang}'))
    os.makedirs(os.path.dirname(base) or '.', exist_ok=True)
    open(base + '.md', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print(f'{n} findings → {base}.md')
    if '--docx' in a:
        ref = opt('--reference-doc') or next((str(o)[9:] for o in brief.get('output', []) if str(o).startswith('template:') and str(o).endswith('.docx')), None)
        cmd = ['pandoc', base + '.md', '-o', base + '.docx', '--resource-path', '.', '--toc', f'--metadata=lang:{lang}']
        if ref:
            cmd += ['--reference-doc', ref]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
        print(f'→ {base}.docx' + (f' (styles from {ref})' if ref else ' (pandoc default styles — give a template for the house look)') if r.returncode == 0 else 'pandoc failed: ' + r.stderr[:300])


if __name__ == '__main__':
    main()
