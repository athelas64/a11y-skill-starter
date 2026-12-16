# -*- coding: utf-8 -*-
"""links.py on two local servers (127.0.0.1 = the audited site, localhost = "elsewhere") — never a live site.

    python tests/test_links.py

Checks the tiers, documents and displayed media with a high severity wherever they are hosted, the caption track
(1.2.2), the skip link (2.4.1), the same-TLD scope, robots.txt, logout links, the variant cap and the budget stop.
"Elsewhere" also answers as Amazon S3 (403 for a missing key, 301 without Location), a CloudFront/WAF block, a
CloudFront error page served with 200, a hotlink rule and YouTube's oEmbed; a frame's content (a social feed) must
never be read. Exit 0 = all passed.
"""
import functools, http.server, json, os, subprocess, sys, tempfile, threading, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, '..', 'scripts')
sys.path.insert(0, SCRIPTS)
import links  # noqa: E402

FAILED = []


def ok(cond, what):
    print(('PASS ' if cond else 'FAIL ') + what)
    if not cond:
        FAILED.append(what)


class Handler(http.server.SimpleHTTPRequestHandler):
    """Files from `directory`, plus the routes of the "elsewhere" server; every request logged with Referer and Cookie."""
    log, site, out = [], [''], ['']

    def log_message(self, *a):
        pass

    def answer(self, code, ctype, body=b'', server=None, **headers):
        if server:
            self.version_string = lambda: server
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        for k, v in headers.items():
            self.send_header(k.replace('_', '-'), v)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)
        return True

    def route(self):
        self.log.append((self.command, self.path, self.headers.get('Referer') or '', self.headers.get('Cookie') or ''))
        u = urllib.parse.urlsplit(self.path)
        if u.path == '/go-out':                  # the site redirects to another host
            return self.answer(302, 'text/plain', b'', Location=self.out[0])
        if u.path.startswith('/s3/'):            # private bucket: a missing key is 403, not 404
            return self.answer(403, 'application/xml', b'<Error><Code>AccessDenied</Code></Error>', 'AmazonS3',
                               x_amz_request_id='TEST', X_Cache='Error from cloudfront')
        if u.path.startswith('/s3-region/'):     # path-style request to the wrong region
            return self.answer(301, 'application/xml', b'<Error><Code>PermanentRedirect</Code></Error>', 'AmazonS3',
                               x_amz_request_id='TEST')
        if u.path.startswith('/waf/'):           # a bot block in front of a working file
            return self.answer(403, 'text/html', b'<h1>Request blocked</h1>', 'CloudFront', X_Cache='Error from cloudfront')
        if u.path.startswith('/spa/'):           # CloudFront custom error response: index.html with 200
            return self.answer(200, 'text/html', b'<!doctype html><title>app</title>', 'CloudFront')
        if u.path == '/hotlink.jpg':
            good = (self.headers.get('Referer') or '').startswith(self.site[0])
            return self.answer(200 if good else 403, 'image/jpeg' if good else 'text/plain', b'x')
        if u.path == '/oembed':
            vid = urllib.parse.parse_qs(urllib.parse.urlsplit(urllib.parse.parse_qs(u.query)['url'][0]).query)['v'][0]
            return self.answer(404, 'text/plain', b'Not Found') if vid == 'aaaaaaaaaa0' else self.answer(200, 'application/json', b'{}')
        return False

    def do_GET(self):
        if not self.route():
            super().do_GET()

    def do_HEAD(self):
        if not self.route():
            super().do_HEAD()


def serve(root):
    H = type('H', (Handler,), {'log': [], 'site': [''], 'out': ['']})
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1], H


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(text)


def unit():
    ok(links.base_domain('novy.priklad.sk') == 'priklad.sk', 'base domain of a subdomain')
    ok(links.base_domain('www.example.co.uk') == 'example.co.uk', 'base domain under a two-label suffix')
    ok(links.tld('novy.priklad.sk') == 'sk' and links.tld('127.0.0.1') == '', 'top-level domain')
    own = ['priklad.sk']
    ok(links.tier_of('link', 'https://www.priklad.sk/o-nas', own) == 1, 'sibling host of the own domain = tier 1')
    ok(links.tier_of('link', 'https://www.slovensko.sk/', own) == 2, 'another site = tier 2')
    ok(links.tier_of('media', 'https://example-bucket.s3.eu-central-1.amazonaws.com/v.mp4', own) == 1
       and links.tier_of('frame', 'https://www.youtube.com/embed/dQw4w9WgXcQ', own) == 1
       and links.tier_of('track', 'https://d1.cloudfront.net/sk.vtt', own) == 1, 'media, frames, tracks from anywhere = tier 1')
    ok(links.tier_of('text-url', 'https://www.slovensko.sk/', own) == 3, 'a URL in the text = tier 3')
    gov = [links.base_domain('mirri.gov.sk')]
    ok(gov == ['mirri.gov.sk'] and links.tier_of('link', 'https://www.minv.gov.sk/', gov) == 2
       and links.tier_of('link', 'https://www.mirri.gov.sk/x', gov) == 1, 'gov.sk: another ministry is tier 2')
    ok(links.tier_of('link', 'https://ina.priklad-obce.sk/', ['nasa.priklad-obce.sk']) == 2
       and links.tier_of('link', 'https://www.nasa.priklad-obce.sk/', ['nasa.priklad-obce.sk']) == 1, 'own_domains narrows tier 1')
    ok(links.is_doc('https://x.sk/files/42', '', 'Výročná správa (PDF, 2 MB)'), 'document by the format in the text')
    ok(links.is_doc('https://x.sk/a', 'download="zmluva.docx"', ''), 'document by download')
    ok(links.is_doc('https://x.sk/a', 'type="application/pdf"', ''), 'document by type')
    ok(not links.is_doc('https://x.sk/ludia/novak', '', 'doc. Mgr. Ján Novák'), '"doc." (docent) is not a document')
    rules = links.robots_rules('User-agent: *\nDisallow: /dopyty/*/issue_like\nDisallow: /private/\nAllow: /private/open\n')
    ok(not links.robots_allowed(rules, 'https://x.sk/dopyty/123/issue_like'), 'robots wildcard')
    ok(links.robots_allowed(rules, 'https://x.sk/private/open') and not links.robots_allowed(rules, 'https://x.sk/private/x'),
       'robots Allow beats a shorter Disallow')
    ok(links.pattern('https://x.sk/dopyty/309943?x=1') == links.pattern('https://x.sk/dopyty/12-nazov') == 'x.sk/dopyty/:id',
       'path pattern of ids')
    ok(links.wire('https://x.sk/assets/logo OPII.png?q=á b') == 'https://x.sk/assets/logo%20OPII.png?q=%C3%A1%20b'
       and links.wire('https://x.sk/s%C3%BAbory/a.pdf') == 'https://x.sk/s%C3%BAbory/a.pdf', 'URL encoded once, as a browser sends it')
    ok(links.srcset_urls('a.jpg, b.jpg 2x') == ['a.jpg', 'b.jpg']
       and links.srcset_urls('https://c.io/w_400,c_fill/a.jpg 400w, https://c.io/w_800,c_fill/a.jpg 800w')
       == ['https://c.io/w_400,c_fill/a.jpg', 'https://c.io/w_800,c_fill/a.jpg'], 'srcset: commas inside a URL')
    ok(not links.shown(' src="t" width="1" height="1"') and not links.shown(' src="t" hidden')
       and not links.shown(' style="display: none"') and links.shown(' class="hidden" aria-hidden="true" width="1"'),
       'hidden elements and 1×1 pixels are not displayed; class="hidden" and aria-hidden are')
    yt = links.youtube_oembed('https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?si=x&start=5')
    ok(yt and yt.endswith(urllib.parse.quote('https://www.youtube.com/watch?v=dQw4w9WgXcQ', safe=''))
       and not links.youtube_oembed('https://www.youtube.com/embed/videoseries?list=PL123'), 'YouTube embed → oEmbed URL')
    ok(links.object_store({'Server': 'AmazonS3', 'X-Cache': 'Error from cloudfront'}, 'd1.cloudfront.net') == 'Amazon S3 via CloudFront'
       and links.object_store({'Server': 'CloudFront', 'X-Cache': 'Error from cloudfront'}, 'd1.cloudfront.net') is None,
       'an S3 answer is an object store, a CloudFront/WAF block is not')


def run(args, cwd, env):
    out = os.path.join(cwd, 'out.json')
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'links.py')] + args + ['--json', out, '--delay', '0',
                        '--reports', os.path.join(cwd, 'none')], cwd=cwd, capture_output=True, text=True, encoding='utf-8',
                       env={**os.environ, **env})
    if p.returncode:
        print(p.stdout, p.stderr)
    return json.load(open(out, encoding='utf-8')), p.stdout


def main():
    unit()
    tmp = tempfile.mkdtemp(prefix='links-test-')
    site, other, work = (os.path.join(tmp, d) for d in ('site', 'other', 'work'))
    os.makedirs(work)
    write(other, 'ok.html', '<p>ok</p>')
    write(other, 'feed.html', ''.join(f'<a href="/feed/post-{i}">príspevok {i}</a><img src="/feed/img-{i}.jpg" alt="">'
                                      for i in range(50)))
    for f in ('cdn/w_400,c_fill/a.png', 'cdn/w_800,c_fill/a.png', 'hidden-pixel.gif', 'hidden-attr.gif', 'tr', 'ns.html'):
        write(other, f, 'x')
    s2, p2, H2 = serve(other)
    ext = f'http://localhost:{p2}'
    variants = ''.join(f'<a href="/list.html?f={i}">filter {i}</a><a href="/items/{i}/">item {i}</a>' for i in range(1, 9))
    write(site, 'robots.txt', 'User-agent: *\nDisallow: /private/\n')
    write(site, 'index.html', f'''<!doctype html><html lang="sk"><head><title>t</title><link rel="stylesheet" href="/gone.css"></head>
<body><a href="#main">Preskočiť na obsah</a>
<a href="/ok.html">ok</a> <a href="/missing.html">Chýbajúca stránka</a>
<a href="/files/report">Výročná správa (PDF, 2 MB)</a> <a href="/dokument.docx">Zmluva</a> <a href="/súbory/správa.pdf">Správa</a>
<a href="/private/secret.html">súkromné</a> <a href="/odhlasenie">Odhlásiť sa</a>
<a href="/zmazat" data-turbo-method="delete">Zmazať</a> <a href="mailto:nikto">napíšte</a>
<a href="{ext}/ok.html">partner</a> <a href="{ext}/gone.html">starý partner</a> <a href="/go-out">von</a> {variants}
<img src="/img/missing.png" alt="graf"> <img src="/img/ok.png" alt="ok" srcset="/img/ok.png 1x, /img/missing-2x.png 2x">
<img src="/img/logo OPII.png" alt="logo s medzerou">
<img src="/img/ok.png" alt="cdn" srcset="{ext}/cdn/w_400,c_fill/a.png 400w, {ext}/cdn/w_800,c_fill/a.png 800w">
<video src="/v.mp4"><track kind="captions" src="/missing.vtt" srclang="sk"></video>
<video controls>
  <source src="{ext}/s3/missing.mp4" type="video/mp4">
  <track kind="captions" src="{ext}/s3/missing.vtt" srclang="sk">
</video>
<img src="{ext}/s3-region/x.jpg" alt="zlý región"> <img src="{ext}/spa/missing.jpg" alt="SPA">
<img src="{ext}/waf/blocked.jpg" alt="WAF"> <img src="{ext}/hotlink.jpg" alt="hotlink">
<img src="http://no-such-host.invalid/x.png" alt="DNS">
<img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" data-src="{ext}/lazy-missing.jpg" alt="lazy">
<div style="background-image: url('{ext}/bg-missing.jpg')">pozadie</div>
<img src="{ext}/hidden-pixel.gif" width="1" height="1" alt=""> <img src="{ext}/hidden-attr.gif" hidden alt="">
<noscript><img src="{ext}/tr?id=1&amp;noscript=1" height="1" width="1"><iframe src="{ext}/ns.html" height="0" width="0"></iframe></noscript>
<iframe src="{ext}/missing-frame.html" title="mapa"></iframe>
<iframe src="{ext}/feed.html" title="Facebook"></iframe> <iframe src="/embed.html" title="formulár"></iframe>
<iframe src="https://www.youtube-nocookie.com/embed/aaaaaaaaaa0?si=x" title="video"></iframe>
<iframe src="about:blank" data-src="https://www.youtube.com/embed/dQw4w9WgXcQ?start=5" title="video 2"></iframe>
<p>Viac na {ext}/text-gone.html.</p>
<script>var u = "/script-only.html";</script></body></html>''')
    for f in ('ok.html', 'list.html', 'private/secret.html', 'súbory/správa.pdf', 'img/logo OPII.png'):
        write(site, f, '<!doctype html><title>ok</title><p>ok</p>')
    write(site, 'embed.html', '<!doctype html><title>embed</title><a href="/embed-only.html">vnútri rámu</a>')
    for i in range(1, 9):
        write(site, f'items/{i}/index.html', '<!doctype html><title>item</title><p>item</p>')
    write(site, 'img/ok.png', 'x')
    write(site, 'v.mp4', 'x')
    s1, p1, H1 = serve(site)
    start = f'http://127.0.0.1:{p1}/index.html'
    H2.site[0] = f'http://127.0.0.1:{p1}/'
    H1.out[0] = f'{ext}/redirected.html'
    write(other, 'redirected.html', '<p>ok</p>')
    env = {'A11Y_OEMBED_YOUTUBE': f'{ext}/oembed'}

    d, out = run([start, '--tier', '3', '--variants', '3', '--max-minutes', '2'], work, env)
    by = {}
    for pr in d['problems']:
        by.setdefault(pr['check'], []).append(pr)
    find = lambda check, s: next((x for x in by.get(check, []) if s in x['detail']), None)
    shown = lambda x: x and x['tier'] == 1 and x['severity_hint'] == 'high'
    ok(d['final'] and d['tiers_done'] == [1, 2, 3] and not d['stopped'], 'tier 3 run completes')
    x = find('broken-link', '/missing.html')
    ok(x and x['tier'] == 1 and x['severity_hint'] == 'medium', 'tier 1: broken own page, medium')
    x = find('broken-document', '/files/report')
    ok(x and x['severity_hint'] == 'high', 'document without an extension (link text) — high')
    x = find('broken-document', '/dokument.docx')
    ok(x and x['severity_hint'] == 'high', 'DOCX — high')
    x = find('anchor-missing', '#main')
    ok(x and x['cls'] == 'failure' and x['criterion'] == '2.4.1', 'skip link without a target → 2.4.1')
    x = find('broken-link', '/gone.html')
    ok(x and x['tier'] == 2 and x['severity_hint'] == 'low', 'tier 2: broken external link, low')
    ok(not find('broken-link', f'{ext}/ok.html'), 'working external link not reported')
    ok(shown(find('broken-media', '/img/missing.png')) and shown(find('broken-media', 'missing-2x.png')),
       'broken image and srcset candidate: tier 1, high')
    x = find('broken-track', '/missing.vtt')
    ok(x and x['cls'] == 'failure' and x['criterion'] == '1.2.2' and x['tier'] == 1, 'caption track missing → 1.2.2, tier 1')
    ok(not any('logo OPII' in p['detail'] or 'správa.pdf' in p['detail'] or '/cdn/' in p['detail'] for p in d['problems']),
       'a space or diacritics in the path and commas in a srcset URL are not reported')
    x = find('broken-media', '/s3/missing.mp4')
    ok(shown(x) and 'Amazon S3' in x['detail'], 'S3 403 for a missing key → broken video, high')
    x = find('broken-track', '/s3/missing.vtt')
    ok(x and x['cls'] == 'failure' and x['criterion'] == '1.2.2', 'caption track 403 on S3 keeps 1.2.2')
    ok(shown(find('broken-media', '/s3-region/')), 'S3 301 without Location → broken')
    ok(shown(find('broken-media', '/spa/missing.jpg')), 'image answered with a web page (200 text/html) → broken')
    x = find('unverified', '/waf/blocked.jpg')
    ok(x and x['severity_hint'] == 'high' and not find('broken-media', '/waf/'), 'CloudFront/WAF block → unverified, not broken')
    ok(not any('/hotlink.jpg' in p['detail'] for p in d['problems']), 'hotlink rule passes: the page is sent as Referer')
    ok(shown(find('broken-media', 'no-such-host.invalid')), 'host that does not resolve → broken')
    ok(shown(find('broken-media', '/lazy-missing.jpg')) and shown(find('broken-media', '/bg-missing.jpg')),
       'lazy data-src and inline background-image are checked')
    ok(shown(find('broken-frame', 'missing-frame.html')), 'broken iframe: tier 1, high')
    x = find('broken-frame', 'aaaaaaaaaa0')
    ok(shown(x) and 'no such video' in x['detail'], 'YouTube embed of a missing video → broken (oEmbed 404)')
    ok(not find('broken-frame', 'dQw4w9WgXcQ'), 'lazy YouTube embed of an existing video passes')
    x = find('broken-text-url', 'text-gone.html')
    ok(x and x['tier'] == 3 and x['severity_hint'] == 'low', 'URL written in the text: tier 3, low')
    ok(by.get('mailto-invalid'), 'malformed mailto')
    ok(not any('/gone.css' in p['detail'] or 'script-only' in p['detail'] for p in d['problems']),
       'stylesheets and script strings are not links')
    paths = [p for _, p, _, _ in H1.log]
    ok(not any(p.startswith('/private/') or p.startswith('/odhlasenie') or p.startswith('/zmazat') for p in paths),
       'no request to robots-disallowed, logout or delete URLs')
    ok(d['skipped']['robots'] >= 1 and d['skipped']['logout'] >= 1, 'robots and logout counted as skipped')
    ok(len({p for p in paths if p.startswith('/list.html?')}) <= 3, 'filter variants capped at 3 per path')
    ok(len({p for p in paths if p.startswith('/items/')}) <= 3, 'id variants capped at 3 per pattern')
    ok(sum(d['skipped']['variants'].values()) >= 10, 'capped variants counted')
    ok(not any(m == 'GET' and p == '/embed.html' for m, p, _, _ in H1.log) and '/embed-only.html' not in paths,
       'an own iframe is checked, not crawled')
    other = [p for _, p, _, _ in H2.log]
    ok('/feed.html' in other and not any(p.startswith('/feed/') for p in other), 'a feed iframe is one target, never read')
    ok(not any(p.startswith(('/hidden-', '/tr', '/ns.html')) for p in other), 'hidden, 1×1 and <noscript> media not requested')
    ok(any(p.startswith('/oembed') for p in other), 'YouTube checked through oEmbed')
    ok(all(r == H2.site[0] for _, p, r, _ in H2.log if p.startswith(('/s3/', '/hotlink', '/gone.html'))),
       'another host gets the page origin as Referer, not the path')

    auth = os.path.join(work, 'state.json')
    json.dump({'cookies': [{'name': 'session', 'value': 'secret', 'domain': '127.0.0.1'}]}, open(auth, 'w', encoding='utf-8'))
    n1, n2 = len(H1.log), len(H2.log)
    run([start, '--tier', '1', '--variants', '3', '--auth', auth], work, env)
    went = [x for x in H2.log[n2:] if x[1] == '/redirected.html']
    ok(any(p == '/go-out' and c == 'session=secret' for _, p, _, c in H1.log[n1:])
       and went and all(c == '' and r in ('', H2.site[0]) for _, _, r, c in went),
       'a redirect to another host drops the session cookie and the page path')

    d1, _ = run([start, '--tier', '1', '--variants', '3'], work, env)
    ok({p['tier'] for p in d1['problems']} == {1} and any('/s3/missing.mp4' in p['detail'] for p in d1['problems']),
       'tier 1 run reports tier 1 only — media from elsewhere included')

    d2, _ = run([start, '--tier', '3', '--same-tld', '--variants', '3'], work, env)
    ok(d2['skipped']['other_tld'] == 3 and not any(p['tier'] == 2 for p in d2['problems'])
       and any('/s3/missing.mp4' in p['detail'] for p in d2['problems']),
       '--same-tld: other-TLD links and text URLs skipped (3), media checked wherever hosted')

    d3, out3 = run([start, '--tier', '3', '--max-requests', '6', '--variants', '3'], work, env)
    ok(d3['final'] and d3['stopped'] and 'request budget' in d3['stopped'] and d3['requests'] <= 6,
       'request budget stops the run and the JSON is still written')
    ok('STOPPED' in out3, 'stop reported on the console')

    s1.shutdown(); s2.shutdown()
    print(f'\n{"ALL PASSED" if not FAILED else str(len(FAILED)) + " FAILED"}')
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
