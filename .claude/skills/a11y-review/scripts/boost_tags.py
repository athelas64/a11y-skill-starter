# -*- coding: utf-8 -*-
"""Tags on Basecamp to-dos, as boosts — severity as a coloured dot on every open to-do, 🐞 on functional findings, and
whatever the draft's `tags:` line asks for (e.g. `tags: security` → 🚨). Basecamp only: GitHub issues have labels.

Basecamp to-dos have no tags; a boost (at most 16 characters, emoji allowed, shown under the to-do) is the only element
that looks like one (the user's idea, an audited app audit, 9.10.2026). Boosts are posted as the CLI user and cannot be
edited, only deleted and created again; boosting someone else's to-do may notify its creator.

Run in the audit folder after `create_todos.py todos|update` (Mode B) or `apply_notes.py` (Mode A) — and after
`build_new.py` whenever a severity, class or tags line changed. Like every Basecamp write: after the user's sign-off;
--dry-run shows what would change.

Where the tags come from, for each open to-do of the list (fetched live):
  Mode B  bc-state.json todos → out/<key>.meta.json: severity, class, tags (build_new.py copies them from the draft)
  Mode A  drafts whose `id:` is the to-do id, in --intake DIR (default drafts/; repeatable): severity, class and tags
          from the frontmatter, else from the text — "Severity: **…**" / „Závažnosť: **…**“, and "No success criterion
          is violated" / „bez porušenia kritéria úspešnosti“ for the class functional
  --from-text  for the remaining to-dos (another auditor's, written in the house format): severity and class from the
          stored description — the "Severity: …" line and "No success criterion is violated"
A to-do with no source is reported UNKNOWN and left alone.

What is written (dots in the severity's own language, the rest in the brief's language):
  severity    🔴 critical · 🟠 high · 🟡 medium · ⚪ low  (🔴 kritická · 🟠 vysoká · 🟡 stredná · ⚪ nízka) — exactly one;
              a dot that no longer matches the severity is deleted and created anew
  functional  🐞 bug (🐞 chyba)
  tags:       comma-separated; security → 🚨 security (🚨 bezpečnosť); any other value is used as written (≤ 16 characters)
Tags are only added. A managed tag (🐞, 🚨, a value from some draft's tags:) that a to-do no longer needs is reported
EXTRA and kept — unless --prune. Other boosts (people's own) are never touched.

Usage: python boost_tags.py [--dry-run] [--prune] [--list ID] [--intake DIR …] [--from-text]
       python boost_tags.py check [--list ID] [--intake DIR …] [--from-text]   read-only; exit 1 when any to-do differs
A run that writes remembers its --intake folders and --from-text in bc-state.json (`tags`); later runs reuse them, and
final_review.py prepare runs the same check (one boost call per open to-do) once tags exist, listing differences.
"""
import collections, glob, json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_common import bn, bc, language, load_config  # noqa: E402
from bcverify import without_footer  # noqa: E402

SEV_TAGS = {'critical': '🔴 critical', 'high': '🟠 high', 'medium': '🟡 medium', 'low': '⚪ low',
            'kritická': '🔴 kritická', 'vysoká': '🟠 vysoká', 'stredná': '🟡 stredná', 'nízka': '⚪ nízka'}
DOTS = ('🔴', '🟠', '🟡', '⚪')
NAMED = {'en': {'functional': '🐞 bug', 'security': '🚨 security'},
         'sk': {'functional': '🐞 chyba', 'security': '🚨 bezpečnosť'}}
MAX = 16
SEV_TEXT = re.compile(r'(?:Závažnosť|Severity): \*\*([^*]+)\*\*')
SEV_STORED = re.compile(r'(?:Závažnosť|Severity):\s*([^\s—–,.;:]+)')     # the same line in a stored description, tags removed
FUNCTIONAL_TEXT = re.compile(r'No success criterion is violated|bez porušenia kritéria úspešnosti', re.I)
LOG = None


def log(*a):
    global LOG
    s = ' '.join(str(x) for x in a); print(s, flush=True)
    if LOG is None:
        LOG = open('bc-apply.log', 'a', encoding='utf-8')
    LOG.write(time.strftime('%Y-%m-%d %H:%M:%S ') + 'tags ' + s + '\n'); LOG.flush()


def split_tags(v):
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [x.strip() for x in re.split(r',', (v or '').strip('[] ')) if x.strip()]


def sources(intake):
    """{to-do id: (label, severity, class, [tags])} from bc-state.json + out/ (Mode B) and id-drafts (Mode A)."""
    st = json.load(open('bc-state.json', encoding='utf-8')) if os.path.exists('bc-state.json') else {}
    out = {}
    for key, rec in (st.get('todos') or {}).items():
        p = os.path.join('out', key + '.meta.json')
        if rec.get('id') and os.path.exists(p):
            m = json.load(open(p, encoding='utf-8'))
            out[int(rec['id'])] = (key, m.get('severity'), m.get('class') or 'failure', split_tags(m.get('tags')))
    for d in intake:
        for p in sorted(glob.glob(os.path.join(d, '*.md'))):
            try:
                meta, md = bn.parse_draft(p)
            except ValueError:
                continue
            if not str(meta.get('id', '')).isdigit():
                continue                        # NN-key drafts (Mode B) get their to-do id from bc-state.json
            m = SEV_TEXT.search(md)
            sev = meta.get('severity') or (m.group(1).strip() if m else None)
            cls = meta.get('class') or ('functional' if FUNCTIONAL_TEXT.search(md) else 'failure')
            out.setdefault(int(meta['id']), ('intake ' + meta['id'], sev, cls, split_tags(meta.get('tags'))))
    return out


def wanted(sev, cls, tags, names):
    w = [SEV_TAGS[sev]] if sev in SEV_TAGS else []
    if cls == 'functional':
        w.append(names['functional'])
    w += [names.get(t, t) for t in tags]
    return list(dict.fromkeys(w))


def boosts(tid, project):
    r = bc('boost', 'list', str(tid), '--in', str(project))
    if not r.get('ok') or not isinstance(r.get('data', []), list):      # no boosts: ok, no `data` ("0 boosts")
        raise RuntimeError('boost list %s: %s' % (tid, r.get('error') or r.get('raw')))
    return [(b['id'], b.get('content') or '') for b in r.get('data') or []]


def plan(want, have, managed, prune):
    """(add, delete, extra): contents to create, (id, content) boosts to delete, managed contents kept although unwanted."""
    dot = next((w for w in want if w.startswith(DOTS)), None)
    delete, seen = [], set()
    for bid, c in have:
        if c.startswith(DOTS) and c != dot:
            delete.append((bid, c))             # a stale or second severity dot
        elif c in want and c in seen:
            delete.append((bid, c))             # the same tag twice
        elif prune and c in managed and c not in want:
            delete.append((bid, c))
        seen.add(c)
    left = {c for bid, c in have if (bid, c) not in delete}
    add = [w for w in want if w not in left]
    extra = [c for bid, c in have if c in managed and c not in want and (bid, c) not in delete]
    return add, delete, extra


def from_text(t):
    """(label, severity, class, []) from a stored to-do in the house format, or None."""
    text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', without_footer(t.get('description'))))  # the finding's own text
    m = SEV_STORED.search(text)
    if not m:
        return None
    return ('text', m.group(1), 'functional' if FUNCTIONAL_TEXT.search(text) else 'failure', [])


def compare(cfg, list_id, intake, prune=False, text=False):
    """[(todo, label, want, have, add, delete, extra, problem)] for every open to-do of the list, as stored now."""
    project = cfg['basecamp']['project']
    names = NAMED.get(language(cfg), NAMED['en'])
    src = sources(intake)
    managed = {v for n in NAMED.values() for v in n.values()} | {
        names.get(t, t) for _, _, _, tags in src.values() for t in tags}
    r = bc('todos', 'list', '--list', str(list_id), '--in', str(project), '--all')
    if not r.get('ok') or not isinstance(r.get('data'), list):
        raise RuntimeError('todos list %s: %s' % (list_id, r.get('error') or r.get('raw')))
    rows = []
    for t in [t for t in r['data'] if not t.get('completed')]:
        tid = t['id']
        found = src.get(tid) or (from_text(t) if text else None)
        if not found:
            rows.append((t, '?', [], [], [], [], [], 'UNKNOWN — no draft or bc-state entry for this to-do'
                         + ('' if text else ' (--from-text reads a stored "Severity:" line)'))); continue
        label, sev, cls, tags = found
        want = wanted(sev, cls, tags, names)
        long = [w for w in want if len(w) > MAX]
        problem = ('no severity (%r)' % sev if sev not in SEV_TAGS else
                   'longer than %d characters: %s' % (MAX, long) if long else None)
        have = boosts(tid, project)
        add, delete, extra = plan(want, have, managed, prune) if not problem else ([], [], [])
        rows.append((t, label, want, have, add, delete, extra, problem))
    return rows


def check_list(cfg):
    """Read-only lines for final_review.py: one per open to-do whose tags differ (empty = all as wanted). Uses the list
    and the --intake folders of the last boost_tags.py run (bc-state.json `tags`)."""
    st = json.load(open('bc-state.json', encoding='utf-8')) if os.path.exists('bc-state.json') else {}
    if not (st.get('tags') and st.get('list')):
        return []                               # tags were never written for this list
    lines = []
    for t, label, want, have, add, delete, extra, problem in compare(cfg, st['list'], st['tags'].get('intake', ['drafts']),
                                                                     text=bool(st['tags'].get('from_text'))):
        if problem or add or delete:
            lines.append('%s %s: %s' % (t['id'], label, problem or 'missing %s%s' % (
                add, ', to delete %s' % [c for _, c in delete] if delete else '')))
    return lines


def main(a):
    cfg = load_config()
    mode = 'check' if 'check' in a else 'dry' if '--dry-run' in a else 'apply'
    prune = '--prune' in a
    st = json.load(open('bc-state.json', encoding='utf-8')) if os.path.exists('bc-state.json') else {}
    intake = ([a[i + 1] for i, x in enumerate(a) if x == '--intake' and i + 1 < len(a)]
              or (st.get('tags') or {}).get('intake') or ['drafts'])
    text = '--from-text' in a or bool((st.get('tags') or {}).get('from_text'))
    list_id = a[a.index('--list') + 1] if '--list' in a else st.get('list')
    if not list_id:
        raise SystemExit('no list: bc-state.json has none — pass --list ID')
    project = cfg['basecamp']['project']
    rows = compare(cfg, list_id, intake, prune, text)
    n = collections.Counter()
    log('== list %s: %d open to-do(s)%s' % (list_id, len(rows), {'dry': ' — DRY RUN', 'check': ' — CHECK'}.get(mode, '')))
    for t, label, want, have, add, delete, extra, problem in rows:
        tid = t['id']
        if problem:
            n['problem'] += 1; log('SKIP', tid, label, problem, '|', t['content'][:60]); continue
        if extra:
            n['extra'] += 1; log('EXTRA', tid, label, 'kept (no longer wanted):', extra)
        if not add and not delete:
            n['ok'] += 1; continue
        if mode != 'apply':
            n['differ'] += 1
            log('WOULD' if mode == 'dry' else 'DIFF ', tid, label, 'add', add, 'delete', [c for _, c in delete],
                '| has', [c for _, c in have]); continue
        for bid, c in delete:
            bc('boost', 'delete', str(bid), '--in', str(project))
        for w in add:
            bc('boost', 'create', str(tid), w, '--in', str(project))
        after = [c for _, c in boosts(tid, project)]
        good = (all(after.count(w) == 1 for w in want) and [c for c in after if c.startswith(DOTS)] == want[:1]
                and not (prune and any(c in [x for _, x in delete] and c not in want for c in after)))
        n['changed' if good else 'fail'] += 1
        log('OK  ' if good else 'FAIL', tid, label, 'added', add, 'deleted', [c for _, c in delete], '| now', after)
    log('totals:', dict(n))
    if mode == 'apply' and str(list_id) == str(st.get('list')):
        st['tags'] = {'intake': intake, 'from_text': text, 'last_run': time.strftime('%Y-%m-%d %H:%M')}   # for `check`, final_review.py
        json.dump(st, open('bc-state.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 1 if n['fail'] or n['problem'] or (mode == 'check' and n['differ']) else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
