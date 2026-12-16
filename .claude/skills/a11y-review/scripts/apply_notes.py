# -*- coding: utf-8 -*-
"""Apply built descriptions to Basecamp via the raw API (no Markdown conversion).

Sends out/<id>.html + out/<id>.title through `basecamp api put`, which stores
the body byte-faithfully — the only safe path for descriptions that carry
<bc-attachment> blocks (`--description` would run Markdown conversion and
destroy them). Sends BOTH content and description: omitted fields can be
cleared server-side.

After every write it verifies (bcverify.same_content) that the stored description
carries the same visible text, every sent link and the same attachment count.
Basecamp normalises links (target/rel, autolinked URLs and e-mail addresses) and
list whitespace, so byte identity is reported for information only — a
"server-normalised" OK is a real OK. Run build_notes.py first and check its
manifest before applying anything.

Usage:
    python apply_notes.py --snapshot snapshots/raw-….json [--project <id>]
                          [--out out] <todo_id> [...]
    python apply_notes.py --snapshot … --restore <todo_id> [...]

--restore puts back the title + description exactly as recorded in the
snapshot. --project is only needed when the snapshot's todos carry no bucket id.
"""
import argparse, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcverify import same_content, explain  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass


def put(project, tid, content, description):
    payload = json.dumps({'content': content, 'description': description},
                         ensure_ascii=False)
    # `api put --data -` does NOT read stdin; the body must be a direct argv
    # value. A subprocess list means no shell, so diacritics survive unquoted.
    p = subprocess.run(
        ['basecamp', 'api', 'put',
         '/buckets/%d/todos/%d.json' % (project, tid),
         '--data', payload, '--json'],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode('utf-8', 'replace')
    try:
        j = json.loads(out)
        d = j.get('data', {})
        return (j.get('ok', False), d.get('title', ''),
                len(d.get('description_attachments') or []),
                d.get('description') or '')
    except Exception:
        return False, out[:300], 0, ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--snapshot', required=True)
    ap.add_argument('--project', type=int, default=0)
    ap.add_argument('--out', default='out')
    ap.add_argument('--restore', action='store_true')
    ap.add_argument('ids', nargs='+', type=int)
    args = ap.parse_args()

    by_id = {t['id']: t for t in
             json.load(open(args.snapshot, encoding='utf-8'))['data']}

    fails = 0
    for tid in args.ids:
        rec = by_id.get(tid)
        project = args.project or (rec or {}).get('bucket', {}).get('id', 0)
        if not project:
            print('FAIL %d  no project id — pass --project' % tid)
            fails += 1
            continue
        if args.restore:
            if not rec:
                print('FAIL %d  not in snapshot, cannot restore' % tid)
                fails += 1
                continue
            # `title` is a server-truncated display form; `content` is the
            # full to-do text — restoring from `title` would shorten long ones.
            title = rec.get('content') or rec['title']
            html = rec.get('description') or ''
        else:
            title = open(os.path.join(args.out, '%d.title' % tid),
                         encoding='utf-8').read().strip()
            html = open(os.path.join(args.out, '%d.html' % tid),
                        encoding='utf-8').read()

        want_shots = html.count('<bc-attachment')
        ok, got_title, shots, stored = put(project, tid, title, html)
        good = ok and same_content(html, stored, shots)
        if not good:
            fails += 1
        flag = ''
        if not good:
            flag = '   <-- CHECK: ' + (explain(html, stored) if ok else 'write failed')
        elif stored != html:
            flag = '   (server-normalised, content identical)'
        print('%s %d  shots %d/%d  %s%s'
              % ('OK ' if good else 'FAIL', tid, shots, want_shots,
                 str(got_title)[:58], flag))
    print('\nfailures: %d' % fails)
    sys.exit(0 if fails == 0 else 1)


if __name__ == '__main__':
    main()
