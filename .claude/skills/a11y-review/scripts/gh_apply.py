# -*- coding: utf-8 -*-
"""Mirror findings to GitHub issues with the gh CLI (as the account gh is logged in with).

Run in the audit folder (the brief's github block: repo, parent, label, strip_prefix). State: gh-state.json.
  existing          discover the accessibility issues that exist NOW (title prefix, label, or already a
                    sub-issue of the parent — never a list remembered from earlier), snapshot each to
                    gh-backup.json before first touching it, then strip the old title prefix, add the label and
                    attach it to the parent issue
  create [--limit N]  create the next issues in out/_order.json from gh/<key>.title|.md, label them, attach
                    them to the parent, verify stored title/body/label; resumes without duplicates
  refs [KEY ...] [--apply]
                    re-render all bodies (gh_bodies.py) and list the issues whose stored body differs — a DRY
                    RUN unless --apply is given, and --apply needs the keys to update. Published bodies can carry
                    edits made after the drafts (hand-added links): updating "everything that differs" would
                    silently revert them (found 3. 10. 2026: four issues would have lost their links). Look at
                    the dry run, then: refs 21-turbo-focus 30-clipboard --apply
  images            anonymous HTTP check of every image URL used (an upload stays 404 for logged-out visitors
                    until a published issue references it)
  status            print gh-state.json
Before running `existing` or `create`, run `gh auth status` and confirm the account with the user.
"""
import json, os, re, subprocess, sys, urllib.request

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from audit_common import load_config, publishable  # noqa: E402

CFG = load_config()['github']
REPO, PARENT, LABEL = CFG['repo'], CFG.get('parent'), CFG.get('label')
STRIP = CFG.get('strip_prefix', '')
STATE_F = 'gh-state.json'
LOG = open('gh-apply.log', 'a', encoding='utf-8')


def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()


def gh(method, path, payload=None):
    cmd = ['gh', 'api', '--method', method, path, '-H', 'Accept: application/vnd.github+json']
    if payload is not None:
        cmd += ['--input', '-']
    p = subprocess.run(cmd, input=json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else None,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out = p.stdout.decode('utf-8', 'replace')
    if p.returncode != 0:
        raise RuntimeError(f'gh {method} {path}: {p.stderr.decode("utf-8", "replace")[:300]} {out[:300]}')
    return json.loads(out) if out.strip() else {}


def load():
    return json.load(open(STATE_F, encoding='utf-8')) if os.path.exists(STATE_F) else {'issues': {}, 'existing': {}}


def save(st):
    json.dump(st, open(STATE_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def nl(s):
    return (s or '').replace('\r\n', '\n').strip()


def sub_numbers():
    return {i['number'] for i in gh('GET', f'repos/{REPO}/issues/{PARENT}/sub_issues?per_page=100')} if PARENT else set()


def discover(st):
    """Accessibility issues that exist now, excluding the parent and the ones this script created."""
    ours = {v['number'] for v in st.get('issues', {}).values() if v.get('number')}
    found, page = set(), 1
    prefix = STRIP.strip().rstrip(':').lower()
    while True:
        batch = gh('GET', f'repos/{REPO}/issues?state=all&per_page=100&page={page}')
        for i in batch:
            if 'pull_request' in i or i['number'] in ours or i['number'] == PARENT:
                continue
            if (prefix and i['title'].lower().startswith(prefix)) or (LABEL and LABEL in [l['name'] for l in i['labels']]):
                found.add(i['number'])
        if len(batch) < 100:
            break
        page += 1
    return sorted(found | (sub_numbers() - ours))


def existing(st):
    nums = discover(st)
    log('accessibility issues found now:', ', '.join(f'#{n}' for n in nums) or 'none')
    saved = json.load(open('gh-backup.json', encoding='utf-8')) if os.path.exists('gh-backup.json') else {}
    for n in nums:
        if str(n) not in saved:
            v = gh('GET', f'repos/{REPO}/issues/{n}')
            saved[str(n)] = {k: v[k] for k in ('number', 'title', 'labels', 'state', 'body', 'user')}
    json.dump(saved, open('gh-backup.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    linked = sub_numbers()
    for n in nums:
        issue = gh('GET', f'repos/{REPO}/issues/{n}')
        if STRIP and issue['title'].startswith(STRIP):
            new = issue['title'][len(STRIP):]
            gh('PATCH', f'repos/{REPO}/issues/{n}', {'title': new}); log(f'#{n} title -> "{new}"')
        if LABEL and LABEL not in [l['name'] for l in issue['labels']]:
            gh('POST', f'repos/{REPO}/issues/{n}/labels', {'labels': [LABEL]}); log(f'#{n} label added')
        if PARENT and n not in linked:
            gh('POST', f'repos/{REPO}/issues/{PARENT}/sub_issues', {'sub_issue_id': issue['id']}); log(f'#{n} attached to #{PARENT}')
        st['existing'][str(n)] = True; save(st)


def create(st, limit):
    made = 0
    for key in [k for k in json.load(open(os.path.join('out', '_order.json'), encoding='utf-8')) if publishable(k, 'github')]:
        rec = st['issues'].get(key, {})
        if rec.get('verified'):
            continue
        if made >= limit:
            break
        title = open(os.path.join('gh', key + '.title'), encoding='utf-8').read().strip()
        body = open(os.path.join('gh', key + '.md'), encoding='utf-8').read()
        if not rec.get('number'):
            issue = gh('POST', f'repos/{REPO}/issues', {'title': title, 'body': body, **({'labels': [LABEL]} if LABEL else {})})
            rec = {'number': issue['number'], 'id': issue['id'], 'url': issue['html_url']}
            st['issues'][key] = rec; save(st); log(f'created #{rec["number"]} {key}')
        if PARENT and not rec.get('sub'):
            if rec['number'] not in sub_numbers():
                gh('POST', f'repos/{REPO}/issues/{PARENT}/sub_issues', {'sub_issue_id': rec['id']})
            rec['sub'] = True; save(st)
        got = gh('GET', f'repos/{REPO}/issues/{rec["number"]}')
        ok = got['title'] == title and nl(got['body']) == nl(body) and (not LABEL or LABEL in [l['name'] for l in got['labels']])
        rec['verified'] = ok; save(st)
        log(f'{"OK  " if ok else "FAIL"} #{rec["number"]} {key}')
        if not ok:
            log('STOP'); return False
        made += 1
    return True


def refs(st, keys, apply):
    if apply and not keys:
        log('refused: --apply needs the keys to update (run without --apply first to see what differs)'); return
    subprocess.run([sys.executable, os.path.join(HERE, 'gh_bodies.py')], check=True)
    for key, rec in st['issues'].items():
        if keys and key not in keys:
            continue
        body = open(os.path.join('gh', key + '.md'), encoding='utf-8').read()
        live = gh('GET', f'repos/{REPO}/issues/{rec["number"]}')['body']
        if nl(live) == nl(body):
            continue
        if not apply:
            changed = sum(1 for a, b in zip(nl(live).split('\n'), nl(body).split('\n')) if a != b)
            log(f'DIFF #{rec["number"]} {key}: ~{changed} lines differ (dry run)'); continue
        json.dump({'number': rec['number'], 'body': live}, open(os.path.join('snapshots', f'gh-{rec["number"]}-before-refs.json')
                  if os.path.isdir('snapshots') else f'gh-{rec["number"]}-before-refs.json', 'w', encoding='utf-8'), ensure_ascii=False)
        gh('PATCH', f'repos/{REPO}/issues/{rec["number"]}', {'body': body})
        ok = nl(gh('GET', f'repos/{REPO}/issues/{rec["number"]}')['body']) == nl(body)
        log(f'{"OK  " if ok else "FAIL"} #{rec["number"]} {key} body updated')


def images(st):
    bad = 0
    for key, rec in st['issues'].items():
        for u in re.findall(r'https://github\.com/user-attachments/assets/[0-9a-f-]{36}', open(os.path.join('gh', key + '.md'), encoding='utf-8').read()):
            try:
                code = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).status
            except Exception as e:
                code = getattr(e, 'code', str(e))
            bad += code != 200
            if code != 200: log(f'#{rec["number"]} {key} {u} anonymous={code}')
    log('images not publicly reachable:', bad)


if __name__ == '__main__':
    st = load()
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if cmd == 'existing': existing(st)
    elif cmd == 'create': sys.exit(0 if create(st, int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 10**6) else 1)
    elif cmd == 'refs': refs(st, [a for a in sys.argv[2:] if not a.startswith('--')], '--apply' in sys.argv)
    elif cmd == 'images': images(st)
    else: print(json.dumps(st, ensure_ascii=False, indent=1))
