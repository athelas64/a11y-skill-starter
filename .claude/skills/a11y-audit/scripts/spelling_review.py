# -*- coding: utf-8 -*-
"""Review loop for spelling.py results: grouped review file → house rules → a branch / PR with the accepted
fixes only. Nothing the user did not accept is changed.

    python spelling_review.py review <result.json> --out review.md [--ignore-file spelling-ignore.txt]
    python spelling_review.py apply <review.md> --repo <repo> --branch <name> [--ignore-file spelling-ignore.txt]
                                    [--message "…"] [--pr]

review  one block per distinct problem (the same word + suggestion across all files), sorted by frequency, with
        every occurrence (file:key or file:line) and its context; then terminology variants; then hard-coded
        English literals (mostly fine — mark only those to translate).
        Decision line per block: accept (use the suggestion) | fix: <replacement> | reject (written to the ignore
        file, never shown again — pass the same file to spelling.py --ignore-file) | blank (not reviewed: ignored now,
        shown again next time).
apply   edits exactly the listed occurrences (locale files: the line of that key; code: that line), shows the diff
        on a new branch and stops; with --pr it commits, pushes and opens a pull request (gh). Run --pr only after the
        user has seen the diff.
"""
import glob, json, os, re, subprocess, sys

sys.stdout.reconfigure(encoding='utf-8')


def load_ignore(path):
    if not path or not os.path.exists(path):
        return set()
    return {l.rstrip('\n') for l in open(path, encoding='utf-8') if l.strip() and not l.startswith('#')}


def review(a):
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    d = json.load(open(a[0], encoding='utf-8'))
    ign = load_ignore(opt('--ignore-file'))
    groups = {}
    for m in d.get('matches', []):
        if m['bad'] in ign:
            continue
        groups.setdefault((m['category'], m['bad'], (m['suggest'] or [''])[0]), []).append(m)
    out = opt('--out', 'spelling-review.md')
    L = ['# Spelling review', '', f'Source: `{a[0]}`. Write a decision on each `decision:` line — `accept` (use the suggestion),',
         '`fix: <your text>`, `reject` (never show again) or leave it blank (ignore for now). Only accept/fix change',
         'anything, and `apply` shows the diff before any pull request.', '', '## Typos and grammar', '']
    for n, ((cat, bad, sug), ms) in enumerate(sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0][1].lower())), 1):
        L += [f'### S{n}. „{bad}“ → „{sug or "—"}“  ({cat}, {len(ms)}×)', f'id: S|{bad}|{sug}', 'decision: ', '']
        L += [f'- `{m["key"]}` — …{m["context"].strip()}…' for m in ms[:15]]
        if len(ms) > 15:
            L.append(f'- … {len(ms) - 15} more (all are changed on accept)')
            L += [f'<!-- `{m["key"]}` -->' for m in ms[15:]]
        L.append('')
    L += ['## Terminology variants', '', 'Decision: the form to use everywhere (`fix: e-mail`), or `reject`.', '']
    for n, (k, forms) in enumerate(sorted(d.get('variants', {}).items(), key=lambda kv: -sum(kv[1].values())), 1):
        if k in ign:
            continue
        L += [f'### T{n}. ' + ' / '.join(f'{w} ({c}×)' for w, c in sorted(forms.items(), key=lambda x: -x[1])), 'id: T|' + k + '|' + '|'.join(forms), 'decision: ', '']
    L += ['## Hard-coded English text', '', 'Mostly fine (technical text, modern usage). Mark only what users see and should read in',
          'Slovak: `fix: <Slovak text>` replaces the literal on that line.', '']
    for n, (key, v) in enumerate(d.get('english_literals', []), 1):
        if v in ign:
            continue
        L += [f'### E{n}. `{key}` — „{v[:160]}“', 'id: E|' + v, 'decision: ', '', f'- `{key}`', '']
    open(out, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print(f'{len(groups)} problem groups, {len(d.get("variants", {}))} variant groups, {len(d.get("english_literals", []))} English literals → {out}')


def parse(path):
    res = []
    for b in re.split(r'(?m)^### ', open(path, encoding='utf-8').read())[1:]:
        idm = re.search(r'(?m)^id: (.+)$', b)
        dm = re.search(r'(?m)^decision:[ \t]*(.*)$', b)
        if idm and dm and dm.group(1).strip():
            res.append({'id': idm.group(1).split('|'), 'decision': dm.group(1).strip(), 'occ': re.findall(r'`([^`]+:[^`]+)`', b.split('decision:', 1)[1])})
    return res


def apply(a):
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    repo, branch = opt('--repo'), opt('--branch', 'spelling-fixes')
    changed, notfound, rejected = {}, [], []

    def edit(rel, pick, old, new):
        p = os.path.join(repo, rel)
        if not os.path.exists(p):
            return 0
        lines = changed.get(rel) or open(p, encoding='utf-8').read().split('\n')
        rx = re.compile(r'(?<![\wÀ-ž-])' + re.escape(old) + r'(?![\wÀ-ž-])')
        n = 0
        for i, l in enumerate(lines):
            if pick(i, l) and rx.search(l):
                lines[i] = rx.sub(lambda m: new[0].upper() + new[1:] if m.group(0)[0].isupper() and new[:1].islower() else new, l)
                n += 1
        if n:
            changed[rel] = lines
        return n

    for d in parse(a[0]):
        kind, dec = d['id'][0], d['decision']
        if dec.lower() == 'reject':
            rejected.append(d['id'][1]); continue
        new = d['id'][2] if (dec.lower() == 'accept' and kind == 'S') else dec[4:].strip() if dec.lower().startswith('fix:') else None
        if not new:
            print(f'skipped: decision „{dec}“ for {d["id"][:2]} not understood'); continue
        if kind == 'S':
            for occ in d['occ']:
                rel, _, where = occ.rpartition(':') if occ.rsplit(':', 1)[-1].isdigit() else occ.partition(':')
                if where.isdigit():
                    ok = edit(rel, lambda i, l, w=int(where): i == w - 1, d['id'][1], new)
                else:
                    leaf = where.split('.')[-1]
                    ok = edit(rel, lambda i, l, k=leaf: re.match(r'\s*["\']?' + re.escape(k) + r'["\']?\s*:', l) is not None, d['id'][1], new)
                if not ok:
                    notfound.append(f'{occ} „{d["id"][1]}“')
        elif kind == 'T':
            for form in d['id'][2:]:
                if form.lower() != new.lower():
                    for f in glob.glob(os.path.join(repo, '**', 'locales', '**', '*.yml'), recursive=True):
                        edit(os.path.relpath(f, repo).replace('\\', '/'), lambda i, l: ':' in l, form, new)
        elif kind == 'E':
            literal = '|'.join(d['id'][1:])
            for occ in d['occ']:
                rel, _, line = occ.rpartition(':')
                p = os.path.join(repo, rel)
                lines = changed.get(rel) or open(p, encoding='utf-8').read().split('\n')
                i = int(line) - 1
                if literal in lines[i]:
                    lines[i] = lines[i].replace(literal, new); changed[rel] = lines
                else:
                    notfound.append(f'{occ} „{literal[:40]}“')
    if rejected and opt('--ignore-file'):
        with open(opt('--ignore-file'), 'a', encoding='utf-8') as f:
            f.write('\n'.join(rejected) + '\n')
        print(f'{len(rejected)} rejected item(s) added to {opt("--ignore-file")}')
    for n in notfound:
        print('not found (fix by hand):', n)
    if not changed:
        print('nothing to change'); return
    subprocess.run(['git', '-C', repo, 'checkout', '-q', '-B', branch], check=True)
    for rel, lines in changed.items():
        open(os.path.join(repo, rel), 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print(subprocess.run(['git', '-C', repo, 'diff', '--stat'], capture_output=True, text=True, encoding='utf-8').stdout)
    if '--pr' not in a:
        print(f'Dry run: the changes are on branch {branch} in {repo}, not committed. `git -C {repo} diff` shows them;'
              ' re-run with --pr to commit, push and open the pull request.')
        return
    subprocess.run(['git', '-C', repo, 'commit', '-qam', opt('--message', 'Oprava pravopisu a jednotnej terminológie')], check=True)
    subprocess.run(['git', '-C', repo, 'push', '-u', 'origin', branch], check=True)
    print(subprocess.run(['gh', 'pr', 'create', '--fill', '--head', branch], cwd=repo, capture_output=True, text=True).stdout)


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] not in ('review', 'apply'):
        raise SystemExit(__doc__)
    {'review': review, 'apply': apply}[sys.argv[1]](sys.argv[2:])
