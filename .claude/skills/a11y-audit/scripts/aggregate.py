"""Aggregate harness outputs across states (run in the audit folder):
    python aggregate.py <section> [--reports DIR] [labels...]
sections: axe, htmlcs, ibm, target, target-mobile, hover, focus, kbd, reflow, spacing, textzoom, struct,
          borders (1.4.11 field boundaries), forcedstates (state indicators lost in forced colours),
          patterns (heuristic candidates), interact (scripted interactions), nav (navigation across states, 2.4.5)
Labels default to every state folder in the reports dir (default ./reports).
"""
import json, os, sys, glob
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8')
argv = sys.argv[1:]
R = 'reports'
if '--reports' in argv:
    i = argv.index('--reports'); R = argv[i + 1]; del argv[i:i + 2]
sec = argv[0]
labels = argv[1:] or sorted(d for d in os.listdir(R) if not d.startswith('_') and os.path.isdir(os.path.join(R, d)))


def load(lab, name):
    p = os.path.join(R, lab, name)
    if not os.path.exists(p):
        return None
    with open(p, encoding='utf-8') as f:
        return json.load(f)


if sec == 'axe':
    agg = defaultdict(lambda: {'states': set(), 'nodes': {}})
    for lab in labels:
        d = load(lab, 'axe.json')
        if not d: continue
        for v in d['violations']:
            a = agg[(v['id'], v['impact'], v['help'])]
            a['states'].add(lab)
            for n in v['nodes']:
                key = ' '.join(map(str, n['target']))
                a['nodes'].setdefault(key, (n['html'][:200], (n.get('failureSummary') or '')[:300].replace('\n', ' ')))
    for (rid, imp, hlp), a in sorted(agg.items()):
        print(f"\n### {rid} [{imp}] {hlp}\n  states: {', '.join(sorted(a['states']))}")
        for k, (h, fs) in list(a['nodes'].items())[:12]:
            print(f"  - {k}\n      {h}\n      {fs}")
elif sec == 'htmlcs':
    agg = defaultdict(lambda: {'states': set(), 'ex': {}})
    for lab in labels:
        d = load(lab, 'htmlcs.json')
        if not d: continue
        for m in d:
            if m['type'] != 1: continue
            a = agg[(m['code'], m['msg'][:200])]
            a['states'].add(lab); a['ex'].setdefault(m['sel'], m['snip'])
    for (c, msg), a in sorted(agg.items()):
        print(f"\n### {c}\n  {msg}\n  states: {', '.join(sorted(a['states']))}")
        for s, sn in list(a['ex'].items())[:8]:
            print(f"  - {s}\n      {sn[:180]}")
elif sec == 'ibm':
    agg = defaultdict(lambda: {'states': set(), 'ex': {}})
    for lab in labels:
        d = load(lab, 'ibm.json')
        if not d: continue
        for m in d:
            a = agg[(m['ruleId'], m['level'])]
            a['states'].add(lab); a['ex'].setdefault(m['path'], (m['message'][:200], (m.get('snippet') or '')[:180]))
    for (r, lv), a in sorted(agg.items()):
        print(f"\n### {r} [{lv}]  states: {', '.join(sorted(a['states']))}")
        for p, (msg, sn) in list(a['ex'].items())[:8]:
            print(f"  - {p}\n      {msg}\n      {sn}")
elif sec in ('target', 'target-mobile'):
    seen = {}
    for lab in labels:
        d = load(lab, sec + '.json')
        if not d: continue
        for t in d:
            if t['pass']: continue
            k = (t['sel'], t['name'])
            seen.setdefault(k, (lab, t['rect'], t['conflict'], t['snip'][:150]))
    for (s, n), (lab, r, c, sn) in seen.items():
        print(f"- [{lab}] {n!r} {r['w']}x{r['h']} conflict={c}\n    {s}\n    {sn}")
elif sec == 'hover':
    seen = {}
    for lab in labels:
        d = load(lab, 'hover.json')
        if not d: continue
        for h in d:
            k = h['el']['sel']
            if k in seen: continue
            seen[k] = (lab, h['el']['name'], [v['msg'][:220] for v in h['v']][:2])
    for k, (lab, n, msgs) in seen.items():
        print(f"- [{lab}] {n!r} {k}\n    " + '\n    '.join(msgs))
elif sec in ('focus', 'kbd'):
    for lab in labels:
        d = load(lab, 'kbd.json')
        if not d: continue
        print(f"\n## {lab}: {len([s for s in d if s.get('sel')])} stops, end={d[-1] if not d[-1].get('sel') else 'max'}")
        for s in d:
            if not s.get('sel'): continue
            flags = []
            if s.get('diff') and s['diff'].get('changed') == 0: flags.append('NO-VISIBLE-CHANGE')
            if s.get('diff') and 0 < s['diff'].get('changed', 0) < 40: flags.append(f"tiny-change({s['diff']['changed']}px)")
            if not s.get('visible'): flags.append('INVISIBLE')
            if s.get('obscured', {}).get('ratio', 0) >= 0.3: flags.append(f"obscured {s['obscured']['ratio']:.0%} by {s['obscured']['by']}")
            if isinstance(s.get('focusContrast'), list) and s['focusContrast']: flags.append('FOCUS-CONTRAST: ' + s['focusContrast'][0][:160])
            if sec == 'kbd' or flags:
                print(f"  {s['i']:>3} {s.get('shot') or '-':>8} {s['role']}:{(s['name'] or '')[:50]!r} {' | '.join(flags)}")
elif sec == 'reflow':
    for lab in labels:
        d = load(lab, 'reflow.json')
        if not d or not d['horizontalScroll']: continue
        print(f"\n## {lab}: scrollWidth {d['scrollWidth']} > {d['clientWidth']}")
        for o in d['offenders'][:10]:
            print(f"  - {o['sel']} {o['rect']}\n      {o['snip'][:160]}")
elif sec in ('spacing', 'textzoom'):
    for lab in labels:
        d = load(lab, sec + '.json')
        if not d: continue
        nc = d['newlyClipped']
        extra = f" reflow={d['reflow']['horizontalScroll']}" if 'reflow' in d else ''
        if nc or extra.endswith('True'):
            print(f"\n## {lab}: {len(nc)} newly clipped{extra}")
            for c in nc[:10]:
                print(f"  - {c['sel']} {c['text'][:60]!r} clipX={c['clipX']} clipY={c['clipY']} ell={c['ellipsis']}")
elif sec == 'borders':
    seen = {}
    for lab in labels:
        d = load(lab, 'borders.json')
        if not d: continue
        for b in d:
            if b['pass']: continue
            k = (b['kind'], b.get('border'), b.get('parentBackground'), b.get('name'))
            seen.setdefault(k, []).append((lab, b['sel'], b['borderRatio'], b['backgroundRatio'], b.get('note', '')))
    for (kind, border, bg, name), where in seen.items():
        lab, sel, br, bgr, note = where[0]
        print(f"- {kind} {name!r}: border {border} on {bg} = {br}:1, field background {bgr}:1 {note}")
        print(f"    {sel}  [{len(where)}x, e.g. {lab}]")
elif sec == 'forcedstates':
    for lab in labels:
        d = load(lab, 'forced-states.json')
        if not d or not d.get('findings'): continue
        print(f"\n## {lab}")
        for f in d['findings']:
            print(f"  {f['verdict']}: {f['kind']}")
            print(f"    state: {f['state']['sel']} {f['state']['text']!r}")
            print(f"    peer:  {f['peer']['sel']} {f['peer']['text']!r}")
elif sec == 'struct':
    for lab in labels:
        d = load(lab, 'struct.json')
        if not d: continue
        print(f"\n## {lab}: title={d['title']!r} lang={d['lang']!r}")
        print('  landmarks:', [(l['role'], l['name']) for l in d['landmarks']])
        print('  headings:', [(h['level'], h['text'][:40]) for h in d['headings']])
        if d['duplicateIds']: print('  dupIds:', d['duplicateIds'])
        if d['mouseOnly']: print('  mouseOnly:', [(m['tag'], m['name'], m['sel']) for m in d['mouseOnly']][:8])
        if d['pointerNonFocusable']: print('  pointerNonFocusable:', [(m['tag'], m['text'][:30], m['sel']) for m in d['pointerNonFocusable']][:8])
        if d['ariaHiddenFocusable']: print('  ariaHiddenFocusable:', [m['sel'] for m in d['ariaHiddenFocusable']])
        if d['liveRegions']: print('  live:', d['liveRegions'][:5])
        bad = [f for f in d['fields'] if f['visible'] and not f['accName']]
        if bad: print('  fields w/o name:', [(f['type'], f['sel']) for f in bad])
        print('  fields:', [(f['type'], f['accName'], f['autocomplete'], f['required']) for f in d['fields'] if f['visible']][:10])
        nb = [b for b in d['buttons'] if not (b['name'] or '').strip()]
        if nb: print('  buttons w/o name:', [(b['sel'], b['title']) for b in nb])
        nl = [l for l in d['links'] if not (l['name'] or '').strip()]
        if nl: print('  links w/o name:', [(l['sel'], l['href']) for l in nl])
        tb = [l for l in d['links'] if l['target'] == '_blank']
        if tb: print('  target=_blank:', [(l['name'][:40], l['href']) for l in tb][:8])
        ifr = d['iframes']
        if ifr: print('  iframes:', ifr)
elif sec in ('patterns', 'interact'):
    # candidates from lib/patterns.js / lib/interact.cjs, grouped by check; every one is verified before writing up
    agg = defaultdict(lambda: {'states': set(), 'items': {}, 'criterion': '', 'cls': '', 'remark': ''})
    for lab in labels:
        d = load(lab, 'patterns.json' if sec == 'patterns' else 'interact.json')
        if not d: continue
        cands = d if sec == 'patterns' else d.get('candidates', [])
        for c in cands:
            if c.get('cls') == 'info': continue
            a = agg[c['check']]; a['states'].add(lab); a['criterion'] = c.get('criterion', ''); a['cls'] = c.get('cls', ''); a['remark'] = c.get('remark', '')
            a['items'].setdefault((c.get('sel') or '') + '|' + c.get('detail', ''), c)
    for check, a in sorted(agg.items(), key=lambda kv: (kv[1]['cls'] != 'failure', kv[0])):
        rm = ' (remark: optional fix)' if a['remark'] else ''
        print(f"\n### {check} [{a['cls']}] {a['criterion']}{rm}\n  states: {', '.join(sorted(a['states']))}")
        for c in list(a['items'].values())[:10]:
            print(f"  - {c.get('sel', '')[:110]}\n      {c.get('detail', '')[:260]}")
    if sec == 'patterns':
        # the same visual pattern coded in different ways across the site (house rule 2026-10-06: card groups)
        variants = defaultdict(set)
        eyebrows = {}
        for lab in labels:
            for c in load(lab, 'patterns.json') or []:
                if c.get('check') == 'card-group-not-list':
                    variants[c.get('variant', '?')].add(lab)
                if c.get('check') == 'eyebrow-inventory':
                    for e in c.get('eyebrows', []):
                        eyebrows.setdefault((e['eyebrow'], e['heading']), set()).add(lab)
        if variants:
            print(f"\n### card groups by structure — {len(variants)} variant(s): " + '; '.join(f"<{v}> in {', '.join(sorted(ls))}" for v, ls in sorted(variants.items())))
        if eyebrows:
            print(f"\n### eyebrow labels above headings ({len(eyebrows)}) — for the NVDA planner (informative or decorative?)")
            for (e, h), ls in sorted(eyebrows.items()):
                print(f"  - „{e}“ above „{h}“ ({len(ls)} state(s))")
elif sec == 'nav':
    # navigation compared across states: 3.2.3 consistent navigation, information-architecture gaps; 2.4.5 info
    seqs = {}; ways = {}
    for lab in labels:
        d = load(lab, 'patterns.json')
        if not d: continue
        for c in d:
            if c['check'] == 'nav-inventory':
                for n in c.get('navs', []):
                    key = n.get('name') or n.get('sel')
                    seqs.setdefault(key, {})[lab] = [l[0] for l in n['links']]
            if c['check'] == 'multiple-ways-info':
                ways[lab] = (c.get('search'), c.get('sitemap'))
    for key, per in seqs.items():
        variants = defaultdict(list)
        for lab, links in per.items(): variants[tuple(links)].append(lab)
        print(f"\n### navigation „{key}“ — {len(variants)} variant(s) across {len(per)} states")
        base = max(variants.items(), key=lambda kv: len(kv[1]))[0]
        for links, labs in sorted(variants.items(), key=lambda kv: -len(kv[1])):
            if links == base:
                print(f"  most common ({len(labs)}): {' | '.join(links)}")
                continue
            missing = [x for x in base if x not in links]; extra = [x for x in links if x not in base]
            order = 'same items, different order' if not missing and not extra else ''
            print(f"  {', '.join(labs[:6])}{'…' if len(labs) > 6 else ''}: missing {missing or '—'}; extra {extra or '—'} {order}")
    if ways:
        s = sum(1 for v in ways.values() if v[0]); m = sum(1 for v in ways.values() if v[1])
        print(f"\n### 2.4.5 multiple ways: search on {s}/{len(ways)} states, sitemap link on {m}/{len(ways)} states")
elif sec == 'media':
    # media inventory across states: decides the media clauses (clauses.py --conditions video=yes|no) and prompts checks
    items = {}
    for lab in labels:
        d = load(lab, 'patterns.json')
        for c in (d or []):
            if c['check'] == 'media-inventory':
                for m in c.get('media', []):
                    items.setdefault((m['kind'], m.get('src') or m.get('sel')), []).append(lab)
    print(f"{len(items)} distinct media item(s)")
    for (kind, src), labs in sorted(items.items()):
        print(f"  {kind}: {src}  — {', '.join(labs[:4])}{'…' if len(labs) > 4 else ''}")
    video = any(k in ('video', 'embedded player') for k, _ in items)
    print(f"\nclauses.py --conditions video={'yes' if video else 'no'}  (media clauses 1.2.x / EN 7.x {'apply' if video else 'do not apply'})")
