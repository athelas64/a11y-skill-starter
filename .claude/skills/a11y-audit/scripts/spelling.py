# -*- coding: utf-8 -*-
"""Spelling, grammar and terminology consistency of an application's texts (class functional).

    python spelling.py <repo or folder> [--lang sk-SK] [--server URL] [--style] [--json out.json] [--max-kb 300]

Texts: Rails/i18n locale files (config/locales/*<lang>*.yml, locales/**/<lang>*.json) and string literals in
TS/TSX/JS/Vue/ERB with at least two words or diacritics (e.g. one audited app keeps its texts in components).
Checker: your own LanguageTool, --server http://localhost:8081 (https://dev.languagetool.org/http-server).
The public API does not allow automated requests, so this script does not use it.
Also reports terminology variants: the same word written in several forms (e-mail / email, prihlásiť sa / prihlasit).

    python spelling.py --reports reports [--lang sk-SK] [--json out.json]
Live sites without a repository: the texts of the captured pages (reports/*/dom.html) — visible text blocks AND the
attribute texts users hear but do not see (aria-label, alt, title, placeholder; an audited site: aria-label="Drobková
navigácia" was never checked). Both modes also check data/terminology.<lang>.json (established terms, e.g. the
ID-SK component names) and report every hit as class functional.
Placeholders (%{x}, {{x}}, ${x}), tags and URLs are masked before checking.
"""
import glob, json, os, re, sys, time, urllib.parse, urllib.request

import yaml

sys.stdout.reconfigure(encoding='utf-8')
SKIP = re.compile(r'(node_modules|vendor|\.git|dist|build|coverage|public|static/js|tmp|__snapshots__)([\\/]|$)|\.min\.js$|jquery')
DEFAULT_CATS = {'TYPOS', 'GRAMMAR', 'CASING', 'CONFUSED_WORDS', 'PUNCTUATION', 'COMPOUNDING'}


def flatten(d, prefix=''):
    out = []
    if isinstance(d, dict):
        for k, v in d.items():
            out += flatten(v, f'{prefix}.{k}' if prefix else str(k))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            out += flatten(v, f'{prefix}[{i}]')
    elif isinstance(d, str):
        out.append((prefix, d))
    return out


ENGLISH = []   # hard-coded English literals in the code of a non-English app (3.1.2 / untranslated)


def collect(root, lang2):
    texts = []
    for f in glob.glob(os.path.join(root, '**', f'*{lang2}*.yml'), recursive=True) + glob.glob(os.path.join(root, '**', f'*{lang2}*.yaml'), recursive=True):
        if SKIP.search(f.replace('\\', '/')) or 'locale' not in f.replace('\\', '/'):
            continue
        data = yaml.safe_load(open(f, encoding='utf-8')) or {}
        for k, v in flatten(data.get(lang2, data)):
            texts.append((os.path.relpath(f, root).replace('\\', '/') + ':' + k, v))
    for f in glob.glob(os.path.join(root, '**', f'{lang2}*.json'), recursive=True):
        if SKIP.search(f.replace('\\', '/')) or 'locale' not in f.replace('\\', '/').lower():
            continue
        try:
            for k, v in flatten(json.load(open(f, encoding='utf-8'))):
                texts.append((os.path.relpath(f, root).replace('\\', '/') + ':' + k, v))
        except ValueError:
            pass
    lit = re.compile(r'''(?<![\w$])(["'`])((?:(?!\1)[^\\\n]|\\.){6,400})\1''')
    classy = re.compile(r'^[!a-z0-9\[\]():/._%#&>=@-]+$')   # utility-class lists: flex items-center text-sm …
    for ext in ('ts', 'tsx', 'js', 'jsx', 'vue', 'erb', 'svelte'):
        for f in glob.glob(os.path.join(root, '**', f'*.{ext}'), recursive=True):
            rel = os.path.relpath(f, root).replace('\\', '/')
            if SKIP.search(rel) or re.search(r'(test|spec|__tests__|cypress|\.d\.ts$|config/)', rel):
                continue
            for i, line in enumerate(open(f, encoding='utf-8', errors='replace'), 1):
                if re.match(r'\s*(import|export \* from|//|\*)', line) or re.search(r'console\.|logger\.|\bdebug\(', line):
                    continue
                for m in (lit.finditer(line) if ext != 'erb' else []):   # ERB: text nodes only, texts live in locales
                    s = m.group(2)
                    if all(classy.match(w) for w in s.split()) and re.search(r'[-:\[/]', s):
                        continue
                    if len(re.findall(r'[A-Za-zÀ-ž]{3,}', s)) < 2 or re.search(r'^[\w.#:\s,>+~*\[\]=\"-]+$', s) and not re.search(r'\s[a-zà-ž]{3,}\s[a-zà-ž]{3,}', s):
                        continue   # not prose: selectors, SVG paths, numbers, identifiers
                    if lang2 != 'en' and not re.search(r'[áäčďéíĺľňóôŕšťúýžěřů]', s, re.I) and len(s.split()) >= 3:
                        ENGLISH.append((f'{rel}:{i}', s)); continue
                    if (re.search(r'[áäčďéíĺľňóôŕšťúýž]', s, re.I) or len(s.split()) >= 3) and not re.search(r'^[\w./#:-]+$|className|https?://|\$\{|=>|^[a-z]+(-[a-z]+)+$', s):
                        texts.append((f'{rel}:{i}', s))
            # JSX text between tags
            src = open(f, encoding='utf-8', errors='replace').read() if ext in ('tsx', 'jsx', 'vue', 'svelte', 'erb') else ''
            for m in re.finditer(r'>([^<>{}\n]*[A-Za-zÀ-ž]{3}[^<>{}\n]*)<', src):
                s = m.group(1).strip()
                if len(s) >= 6 and (len(s.split()) >= 2 or re.search(r'[áäčďéíĺľňóôŕšťúýž]', s, re.I)):
                    texts.append((f'{rel}:{src[:m.start()].count(chr(10)) + 1}', s))
    seen, out = set(), []
    for k, v in texts:
        if v.strip() and v not in seen:
            seen.add(v); out.append((k, v))
    return out


def mask(s):
    s = re.sub(r'<[^>]+>', ' ', s)
    s = re.sub(r'https?://\S+|\S+@\S+\.\w+', 'odkaz', s)
    return re.sub(r'%\{[^}]*\}|\{\{[^}]*\}\}|\$\{[^}]*\}|%[sd]|\{\w+\}', '5', s)


def check(chunks, lang, server):
    if not server:
        sys.exit('Start your own LanguageTool and pass --server http://localhost:8081 — the public API does not '
                 'allow automated requests (https://dev.languagetool.org/public-http-api)')
    url = server.rstrip('/') + '/v2/check'
    results = []
    for n, (text, spans) in enumerate(chunks):
        data = urllib.parse.urlencode({'text': text, 'language': lang}).encode()
        for attempt in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data=data, headers={'User-Agent': 'a11y-audit spelling'}), timeout=60) as r:
                    res = json.load(r); break
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    time.sleep(30 if e.code == 429 else 10); res = {'matches': [], 'error': e.code}; continue
                raise
        for m in res.get('matches', []):
            off = m['offset']
            key = next((k for (a, b, k) in spans if a <= off < b), '?')
            results.append({'key': key, 'rule': m['rule']['id'], 'category': m['rule']['category']['id'], 'message': m['message'],
                            'context': m['context']['text'], 'bad': m['context']['text'][m['context']['offset']:m['context']['offset'] + m['context']['length']],
                            'suggest': [r['value'] for r in m.get('replacements', [])[:3]]})
    return results


def variants(texts):
    forms = {}
    for _, v in texts:
        for w in re.findall(r'[A-Za-zÀ-ž]+(?:-[A-Za-zÀ-ž]+)*', mask(v)):
            if len(w) < 4: continue
            key = w.lower().replace('-', '')
            forms.setdefault(key, {}).setdefault(w.lower(), 0)
            forms[key][w.lower()] += 1
    return {k: f for k, f in forms.items() if len(f) > 1}


def collect_reports(folder):
    """Visible text blocks and attribute texts (aria-label, alt, title, placeholder) of the captured pages."""
    import glob, html as H
    texts, seen = [], set()
    for f in sorted(glob.glob(os.path.join(folder, '*', 'dom.html'))):
        state = os.path.basename(os.path.dirname(f))
        t = open(f, encoding='utf-8', errors='replace').read()
        t = re.sub(r'(?is)<(script|style|svg|noscript|template)\b[^>]*>.*?</\1>', ' ', t)
        for m in re.finditer(r'\s(aria-label|alt|title|placeholder)\s*=\s*"([^"]{3,300})"', t):
            v = H.unescape(m.group(2)).strip()
            if v and v not in seen:
                seen.add(v); texts.append((f'{state}:@{m.group(1)}', v))
        t = re.sub(r'(?is)<span class="material-icons[^"]*"[^>]*>.*?</span>', ' ', t)
        for m in re.finditer(r'(?is)<(h[1-6]|p|li|dt|dd|a|button|td|th|label|legend|figcaption|summary)\b[^>]*>(.*?)</\1>', t):
            v = re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', m.group(2)))).strip()
            if len(v) >= 3 and v not in seen:
                seen.add(v); texts.append((f'{state}:{m.group(1)}', v))
    return texts


def terminology(texts, lang2):
    """Established terms (data/terminology.<lang>.json: [{"wrong": regex, "right": term, "source": …}])."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', f'terminology.{lang2}.json')
    if not os.path.exists(path):
        return []
    rules = json.load(open(path, encoding='utf-8'))
    hits = []
    for r in rules:
        rx = re.compile(r['wrong'], re.I)
        for k, v in texts:
            m = rx.search(v)
            if m:
                hits.append({'key': k, 'bad': m.group(0), 'right': r['right'], 'source': r.get('source', ''), 'context': v[:120]})
    return hits


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    lang = opt('--lang', 'sk-SK'); lang2 = lang.split('-')[0]
    texts = collect_reports(opt('--reports')) if opt('--reports') else collect(a[0], lang2)
    budget = int(opt('--max-kb', 300)) * 1024
    chunks, cur, spans, size = [], '', [], 0
    for k, v in texts:
        piece = mask(v).strip() + '\n\n'
        if size + len(piece.encode()) > budget: break
        if len((cur + piece).encode()) > 19000:
            chunks.append((cur, spans)); cur, spans = '', []
        spans.append((len(cur), len(cur) + len(piece), k)); cur += piece; size += len(piece.encode())
    if cur: chunks.append((cur, spans))
    print(f'{len(texts)} texts, {size // 1024} kB in {len(chunks)} request(s) to {opt("--server") or "no server"}…', flush=True)
    cats = DEFAULT_CATS | ({'STYLE', 'TYPOGRAPHY', 'REDUNDANCY', 'MISC'} if '--style' in a else set())
    caps = {}
    for _, v in texts:
        for w in re.findall(r'[A-ZÁ-Ž][a-zá-ž]+', v): caps[w] = caps.get(w, 0) + 1
    names = {w for w, n in caps.items() if n >= 8} | set((opt('--ignore', '') or '').split(','))   # product names: Aplikácia, Portal…
    if opt('--ignore-file') and os.path.exists(opt('--ignore-file')):   # items rejected in an earlier review (spelling_review.py)
        rejected = {l.rstrip('\n') for l in open(opt('--ignore-file'), encoding='utf-8') if l.strip() and not l.startswith('#')}
        names |= rejected
        ENGLISH[:] = [(k, v) for k, v in ENGLISH if v not in rejected]
    IGNORE_RULES = {'UPPERCASE_SENTENCE_START', 'WHITESPACE_RULE', 'COMMA_PARENTHESIS_WHITESPACE', 'DOUBLE_PUNCTUATION'}
    res = [r for r in check(chunks, lang, opt('--server')) if r['category'] in cats and r['rule'] not in IGNORE_RULES and r['bad'] not in names
           and not re.match(r'^(?=(?:\w*[A-Z]){2})[\w-]+$|^[a-z]+[A-Z]\w*$', r['bad'])]   # technical terms: PAdES, ASiC-E, eID, eIdentita
    by = {}
    for r in res: by.setdefault(r['category'], []).append(r)
    for cat, items in sorted(by.items()):
        print(f'\n### {cat} — {len(items)}')
        for r in items[:25]:
            print(f"  {r['key']}  „{r['bad']}“ → {', '.join(r['suggest']) or '—'}  ({r['message'][:90]})")
        if len(items) > 25: print(f'  … {len(items) - 25} more (see --json)')
    if ENGLISH:
        print(f'\n### hard-coded English text in code — {len(ENGLISH)} (check whether users see it; 3.1.2 / untranslated)')
        for k, v in ENGLISH[:15]: print(f'  {k}  „{v[:90]}“')
    terms = terminology(texts, lang2)
    if terms:
        print(f'\n### established terms (data/terminology.{lang2}.json) — {len(terms)} (class functional)')
        for t in terms[:25]:
            print(f"  {t['key']}  „{t['bad']}“ → „{t['right']}“ ({t['source']})  — {t['context'][:80]}")
    var = {k: f for k, f in variants(texts).items() if k not in names}
    print(f'\n### terminology variants — {len(var)}')
    for k, f in sorted(var.items(), key=lambda kv: -sum(kv[1].values()))[:25]:
        print('  ' + ' / '.join(f'{w} ({n}×)' for w, n in sorted(f.items(), key=lambda x: -x[1])))
    if opt('--json'):
        json.dump({'matches': res, 'variants': var, 'english_literals': ENGLISH, 'terminology': terms}, open(opt('--json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
