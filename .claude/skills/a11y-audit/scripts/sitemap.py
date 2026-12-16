# -*- coding: utf-8 -*-
"""Search and sitemap — 2.4.5 Multiple Ways, plus house rules: a site of 50+ pages needs a working search, and a
sitemap should exist and be current.

    python sitemap.py <base URL> [--reports reports] [--sample 25] [--json reports/_sitemap.json]

- robots.txt `Sitemap:` lines, else /sitemap.xml and /sitemap_index.xml (indexes followed, at most 20 files)
- URL count, lastmod: newest, oldest, share older than 12 months, entries without lastmod
- spot check: status of the first --sample URLs (404/5xx → functional)
- navigation targets seen in the captured pages (patterns.json nav-inventory) missing from the sitemap → not current
- HTML sitemap link and search presence per state (patterns.json multiple-ways-info)
- a GET search form found in a captured page is tried with a word from the site; results must mention it
Read-only: only GET requests.
"""
import datetime as dt, glob, gzip, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')
UA = {'User-Agent': 'Mozilla/5.0 (a11y-audit sitemap check)', 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'}  # without it some Rails routes answer 404


def get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(8_000_000)
            if url.endswith('.gz') or r.headers.get('Content-Encoding') == 'gzip':
                try: data = gzip.decompress(data)
                except OSError: pass
            return r.status, data.decode('utf-8', 'replace'), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, '', url
    except Exception as e:  # noqa: BLE001
        return None, str(e), url


def parse_sitemap(xml):
    try:
        root = ET.fromstring(xml.encode('utf-8'))
    except ET.ParseError:
        return [], []
    ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    subs = [e.findtext(f'{ns}loc') for e in root.iter(f'{ns}sitemap')]
    urls = [(e.findtext(f'{ns}loc'), e.findtext(f'{ns}lastmod')) for e in root.iter(f'{ns}url')]
    return [s.strip() for s in subs if s], [(u.strip(), (m or '').strip()) for u, m in urls if u]


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    base = a[0].rstrip('/') + '/'
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    reports, sample, out_json = opt('--reports', 'reports'), int(opt('--sample', 25)), opt('--json')
    res = {'base': base, 'candidates': []}
    C = lambda check, crit, cls, detail: res['candidates'].append({'check': check, 'criterion': crit, 'cls': cls, 'detail': detail})
    st, robots, _ = get(base + 'robots.txt')
    maps = re.findall(r'(?im)^\s*sitemap:\s*(\S+)', robots or '') if st == 200 else []
    res['robots'] = st
    if not maps:
        maps = [base + 'sitemap.xml', base + 'sitemap_index.xml']
    seen, urls, files = set(), [], []
    while maps and len(files) < 20:
        m = maps.pop(0)
        if m in seen: continue
        seen.add(m)
        code, body, _ = get(m)
        if code != 200 or '<' not in (body or ''): continue
        subs, us = parse_sitemap(body)
        files.append(m); maps += subs; urls += us
    urls = list({u: (u, m) for u, m in urls}.values())   # the same URL listed by two sitemap files counts once
    res['sitemaps'] = files; res['urls'] = len(urls)
    if not files:
        C('sitemap-missing', '2.4.5 / house rule', 'best-practice', 'no XML sitemap (robots.txt, /sitemap.xml, /sitemap_index.xml)')
    else:
        now = dt.datetime.now(dt.timezone.utc)
        dates = []
        for _, m in urls:
            if not m: continue
            try:
                d = dt.datetime.fromisoformat(m.replace('Z', '+00:00'))
                dates.append(d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc))
            except ValueError:
                pass
        res['lastmod'] = {'with': len(dates), 'without': len(urls) - len(dates)}
        if dates:
            old = sum(1 for d in dates if (now - d).days > 365)
            res['lastmod'].update(newest=max(dates).date().isoformat(), oldest=min(dates).date().isoformat(), older_than_year=old)
            if (now - max(dates)).days > 365:
                C('sitemap-stale', 'house rule', 'best-practice', f'newest lastmod {max(dates).date()} — the sitemap has not been regenerated for over a year')
        bad = []
        for u, _ in urls[:sample]:
            code, _, _ = get(u, timeout=15)
            if code is None or code >= 400: bad.append(f'{u} → {code}')
        res['spot_check'] = {'checked': min(sample, len(urls)), 'broken': bad}
        if bad:
            C('sitemap-broken-urls', '—', 'functional', f'{len(bad)} of {min(sample, len(urls))} sampled sitemap URLs fail: ' + '; '.join(bad[:5]))
    # captured pages: navigation, HTML sitemap link, search
    nav, ways, internal, search_forms = set(), {}, set(), []
    host = urllib.parse.urlparse(base).netloc
    for f in glob.glob(os.path.join(reports, '*', 'patterns.json')):
        lab = os.path.basename(os.path.dirname(f))
        for c in json.load(open(f, encoding='utf-8')):
            if c['check'] == 'nav-inventory':
                for n in c.get('navs', []):
                    for _, href in n['links']:
                        u = urllib.parse.urljoin(base, href or '')
                        if urllib.parse.urlparse(u).netloc == host and not (href or '').startswith('#'): nav.add(u.split('#')[0])
            if c['check'] == 'multiple-ways-info': ways[lab] = (c.get('search'), c.get('sitemap'))
    for f in glob.glob(os.path.join(reports, '*', 'struct.json')):
        for l in json.load(open(f, encoding='utf-8')).get('links', []):
            u = urllib.parse.urljoin(base, l.get('href') or '')
            if urllib.parse.urlparse(u).netloc == host: internal.add(u.split('#')[0].rstrip('/'))
    doms = [open(f, encoding='utf-8', errors='replace').read() for f in glob.glob(os.path.join(reports, '*', 'dom.html'))]
    if not doms:   # no captured pages: look at the home page itself
        code, h0, _ = get(base)
        doms = [h0] if code == 200 else []
        if code == 200 and re.search(r'role="search"|type="search"', h0): res['search_on_states'] = 1
    for h in doms:
        for m in re.finditer(r'<form\b([^>]*)>(.*?)</form>', h, re.S | re.I):
            attrs, inner = m.group(1), m.group(2)
            if re.search(r'role="search"|type="search"|name="(q|query|s|search|hladat|vyhladavanie)"', attrs + inner, re.I) and not re.search(r'method="post"', attrs, re.I):
                act = (re.search(r'action="([^"]*)"', attrs) or [None, ''])[1]
                name = (re.search(r'<input[^>]*type="(?:search|text)"[^>]*name="([^"]+)"', inner) or re.search(r'<input[^>]*name="([^"]+)"[^>]*type="(?:search|text)"', inner) or [None, None])[1]
                if name: search_forms.append((urllib.parse.urljoin(base, act or ''), name))
    sm_urls = {u.rstrip('/') for u, _ in urls}
    res['site_size_estimate'] = max(len(urls), len(internal))
    if files and nav:
        missing = sorted(u for u in nav if u.rstrip('/') not in sm_urls)
        res['nav_missing_from_sitemap'] = missing[:20]
        if missing: C('sitemap-not-current', 'house rule', 'best-practice', f'{len(missing)} navigation targets are not in the sitemap, e.g. {", ".join(missing[:3])}')
    res['search_on_states'] = max(res.get('search_on_states', 0), sum(1 for v in ways.values() if v[0])); res['states'] = len(ways)
    res['html_sitemap_link'] = sorted({v[1] for v in ways.values() if v[1]})
    if res['site_size_estimate'] >= 50 and not search_forms and not res['search_on_states']:
        C('search-missing', '2.4.5 / house rule', 'best-practice', f'about {res["site_size_estimate"]} pages and no search function found')
    if search_forms:
        action, name = search_forms[0]
        word = 'prístupnosť'
        for f in glob.glob(os.path.join(reports, '*', 'struct.json')):
            hs = json.load(open(f, encoding='utf-8')).get('headings', [])
            w = [x for h in hs for x in re.findall(r'[A-Za-zÀ-ž]{6,}', h.get('text', ''))]
            if w: word = w[0]; break
        q = action + ('&' if '?' in action else '?') + urllib.parse.urlencode({name: word})
        code, body, final = get(q)
        hits = len(re.findall(re.escape(word.lower()), (body or '').lower()))
        res['search_test'] = {'url': q, 'status': code, 'mentions': hits}
        if code != 200 or hits < 2: C('search-not-working', '—', 'functional', f'searching for „{word}“ ({q}) returned {code} with {hits} mentions')
    for c in res['candidates']:
        print(f"[{c['cls']}] {c['check']} ({c['criterion']}): {c['detail']}")
    print(json.dumps({k: v for k, v in res.items() if k != 'candidates'}, ensure_ascii=False)[:900])
    if out_json:
        json.dump(res, open(out_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
