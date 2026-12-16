# -*- coding: utf-8 -*-
"""Final review — the last step of every audit: one sub-agent on the brief's `agents.final_review` model (default
fable) reviews what was PUBLISHED, as stored, not the drafts.

    python final_review.py prepare [--date YYYY-MM-DD] [--channels basecamp,github,report,statement] [--no-links]
    python final_review.py check [notes/final-review-<date>.md]

Run in the audit folder.
prepare  discovers the published items (bc-state.json or state.json → Basecamp to-dos, gh-state.json → GitHub issues,
         out/report-*.md, the a11y-statement results), fetches each as stored (basecamp api, gh issue view) into
         notes/final-review/<date>/items/, runs the mechanical checks (quotes against the captures, terminology,
         notation, house sections, personal data in public channels, links and images for logged-out visitors,
         titles vs drafts, completeness per publish class, the a11y-nvda REPORT.md and re-test state in
         nvda/state.json) and writes notes/final-review/<date>/brief.md — the
         reviewer's complete task. It prints the model and the prompt for the sub-agent.
check    validates the reviewer's result table: one row per item with a mark per dimension (real, sense, terms,
         filing, severity, evidence, house, privacy), a verdict that follows from the marks (OK / CORRECTION /
         FALSE-POSITIVE), and a correction line with evidence and fix for every failed dimension. Exit code 1 otherwise.
The reviewer is read-only: it writes only notes/final-review-<date>.md. Corrections are verified by the main agent,
shown to the user, and applied after sign-off through the normal paths (apply_notes.py, gh_apply.py refs).
"""
import concurrent.futures as cf, datetime as dt, glob, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from audit_common import bc_api, bn, brief_name, drafts, load_config  # noqa: E402
from bcverify import text_of  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
SECTIONS = {'sk': ['Popis problému', 'Dopad', 'Efektívne riešenie'], 'en': ['Problem description', 'Impact', 'Effective remediation']}
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
PHONE = re.compile(r'(?<![\w/])(?:\+421|00421|0)\s?9\d{2}\s?\d{3}\s?\d{3}(?!\d)')
URL = re.compile(r'https?://[^\s)<>"\]]+')
SAFE_MAIL = re.compile(r'@(example\.(com|org|net)|slovensko\.digital|users\.noreply\.github\.com)$', re.I)
EN_TERMS = re.compile(r'(?<![\w.-])(focus|label|placeholder|landmarks?|screen reader|tooltip|toggle|dropdown|checkbox|radio button|tab order|skip link|alt text)(?![\w-])', re.I)
CODEISH = re.compile(r'(?s)```.*?```|<pre.*?</pre>|<code.*?</code>|`[^`\n]*`|\]\([^)]*\)|https?://\S+|\([^)]*\)|<[^>]+>')


def opt(a, k, d=None):
    return a[a.index(k) + 1] if k in a else d


def gh(*args):
    p = subprocess.run(['gh', *args], capture_output=True, text=True, encoding='utf-8')
    return json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip().startswith('{') else None


def discover(cfg, channels):
    """[(channel, key, url, title, text, extra)] as stored now."""
    items = []
    if 'basecamp' in channels:
        st = next((json.load(open(p, encoding='utf-8')) for p in ('bc-state.json', 'state.json') if os.path.exists(p)), {})
        project = (cfg.get('basecamp') or {}).get('project')
        for key, rec in sorted((st.get('todos') or {}).items()):
            j = bc_api('get', f'/buckets/{project}/todos/{rec["id"]}.json') if project else {}
            d = j.get('data', j) if isinstance(j, dict) else {}
            desc = d.get('description') or ''
            items.append(('basecamp', key, rec.get('url', ''), d.get('content') or d.get('title') or '?', text_of(desc),
                          {'attachments': desc.count('<bc-attachment'), 'html': desc, 'error': None if d else str(j)[:200]}))
    if 'github' in channels and os.path.exists('gh-state.json'):
        repo = (cfg.get('github') or {}).get('repo')
        for key, rec in sorted((json.load(open('gh-state.json', encoding='utf-8')).get('issues') or {}).items()):
            j = gh('issue', 'view', str(rec['number']), '-R', repo, '--json', 'title,body,url,state,labels') or {}
            items.append(('github', key, j.get('url', rec.get('url', '')), j.get('title', '?'), j.get('body', ''),
                          {'number': rec['number'], 'state': j.get('state'), 'labels': [l['name'] for l in j.get('labels', [])],
                           'error': None if j else 'gh issue view failed'}))
    if 'report' in channels:
        for p in sorted(glob.glob(os.path.join('out', 'report-*.md'))):
            items.append(('report', os.path.basename(p), p, os.path.basename(p), open(p, encoding='utf-8').read(),
                          {'docx': os.path.exists(p[:-3] + '.docx')}))
    if 'statement' in channels:
        for p in [x for x in ('notes/statement-claims.md', 'statement.json') if os.path.exists(x)] + sorted(glob.glob('out/statement-*.md')):
            items.append(('statement', os.path.basename(p), p, os.path.basename(p), open(p, encoding='utf-8').read(), {}))
    return items


def nvda_facts(brief, dr):
    """The a11y-nvda run as the reviewer needs it: REPORT.md (models, versions, verified quotes), the single re-test
    (nvda/state.json), and drafts that rest on speech although the run was never reported."""
    notes, report = [], os.path.join('reports', 'nvda', 'REPORT.md')
    transcripts = sorted(glob.glob(os.path.join('reports', 'nvda', '*.txt')))
    enabled = bool((brief.get('nvda') or {}).get('enabled'))
    if not (enabled or transcripts or os.path.exists(report)):
        return notes
    st = {}
    if os.path.exists(os.path.join('nvda', 'state.json')):
        st = json.load(open(os.path.join('nvda', 'state.json'), encoding='utf-8'))
    if os.path.exists(report):
        head = open(report, encoding='utf-8').read()
        models = sorted(set(m.lower() for m in re.findall(r'(?i)\b(fable|opus|sonnet|haiku)\b', head)))
        notes.append(f'NVDA: {report} ({len(transcripts)} transcript(s); models named: {", ".join(models) or "NONE — the report must name them"})'
                     ' — check every speech-based claim against it and the transcripts (line numbers)')
    else:
        notes.append(f'NVDA: no {report} although {"the brief enables NVDA" if enabled else "transcripts exist"} — speech-based '
                     'claims are not verified by the planner (a11y-nvda protocol step 5)')
    notes.append('NVDA re-test: ' + (f'used ({st.get("retest_file", "?")}, started {st.get("retest_started", "?")})'
                                     if st.get('retest') == 'used' else 'not used'))
    if not os.path.exists(report):
        rest = [k for k, (meta, body, _) in dr.items() if re.search(r'\bNVDA\b', body)]
        if rest:
            notes.append('drafts that cite NVDA without a REPORT.md: ' + ', '.join(rest))
    return notes


def mechanical(items, cfg, lang, links=True):
    """Per item a list of issues the reviewer must confirm or dismiss; plus audit-wide notes."""
    brief = cfg.get('brief') or {}
    pub = brief.get('publish_classes') or {}
    dr = {}
    for p in drafts():
        meta, body = bn.parse_draft(p)
        dr[os.path.basename(p)[:-3]] = (meta, body, p)
    res, notes = {}, []
    public = {'github', 'report'}
    urls = {}
    for ch, key, url, title, text, extra in items:
        iss = []
        if extra.get('error'):
            iss.append(f'could not fetch: {extra["error"]}')
        if lang == 'sk' and re.search(r'čítačk', text + title, re.I):
            iss.append('„čítačka“ — a software screen reader is „čítač obrazovky“')
        if lang == 'sk' and re.search(r'zameriteľn|zaškrtávac', text + title, re.I):
            iss.append('„zameriteľný“ / „zaškrtávací“ — the terms are „zamerateľný“ and „začiarkavacie pole“')
        if lang == 'sk':
            src = extra.get('html') or text      # Basecamp: the stored HTML still marks code
            plain = re.sub(CODEISH, ' ', src)    # code blocks, inline code, link targets, URLs, parentheses, tags may hold English
            plain = re.sub(r'„[^“]*“', ' ', plain)   # verbatim quotes too: NVDA speech („…, radio button, …“), an earlier audit 12. 11. 2026
            eng = sorted({m.lower() for m in EN_TERMS.findall(plain)})
            if eng:
                iss.append('English term(s) outside code/parentheses: ' + ', '.join(eng) + ' — check the house term (finding-structure.md §5)')
        if lang == 'sk' and re.search(r'\d\.\d+\s?:\s?1\b', text):
            iss.append('contrast ratio with a decimal point — house notation is „4,5 : 1“')
        if re.search(r'\d[.,]\d+:1\b', text):
            iss.append('contrast ratio without spaces around the colon')
        if ch in ('basecamp', 'github'):
            miss = [s for s in SECTIONS.get(lang, []) if s not in text]
            if miss:
                iss.append('house sections missing: ' + ', '.join(miss))
            if key in dr:
                dt_title = dr[key][0].get('title', '')
                if ch == 'basecamp' and title.strip() != dt_title.strip():
                    iss.append(f'title differs from the draft: stored „{title}“ / draft „{dt_title}“')
                if ch == 'github':      # GitHub titles are title_prefix + the draft title without its criteria (gh_bodies.py)
                    sent = os.path.join('gh', key + '.title')
                    want = (open(sent, encoding='utf-8').read().strip() if os.path.exists(sent) else
                            (cfg.get('github') or {}).get('title_prefix', '') + re.sub(r'^(\d+(?:\.\d+)+(?:;\s*\d+(?:\.\d+)+)*)(\s+\([^)]*\))?\s+', '', dt_title))
                    if title.strip() != want:
                        iss.append(f'title differs from what was sent: stored „{title}“ / sent „{want}“')
            elif ch in ('basecamp', 'github'):
                iss.append('no draft with this key — cannot compare')
        if ch in public:
            mails = sorted({m for m in EMAIL.findall(text) if not SAFE_MAIL.search(m)})
            phones = sorted(set(PHONE.findall(text)))
            if mails or phones:
                iss.append('possible personal data in a public channel: ' + ', '.join(mails + phones))
        if ch == 'github':
            for u in URL.findall(text):
                urls.setdefault(u.rstrip('.,;'), []).append(f'{ch}:{key}')
        res[(ch, key)] = iss
    # completeness per channel
    for ch in ('basecamp', 'github'):
        got = {k for c, k, *_ in items if c == ch}
        if not got:
            continue
        allowed = pub.get(ch, ['failure', 'best-practice', 'functional'])
        for k, (meta, _, _) in dr.items():
            cls = meta.get('class', 'failure')
            if cls in allowed and k not in got:
                notes.append(f'{ch}: verified draft {k} (class {cls}) is not published')
            if cls not in allowed and k in got:
                notes.append(f'{ch}: {k} is published but its class {cls} is not in publish_classes.{ch}')
    # links and images, as a logged-out visitor sees them (GitHub bodies; Basecamp needs a login anyway)
    site = ((brief.get('input') or {}).get('url') or '').rstrip('/')
    if links and urls:
        def head(u):
            try:
                r = urllib.request.urlopen(urllib.request.Request(u, method='GET', headers={'User-Agent': 'Mozilla/5.0 (a11y final review)'}), timeout=15)
                return u, r.status
            except Exception as e:  # noqa: BLE001
                return u, getattr(e, 'code', None) or str(e)[:60]
        with cf.ThreadPoolExecutor(8) as ex:
            for u, status in ex.map(head, list(urls)):
                if not (isinstance(status, int) and status < 400):
                    hint = ' — the audited site behind its login, expected' if status in (401, 403) and site and u.startswith(site) else ''
                    for where in urls[u]:
                        res[tuple(where.split(':', 1))].append(f'link/image not reachable logged out ({status}): {u}{hint}')
    # quotes against the captures (drafts are what was published; check_quotes reads Popis problému)
    q = subprocess.run([sys.executable, os.path.join(HERE, 'check_quotes.py')], capture_output=True, text=True, encoding='utf-8')
    notes.append('check_quotes.py: ' + (q.stdout.strip().splitlines()[-1] if q.stdout.strip() else q.stderr.strip()[:200]))
    if q.returncode:
        notes.append('check_quotes.py output:\n' + q.stdout.strip())
    notes += nvda_facts(brief, dr)
    if any(c == 'basecamp' for c, *_ in items):       # boosts as tags (boost_tags.py), once they were written for the list
        try:
            import boost_tags
            diff = boost_tags.check_list(cfg)
            notes += (['Basecamp tags (boosts) differ on %d open to-do(s) — mechanical, fix with boost_tags.py after sign-off:' % len(diff)]
                      + ['  ' + d for d in diff]) if diff else []
        except Exception as e:  # noqa: BLE001
            notes.append(f'Basecamp tags (boosts) not checked: {e}')
    return res, notes


def prepare(a):
    cfg = load_config()
    brief = cfg.get('brief') or {}
    lang = brief.get('language', 'sk')
    date = opt(a, '--date', dt.date.today().isoformat())
    channels = (opt(a, '--channels') or 'basecamp,github,report,statement').split(',')
    model = (brief.get('agents') or {}).get('final_review') or 'fable'
    base = os.path.join('notes', 'final-review', date)
    os.makedirs(os.path.join(base, 'items'), exist_ok=True)
    items = discover(cfg, channels)
    res, notes = mechanical(items, cfg, lang, links='--no-links' not in a)
    rows = []
    for ch, key, url, title, text, extra in items:
        f = os.path.join(base, 'items', f'{ch}-{re.sub(r"[^A-Za-z0-9._-]", "_", key)}.md')
        meta = {k: v for k, v in extra.items() if k != 'html'}
        open(f, 'w', encoding='utf-8').write(f'<!-- {ch}:{key}  {url}  {json.dumps(meta, ensure_ascii=False)} -->\n# {title}\n\n{text}\n')
        rows.append((ch, key, url, f, res.get((ch, key), [])))
    evidence = [p for p in ('reports', 'shots', 'shots-public', 'reports/nvda', 'notes', 'drafts', 'recheck') if os.path.isdir(p)]
    out_file = os.path.join('notes', f'final-review-{date}.md')
    tpl = open(os.path.join(HERE, '..', 'references', 'final-review.md'), encoding='utf-8').read()
    task = tpl.split('<!-- TASK -->', 1)[1].replace('<a11y-review>', os.path.abspath(os.path.join(HERE, '..'))).replace(
        '<a11y-audit>', os.path.abspath(os.path.join(HERE, '..', '..', 'a11y-audit')))
    lines = [f'# Final review task — {cfg.get("title") or brief.get("title") or os.path.basename(os.getcwd())} ({date})', '',
             f'Audit folder: `{os.getcwd()}`  ', f'Language: {lang}  ', f'Model for this review: {model}  ',
             f'Write your result to: `{out_file}` (nothing else)', '', '## Items as stored', '',
             '| item | url | stored copy | mechanical flags |', '|---|---|---|---|']
    for ch, key, url, f, iss in rows:
        lines.append(f'| {ch}:{key} | {url} | `{f}` | {len(iss)} |')
    lines += ['', '## Mechanical flags (confirm or dismiss each one)', '']
    for ch, key, url, f, iss in rows:
        for i in iss:
            lines.append(f'- {ch}:{key} — {i}')
    lines += [''] + [f'- {n}' for n in notes] + ['', '## Evidence', ''] + [f'- `{p}/`' for p in evidence]
    ref = lambda name, skill='a11y-review': os.path.abspath(os.path.join(HERE, '..', '..', skill, 'references', name))
    lines += [f'- brief: {brief_name()} (groups, publish_classes, legal frame, language, the user\'s instructions)',
              f"- house structure, terminology, severity scale: `{ref('finding-structure.md' if lang == 'sk' else 'finding-structure-en.md')}`",
              f"- WCAG 2.2 criteria and the common failures from W3C: `{ref('wcag.json', 'a11y-check')}`",
              f"- known false positives and decision rules: `{ref('checks.md', 'a11y-audit')}`", '']
    open(os.path.join(base, 'brief.md'), 'w', encoding='utf-8').write('\n'.join(lines) + task)
    nflags = sum(len(r[4]) for r in rows)
    print(f'{len(rows)} item(s) ({", ".join(f"{c} {sum(1 for r in rows if r[0] == c)}" for c in channels if any(r[0] == c for r in rows))}), '
          f'{nflags} mechanical flag(s) → {base}/brief.md')
    print(f'\nLaunch ONE read-only sub-agent, model: {model} (from the brief, agents.final_review — no need to ask).\nPrompt:\n'
          f'  Read {os.path.abspath(os.path.join(base, "brief.md"))} and carry out the final review it describes. Read-only: '
          f'never write to Basecamp, GitHub or any file except {os.path.abspath(out_file)}.\nThen: python {os.path.join(HERE, "final_review.py")} check {out_file}')


COLS = ['real', 'sense', 'terms', 'filing', 'severity', 'evidence', 'house', 'privacy']


def check(a):
    files = [x for x in a if not x.startswith('--')] or sorted(glob.glob(os.path.join('notes', 'final-review-*.md')))[-1:]
    if not files:
        raise SystemExit('no notes/final-review-*.md')
    f = files[-1]
    date = re.search(r'final-review-(\d{4}-\d{2}-\d{2})', f).group(1)
    expected = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join('notes', 'final-review', date, 'items', '*.md'))}
    text = open(f, encoding='utf-8').read()
    bad, seen, verdicts = [], set(), {}
    if not re.search(r'(?im)^model:\s*\S+', text):
        bad.append('no "Model:" line')
    # corrections: "### <item>" sections with "- <column>: … | evidence: … | fix: …" lines
    corr = {}
    for m in re.finditer(r'(?ms)^### (\S+)\s*\n(.*?)(?=^### |^## |\Z)', text):
        corr[m.group(1)] = {c for c, line in re.findall(r'(?m)^- (\w+):(.*)$', m.group(2))
                            if 'evidence:' in line and 'fix:' in line}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) != len(COLS) + 2 or not re.match(r'^(basecamp|github|report|statement):\S+$', cells[0]):
            continue
        item, marks, verdict = cells[0], cells[1:-1], cells[-1]
        ch, key = item.split(':', 1)
        seen.add(f'{ch}-{re.sub(r"[^A-Za-z0-9._-]", "_", key)}')
        verdicts[verdict] = verdicts.get(verdict, 0) + 1
        if any(m not in ('✓', '✗', '–', '-') for m in marks):
            bad.append(f'{item}: cells must be ✓, ✗ or –')
        failed = [c for c, m in zip(COLS, marks) if m == '✗']
        want = 'OK' if not failed else 'FALSE-POSITIVE' if 'real' in failed else 'CORRECTION'
        if verdict != want:
            bad.append(f'{item}: verdict {verdict}, the cells say {want}')
        missing = [c for c in failed if c not in corr.get(item, set())]
        if missing:
            bad.append(f'{item}: no correction line (with evidence: and fix:) for ' + ', '.join(missing))
    for x in sorted(expected - seen):
        bad.append(f'no row for {x}')
    print(f'{f}: {len(seen)}/{len(expected)} items reviewed — ' + ', '.join(f'{v} {k}' for k, v in sorted(verdicts.items()))
          + ('' if not bad else f'; {len(bad)} problem(s):'))
    for b in bad:
        print('  ' + b)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] not in ('prepare', 'check'):
        raise SystemExit(__doc__)
    (prepare if a[0] == 'prepare' else check)(a[1:])
