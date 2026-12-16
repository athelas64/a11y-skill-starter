# -*- coding: utf-8 -*-
"""Snapshot a Basecamp to-do list to a timestamped JSON file.

Non-negotiable first step before ANY description write: `--description` and
`api put` both replace the whole description field, and pasted screenshots live
in that field as <bc-attachment> blocks. The snapshot is the only recovery path.

Usage:
    python snapshot.py --list <todolist_id> --project <project_id> [--dir snapshots]

Fetches with --all (the CLI caps a plain list at 100 items — a 120-item list
would otherwise be silently truncated). Writes <dir>/raw-YYYYMMDD-HHMMSS.json
(the CLI's JSON, byte-verbatim) and prints
the path, the item count and the total attachment count.
"""
import argparse, json, os, subprocess, sys, time

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', required=True, help='todolist id')
    ap.add_argument('--project', required=True, help='project (bucket) id')
    ap.add_argument('--dir', default='snapshots')
    args = ap.parse_args()

    p = subprocess.run(
        ['basecamp', 'todos', 'list', '--list', str(args.list),
         '--in', str(args.project), '--all', '--json'],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    raw = p.stdout
    try:
        j = json.loads(raw.decode('utf-8'))
    except Exception:
        print('FAIL: CLI output is not JSON:\n%s' % raw.decode('utf-8', 'replace')[:400])
        sys.exit(1)
    if not j.get('ok') or not isinstance(j.get('data'), list) or not j['data']:
        print('FAIL: no data (ok=%r, %d items) — refusing to write an empty snapshot'
              % (j.get('ok'), len(j.get('data') or [])))
        sys.exit(1)

    os.makedirs(args.dir, exist_ok=True)
    path = os.path.join(args.dir, 'raw-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
    with open(path, 'wb') as f:
        f.write(raw)

    shots = sum(len(t.get('description_attachments') or []) for t in j['data'])
    print('snapshot: %s' % path)
    print('todos: %d   attachments: %d' % (len(j['data']), shots))


if __name__ == '__main__':
    main()
