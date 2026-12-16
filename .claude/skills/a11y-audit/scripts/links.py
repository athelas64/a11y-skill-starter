# -*- coding: utf-8 -*-
"""Broken links and missing media in three tiers (class functional — 2.4.1 for a broken skip-link
target, 1.2.2 for a missing caption track).

    python links.py [<start URL>] [--tier 1|2|3] [--same-tld | --any-tld] [--max-pages 150] [--max-minutes 30]
                    [--max-requests 0] [--variants 5] [--delay 0.3] [--reports reports] [--auth state.json]
                    [--json reports/_links.json] [--brief <audit folder>]

Settings come from the brief (`extras.broken_links` in AUDIT.md of the current folder, or --brief) and the command
line overrides them; the start URL defaults to the brief's input.url. `--external` is the old spelling of --tier 2.

Tiers (each one includes the tiers below it):
  1  links to the audited site and its domain (novy.example.sk → example.sk, www.example.sk …; under gov.sk each
     ministry is its own site; `own_domains` in the brief replaces this guess), in-page anchors — and everything the
     page displays, wherever it is hosted (S3, CloudFront, YouTube …): images (src, srcset, poster, lazy data-src /
     data-srcset, inline background-image), video and audio sources, caption tracks, iframes, embeds, objects
  2  + every link a user can click (<a href>, <area href>), external ones too
  3  + URLs written out in the text
Missing media, frames and tracks are severity high (decision of 9. 10. 2026); so are documents (PDF, DOC/DOCX, RTF,
ODT/ODS/ODP, XLS/XLSX, PPT/PPTX, EPUB — by extension, `type`, `download` or a format name in the link text).
--same-tld checks only links and text URLs under the start URL's top-level domain (.sk) — never media, which are
checked wherever they come from; the others are counted as skipped, not dropped silently.

Not displayed, so not checked: <noscript> content (tracking pixels, the tag-manager iframe), elements with `hidden` or
an inline display:none, and 0×0 / 1×1 images and frames. A frame is one target: its own URL is checked, its content is
never read and never crawled — an embedded social-media feed is not followed into its posts. A YouTube embed answers
200 even for a video that does not exist, so it is checked through YouTube's oEmbed instead (404 = no such video).

What counts as missing: 4xx/5xx; a redirect that cannot be followed (S3's 301 to another region has no Location); a
host that does not resolve (a deleted CloudFront distribution); an image, video, audio or caption URL answered with a
web page or an XML error instead of the file (CloudFront serving its error page with 200). 401/403/405/429/999 from
another host are `unverified` (bot protection or a hotlink rule — open it in a browser), except 401/403 from an object
store (Amazon S3 directly or behind CloudFront, Google Cloud Storage, Azure Blob): a bucket that does not allow listing
answers a missing file with 403, and visitors get the same answer, so it is reported as missing. Requests to another
host carry the page's origin as Referer, as a browser's default policy does (enough for hotlink rules and
domain-restricted Vimeo embeds; no signed-in path leaves the site), and a redirect to another host drops the cookie.

Static HTML only: the pages captured in --reports are added to the crawl, but read again as static HTML — links and
media that JavaScript inserts (players, feeds, lazy loaders without data-src) are not seen. Whether a link is visible
on screen is not known here — a link in a collapsed menu counts as clickable.

Load on the server — a crawl of a production site must stay bounded (Odkaz pre starostu, 9. 10. 2026: 2 000 filter
variants of one list page were each fetched in full; stopped after 2,5 h with no result):
  - the crawl stays on the start host; robots.txt Disallow is honoured for every request to the start host;
  - pages of the start host: at most --variants URLs per path pattern (`/dopyty?…` filter variants, `/dopyty/123`
    → `/dopyty/:id`), in the crawl and in the checks; the rest are counted, not fetched. Documents and media are not
    capped (each one is different content, and a HEAD is cheap);
  - logout links are never followed;
  - --max-minutes and --max-requests stop the run (the crawl may use half of the time); targets are checked tier by
    tier and the JSON is rewritten as the run goes, so a stopped run still has tier 1 (`tiers_done`, `stopped`);
  - one request at a time with --delay between them; documents, media and other hosts with HEAD (GET with
    Range: bytes=0-0 when HEAD fails), pages of the start host with GET (the anchor check needs their HTML);
  - tier 1 is no longer local only: every image and video host the pages use gets one HEAD per file.
"""
import glob, html, json, os, re, socket, sys, time, urllib.error, urllib.parse, urllib.request
from collections import deque, namedtuple

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_config import BROKEN_LINKS_DEFAULT  # noqa: E402

UA = 'Mozilla/5.0 (a11y-audit link check)'
DOC_EXT = r'pdf|docx?|dotx?|rtf|odt|ods|odp|xlsx?|pptx?|epub'
DOC_TYPE = r'application/(pdf|msword|rtf|epub\+zip|vnd\.ms-(excel|powerpoint)|vnd\.openxmlformats-officedocument|vnd\.oasis\.opendocument)|text/rtf'
DOC_WORD = r'(?i:\b(pdf|docx|rtf|odt|ods|odp|xlsx|pptx|epub)\b)|\b(DOC|XLS|PPT)\b'   # lower-case "doc." is a docent
NOT_PAGE = re.compile(r'\.(' + DOC_EXT + r'|zip|7z|rar|png|jpe?g|gif|webp|avif|svg|ico|mp4|webm|ogg|mp3|wav|m4a|vtt|srt|css|js|json|xml|gz)$', re.I)
LOGOUT = re.compile(r'log_?out|sign_?out|odhl[aá]s', re.I)
# two-label suffixes under which each name is a site of its own — gov.sk: mirri.gov.sk and minv.gov.sk are two sites
SLD2 = {'gov.sk', 'gov.cz', 'co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'me.uk', 'com.au', 'net.au', 'org.au', 'gov.au', 'co.at', 'or.at',
        'gv.at', 'com.br', 'co.jp', 'co.nz', 'com.pl', 'org.pl', 'com.tr', 'co.za', 'com.cn'}
UNSURE = {401, 403, 405, 429, 999}          # other servers that refuse robots: verify in a browser before reporting
SHOWN = ('media', 'track', 'frame')         # what the page displays: tier 1 and high, wherever it is hosted
SEVERITY = {'document': 'high', 'track': 'high', 'media': 'high', 'frame': 'high', 'skip-anchor': 'medium',
            'page': 'medium', 'external': 'low', 'text-url': 'low', 'anchor': 'low', 'mailto': 'low'}
# youtube.com/embed/<id> answers 200 with "Video unavailable" inside for any id; the oEmbed endpoint answers 404
YOUTUBE = re.compile(r'^https?://(?:www\.)?youtube(?:-nocookie)?\.com/embed/(?!videoseries)([\w-]{11})(?:[/?#]|$)', re.I)
OEMBED_YOUTUBE = os.environ.get('A11Y_OEMBED_YOUTUBE', 'https://www.youtube.com/oembed')   # the tests point it elsewhere
# a media URL answered with one of these is an error page, not the file (manifests and SVG are XML on purpose)
NOT_MEDIA = re.compile(r'^\s*(text/html|application/xhtml|application/xml|text/xml)', re.I)
XML_MEDIA = re.compile(r'\.(svg|mpd|xml|ttml|dfxp|smil)$', re.I)
Res = namedtuple('Res', 'status body url ctype headers error')
NO_HOST = {socket.EAI_NONAME, getattr(socket, 'EAI_NODATA', socket.EAI_NONAME)}   # not EAI_AGAIN: that one is temporary


def origin(url):
    p = urllib.parse.urlsplit(url)
    return f'{p.scheme}://{p.netloc}/'


class Redirect(urllib.request.HTTPRedirectHandler):
    """A redirect to another host keeps neither the session cookie nor the page path in the Referer."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlsplit(newurl).netloc != urllib.parse.urlsplit(req.full_url).netloc:
            new.remove_header('Cookie')
            if new.has_header('Referer'):
                new.add_header('Referer', origin(new.get_header('Referer')))
        return new


OPENER = urllib.request.build_opener(Redirect)


class Stop(Exception):
    pass


def attr(attrs, name):
    m = re.search(r'(?<![\w-])' + name + r'\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>"\']+))', attrs or '', re.I)
    return None if not m else next(g for g in m.groups() if g is not None)


def base_domain(host):
    """The registrable domain: novy.priklad.sk → priklad.sk; IPs and single labels unchanged."""
    host = (host or '').lower().rstrip('.')
    if not host or '.' not in host or re.match(r'^[\d.]+$', host) or ':' in host:
        return host
    parts = host.split('.')
    return '.'.join(parts[-3:] if len(parts) >= 3 and '.'.join(parts[-2:]) in SLD2 else parts[-2:])


def tld(host):
    host = (host or '').lower().rstrip('.')
    return '' if not host or re.match(r'^[\d.]+$', host) or ':' in host else host.rsplit('.', 1)[-1]


def pattern(url):
    """Path pattern for the variant cap: numeric ids and long keys become placeholders, the query is dropped."""
    p = urllib.parse.urlparse(url)
    segs = [':id' if re.match(r'^\d+(-[\w-]*)?$', s) else ':key' if re.match(r'^[\w=-]{24,}$', s) else s
            for s in p.path.split('/')]
    return p.netloc + '/'.join(segs)


def is_doc(url, attrs='', text=''):
    if re.search(r'\.(' + DOC_EXT + r')$', urllib.parse.urlparse(url).path, re.I):
        return True
    if re.match(DOC_TYPE, attr(attrs, 'type') or '', re.I):
        return True
    if re.search(r'\.(' + DOC_EXT + r')$', attr(attrs, 'download') or '', re.I):
        return True
    return bool(re.search(DOC_WORD, text or ''))


def is_own(host, own):
    """own = domains or hosts that count as the audited site; a host matches itself and its subdomains."""
    host = (host or '').lower().rstrip('.')
    return any(host == d or host.endswith('.' + d) for d in own)


def tier_of(kind, url, own):
    """1 = link to the own site or domain, and what the page displays (media, frames, caption tracks) wherever it is
    hosted; 2 = link elsewhere; 3 = URL written in the text."""
    if kind in ('link', 'area'):
        return 1 if is_own(urllib.parse.urlparse(url).hostname, own) else 2
    return 3 if kind == 'text-url' else 1


def wire(url):
    """The URL as a browser sends it: spaces, diacritics and other unsafe characters percent-encoded, the host in IDNA.
    urllib refuses them raw (`/assets/logo OPII_ESIF.png` on an audited site, 9. 10. 2026: reported broken,
    loads fine in a browser)."""
    p = urllib.parse.urlsplit(url)
    netloc = p.netloc if p.netloc.isascii() else p.netloc.encode('idna').decode('ascii')
    return urllib.parse.urlunsplit((p.scheme, netloc, urllib.parse.quote(p.path, safe="/%:@!$&'()*+,;=~"),
                                    urllib.parse.quote(p.query, safe="/%:@!$&'()*+,;=?~"), ''))


def shown(attrs):
    """False for what the page does not display: `hidden`, inline display:none / visibility:hidden, 0×0 and 1×1
    (tracking pixels, the tag-manager iframe)."""
    names = re.sub(r'"[^"]*"|\'[^\']*\'', '""', attrs or '')            # attribute names only, not class="hidden"
    if re.search(r'(?<![\w=-])hidden(?![\w-])', names, re.I):
        return False
    if re.search(r'display\s*:\s*none|visibility\s*:\s*hidden', attr(attrs, 'style') or '', re.I):
        return False
    tiny = lambda v: v is not None and re.match(r'^\s*[01](\.0+)?\s*(px)?\s*$', v)
    return not (tiny(attr(attrs, 'width')) and tiny(attr(attrs, 'height')))


def srcset_urls(value):
    """URLs of a srcset; a URL may contain commas (Cloudinary `w_400,c_fill/…`), so candidates are not split on ','."""
    out, pos, value = [], 0, value or ''
    while True:
        m = re.compile(r'[\s,]*(\S+)').match(value, pos)
        if not m:
            return out
        url, pos = m.group(1), m.end()
        if url.endswith(','):                                   # a candidate without a descriptor
            out.append(url.rstrip(','))
        else:
            out.append(url)
            pos = re.compile(r'[^,]*,?').match(value, pos).end()  # skip the descriptor (2x, 400w)


def object_store(headers, host):
    """Amazon S3 (directly or behind CloudFront), Google Cloud Storage or Azure Blob answered — there a 401/403 means
    missing or private, not a refused robot. A CloudFront or WAF block (Server: CloudFront, no S3 headers) is not one."""
    h = headers or {}
    if (h.get('Server') or '').startswith('AmazonS3') or h.get('x-amz-request-id'):
        return 'Amazon S3' + (' via CloudFront' if 'cloudfront' in (h.get('X-Cache') or '').lower() else '')
    if re.search(r'(^|\.)storage\.googleapis\.com$', host or ''):
        return 'Google Cloud Storage'
    if h.get('x-ms-error-code') or (h.get('Server') or '').startswith('Windows-Azure-Blob'):
        return 'Azure Blob Storage'
    return None


def youtube_oembed(url):
    m = YOUTUBE.match(url)
    return m and OEMBED_YOUTUBE + '?format=json&url=' + urllib.parse.quote(f'https://www.youtube.com/watch?v={m.group(1)}', safe='')


def robots_rules(text):
    rules, active, in_ua = [], False, False
    for line in text.splitlines():
        line = line.split('#', 1)[0].strip()
        if ':' not in line:
            continue
        k, v = (x.strip() for x in line.split(':', 1))
        k = k.lower()
        if k == 'user-agent':
            active = (active if in_ua else False) or v == '*'
            in_ua = True
        else:
            in_ua = False
            if active and k in ('allow', 'disallow') and v:
                rules.append((k, v))
    return rules


def robots_allowed(rules, url):
    p = urllib.parse.urlparse(url)
    path = (p.path or '/') + (('?' + p.query) if p.query else '')
    best = None
    for k, v in rules:
        rx = re.escape(v).replace(r'\*', '.*')
        rx = rx[:-2] + '$' if rx.endswith(r'\$') else rx
        if re.match(rx, path) and (best is None or len(v) > len(best[1]) or (len(v) == len(best[1]) and k == 'allow')):
            best = (k, v)
    return best is None or best[0] == 'allow'


def refs_of(page_url, body, tier):
    """Everything on one page that points somewhere: dicts with kind, href, url, text, attrs, doc."""
    out = []
    # links inside <script>/<template> are code, not links (an audited site: `${cookiesPolicyUrl}` in a template literal of
    # the consent script was reported as 8 broken pages); <noscript> is not displayed — and fetching its tracking pixel
    # would count a visit in the site's analytics
    body = re.sub(r'(?is)<(script|template|style|noscript)\b[^>]*>.*?</\1>', ' ', body)

    def add(kind, href, attrs='', text=''):
        href = html.unescape(href or '').strip()
        if not href or '${' in href or '{{' in href or re.match(r'(javascript:|tel:|data:|blob:|about:)', href, re.I):
            return
        absu = urllib.parse.urljoin(page_url, href)
        out.append({'kind': kind, 'href': href, 'url': absu, 'text': text, 'attrs': attrs,
                    'doc': kind in ('link', 'area') and is_doc(absu, attrs, text)})

    def clickable(kind, attrs, inner=''):
        href = attr(attrs, 'href')
        if href is None:
            return
        method = attr(attrs, 'data-turbo-method') or attr(attrs, 'data-method')
        if method and method.lower() != 'get':
            return                                            # a button that looks like a link: never followed
        img = re.search(r'<img\b([^>]*)>', inner, re.I)
        text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', inner))).strip()
        text = text or (attr(img.group(1), 'alt') if img else '') or attr(attrs, 'aria-label') or attr(attrs, 'alt') or ''
        add(kind, href, attrs, text[:60])

    for m in re.finditer(r'<a\b([^>]*)>(.*?)</a>', body, re.S | re.I):
        clickable('link', m.group(1), m.group(2))
    for m in re.finditer(r'<area\b([^>]*)>', body, re.I):
        clickable('area', m.group(1))
    # what the page displays — every tier; a frame is its src only, its content is never fetched
    for m in re.finditer(r'<(img|source|video|audio|track|iframe|embed|object|input)\b([^>]*)>', body, re.I):
        el, attrs = m.group(1).lower(), m.group(2)
        if el == 'input' and (attr(attrs, 'type') or '').lower() != 'image' or not shown(attrs):
            continue
        kind = {'track': 'track', 'iframe': 'frame', 'embed': 'frame', 'object': 'frame'}.get(el, 'media')
        label = f'<{el}' + (f' kind={attr(attrs, "kind")}' if attr(attrs, 'kind') else '') + (
            f' alt="{attr(attrs, "alt")[:40]}"' if attr(attrs, 'alt') else '') + '>'
        for name in (('data',) if el == 'object' else ('src', 'poster', 'data-src', 'data-lazy-src', 'data-original')):
            if attr(attrs, name):
                add(kind, attr(attrs, name), attrs, label)
        for name in ('srcset', 'data-srcset', 'data-lazy-srcset'):
            for u in srcset_urls(attr(attrs, name)):
                add('media', u, attrs, f'<{el} {name}>')
    for m in re.finditer(r'<([a-z][\w-]*)\b([^>]*(?:url\(|data-bg|data-background)[^>]*)>', body, re.I):
        el, attrs = m.group(1).lower(), m.group(2)
        if not shown(attrs):
            continue
        style = html.unescape(attr(attrs, 'style') or '')
        for _, u in re.findall(r'background(?:-image)?\s*:[^;]*?url\(\s*([\'"]?)(.*?)\1\s*\)', style, re.I):
            add('media', u, attrs, f'<{el} style background>')
        for name in ('data-bg', 'data-background', 'data-background-image'):
            v = html.unescape(attr(attrs, name) or '')
            u = re.search(r'url\(\s*([\'"]?)(.*?)\1\s*\)', v)
            if v:
                add('media', u.group(2) if u else v, attrs, f'<{el} {name}>')
    if tier < 3:
        return out
    text = re.sub(r'(?is)<head\b.*?</head>|<a\b.*?</a>', ' ', body)   # linked URLs are tier 2
    text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
    for u in re.findall(r'\b(?:https?://|www\.)[^\s<>"„“”‚‘’«»]+', text):
        u = u.rstrip('.,;:!?)]}\'')
        add('text-url', u if u.lower().startswith('http') else 'https://' + u, '', u[:60])
    return out


def main():
    a = sys.argv[1:]
    if a and a[0] in ('-h', '--help'):
        raise SystemExit(__doc__)
    valued = {'--tier', '--max-pages', '--max-minutes', '--max-requests', '--variants', '--delay', '--reports',
              '--auth', '--json', '--brief'}
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    pos = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] not in valued)]
    bl, start = dict(BROKEN_LINKS_DEFAULT), (pos[0] if pos else None)
    folder = opt('--brief', '.')
    if os.path.exists(os.path.join(folder, 'AUDIT.md')):
        from audit_config import load
        cfg = load(folder)
        bl = cfg['extras']['broken_links']
        start = start or cfg['input'].get('url')
    if not start:
        raise SystemExit(__doc__)
    tier = int(opt('--tier', 0)) or (max(bl['tier'], 2) if '--external' in a else bl['tier'])
    if tier == 0:
        print('broken links are off in the brief (extras.broken_links: false) — pass --tier to run anyway')
        return
    if tier not in (1, 2, 3):
        raise SystemExit('--tier must be 1, 2 or 3')
    same_tld = True if '--same-tld' in a else False if '--any-tld' in a else bool(bl['same_tld'])
    max_pages = int(opt('--max-pages', bl['max_pages']))
    max_minutes = float(opt('--max-minutes', bl['max_minutes']))
    max_requests = int(opt('--max-requests', 0))
    variants = int(opt('--variants', bl['variants']))
    delay = float(opt('--delay', 0.3))
    out_json = opt('--json', os.path.join(opt('--reports', 'reports'), '_links.json'))
    sp = urllib.parse.urlparse(start)
    host, own_tld = sp.netloc, tld(sp.hostname)
    own = [d.lower().strip().strip('.') for d in bl.get('own_domains') or []] or [base_domain(sp.hostname)]
    cookie = ''
    if opt('--auth'):
        st = json.load(open(opt('--auth'), encoding='utf-8'))
        cookie = '; '.join(f"{c['name']}={c['value']}" for c in st.get('cookies', []) if sp.hostname.endswith(c['domain'].lstrip('.')))
    t0 = time.time()
    deadline, crawl_until = t0 + max_minutes * 60, t0 + max_minutes * 30
    cache, state = {}, {'requests': 0}

    def fetch(url, method='GET', light=False, text=False, until=None, referer=None, media=False):
        """Res(status, body, url, ctype, headers, error); error 'dns' = the host does not exist. Media are asked for
        with Accept */*; the Referer is the page on the same host and only its origin on another one — what a
        browser sends by default (strict-origin-when-cross-origin), so no signed-in path leaves the site."""
        key = (url, method, light)
        if key in cache:
            return cache[key]
        if time.time() > (until or deadline):
            raise Stop('crawl budget (half of the time)' if until else f'time budget ({max_minutes:g} min)')
        if max_requests and state['requests'] >= max_requests:
            raise Stop(f'request budget ({max_requests})')
        state['requests'] += 1
        h = {'User-Agent': UA, 'Accept': '*/*' if media else 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'}  # Rails CMS routes answer */* with 404
        if light:
            h['Range'] = 'bytes=0-0'
        if referer:
            h['Referer'] = referer if urllib.parse.urlsplit(referer).netloc == urllib.parse.urlsplit(url).netloc else origin(referer)
        if cookie and urllib.parse.urlparse(url).netloc == host:
            h['Cookie'] = cookie
        try:
            with OPENER.open(urllib.request.Request(wire(url), headers=h, method=method), timeout=20) as r:
                ctype = r.headers.get('Content-Type') or ''
                read = method == 'GET' and not light and (text or 'html' in ctype)
                res = Res(r.status, r.read(3_000_000).decode('utf-8', 'replace') if read else '', r.geturl(), ctype, r.headers, None)
        except urllib.error.HTTPError as e:      # also a 3xx urllib cannot follow: no Location, or a loop
            res = Res(e.code, '', url, (e.headers or {}).get('Content-Type') or '', e.headers, None)
        except Exception as e:  # noqa: BLE001
            reason = getattr(e, 'reason', None)
            dns = isinstance(reason, socket.gaierror) and reason.errno in NO_HOST
            res = Res(None, str(getattr(e, 'reason', e))[:120], url, '', None, 'dns' if dns else 'error')
        cache[key] = res
        time.sleep(delay)
        return res

    try:
        r = fetch(f'{sp.scheme}://{host}/robots.txt', text=True)
        rules = robots_rules(r.body) if r.status == 200 else []
    except Stop:
        rules = []

    skipped = {'variants': {}, 'robots': 0, 'other_tld': 0, 'logout': 0, 'not_reached': 0}
    seen_variants = {}

    def allowed(url, page, count=True):
        """Filter shared by the crawl and the checks (start host only): logout, robots.txt, variant cap for pages."""
        p = urllib.parse.urlparse(url)
        if p.netloc != host:
            return True
        if LOGOUT.search(p.path):
            skipped['logout'] += count
            return False
        if rules and not robots_allowed(rules, url):
            skipped['robots'] += count
            return False
        if page:
            key, full = pattern(url), p.path + ('?' + p.query if p.query else '')
            got = seen_variants.setdefault(key, set())
            if full not in got and len(got) >= variants:
                if count:
                    skipped['variants'][key] = skipped['variants'].get(key, 0) + 1
                return False
            got.add(full)
        return True

    problems, done, checked = [], [], {1: 0, 2: 0, 3: 0}
    pages, stopped = {}, None

    def save(final=False):
        data = {'start': start, 'tier': tier, 'same_tld': same_tld, 'own_domains': own, 'tld': own_tld,
                'budget': {'max_pages': max_pages, 'max_minutes': max_minutes, 'max_requests': max_requests,
                           'variants': variants, 'delay': delay},
                'pages': len(pages), 'requests': state['requests'], 'seconds': round(time.time() - t0),
                'checked': checked, 'tiers_done': done, 'stopped': stopped, 'final': final,
                'skipped': skipped, 'problems': problems}
        os.makedirs(os.path.dirname(out_json) or '.', exist_ok=True)
        json.dump(data, open(out_json + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.replace(out_json + '.tmp', out_json)

    # 1. crawl the start host (pages only), seeded with the pages the harness captured
    queue, seen = deque([start]), set()
    for f in sorted(glob.glob(os.path.join(opt('--reports', 'reports'), '*', 'summary.json'))):
        u = json.load(open(f, encoding='utf-8')).get('finalUrl')
        if u and urllib.parse.urlparse(u).netloc == host:
            queue.append(u)
    try:
        while queue and len(pages) < max_pages:
            u = queue.popleft().split('#')[0]
            if u in seen:
                continue
            seen.add(u)
            if not allowed(u, page=True, count=False):
                continue
            res = fetch(u, until=min(crawl_until, deadline))
            if res.status == 200 and res.body:
                pages[u] = res.body
                for r in refs_of(u, res.body, 1):
                    p = urllib.parse.urlparse(r['url'])
                    # links only — never an iframe (an own embed page, a feed) or an image path without an extension
                    if (r['kind'] in ('link', 'area') and p.netloc == host and p.scheme.startswith('http')
                            and not NOT_PAGE.search(p.path) and not r['doc']):
                        queue.append(r['url'].split('#')[0])
    except Stop as e:
        print(f'crawl stopped: {e}', flush=True)
    print(f'crawled {len(pages)} page(s) on {host} — tier {tier}' + (f', same TLD .{own_tld}' if same_tld else ''), flush=True)
    save()

    # 2. every target once per tier, with the pages it appears on
    targets = {1: {}, 2: {}, 3: {}}
    for page, body in pages.items():
        for r in refs_of(page, body, tier):
            p = urllib.parse.urlparse(r['url'])
            if p.scheme == 'mailto':
                if not re.match(r'^mailto:[^@\s]+@[^@\s]+\.\w+', r['url']):
                    problems.append({'check': 'mailto-invalid', 'tier': 1, 'cls': 'functional', 'criterion': '—',
                                     'severity_hint': SEVERITY['mailto'], 'page': page, 'pages': [page],
                                     'occurrences': 1, 'href': r['href'], 'text': r['text'], 'status': None,
                                     'detail': 'malformed mailto: address'})
                continue
            if not p.scheme.startswith('http'):
                continue
            t = tier_of(r['kind'], r['url'], own)
            target = r['url'].split('#')[0]
            if t > tier or r['href'] == '#' or (p.netloc == host and target == page and not p.fragment):
                continue
            e = targets[t].setdefault((target, r['kind']), {'ref': r, 'pages': [], 'frags': {}})
            if page not in e['pages']:
                e['pages'].append(page)
            if p.fragment and p.netloc == host:
                e['frags'].setdefault(urllib.parse.unquote(p.fragment), (page, r))

    def report(t, key, r, target, pg, status, check, cls='functional', criterion='—', detail=None):
        problems.append({'check': check, 'tier': t, 'cls': cls, 'criterion': criterion, 'severity_hint': SEVERITY[key],
                         'page': pg[0], 'pages': pg[:20], 'occurrences': len(pg), 'href': r['href'], 'text': r['text'],
                         'status': status, 'detail': detail or f'{target} → {status}'})

    # 3. check tier by tier, so that a stop keeps the most important tier complete
    processed, saved = {1: 0, 2: 0, 3: 0}, [0]
    try:
        for t in range(1, tier + 1):
            for (target, kind), e in targets[t].items():
                processed[t] += 1
                r, pg = e['ref'], e['pages']
                p = urllib.parse.urlparse(target)
                own_page = p.netloc == host and kind in ('link', 'area') and not r['doc'] and not NOT_PAGE.search(p.path)
                if same_tld and kind not in SHOWN and tld(p.hostname) != own_tld:   # media: wherever they come from
                    skipped['other_tld'] += 1
                    continue
                if not allowed(target, page=own_page):
                    continue
                yt = kind == 'frame' and youtube_oembed(target)
                file = kind in ('media', 'track')        # a frame is a page: the HTML Accept (Rails answers */* with 404)
                wrong_type = lambda x: file and NOT_MEDIA.match(x.ctype) and not XML_MEDIA.search(p.path)
                if own_page:
                    res = fetch(target, referer=pg[0])
                elif yt:
                    res = fetch(yt)                  # the embed itself answers 200 for any id
                else:
                    res = fetch(target, 'HEAD', referer=pg[0], media=file)
                    if res.error == 'error' or (res.status or 0) >= 300 or wrong_type(res):
                        # many servers refuse HEAD or answer it with 404 (or with a generic content type)
                        res = fetch(target, light=True, referer=pg[0], media=file)
                checked[t] += 1
                code = res.status
                caption = kind == 'track' and (attr(r['attrs'], 'kind') or '').lower() in ('captions', 'subtitles')
                key = ('document' if r['doc'] else kind if kind in SHOWN else 'text-url' if kind == 'text-url'
                       else 'page' if t == 1 else 'external')
                store = code in (401, 403) and object_store(res.headers, p.hostname)
                why, unsure = None, None             # why it is missing; unsure = the server refused the checker
                if res.error == 'dns':
                    why = 'the host does not exist (DNS)'
                elif yt and code in (400, 401, 403, 404):
                    why = f'YouTube oEmbed {code}' + (' — no such video' if code == 404 else '')
                elif p.netloc != host and (code is None or code in UNSURE) and not store:
                    unsure = (f'no answer ({res.body})' if code is None else
                              f'{code} (refused the checker — bot protection or a hotlink rule?)') + ' — open it in a browser'
                elif code is None:
                    why = f'no answer ({res.body})'
                elif 300 <= code < 400:
                    why = f'{code}, a redirect without a target or a redirect loop'
                elif code >= 400 and code != 416:
                    why = f'{code}' + (f' from {store}: missing or private — visitors get the same answer' if store else '')
                elif wrong_type(res):
                    why = f'{code} {res.ctype.split(";")[0]} — an error page instead of the file'
                if why:
                    report(t, key, r, target, pg, code, 'broken-document' if r['doc'] else f'broken-{kind}',
                           cls='failure' if caption else 'functional', criterion='1.2.2' if caption else '—',
                           detail=f'{target} → {why}' + (' (caption track: the video has no captions)' if caption else ''))
                elif unsure:
                    report(t, key, r, target, pg, code, 'unverified', detail=f'{target} → {unsure}')
                elif own_page and res.body:
                    body = res.body
                    for frag, (page, fr) in e['frags'].items():
                        if not re.search(r'\b(id|name)\s*=\s*["\']' + re.escape(frag) + r'["\']', body):
                            skip = bool(re.search(r'preskočiť|preskoč|prejsť na (hlavný )?obsah|^na (hlavný )?obsah|skip|jump to|zum (haupt)?inhalt|přeskočit', fr['text'], re.I))
                            report(1, 'skip-anchor' if skip else 'anchor', fr, target, [page], code, 'anchor-missing',
                                   cls='failure' if skip else 'functional', criterion='2.4.1' if skip else '—',
                                   detail=f'#{frag} does not exist on {target}' + (' (skip link)' if skip else ''))
                if sum(checked.values()) - saved[0] >= 25:
                    saved[0] = sum(checked.values())
                    save()
                    if saved[0] % 200 < 25:
                        print(f'… {saved[0]} checked, {state["requests"]} requests, {round(time.time() - t0)} s', flush=True)
            done.append(t)
            save()
    except Stop as e:
        stopped = str(e)
    skipped['not_reached'] = sum(len(targets[t]) - processed[t] for t in targets if t <= tier)
    save(final=True)

    order = {'high': 0, 'medium': 1, 'low': 2}
    for pr in sorted(problems, key=lambda x: (x['tier'], order.get(x['severity_hint'], 3), x['detail'])):
        print(f"[tier {pr['tier']} · {pr['cls']} · {pr['severity_hint']}] {pr['check']}: {pr['detail']} — „{pr['text']}“ "
              f"on {pr['occurrences']} page(s), e.g. {pr['page']}")
    print(f"{sum(checked.values())} targets checked (tier 1: {checked[1]}, tier 2: {checked[2]}, tier 3: {checked[3]}), "
          f"{len(problems)} problem(s), {state['requests']} requests in {round(time.time() - t0)} s; tiers done: "
          f"{', '.join(map(str, done)) or 'none'}" + (f'; STOPPED: {stopped}' if stopped else ''))
    sk, nv = skipped, sum(skipped['variants'].values())
    if nv or sk['robots'] or sk['other_tld'] or sk['logout'] or sk['not_reached']:
        top = ', '.join(f'{k} ({v})' for k, v in sorted(sk['variants'].items(), key=lambda kv: -kv[1])[:5])
        print(f"skipped: {nv} page variants over the cap of {variants}" + (f' — {top}' if top else '')
              + f"; robots.txt {sk['robots']}; other TLD {sk['other_tld']}; logout {sk['logout']}; not reached {sk['not_reached']}")
    print(f'→ {out_json}')


if __name__ == '__main__':
    main()
