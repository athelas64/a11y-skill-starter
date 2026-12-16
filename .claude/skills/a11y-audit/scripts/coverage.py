# -*- coding: utf-8 -*-
"""Coverage map: which templates of the application did no tested state render?

    python coverage.py --repo <app repo> [--reports reports [--reports recheck/reports …]] [--locale sk]
                       [--anon-labels REGEX] [--json reports/_coverage.json]

Rails apps (app/views): every template is fingerprinted by the text it renders — its translation strings
(`t('.key')` lazy lookups and full keys, resolved in config/locales/<locale>.yml) and literal text — and the
fingerprints are searched in the captured pages (dom.html of every state). Only strings unique to one template count (text
shared by two templates — a user guide quoting the signing steps — once made the session pages look covered); a
template is covered when one state contains three of them, or 40 % (all, when it has fewer). Run it against the
commit that was tested: templates edited since then no longer match the captured pages.

Also reported: templates whose source branches on the user or permissions (current_user, user_signed_in?,
policy(…), disabled …) but were seen in one role only (signed-in vs anonymous; the harness records `auth` in each
state's summary.json, older runs can pass --anon-labels). E-mail templates are listed apart (test them as e-mails).
It finds the pages and states a first pass usually misses.
"""
import argparse, glob, html, json, os, re, sys

import yaml

sys.stdout.reconfigure(encoding='utf-8')
ROLE = re.compile(r'current_user|user_signed_in\?|signed_in\?|current_tenant|policy\(|authorize|can\?|anonymous|guest|admin\?|disabled[:=]')
MAIL = re.compile(r'(_mailer|mailer/|layouts/mailer)')


def flatten(d, prefix=''):
    out = {}
    for k, v in (d or {}).items():
        key = f'{prefix}.{k}' if prefix else str(k)
        if isinstance(v, dict):
            out.update(flatten(v, key))
        elif isinstance(v, str):
            out[key] = v
    return out


def norm(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip().lower()


def fragments(value):
    """Interpolations split a translation into fixed pieces; keep the pieces that identify it."""
    return [p for p in (norm(x) for x in re.split(r'%\{[^}]*\}|%<[^>]*>[sd]', value)) if len(p) >= 8 and re.search(r'[a-zà-ž]{3}', p)]


def template_strings(path, views_root, i18n):
    src = open(path, encoding='utf-8', errors='replace').read()
    rel = os.path.relpath(path, views_root).replace('\\', '/')
    scope = re.sub(r'\.[^/]*$', '', rel)                       # contracts/sessions/_avm.html.erb → contracts/sessions/_avm
    scope = re.sub(r'/_', '/', scope).replace('/', '.')          # → contracts.sessions.avm
    strings = set()
    for m in re.finditer(r"""\bt\(\s*['"]([.\w]+)['"]""", src):
        key = m.group(1)
        full = scope + key if key.startswith('.') else key
        val = i18n.get(full)
        if val is None and key.startswith('.'):                 # lazy lookup inside a partial rendered from an action
            val = next((v for k, v in i18n.items() if k.endswith(key) and k.startswith(scope.rsplit('.', 1)[0])), None)
        if isinstance(val, str):
            strings.update(fragments(val))
    text = re.sub(r'<%.*?%>', ' ', src, flags=re.S)
    text = re.sub(r'<(script|style)\b.*?</\1>', ' ', text, flags=re.S | re.I)
    for t in re.findall(r'>([^<>]+)<', text):
        t = norm(t)
        if len(t) >= 10 and re.search(r'[a-zà-ž]{4}', t):
            strings.add(t)
    return rel, src, strings


def page_text(path):
    raw = open(path, encoding='utf-8', errors='replace').read()
    attrs = ' '.join(re.findall(r'(?:aria-label|aria-description|title|alt|placeholder|value|data-turbo-confirm|data-confirm)="([^"]*)"', raw))
    raw = re.sub(r'<(script|style)\b.*?</\1>', ' ', raw, flags=re.S | re.I)
    return norm(raw) + ' ' + norm(attrs)


ID = re.compile(r'^([0-9a-f]{8}-[0-9a-f-]{27}|[0-9a-f]{16,}|\d+)$', re.I)


def url_templates(url, views):
    """Rails REST naming: /contracts → contracts/index, /contracts/<id> → contracts/show,
    /contracts/<id>/sign → contracts/sign, /contracts/<id>/onboarding/qscd_check → contracts/onboarding/qscd_check."""
    path = re.sub(r'[?#].*$', '', re.sub(r'^https?://[^/]+', '', url or '')).strip('/')
    segs = [x for x in path.split('/') if x]
    if not segs:
        return []
    names = [x for x in segs if not ID.match(x)]
    cands = []
    if ID.match(segs[-1]):
        cands.append('/'.join(names) + '/show')
    else:
        cands += ['/'.join(names), '/'.join(names) + '/index', '/'.join(names[:-1]) + '/' + names[-1]]
    return [c for c in dict.fromkeys(cands) if c and glob.glob(os.path.join(views, c + '.html*'))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--reports', action='append')
    ap.add_argument('--locale', default='sk')
    ap.add_argument('--anon-labels', default=None, help='regex of state labels that ran without a session (older runs)')
    ap.add_argument('--json', default=None)
    a = ap.parse_args()
    views = os.path.join(a.repo, 'app', 'views')
    if not os.path.isdir(views):
        raise SystemExit('no app/views — only Rails applications are mapped so far')
    i18n = {}
    for f in glob.glob(os.path.join(a.repo, 'config', 'locales', '**', f'*{a.locale}*.yml'), recursive=True):
        data = yaml.safe_load(open(f, encoding='utf-8')) or {}
        i18n.update(flatten(data.get(a.locale, {})))
    pages = {}
    for r in a.reports or ['reports']:
        for d in glob.glob(os.path.join(r, '*', 'dom.html')):
            label = os.path.basename(os.path.dirname(d))
            if label.startswith('_'):
                continue
            summ = os.path.join(os.path.dirname(d), 'summary.json')
            auth = None
            if os.path.exists(summ):
                auth = json.load(open(summ, encoding='utf-8')).get('auth')
            if auth is None and a.anon_labels:
                auth = not re.search(a.anon_labels, label)
            url = ''
            if os.path.exists(summ):
                sj = json.load(open(summ, encoding='utf-8')); url = sj.get('finalUrl') or sj.get('url') or ''
            pages[f'{os.path.basename(os.path.normpath(r))}/{label}'] = (page_text(d), auth, url_templates(url, views))
    rows = []
    parsed = [template_strings(p, views, i18n) for p in sorted(glob.glob(os.path.join(views, '**', '*.erb'), recursive=True))]
    tf = {}
    for _, _, strs in parsed:
        for x in strs:
            tf[x] = tf.get(x, 0) + 1
    for rel, src, strings in parsed:
        distinct = {x for x in strings if tf[x] == 1}   # text shared by two templates (a guide quoting a page) proves nothing
        if not strings:
            rows.append({'template': rel, 'status': 'no fingerprint', 'strings': 0}); continue
        seen = []
        tname = re.sub(r'\.html.*$', '', rel)
        for label, (text, auth, by_url) in pages.items():
            if distinct:
                hits = [s for s in distinct if s in text]
                ok = len(hits) >= min(3, len(distinct)) or len(hits) >= 0.4 * len(distinct)
            else:
                hits = [s for s in strings if s in text]
                ok = len(hits) >= (len(strings) if len(strings) <= 3 else len(strings) / 2)
            if not ok:
                ok = len([x for x in strings if x in text]) >= 0.6 * len(strings) or tname in by_url
            if ok:
                seen.append((label, auth, len(hits)))
        roles = sorted({('signed-in' if au else 'anonymous') for _, au, _ in seen if au is not None})
        rows.append({'template': rel, 'status': 'covered' if seen else 'NOT RENDERED', 'strings': len(strings),
                     'states': [s[0] for s in seen][:8], 'roles': roles,
                     'role_dependent': bool(ROLE.search(src)), 'mail': bool(MAIL.search(rel))})
    web = [r for r in rows if not r.get('mail')]
    mail = [r for r in rows if r.get('mail')]
    miss = [r for r in web if r['status'] == 'NOT RENDERED']
    one_role = [r for r in web if r['status'] == 'covered' and r.get('role_dependent') and len(r['roles']) == 1]
    print(f'{len(pages)} captured states; {len(web)} web templates: {len(web) - len(miss)} covered, {len(miss)} not rendered, '
          f'{sum(1 for r in web if r["status"] == "no fingerprint")} without a text fingerprint; {len(mail)} e-mail templates')
    print('\n## Templates no state rendered (add states, or say why they are out of scope)')
    for r in miss:
        print(f"  {r['template']}  ({r['strings']} strings){'  [role-dependent]' if r['role_dependent'] else ''}")
    print('\n## Role-dependent templates seen in one role only (test the other role too)')
    for r in one_role:
        print(f"  {r['template']}  seen as {r['roles'][0]} in {', '.join(r['states'][:3])}")
    print('\n## E-mail templates (test through real e-mails)')
    print('  ' + ', '.join(r['template'] for r in mail) if mail else '  —')
    if a.json:
        json.dump(rows, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
