# -*- coding: utf-8 -*-
"""Finding IDs and the footer (references/finding-id.md): allocate, publish non-destructively, verify, restore.

Run from the project folder audits/_projects/<CODE>/ — the registry is ..\\projects.yaml
and each target's audit folder is ..\\..\\<audit>\\ (its bc-state.json names the Basecamp list).

  codes [CODE …]         Basecamp search hits in the project for the given codes (default: every code of the
                         registry); a new target, device, cycle or origin code must have none
  collect                read-only: every to-do of every target's list (all groups, open and completed) and its
                         comments -> collect-<time>.json
  propose [--cycle R1]   IDs, footers and relation candidates from the newest collect, the drafts and the ledgers
                         -> proposal.json + proposal.md for sign-off; writes nothing else. A finding without an ID
                         gets the given cycle (default R0, the initial audit; a retest names its own, e.g. R1)
  freeze                 after the user's sign-off: proposal.json -> approved.json, and every ID reserved in its audit
                         folder's finding-ids.json, so a later propose cannot renumber it
  apply [--todo ID …] [--first N] [--via description|comment] [--go]
                         dry run unless --go (which needs --via: how to embed is agreed with the client). Per to-do:
                         the ID must be the approved one; fresh read (stop if title, text or screenshots changed since
                         collect), snapshot, then
                           description: footer appended (an existing footer replaced) without touching anything
                             before it, PUT with every field resent (title, description, assignees, completion
                             subscribers, dates; notify false), verified;
                           comment: one comment with the footer lines (an existing footer comment updated) —
                             Basecamp notifies every subscriber of the to-do; the description is not touched;
                         then the audit folder's finding-ids.json and the draft's fid:. The first failure stops the
                         run and prints the restore command.
  restore SNAPSHOT …     put to-dos back exactly as snapshotted (title, description, assignees, subscribers, dates);
                         a comment snapshot puts back the old comment text, or trashes the comment the run created

In an audit folder (the brief's finding_ids block names project, target and cycle):
  assign [--go]          an ID for every draft without one (today, Bratislava time; origin from the draft's origin:,
                         else inferred and flagged); --go writes fid: into the drafts (into the _batch section when
                         a draft is split from one) and reserves the IDs in the folder's finding-ids.json
  check [--todo ID …] [--search]
                         stored footer = proposed footer; --search also asks Basecamp's search for the quoted ID and
                         for "SEVn <target>" and expects the to-do among the results (the acceptance test of a pilot)
  selftest               offline tests of the footer logic
"""
import argparse, glob, html, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bcverify import same_content, text_of, explain, FOOTER  # noqa: E402
from audit_common import bc, bc_api  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

AUDITS = os.environ.get('A11Y_AUDITS') or os.path.abspath('audits')
SEV_WORDS = {'en': ['critical', 'high', 'medium', 'low'], 'sk': ['kritická', 'vysoká', 'stredná', 'nízka']}
CLASS_CODE = {'failure': 'CLF', 'best-practice': 'CLR', 'functional': 'CLD', 'other-legal': 'CLL'}
CLASS_WORDS = {'en': {'failure': 'failure', 'best-practice': 'recommendation', 'functional': 'functional defect',
                      'other-legal': 'other legal area'},
               'sk': {'failure': 'porušenie', 'best-practice': 'odporúčanie', 'functional': 'funkčná chyba',
                      'other-legal': 'iná právna oblasť'}}
ORIGIN_CODE = {'A': 'OGA', 'X': 'OGX', 'H': 'OGH', 'M': 'OGM'}
ORIGIN_TEXT = {'A': 'automated check, verified and written up by AI', 'X': 'AI-run test, written up by AI',
               'H': 'hybrid — found by a human, written up by AI', 'M': 'manual — found and written by a human auditor'}
FID_CORE = r'[A-Z]{3}-[A-Z]{3}(?:-R[1-9])?-\d{6}-[AXHM]\d{2,3}'
FID = re.compile(r'\b' + FID_CORE + r'\b')
SPACER = '<p dir="auto"><br></p>'
ENGINE = re.compile(r'\baxe\b|HTML_CodeSniffer|HTMLCS|\bIBM\b|Equal Access|validator|Nu Html|links\.py|sitemap\.py'
                    r'|Lighthouse|\bWAVE\b', re.I)
SEV_TEXT = re.compile(r'(?:Severity|Závažnosť):\s*(critical|high|medium|low|kritická|vysoká|stredná|nízka)', re.I)
BROWSE = re.compile(r'/browse/([A-Z][A-Z0-9]+-\d+)')
ACTION = re.compile(r'Action:\s*([^\n<]{1,60}?)\s*(?:Scope:|How it|$|\n)', re.I)
TODO_LINK = re.compile(r'/buckets/(\d+)/todos/(\d+)')


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- registry, audits, drafts

def registry(code=None):
    path = os.path.join(AUDITS, '_projects', 'projects.yaml')
    import yaml
    reg = yaml.safe_load(open(path, encoding='utf-8'))
    code = code or os.path.basename(os.getcwd())
    if code not in reg.get('projects', {}):
        raise SystemExit(f'project {code} not in {path} — run from audits\\_projects\\<CODE>\\ or pass --project')
    return code, reg['projects'][code]


def audit_dir(t):
    return os.path.join(AUDITS, t['audit'])


def audit_language(t):
    try:
        sys.path.insert(0, os.path.join(HERE, '..', '..', 'a11y-audit', 'scripts'))
        from audit_config import brief_path
        path = brief_path(audit_dir(t))
        m = path and re.search(r'^language:\s*(\w+)', open(path, encoding='utf-8').read(), re.M)
        return m.group(1) if m else 'sk'
    except OSError:
        return 'sk'


def front_matter(text):
    m = re.match(r'\s*---\s*\n(.*?)\n---\s*\n', text, re.S)
    meta = {}
    for line in (m.group(1).splitlines() if m else []):
        if ':' in line:
            k, v = line.split(':', 1)
            meta[k.strip()] = v.strip()
    return meta


def drafts_by_todo(t):
    """{to-do id: {'meta', 'key', 'file', 'batch'}} for the audit's drafts (bc-state keys) and intake drafts (id:)."""
    d = audit_dir(t)
    st = json.load(open(os.path.join(d, 'bc-state.json'), encoding='utf-8'))
    out = {}
    batches = {}
    for b in sorted(glob.glob(os.path.join(d, 'drafts', '_batch*.md'))):
        for name in re.findall(r'^=== FILE: (\S+) ===$', open(b, encoding='utf-8').read(), re.M):
            batches[name[:-3]] = b
    for f in sorted(glob.glob(os.path.join(d, 'drafts', '[0-9]*.md'))):
        key = os.path.splitext(os.path.basename(f))[0]
        rec = (st.get('todos') or {}).get(key)
        if rec and rec.get('id'):
            out[int(rec['id'])] = {'meta': front_matter(open(f, encoding='utf-8').read()), 'key': key, 'file': f,
                                   'batch': batches.get(key)}
    intake = (st.get('tags') or {}).get('intake') or (['intake-drafts'] if os.path.isdir(os.path.join(d, 'intake-drafts')) else [])
    for folder in intake:
        for f in sorted(glob.glob(os.path.join(d, folder, '*.md'))):
            meta = front_matter(open(f, encoding='utf-8').read())
            if meta.get('id', '').isdigit():
                out[int(meta['id'])] = {'meta': meta, 'key': None, 'file': f, 'batch': None, 'intake': True}
    return out


def ledger_path(t):
    return os.path.join(audit_dir(t), 'finding-ids.json')


def ledger(t):
    try:
        return json.load(open(ledger_path(t), encoding='utf-8'))
    except OSError:
        return {'version': 1, 'findings': {}}


def local_day(ts, tz):
    """The calendar day of a Basecamp timestamp (UTC, '…Z') in the project's time zone — a to-do created at
    23:30 UTC on 5 October was created on 6 October in Bratislava, and the ID carries that day for good."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone(ZoneInfo(tz)).strftime('%Y-%m-%d')


def newest(pattern):
    files = sorted(glob.glob(pattern))
    if not files:
        raise SystemExit(f'no {pattern} — run the previous step first')
    return files[-1]


def brief_ids(folder='.'):
    """The audit brief's finding_ids block (audit.yaml through a11y-audit's audit_config) and the brief itself."""
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'a11y-audit', 'scripts'))
    from audit_config import load
    cfg = load(folder)
    return cfg.get('finding_ids') or {}, cfg


def local_drafts(folder='.'):
    """Every draft of an audit folder: {'meta', 'key', 'file', 'batch', 'intake', 'text'} — the batches split first,
    as build_new.py does, so split files and their _batch sections agree."""
    from audit_common import drafts
    here = os.getcwd()
    os.chdir(folder)
    try:
        paths = drafts()
    finally:
        os.chdir(here)
    batches = {}
    for b in sorted(glob.glob(os.path.join(folder, 'drafts', '_batch*.md'))):
        for name in re.findall(r'^=== FILE: (\S+) ===\r?$', open(b, encoding='utf-8').read(), re.M):
            batches[name[:-3]] = b
    out = []
    for p in paths:
        p = os.path.join(folder, p) if not os.path.isabs(p) else p
        key = os.path.splitext(os.path.basename(p))[0]
        text = open(p, encoding='utf-8').read()
        out.append({'meta': front_matter(text), 'key': key, 'file': p, 'batch': batches.get(key), 'intake': False,
                    'text': text})
    st = json.load(open(os.path.join(folder, 'bc-state.json'), encoding='utf-8')) \
        if os.path.exists(os.path.join(folder, 'bc-state.json')) else {}
    seen = {os.path.normcase(os.path.abspath(d['file'])) for d in out}
    for d in (st.get('tags') or {}).get('intake') or (['intake-drafts'] if os.path.isdir(os.path.join(folder, 'intake-drafts')) else []):
        for p in sorted(glob.glob(os.path.join(folder, d, '*.md'))):
            if os.path.basename(p).startswith('_') or os.path.normcase(os.path.abspath(p)) in seen:
                continue
            text = open(p, encoding='utf-8').read()
            meta = front_matter(text)
            if meta.get('id', '').isdigit():    # an intake draft carries the Basecamp to-do id it rewrites
                out.append({'meta': meta, 'key': None, 'file': p, 'batch': None, 'intake': True, 'text': text})
    return out


def draft_rec(meta, proj, lang, external=None):
    """The footer record of a draft that carries fid: — for build_new.py (embed: description) and gh_bodies.py."""
    fid = meta.get('fid', '')
    if not FID.fullmatch(fid):
        raise ValueError(f'bad or missing fid: {fid!r} — run finding_ids.py assign')
    parts = fid.split('-')
    tc, cycle, origin = parts[1], (parts[2] if parts[2].startswith('R') else 'R0'), parts[-1][0]
    t = proj['targets'][tc]
    sev = next((s.index(meta.get('severity')) + 1 for s in SEV_WORDS.values() if meta.get('severity') in s), None)
    if not sev:
        raise ValueError(f'{fid}: severity {meta.get("severity")!r} is not on the scale')
    rel = []
    for part in re.split(r'\s*;\s*', meta.get('related', '').strip()):
        m = re.match(r'(%s)\s+([a-z-]+)$' % FID_CORE, part)
        if m:
            rel.append({'fid': m.group(1), 'kind': m.group(2)})
    otext = meta.get('origin_text') or (t.get('origin_text') if t.get('origin') == origin else None) or ORIGIN_TEXT[origin]
    return {'fid': fid, 'severity': sev, 'class': meta.get('class') or 'failure', 'target': tc,
            'devices': [d.strip() for d in meta.get('devices', '').strip('[] ').split(',') if d.strip()] or list(t.get('devices') or []),
            'cycle': cycle, 'origin': origin, 'origin_text': otext,
            'cycle_text': ((proj.get('cycles') or {}).get(cycle) or {}).get('label', cycle),
            'target_text': t['label'] + (f" · {t['at']}" if t.get('at') else ''), 'related': rel,
            'external': external if external is not None else [x.strip() for x in meta.get('external', '').split(',') if x.strip()]}


def embed_of(cfg):
    """(embed, project) from an audit's config as audit_common.load_config returns it; ('none', None) without IDs."""
    ids = ((cfg.get('brief') or {}).get('finding_ids')) or {}
    if not ids.get('project') or ids.get('embed', 'none') == 'none':
        return 'none', None
    return ids['embed'], registry(ids['project'])[1]


def assign(go):
    ids, cfg = brief_ids('.')
    if not ids.get('project') or not ids.get('target'):
        raise SystemExit('the brief has no finding_ids.project / finding_ids.target — fill them in first')
    code, proj = registry(ids['project'])
    tc, cycle = ids['target'], ids.get('cycle', 'R0')
    t = proj['targets'].get(tc)
    if not t:
        raise SystemExit(f'target {tc} is not registered for {code}')
    if os.path.normcase(os.path.abspath(audit_dir(t))) != os.path.normcase(os.path.abspath('.')):
        raise SystemExit(f'target {tc} belongs to the audit folder {audit_dir(t)} — run assign there')
    if cycle not in (proj.get('cycles') or {}):
        raise SystemExit(f'cycle {cycle} is not in the registry')
    from datetime import datetime
    from zoneinfo import ZoneInfo
    day = datetime.now(ZoneInfo(proj.get('timezone', 'Europe/Bratislava'))).strftime('%y%m%d')
    led = ledger(t)
    taken = {int(re.search(r'-[AXHM](\d+)$', f).group(1)) for f in led['findings'] if f'-{day}-' in f and f'-{tc}-' in f}
    n_new = 0
    for d in local_drafts('.'):
        if d['meta'].get('fid'):
            continue
        o = d['meta'].get('origin', '').upper() or t.get('origin', '')   # the draft, else the target's registered origin
        flag = ''
        if o not in ORIGIN_CODE:
            o = 'H' if d['intake'] else ('A' if ENGINE.search(d['text']) else 'X')
            flag = '  (origin inferred — set origin: in the draft to override)'
        n = next(i for i in range(1, 1000) if i not in taken)
        taken.add(n)
        fid = f"{code}-{tc}{'' if cycle == 'R0' else '-' + cycle}-{day}-{o}{n:02d}"
        name = d['key'] or os.path.basename(d['file'])
        if go:
            res = set_fid_in_draft({'draft': d['file'], 'batch': d['batch'], 'key': d['key'], 'fid': fid})
            if not res.startswith('fid written'):
                raise SystemExit(f'{name}: {res}')
            led['findings'][fid] = {'todo': None, 'key': d['key'], 'created': '20' + day[:2] + '-' + day[2:4] + '-' + day[4:],
                                    'origin': o, 'target': tc, 'cycle': cycle, 'status': 'reserved',
                                    'history': [{'at': time.strftime('%Y-%m-%d %H:%M'), 'event': 'assigned'}]}
            json.dump(led, open(ledger_path(t), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        log(f"{'SET ' if go else 'DRY '} {fid}  {name}{flag}")
        n_new += 1
    if go and n_new:
        from audit_common import drafts
        drafts()        # re-split the batches so the split drafts carry their fid as well
    log(f"\n{n_new} draft(s) {'got an ID' if go else 'would get an ID (dry run; --go writes)'}")


# ---------------------------------------------------------------- footer

def footer_lines(rec, lang):
    sev = SEV_WORDS.get(lang, SEV_WORDS['en'])[rec['severity'] - 1]
    cls = CLASS_WORDS.get(lang, CLASS_WORDS['en'])[rec['class']]
    codes = [f"SEV{rec['severity']}", CLASS_CODE[rec['class']], rec['target']] + rec['devices'] + \
            [rec['cycle'], ORIGIN_CODE[rec['origin']]]
    lines = [f"Finding-ID: {rec['fid']}", 'Search: ' + ' '.join(codes), f'Severity: {sev} · Class: {cls}',
             f"Target: {rec['target_text']}", f"Origin: {rec['origin_text']}", f"Cycle: {rec['cycle_text']}"]
    if rec.get('related'):
        lines.append('Related: ' + '; '.join(f"{r['fid']} ({r['kind']})" for r in rec['related']))
    if rec.get('external'):
        lines.append('External: ' + ', '.join(rec['external']))
    return lines


def footer_html(lines):
    return SPACER + '<p dir="auto">' + '<br>'.join(html.escape(x, quote=False) for x in lines) + '</p>'


def place_footer(desc, foot):
    """The description with the footer at its very end; an existing footer is removed first. Returns (new, base),
    base = the description without any footer (what must survive untouched)."""
    base = FOOTER.sub('', desc or '').rstrip()
    return base + foot, base


def stored_footer(desc):
    m = FOOTER.search(desc or '')
    return text_of(m.group(0)) if m else None


# ---------------------------------------------------------------- collect

def collect(code, proj):
    p = proj['basecamp']
    out = {'project': code, 'basecamp': p, 'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'targets': {}}
    for tc, t in proj['targets'].items():
        st = json.load(open(os.path.join(audit_dir(t), 'bc-state.json'), encoding='utf-8'))
        lid = st['list']
        groups = (bc_api('get', f'/buckets/{p}/todolists/{lid}/groups.json').get('data') or [])
        todos = {}
        for completed in (False, True):
            args = ['todos', 'list', '--list', str(lid), '--in', str(p), '--all'] + (['--completed'] if completed else [])
            r = bc(*args)
            if not r.get('ok'):
                raise SystemExit(f'{tc}: listing failed: {r.get("error") or r.get("raw")}')
            for x in r.get('data') or []:
                todos[x['id']] = x
        for tid, x in todos.items():
            c = bc('comments', 'list', str(tid), '--in', str(p), '--all')
            if not c.get('ok'):
                raise SystemExit(f'{tc}: comments of {tid} could not be read: {c.get("error") or c.get("raw")}')
            x['_comments'] = [{'id': k.get('id'), 'by': (k.get('creator') or {}).get('name'), 'at': k.get('created_at'),
                               'content': k.get('content') or ''} for k in (c.get('data') or [])]
        out['targets'][tc] = {'audit': t['audit'], 'list': lid,
                              'groups': [{'id': g['id'], 'name': g['name']} for g in groups],
                              'todos': list(todos.values())}
        log(f'{tc}: list {lid}, {len(groups)} groups, {len(todos)} to-dos, '
            f'{sum(len(x["_comments"]) for x in todos.values())} comments')
    path = 'collect-%s.json' % time.strftime('%Y%m%d-%H%M%S')
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('->', path)


# ---------------------------------------------------------------- propose

def slug_words(rec):
    key = rec.get('key') or ''
    key = re.sub(r'^[0-9]+(?:-[0-9]+)?-', '', key)
    return set(w for w in key.split('-') if len(w) > 2)


def propose(code, proj, cycle='R0'):
    col = json.load(open(newest('collect-*.json'), encoding='utf-8'))
    if cycle not in (proj.get('cycles') or {}):
        raise SystemExit(f'cycle {cycle} is not in the registry — add it to projects.yaml first (label, dates)')
    cyc = proj['cycles'][cycle]
    tz = proj.get('timezone', 'Europe/Bratislava')
    over = {}
    if os.path.exists('overrides.yaml'):   # the user's corrections, keyed by to-do id (stable before IDs exist)
        import yaml
        over = yaml.safe_load(open('overrides.yaml', encoding='utf-8')) or {}
    recs, by_todo = [], {}
    for tc, t in proj['targets'].items():
        lang = audit_language(t)
        drafts = drafts_by_todo(t)
        led = ledger(t)['findings']
        have = {v['todo']: k for k, v in led.items()}
        tdata = col['targets'][tc]
        gorder = {g['id']: i for i, g in enumerate(tdata['groups'])}
        todos = sorted(tdata['todos'], key=lambda x: (local_day(x['created_at'], tz),
                                                      gorder.get((x.get('parent') or {}).get('id'), 99),
                                                      x.get('position') or 0, x['id']))
        for x in todos:
            dr = drafts.get(x['id'])
            meta = dr['meta'] if dr else {}
            txt = text_of(x.get('description') or '')
            flags = []
            sev_word = meta.get('severity') or (SEV_TEXT.search(txt).group(1).lower() if SEV_TEXT.search(txt) else None)
            sev = next((s.index(sev_word) + 1 for s in SEV_WORDS.values() if sev_word in s), None)
            if not sev:
                flags.append('severity unknown'); sev = 4
            if dr:
                cls = meta.get('class') or 'failure'
            else:
                low = txt.lower()
                cls = ('other-legal' if 'other legal' in low or 'inej právnej' in low else   # before functional:
                       'functional' if 'functional defect' in low or 'funkčná chyba' in low else  # both say "no
                       'best-practice' if 'beyond level aa' in low or 'nad rámec úrovne aa' in low else  # criterion"
                       'failure')
                flags.append('severity and class from the text')
            # origin
            creator = (x.get('creator') or {}).get('name')
            if t.get('origin'):
                origin, otext = t['origin'], t.get('origin_text') or ''
            elif creator and creator != proj.get('owner'):
                if dr and dr.get('intake'):
                    origin, otext = 'H', "hybrid — a colleague's intake note, rewritten by AI"
                else:
                    origin, otext = 'M', ORIGIN_TEXT['M']; flags.append('colleague to-do without our draft: M')
            elif '(M)' in (x.get('content') or ''):
                origin, otext = 'H', "hybrid — the auditor's own observation, written up by AI"
                flags.append('(M) title: H — check')
            else:
                body = open(dr['file'], encoding='utf-8').read() if dr else txt
                origin = 'A' if ENGINE.search(body) else 'X'
                otext = ORIGIN_TEXT[origin]; flags.append(f'origin {origin} inferred')
            if x['id'] in over.get('origin', {}):                      # the user's correction at sign-off
                origin = over['origin'][x['id']]
                otext = ORIGIN_TEXT.get(origin) or t.get('origin_text') or otext
                flags = [f for f in flags if 'inferred' not in f] + ['origin set by the user']
            if x['id'] in have:                                         # a reserved or published ID is final
                lo = led[have[x['id']]].get('origin', origin)
                if lo != origin:
                    origin, otext = lo, ORIGIN_TEXT.get(lo) or t.get('origin_text') or otext
                flags = [f for f in flags if 'inferred' not in f]
            created = local_day(x['created_at'], tz)
            ext = sorted({k for c in x.get('_comments', []) for k in BROWSE.findall(c['content'])})
            actions = [(c['by'], (c['at'] or '')[:10], ACTION.search(re.sub(r'<[^>]+>', ' ', c['content'])).group(1).strip())
                       for c in x.get('_comments', []) if ACTION.search(re.sub(r'<[^>]+>', ' ', c['content']))]
            rec = {'todo': x['id'], 'url': x.get('app_url'), 'target': tc, 'audit': t['audit'], 'lang': lang,
                   'title': x.get('content'), 'group': (x.get('parent') or {}).get('title'),
                   'completed': x.get('completed'), 'created': created, 'severity': sev, 'class': cls,
                   'origin': origin, 'origin_text': otext, 'devices': list(t.get('devices') or []),
                   'cycle': led[have[x['id']]].get('cycle', cycle) if x['id'] in have else cycle,
                   'cycle_text': (proj['cycles'].get(led[have[x['id']]].get('cycle', cycle)) if x['id'] in have
                                  else cyc).get('label', 'initial audit'),
                   'target_text': t['label'] + (f" · {t['at']}" if t.get('at') else ''),
                   'key': dr['key'] if dr else None, 'draft': dr['file'] if dr else None,
                   'batch': dr['batch'] if dr else None, 'external': ext, 'actions': actions, 'flags': flags,
                   'fid': have.get(x['id']), 'links': [int(m[1]) for m in TODO_LINK.findall(x.get('description') or '')
                                                       if int(m[0]) == proj['basecamp']],
                   'desc_len': len(x.get('description') or ''), 'attachments': len(x.get('description_attachments') or [])}
            recs.append(rec); by_todo[x['id']] = rec
    # allocate: per project + target + day, numbers already in a ledger stay taken
    used = {}
    for r in recs:
        if r['fid']:
            m = re.search(r'-(\d{6})-[AXHM](\d+)$', r['fid'])
            used.setdefault((r['target'], m.group(1)), set()).add(int(m.group(2)))
    for r in recs:
        if r['fid']:
            continue
        day = r['created'][2:].replace('-', '')
        taken = used.setdefault((r['target'], day), set())
        n = next(i for i in range(1, 1000) if i not in taken)
        taken.add(n)
        r['fid'] = f"{code}-{r['target']}{'' if r['cycle'] == 'R0' else '-' + r['cycle']}-{day}-{r['origin']}{n:02d}"
    # relations: explicit links to another target's to-do; the same key slug on two targets; candidates
    cands = []
    for r in recs:
        r['related'] = []
        for tid in r['links']:
            o = by_todo.get(tid)
            if o and o['target'] != r['target'] and all(x['fid'] != o['fid'] for x in r['related']):
                r['related'].append({'fid': o['fid'], 'kind': 'see-also'})
    for i, a in enumerate(recs):
        for b in recs[i + 1:]:
            if a['target'] == b['target'] or not a['key'] or not b['key']:
                continue
            wa, wb = slug_words(a), slug_words(b)
            if not wa or not wb:
                continue
            j = len(wa & wb) / len(wa | wb)
            if wa == wb:
                a['related'].append({'fid': b['fid'], 'kind': 'counterpart'})
                b['related'].append({'fid': a['fid'], 'kind': 'counterpart'})
            elif j >= 0.5:
                cands.append((round(j, 2), a['fid'], a['key'], b['fid'], b['key']))
    # symmetric, one entry per finding, the stronger kind wins; the user's confirmed and dropped relations last
    by_fid = {r['fid']: r for r in recs}
    rank = {'counterpart': 0, 'same-root': 1, 'regression-of': 2, 'remainder-of': 3, 'duplicate-of': 4, 'see-also': 5}
    pairs = {}
    for r in recs:
        for x in r['related']:
            k = tuple(sorted((r['fid'], x['fid'])))
            if k not in pairs or rank[x['kind']] < rank[pairs[k]]:
                pairs[k] = x['kind']
    for a, b, kind in over.get('relations') or []:
        if a in by_todo and b in by_todo:
            pairs[tuple(sorted((by_todo[a]['fid'], by_todo[b]['fid'])))] = kind
    for a, b in over.get('drop_relations') or []:
        if a in by_todo and b in by_todo:
            pairs.pop(tuple(sorted((by_todo[a]['fid'], by_todo[b]['fid']))), None)
    confirmed = {tuple(sorted((by_todo[a]['fid'], by_todo[b]['fid']))) for a, b, *_ in over.get('relations') or []
                 if a in by_todo and b in by_todo}
    cands = [c for c in cands if tuple(sorted((c[1], c[3]))) not in confirmed]
    for r in recs:
        r['related'] = []
    for (a, b), kind in sorted(pairs.items()):
        by_fid[a]['related'].append({'fid': b, 'kind': kind})
        by_fid[b]['related'].append({'fid': a, 'kind': kind})
    for r in recs:
        r['related'].sort(key=lambda x: x['fid'])
    for r in recs:
        r['footer'] = footer_lines(r, r['lang'])
    json.dump({'project': code, 'collect': newest('collect-*.json'), 'time': time.strftime('%Y-%m-%d %H:%M:%S'),
               'findings': recs, 'candidates': cands},
              open('proposal.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    write_proposal_md(code, proj, recs, cands)
    log(f'{len(recs)} findings -> proposal.json, proposal.md')


def write_proposal_md(code, proj, recs, cands):
    from collections import Counter
    L = [f'# Finding IDs — {proj["name"]} ({code}): proposal', '',
         f'Generated {time.strftime("%Y-%m-%d %H:%M")} by `finding_ids.py propose` from a read-only collect. '
         'Nothing has been written to Basecamp, the drafts or the ledgers.', '',
         '## Summary', '', '| Target | To-dos | SEV1 | SEV2 | SEV3 | SEV4 | failure | recommendation | defect | other-legal | A | X | H | M |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for tc, t in proj['targets'].items():
        rs = [r for r in recs if r['target'] == tc]
        s, c, o = Counter(r['severity'] for r in rs), Counter(r['class'] for r in rs), Counter(r['origin'] for r in rs)
        L.append(f"| {tc} {t['label']} | {len(rs)} | " + ' | '.join(str(s[i]) for i in (1, 2, 3, 4)) + ' | ' +
                 ' | '.join(str(c[k]) for k in ('failure', 'best-practice', 'functional', 'other-legal')) + ' | ' +
                 ' | '.join(str(o[k]) for k in 'AXHM') + ' |')
    L += ['', '## To decide', '']
    inferred = Counter((r['target'], r['origin']) for r in recs if any('inferred' in f for f in r['flags']))
    L.append('- **Inferred origins** (our own findings: `A` when the draft cites an engine or a harness script, else '
             '`X`): ' + ', '.join(f'{tc} {o} ×{n}' for (tc, o), n in sorted(inferred.items())) +
             '. Each is marked in the tables; change any you know better.')
    for r in recs:
        other = [f for f in r['flags'] if 'inferred' not in f]
        if other:
            L.append(f"- `{r['fid']}` {r['title'][:90]} — {'; '.join(other)}")
    if cands:
        L += ['', '**Relation candidates** (similar keys on two targets, not in any footer until you confirm):', '',
              '| Similarity | Finding | Key | Finding | Key |', '|---|---|---|---|---|']
        L += [f'| {j} | `{a}` | {ka} | `{b}` | {kb} |' for j, a, ka, b, kb in sorted(cands, reverse=True)]
    for tc, t in proj['targets'].items():
        rs = [r for r in recs if r['target'] == tc]
        L += ['', f"## {tc} — {t['label']} ({t['audit']}, {len(rs)} to-dos)", '',
              '| ID | Title | SEV | Class | Origin | Related | External | Scr. |', '|---|---|---|---|---|---|---|---|']
        for r in rs:
            o = r['origin'] + ('?' if any('inferred' in f or '(M)' in f for f in r['flags']) else '')
            title = r['title'].replace('|', '\\|')
            L.append(f"| `{r['fid']}` | [{title[:80]}{'…' if len(title) > 80 else ''}]({r['url']})"
                     f"{' ✔' if r['completed'] else ''} | {r['severity']} | {CLASS_CODE[r['class']]} | {o} | "
                     f"{', '.join(x['fid'] + ' ' + x['kind'] for x in r['related'])} | {', '.join(r['external'])} | "
                     f"{r['attachments']} |")
    acts = [(r, a) for r in recs for a in r['actions']]
    if acts:
        L += ['', '## The client\'s fix reports (comments with "Action:") — input for the retest', '',
              '| ID | Title | Reported by | Date | Action |', '|---|---|---|---|---|']
        L += [f"| `{r['fid']}` | {r['title'][:70]} | {a[0]} | {a[1]} | {a[2]} |" for r, a in acts]
    L += ['', '## Footer examples', '']
    for r in [recs[0]] + [r for r in recs if r['related']][:1] + [r for r in recs if r['target'] != recs[0]['target']][:1]:
        L += ['```'] + r['footer'] + ['```', '']
    open('proposal.md', 'w', encoding='utf-8').write('\n'.join(L) + '\n')


# ---------------------------------------------------------------- apply, restore, check

def put_todo(project, d, description):
    """PUT a to-do with every field resent — a field left out may be cleared server-side."""
    data = {'content': d['content'], 'description': description,
            'assignee_ids': [a['id'] for a in d.get('assignees') or []],
            'completion_subscriber_ids': [a['id'] for a in d.get('completion_subscribers') or []],
            'due_on': d.get('due_on'), 'starts_on': d.get('starts_on'), 'notify': False}
    return bc_api('put', f"/buckets/{project}/todos/{d['id']}.json", data)


def people(d, field):
    return sorted(a['id'] for a in d.get(field) or [])


def verify(before, after, sent, base, fid):
    """Problems after a write: nothing before the footer may change, nor the screenshots, people or dates."""
    probs = []
    stored = after.get('description') or ''
    n = len(after.get('description_attachments') or [])
    if after.get('content') != before.get('content'):
        probs.append('title changed')
    if not same_content(sent, stored, n):
        probs.append('stored != sent: ' + explain(sent, stored))
    if not text_of(stored).startswith(text_of(base)):
        probs.append('text before the footer changed')
    if n != len(before.get('description_attachments') or []):
        probs.append(f"screenshots {len(before.get('description_attachments') or [])} -> {n}")
    for f in ('assignees', 'completion_subscribers'):
        if people(before, f) != people(after, f):
            probs.append(f + ' changed')
    for f in ('due_on', 'starts_on', 'completed'):
        if before.get(f) != after.get(f):
            probs.append(f + ' changed')
    if f'Finding-ID: {fid}' not in text_of(stored):
        probs.append('footer missing')
    return probs


def set_fid_in_draft(r):
    """Write fid: into the draft's front matter — into the _batch section when the draft is split from one."""
    if not r.get('draft'):
        return 'no draft'
    path = r['batch'] or r['draft']
    s = open(path, encoding='utf-8', newline='').read()
    if r['batch']:   # batch files are written with CRLF on this machine; single drafts mostly with LF
        m = re.search(r'(=== FILE: %s\.md ===\r?\n\s*---[ \t]*\r?\n)(.*?)(\r?\n---)' % re.escape(r['key']), s, re.S)
    else:
        m = re.search(r'^(\s*---[ \t]*\r?\n)(.*?)(\r?\n---)', s, re.S)
    if not m:
        return 'front matter not found in ' + path
    fm = m.group(2)
    eol = '\r\n' if '\r\n' in m.group(0) else '\n'
    old = re.search(r'^fid:\s*(\S+)', fm, re.M)
    if old:
        return 'already ' + old.group(1) if old.group(1) == r['fid'] else 'CONFLICT: draft has ' + old.group(1)
    lines = fm.split(eol)
    at = next((i + 1 for i, ln in enumerate(lines) if re.match(r'(key|id):', ln)), 0)
    lines.insert(at, 'fid: ' + r['fid'])
    s = s[:m.start(2)] + eol.join(lines) + s[m.end(2):]
    open(path, 'w', encoding='utf-8', newline='').write(s)
    return 'fid written to ' + os.path.basename(path)


def write_ledger(proj, r, via):
    t = proj['targets'][r['target']]
    led = ledger(t)
    f = led['findings'].setdefault(r['fid'], {})
    f.update({'todo': r['todo'], 'key': r['key'], 'created': r['created'], 'origin': r['origin'], 'target': r['target'],
              'devices': r['devices'], 'cycle': r['cycle'], 'severity': r['severity'], 'class': r['class'],
              'related': r['related'], 'external': r['external'], 'status': 'completed' if r['completed'] else 'open',
              'embed': via})
    f.setdefault('history', []).append({'at': time.strftime('%Y-%m-%d %H:%M'), 'event': f'footer published ({via})'})
    json.dump(led, open(ledger_path(t), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def freeze(proj):
    """The user's sign-off made durable: approved.json and every ID reserved in its audit folder's ledger."""
    prop = json.load(open('proposal.json', encoding='utf-8'))
    if os.path.exists('approved.json'):
        before = {r['todo']: r['fid'] for r in json.load(open('approved.json', encoding='utf-8'))['findings']}
        moved = [(t, f, r['fid']) for r in prop['findings'] for t, f in [(r['todo'], before.get(r['todo']))]
                 if f and f != r['fid']]
        if moved:
            raise SystemExit(f'refused: {len(moved)} approved IDs would change, e.g. {moved[:3]}')
    for tc, t in proj['targets'].items():
        led = ledger(t)
        for r in (x for x in prop['findings'] if x['target'] == tc):
            e = led['findings'].get(r['fid'])
            if e and e['todo'] != r['todo']:
                raise SystemExit(f"refused: {r['fid']} already belongs to to-do {e['todo']} in {ledger_path(t)}")
            if not e:
                led['findings'][r['fid']] = {'todo': r['todo'], 'key': r['key'], 'created': r['created'],
                                             'origin': r['origin'], 'target': tc, 'cycle': r['cycle'],
                                             'status': 'reserved', 'history': [{'at': time.strftime('%Y-%m-%d %H:%M'),
                                                                                'event': 'reserved at sign-off'}]}
        json.dump(led, open(ledger_path(t), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        log(f"{tc}: {sum(1 for v in led['findings'].values() if v.get('status') == 'reserved')} reserved in {ledger_path(t)}")
    json.dump(prop, open('approved.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log(f"approved.json: {len(prop['findings'])} findings")


def footer_comment(project, todo):
    """The to-do's comment that carries a finding-ID footer, or None."""
    r = bc('comments', 'list', str(todo), '--in', str(project), '--all')
    if not r.get('ok'):
        raise RuntimeError(f'comments of {todo} could not be read: {r.get("error") or r.get("raw")}')
    return next((c for c in r.get('data') or [] if stored_footer(c.get('content'))), None)


def apply_comment(p, r, d, go):
    """--via comment: one comment with the footer paragraph; an existing footer comment is updated in place."""
    para = footer_html(r['footer'])[len(SPACER):]
    mine = footer_comment(p, r['todo'])
    if mine and stored_footer(mine.get('content')) == text_of(para):
        log(f"SAME {r['fid']} footer comment already in place"); return True
    if not go:
        log(f"DRY  {r['fid']} {r['todo']} {'update comment ' + str(mine['id']) if mine else 'new comment'} "
            f"({d.get('comments_count') or 0} comments; a new comment notifies every subscriber)")
        return True
    snap = os.path.join('snapshots', f"comment-{r['todo']}-{time.strftime('%Y%m%d-%H%M%S')}.json")
    rec = {'mode': 'comment', 'todo': r['todo'], 'old_comment': mine, 'todo_before': d}
    json.dump(rec, open(snap, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    res = (bc_api('put', f"/buckets/{p}/comments/{mine['id']}.json", {'content': para}) if mine else
           bc_api('post', f"/buckets/{p}/recordings/{r['todo']}/comments.json", {'content': para}))
    c = res.get('data') or {}
    rec['comment_id'] = c.get('id') or (mine or {}).get('id')
    json.dump(rec, open(snap, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    after = bc_api('get', f"/buckets/{p}/todos/{r['todo']}.json").get('data') or {}
    probs = [] if res.get('ok') else ['write failed: ' + str(res.get('error') or res.get('raw'))[:200]]
    if stored_footer(c.get('content')) != text_of(para):
        probs.append('comment does not carry the footer')
    if text_of(after.get('description')) != text_of(d.get('description')) or after.get('content') != d.get('content'):
        probs.append('the to-do itself changed')
    if probs:
        log(f"FAIL {r['fid']} {r['todo']}: {'; '.join(probs)}")
        log(f"STOP — restore with: python {os.path.abspath(__file__)} restore {snap}")
        return False
    log(f"OK   {r['fid']} {r['todo']} comment {rec['comment_id']}")
    return True


def apply(code, proj, todos, first, go, via=None):
    prop = json.load(open('proposal.json', encoding='utf-8'))
    approved = {r['todo']: r['fid'] for r in json.load(open('approved.json', encoding='utf-8'))['findings']} \
        if os.path.exists('approved.json') else {}
    if go and not approved:
        log('STOP no approved.json — the user signs off the proposal, then `freeze`'); return False
    if go and via not in ('description', 'comment'):
        log('STOP --go needs --via description or --via comment — how to embed is agreed with the client'); return False
    via = via or 'description'
    col = json.load(open(prop['collect'], encoding='utf-8'))
    then = {x['id']: x for t in col['targets'].values() for x in t['todos']}
    recs = prop['findings']
    if todos:
        recs = [r for r in recs if r['todo'] in todos]
    if first:
        recs = recs[:first]
    p = proj['basecamp']
    os.makedirs('snapshots', exist_ok=True)
    done = 0
    for r in recs:
        if approved.get(r['todo']) != r['fid']:
            log(f"{'STOP' if go else 'NOTE'} {r['fid']} to-do {r['todo']} is not the approved ID "
                f"({approved.get(r['todo']) or 'not approved'})")
            if go:
                return False
        d = bc_api('get', f"/buckets/{p}/todos/{r['todo']}.json").get('data') or {}
        if not d:
            log(f"FAIL {r['fid']} could not read to-do {r['todo']}"); return False
        old = then.get(r['todo']) or {}
        if (d.get('content') != old.get('content') or text_of(FOOTER.sub('', d.get('description') or '')) !=
                text_of(FOOTER.sub('', old.get('description') or '')) or
                len(d.get('description_attachments') or []) != len(old.get('description_attachments') or [])):
            log(f"STOP {r['fid']} to-do {r['todo']} changed since collect — run collect and propose again"); return False
        if via == 'comment':
            if not apply_comment(p, r, d, go):
                return False
            if go:
                write_ledger(proj, r, 'comment')
                log(f"     {set_fid_in_draft(r)}")
                done += 1
                time.sleep(0.5)
            continue
        foot = footer_html(r['footer'])
        new, base = place_footer(d.get('description') or '', foot)
        had = stored_footer(d.get('description'))
        if had == text_of(foot):
            log(f"SAME {r['fid']} footer already in place"); continue
        if not go:
            log(f"DRY  {r['fid']} {r['todo']} {'replace' if had else 'append'} {len(foot)} chars after "
                f"{len(base)} (screenshots {len(d.get('description_attachments') or [])}, "
                f"assignees {len(d.get('assignees') or [])}, comments {d.get('comments_count') or 0})")
            continue
        snap = os.path.join('snapshots', f"todo-{r['todo']}-{time.strftime('%Y%m%d-%H%M%S')}.json")
        json.dump(d, open(snap, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        res = put_todo(p, d, new)
        after = res.get('data') or bc_api('get', f"/buckets/{p}/todos/{r['todo']}.json").get('data') or {}
        probs = ['write failed: ' + str(res.get('error') or res.get('raw'))[:200]] if not res.get('ok') else []
        probs += verify(d, after, new, base, r['fid']) if after else ['could not read back']
        if probs:
            log(f"FAIL {r['fid']} {r['todo']}: {'; '.join(probs)}")
            log(f"STOP — restore with: python {os.path.abspath(__file__)} restore {snap}")
            return False
        write_ledger(proj, r, 'description')
        log(f"OK   {r['fid']} {r['todo']} screenshots {len(after.get('description_attachments') or [])} · "
            f"{set_fid_in_draft(r)}")
        done += 1
        time.sleep(0.5)
    log(f"\n{'written' if go else 'dry run'}: {done if go else len(recs)} to-do(s)")
    return True


def restore(proj, snaps):
    ok = True
    p = proj['basecamp']
    for snap in snaps:
        d = json.load(open(snap, encoding='utf-8'))
        if d.get('mode') == 'comment':     # put the old comment text back, or trash the comment the run created
            if d.get('old_comment'):
                res = bc_api('put', f"/buckets/{p}/comments/{d['old_comment']['id']}.json",
                             {'content': d['old_comment']['content']})
                good = res.get('ok') and text_of((res.get('data') or {}).get('content')) == text_of(d['old_comment']['content'])
            elif d.get('comment_id'):
                res = bc('comments', 'trash', str(d['comment_id']), '--in', str(p))
                good = bool(res.get('ok')) and footer_comment(p, d['todo']) is None
            else:
                good = True        # the run stopped before a comment existed
            log(f"{'OK  ' if good else 'FAIL'} restore comment on {d['todo']} from {snap}")
            ok = ok and good
            continue
        res = put_todo(p, d, d.get('description') or '')
        s = res.get('data') or {}
        good = (res.get('ok') and s.get('content') == d['content'] and
                same_content(d.get('description') or '', s.get('description') or '', len(s.get('description_attachments') or []))
                and people(d, 'assignees') == people(s, 'assignees'))
        log(f"{'OK  ' if good else 'FAIL'} restore {d['id']} from {snap}")
        ok = ok and good
    return ok


def found_by_search(project, query, todo):
    r = bc('search', query, '-p', str(project), '--all')
    data = r.get('data') if isinstance(r.get('data'), list) else []
    return any(x.get('id') == todo or (x.get('parent') or {}).get('id') == todo for x in data), len(data)


def check(proj, todos=None, search=False):
    prop = json.load(open('proposal.json', encoding='utf-8'))
    recs = [r for r in prop['findings'] if not todos or r['todo'] in todos]
    bad = missing = 0
    for r in recs:
        d = bc_api('get', f"/buckets/{proj['basecamp']}/todos/{r['todo']}.json").get('data') or {}
        have = stored_footer(d.get('description'))
        if have is None and d.get('comments_count'):                    # embedded as a comment instead
            c = footer_comment(proj['basecamp'], r['todo'])
            have = stored_footer(c.get('content')) if c else None
        if have is None:
            missing += 1
            continue
        if have != text_of(footer_html(r['footer'])):
            bad += 1; log(f"DIFF {r['fid']} {r['todo']}")
        if search:
            for q in (f'"{r["fid"]}"', f"SEV{r['severity']} {r['target']}"):
                hit, n = found_by_search(proj['basecamp'], q, r['todo'])
                log(f"{'OK  ' if hit else 'MISS'} search {q:<26} {n:3d} result(s) {'include' if hit else 'lack'} "
                    f"{r['fid']}")
                bad += 0 if hit else 1
    log(f"{len(recs)} to-dos: {len(recs) - bad - missing} footers as proposed, {bad} problem(s), "
        f"{missing} without a footer")
    return bad == 0


def codes(proj, wanted):
    p = proj['basecamp']
    if not wanted:
        wanted = [f'SEV{i}' for i in range(1, 5)] + list(CLASS_CODE.values()) + list(ORIGIN_CODE.values()) + \
                 list(proj['targets']) + ['FFP', 'FFT'] + list(proj.get('cycles') or {'R0': 0})
    for c in wanted:
        r = bc('search', c, '-p', str(p), '--all')
        n = len(r.get('data') or []) if isinstance(r.get('data'), list) else 0
        log(f'{n:5d}  {c}' + ('' if n == 0 else '   <- has hits (fine only if the footers carry it already)'))


def selftest():
    att = '<bc-attachment sgid="x" content-type="image/png"><figure><img src="a"></figure></bc-attachment>'
    cases = ['<p dir="auto">Text <strong>x</strong></p>' + SPACER + att,
             '<p dir="auto">Only text.</p>',
             '<div><p dir="auto">Wrapped</p>' + att + '\n</div>']
    rec = {'fid': 'SHP-APK-261007-H05', 'severity': 1, 'class': 'failure', 'target': 'APK', 'devices': [],
           'cycle': 'R0', 'origin': 'H', 'origin_text': "hybrid — a tester's report, written up by AI",
           'cycle_text': 'initial audit, October 2026', 'target_text': 'Android app · TalkBack',
           'related': [{'fid': 'SHP-IPA-261009-H04', 'kind': 'counterpart'}], 'external': ['PROJ-123']}
    foot = footer_html(footer_lines(rec, 'en'))
    assert 'Search: SEV1 CLF APK R0 OGH' in text_of(foot)
    assert FID.fullmatch(rec['fid']) and FID.fullmatch('SHP-WAP-R1-261017-X02') and not FID.fullmatch('SHP-AND-26100-H05')
    for c in cases:
        new, base = place_footer(c, foot)
        assert base == c.rstrip() and new.endswith(foot) and text_of(new).startswith(text_of(c))
        assert new.count('<bc-attachment') == c.count('<bc-attachment')
        again, base2 = place_footer(new, foot)           # idempotent: the footer is replaced, never doubled
        assert again == new and base2 == base and again.count('Finding-ID:') == 1
        rec2 = dict(rec, severity=2)
        changed, _ = place_footer(new, footer_html(footer_lines(rec2, 'en')))
        assert changed.count('Finding-ID:') == 1 and 'SEV2' in changed and text_of(changed).startswith(text_of(c))
        assert stored_footer(new) == text_of(foot)
    sk = text_of(footer_html(footer_lines(dict(rec, class_='x'), 'sk')))
    assert 'Severity: kritická · Class: porušenie' in sk
    before = {'content': 't', 'description': cases[0], 'description_attachments': [1], 'assignees': [{'id': 7}]}
    new, base = place_footer(cases[0], foot)
    after = dict(before, description=new)
    assert verify(before, after, new, base, rec['fid']) == []
    assert verify(before, dict(after, assignees=[]), new, base, rec['fid']) == ['assignees changed']
    assert 'text before the footer changed' in verify(before, dict(after, description=new.replace('Text', 'Txt')), new, base, rec['fid'])
    proj = {'targets': {'WAP': {'label': 'app.example.sk (web app)'},
                        'APK': {'label': 'Android app', 'at': 'TalkBack', 'origin': 'H', 'origin_text': 'hybrid — a report'}},
            'cycles': {'R0': {'label': 'initial audit'}, 'R1': {'label': 'retest 1'}}}
    dr = draft_rec({'fid': 'SHP-WAP-R1-261017-X02', 'severity': 'high', 'class': 'functional',
                    'related': 'SHP-APK-261007-H05 counterpart; nonsense', 'external': 'ABC-1, ABC-2'}, proj, 'en')
    assert (dr['cycle'], dr['origin'], dr['severity'], dr['cycle_text']) == ('R1', 'X', 2, 'retest 1')
    assert dr['related'] == [{'fid': 'SHP-APK-261007-H05', 'kind': 'counterpart'}] and dr['external'] == ['ABC-1', 'ABC-2']
    assert 'Search: SEV2 CLD WAP R1 OGX' in footer_lines(dr, 'en')
    dr2 = draft_rec({'fid': 'SHP-APK-261007-H05', 'severity': 'kritická'}, proj, 'sk')
    assert dr2['origin_text'] == 'hybrid — a report' and dr2['target_text'] == 'Android app · TalkBack'
    for bad in ({'fid': 'SHP-APK-26100-H05', 'severity': 'high'}, {'fid': 'SHP-APK-261007-H05', 'severity': 'huge'}):
        try:
            draft_rec(bad, proj, 'en'); raise AssertionError(f'accepted {bad}')
        except ValueError:
            pass
    log('finding_ids self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['codes', 'collect', 'propose', 'freeze', 'apply', 'restore', 'check', 'assign',
                                    'selftest'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--project')
    ap.add_argument('--todo', type=int, nargs='+')
    ap.add_argument('--first', type=int)
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--cycle', default='R0')
    ap.add_argument('--search', action='store_true')
    ap.add_argument('--via', choices=['description', 'comment'])
    a = ap.parse_args()
    if a.cmd == 'selftest':
        return selftest()
    if a.cmd == 'assign':
        return assign(a.go)
    code, proj = registry(a.project)
    if a.cmd == 'codes':
        codes(proj, a.args)
    elif a.cmd == 'collect':
        collect(code, proj)
    elif a.cmd == 'propose':
        propose(code, proj, a.cycle)
    elif a.cmd == 'freeze':
        freeze(proj)
    elif a.cmd == 'apply':
        sys.exit(0 if apply(code, proj, a.todo, a.first, a.go, a.via) else 1)
    elif a.cmd == 'restore':
        sys.exit(0 if restore(proj, a.args) else 1)
    elif a.cmd == 'check':
        sys.exit(0 if check(proj, a.todo, a.search) else 1)


if __name__ == '__main__':
    main()
