# -*- coding: utf-8 -*-
"""New-audit build: drafts/<NN-key>.md -> out/<key>.html|.title|.meta.json + out/_order.json + manifest.

Run in the audit folder (needs the brief: audit.yaml, or audit.json in older folders). For findings that do not exist in Basecamp yet — the counterpart of
build_notes.py, which merges drafts into existing intake to-dos. Screenshots are not embedded here; they are
attached at create time (create_todos.py), so out/<key>.html is text only.

Checks every draft: known group and severity, severity in text == frontmatter, the three section labels, the house
remedy phrase (or, for findings taken over from someone else's report that proposes none, "The test report proposes
no remedy" / „Správa z testovania nenavrhuje riešenie“), no "čítačka", screenshots present when `shots:` is set,
cross-references point to existing keys. Exit code 1 if any check fails.

Language (the brief's `language`): section labels, severity words and the whole-site lead sentence follow it; inside a
group findings are ordered by severity on the same scale in both languages — or by draft key with `basecamp.order: key`
in the brief, which keeps a source report's numbering (the audited app Android notes, 2026-10-07: keys 1-1-…, 1-2-…). Cross-references [[key|label]] render as
the label only until the target to-do exists; once bc-state.json holds its URL (after `create_todos.py todos`), the
label becomes a link — re-run build_new.py, then `create_todos.py links` pushes the linked texts.

Usage: python build_new.py
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_common import bn, SEVERITIES, SEVERITIES_EN, REF, drafts, language, load_config, sev_index  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')


def main():
    cfg = load_config()
    groups = cfg['groups']
    paths = drafts()
    keys = {os.path.splitext(os.path.basename(p))[0] for p in paths}
    os.makedirs('out', exist_ok=True)
    lang = language(cfg)
    en = lang == 'en'
    sevs = SEVERITIES_EN if en else SEVERITIES
    st = json.load(open('bc-state.json', encoding='utf-8')) if os.path.exists('bc-state.json') else {}
    bc_url = {k: v['url'] for k, v in (st.get('todos') or {}).items() if v.get('url')}
    rows, problems, warnings = [], [], []
    by_key = (cfg.get('basecamp') or {}).get('order') == 'key'    # keep the drafts' key order inside each group
    from finding_ids import embed_of, draft_rec, footer_lines      # finding IDs (references/finding-id.md)
    embed, id_proj = embed_of(cfg)
    for path in paths:
        meta, md = bn.parse_draft(path)
        key = meta.get('key') or os.path.splitext(os.path.basename(path))[0]
        if key != os.path.splitext(os.path.basename(path))[0]:
            problems.append(f'{key}: frontmatter key differs from file name {path}')
        if meta.get('group') not in groups: problems.append(f'{key}: group {meta.get("group")!r} not in the brief (basecamp.groups)')
        if meta.get('severity') not in sevs: problems.append(f'{key}: bad severity {meta.get("severity")!r}')
        m = re.search(r'(?:Závažnosť|Severity): \*\*(\S+)\*\*', md)
        if not m or m.group(1) != meta.get('severity'):
            problems.append(f'{key}: severity in text ({m and m.group(1)}) != frontmatter ({meta.get("severity")})')
        labels = ('## Problem description', '## Impact', '## Effective remediation') if en else ('## Popis problému', '## Dopad', '## Efektívne riešenie')
        for label in labels:
            if label not in md: problems.append(f'{key}: missing {label}')
        if not en and 'čítačk' in md.lower(): problems.append(f'{key}: forbidden term „čítačka“ (software = čítač obrazovky)')
        if not en and re.search(r'zameriteľn|zaškrtávac', md, re.I):
            problems.append(f'{key}: wrong term „zameriteľný“ / „zaškrtávací“ (správne: zamerateľný, začiarkavacie pole)')
        if not re.search(r'Pre splnenie (kritéria|kritérií|požiadavky)|To meet the (success criterion|criteria|requirement)'
                         r'|Správa z testovania nenavrhuje riešenie|The test report proposes no remedy', md) and meta.get('class', 'failure') == 'failure':
            problems.append(f'{key}: remedy does not start with the house phrase („Pre splnenie kritéria úspešnosti …“ / „To meet the success criterion …“)')
        for target, _ in REF.findall(md):
            if target not in keys: problems.append(f'{key}: cross-reference to unknown finding {target}')
        # brevity (finding-structure.md § 3b, an earlier audit 20. 11. 2026): a warning, not a failure — a long body needs a reason
        prose = len(re.sub(r'```.*?```', '', md, flags=re.S).strip())
        if prose > 1800:
            warnings.append(f'{key}: body {prose} characters without code blocks — the house limit is 1 800 '
                            '(finding-structure.md § 3b)')
        shots = sorted(os.path.join('shots', meta['shots'], f) for f in os.listdir(os.path.join('shots', meta['shots']))
                       if f.lower().endswith('.png')) if meta.get('shots') and os.path.isdir(os.path.join('shots', meta['shots'])) else []
        if meta.get('shots') and not shots: problems.append(f'{key}: no PNG in shots/{meta["shots"]}')
        for u in re.split(r'[\s,]+', meta.get('url', '').strip()):
            if u and not u.startswith(('http://', 'https://')): problems.append(f'{key}: url {u!r} is not an http(s) URL')
        # Basecamp: a link to the target to-do once it exists (bc-state.json), the label alone before that
        body = REF.sub(lambda m: f'[{m.group(2)}]({bc_url[m.group(1)]})' if m.group(1) in bc_url else m.group(2), md)
        html = bn.lead_para(meta, lang) + bn.SPACER + bn.render_body(body)
        footer = []          # the finding-ID footer: create_todos.py puts it after the screenshots, or posts a comment
        if embed != 'none':
            if not meta.get('fid'):
                problems.append(f'{key}: no fid — run finding_ids.py assign (the brief embeds finding IDs: {embed})')
            else:
                try:
                    footer = footer_lines(draft_rec(meta, id_proj, lang), lang)
                except (ValueError, KeyError) as e:
                    problems.append(f'{key}: footer — {e}')
        open(os.path.join('out', key + '.html'), 'w', encoding='utf-8').write(html)
        open(os.path.join('out', key + '.title'), 'w', encoding='utf-8').write(meta['title'])
        json.dump({'key': key, 'title': meta['title'], 'group': meta['group'], 'severity': meta['severity'], 'class': meta.get('class', 'failure'), 'remark': meta.get('remark'),
                   'tags': [t.strip() for t in meta.get('tags', '').strip('[] ').split(',') if t.strip()],   # Basecamp boosts (boost_tags.py)
                   'shots': [s.replace('\\', '/') for s in shots],
                   'fid': meta.get('fid'), 'embed': embed, 'footer': footer},
                  open(os.path.join('out', key + '.meta.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        rows.append((groups.index(meta['group']) if meta['group'] in groups else 99,
                     0 if by_key else sev_index(meta['severity']),
                     key, meta['severity'], len(shots), len(bn.TAG.sub('', html)), meta['title'], meta['group']))
    rows.sort()
    json.dump([r[2] for r in rows], open(os.path.join('out', '_order.json'), 'w', encoding='utf-8'), indent=1)
    cur = None
    for _, _, key, sev, n, chars, title, group in rows:
        if group != cur:
            print(f'\n## {group}'); cur = group
        print(f'  {key:<22} {sev:<8} shots={n} chars={chars:>5}  {title}')
    print(f'\n{len(rows)} findings · ' + ', '.join(f'{s} {sum(1 for r in rows if r[3] == s)}' for s in sevs)
          + f' · {sum(r[4] for r in rows)} screenshots')
    if warnings:
        print('\nWARNINGS (brevity):', *warnings, sep='\n  ')
    print('\nPROBLEMS:' if problems else '\nchecks OK', *problems, sep='\n  ')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
