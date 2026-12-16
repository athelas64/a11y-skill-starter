# -*- coding: utf-8 -*-
"""Build Basecamp to-do descriptions from Markdown finding drafts.

Reads drafts/<todo_id>.md, renders the house-style HTML, merges it with the
to-do's existing description from the snapshot (preserving every
<bc-attachment> block), and writes out/<todo_id>.html + out/<todo_id>.title.
Nothing is sent to Basecamp — that is apply_notes.py's job.

Draft format (see references/finding-structure.md for the content rules):

    ---
    id: 1234567890
    title: 1.3.1 Položky zoznamu <li> nemajú povinnú rodičovskú značku
    url: https://www.example.sk/o-univerzite
    ---
    ## Popis problému
    First paragraph with `code spans` and **bold**.

    Second paragraph…

    ## Dopad
    …

    ## Efektívne riešenie
    …

    ```html
    <button type="button" aria-expanded="false">…</button>
    ```

    - bullet item
    - bullet item

`url:` may be replaced by `scope: site` for site-wide findings (renders the
italic sentence "Porušenie sa týka celého webového sídla.", or "The issue
affects the whole website." with --lang en). `url:` may hold several URLs
separated by commas (one finding over two PDFs): the lead line links each. Where there is
no URL (a mobile app screen), `where: <text>` is the italic lead line as written
(the audited app Android notes, 2026-10-07: "Android app (production), TalkBack — Start screen"). Block markup:
`## Label` renders as a bold label paragraph ("Label:") directly followed by
its content (the unlabelled three-paragraph form of v0.1 still works — simply
omit the labels); fenced code blocks render as Basecamp <pre> blocks; lines
starting with "- " render as a bulleted list. Inline markup is exactly:
`code`, **bold** (bold may wrap a code span) and [text](url) links. Paragraphs
are separated by blank lines.

Usage:
    python build_notes.py --snapshot snapshots/raw-….json [--drafts drafts]
                          [--out out] [--keep-rest] [--lang sk|en] [id ...]

By default only <bc-attachment> blocks from the old description are carried
over (the old placeholder text is dropped — the manifest shows how many
characters were dropped). --keep-rest instead appends the old description body
verbatim after the new text, byte-for-byte.
"""
import argparse, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bcverify import footer_of, without_footer  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

SPACER = '<p dir="auto"><br></p>'
SITE_SENTENCE = 'Porušenie sa týka celého webového sídla.'
SITE_SENTENCES = {'sk': SITE_SENTENCE, 'en': 'The issue affects the whole website.'}
# best-practice and functional items violate no criterion, so their whole-site lead must not say „Porušenie“
# (an earlier audit final review, 12. 11. 2026; house rule)
SITE_SENTENCES_BY_CLASS = {
    'best-practice': {'sk': 'Odporúčanie sa týka celého webového sídla.',
                      'en': 'The recommendation applies to the whole website.'},
    'functional': {'sk': 'Zistenie sa týka celého webového sídla.', 'en': 'The finding affects the whole website.'},
}


def site_sentence(meta, lang='sk'):
    """The whole-site lead sentence for the finding's class (failure and other-legal: „Porušenie …“)."""
    by_lang = SITE_SENTENCES_BY_CLASS.get(((meta or {}).get('class') or '').strip(), SITE_SENTENCES)
    return by_lang.get(lang, by_lang['sk'])


LEAD_EMPTY = re.compile(r'^(?:<p dir="auto">(?:<br>)?</p>\s*)+')
FIRST_P = re.compile(r'^\s*<p dir="auto">(.*?)</p>', re.S)
URL_ONLY = re.compile(r'^(?:URL:\s*\S+(?:,\s*\S+)*|https?://\S+)$', re.I)
ATTACH = re.compile(r'<bc-attachment\b.*?</bc-attachment>', re.S)
CODE = re.compile(r'`([^`]+)`')
BOLD = re.compile(r'\*\*(.+?)\*\*', re.S)
LINK = re.compile(r'\[([^\]]+)\]\((https?://[^)\s]+)\)')
TAG = re.compile(r'<[^>]+>')
SECTION = re.compile(r'^##\s+(.+?)\s*$')
FENCE = re.compile(r'^```(\w*)\s*$')
BULLET = re.compile(r'^\s*[-*]\s+(.*)$')


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def render_inline(text):
    """`code` -> <code>, **bold** -> <strong>, [t](url) -> <a>; rest escaped."""
    stash = []

    def keep(html):
        stash.append(html)
        return '\x00%d\x00' % (len(stash) - 1)

    t = CODE.sub(lambda m: keep('<code>%s</code>' % esc(m.group(1))), text)
    t = LINK.sub(lambda m: keep('<a href="%s" target="_blank" rel="noreferrer">%s</a>'
                                % (m.group(2), esc(m.group(1)))), t)
    t = esc(t)
    t = BOLD.sub(lambda m: '<strong>%s</strong>' % m.group(1), t)
    return re.sub('\x00(\\d+)\x00', lambda m: stash[int(m.group(1))], t)


def parse_blocks(md):
    """Split the draft body into (kind, payload) blocks.

    kinds: label (text), para (text), code ((lang, text)), list ([items])."""
    blocks, para, items = [], [], []
    lines = md.strip().splitlines()
    i = 0

    def flush():
        if para:
            blocks.append(('para', ' '.join(' '.join(para).split())))
            del para[:]
        if items:
            blocks.append(('list', list(items)))
            del items[:]

    while i < len(lines):
        line = lines[i]
        m = FENCE.match(line)
        if m:
            flush()
            lang = m.group(1) or 'html'
            j = i + 1
            code = []
            while j < len(lines) and not FENCE.match(lines[j]):
                code.append(lines[j])
                j += 1
            blocks.append(('code', (lang, '\n'.join(code).strip('\n'))))
            i = j + 1
            continue
        m = SECTION.match(line)
        if m:
            flush()
            blocks.append(('label', m.group(1)))
            i += 1
            continue
        m = BULLET.match(line)
        if m:
            if para:
                flush()
            items.append(m.group(1).strip())
            i += 1
            continue
        if not line.strip():
            flush()
            i += 1
            continue
        if items:          # continuation line of a bullet
            items[-1] += ' ' + line.strip()
        else:
            para.append(line)
        i += 1
    flush()
    return blocks


def render_block(kind, payload):
    if kind == 'label':
        text = payload if payload.endswith(':') else payload + ':'
        return '<p dir="auto"><strong>%s</strong></p>' % render_inline(text)
    if kind == 'para':
        return '<p dir="auto">%s</p>' % render_inline(payload)
    if kind == 'code':
        lang, code = payload
        return ('<pre data-language="%s" data-highlight-language="%s" '
                'data-controller="syntax-highlight">%s</pre>' % (lang, lang, esc(code)))
    if kind == 'list':
        return ('<ul dir="auto">\n%s\n</ul>'
                % '\n'.join('<li value="%d">%s</li>' % (n + 1, render_inline(it))
                            for n, it in enumerate(payload)))
    raise ValueError(kind)


def render_body(md):
    out = []
    prev = None
    for kind, payload in parse_blocks(md):
        html = render_block(kind, payload)
        if out and prev != 'label':
            out.append(SPACER)
        out.append(html)
        prev = kind
    return ''.join(out)


def lead_para(meta, lang='sk'):
    """Italic lead line: the page URL(s), or the whole-site sentence in the finding's language.
    `url:` may list several URLs separated by commas (an audited site finding 22 covered two PDFs); `where:` (no URL, e.g. a
    mobile app screen) is printed as written."""
    if meta.get('where'):
        return '<p dir="auto"><em>%s</em></p>' % esc(meta['where'])
    urls =[u for u in re.split(r'[\s,]+', meta.get('url', '').strip()) if u]
    if urls and meta.get('scope', '').strip() != 'site':
        links = '<em>, </em>'.join(
            '<a href="%s" target="_blank" rel="noreferrer"><em>%s</em></a>'
            % (esc(u), esc(re.sub(r'^https?://', '', u).rstrip('/'))) for u in urls)
        return '<p dir="auto"><em>URL: </em>%s</p>' % links
    return '<p dir="auto"><em>%s</em></p>' % site_sentence(meta, lang)


def parse_draft(path):
    text = open(path, encoding='utf-8').read()
    m = re.match(r'\s*---\s*\n(.*?)\n---\s*\n(.*)$', text, re.S)
    if not m:
        raise ValueError('%s: missing --- frontmatter block' % path)
    meta = {}
    for line in m.group(1).splitlines():
        if ':' in line:
            k, v = line.split(':', 1)
            meta[k.strip()] = v.strip()
    if 'title' not in meta:
        raise ValueError('%s: frontmatter needs a title' % path)
    if not meta.get('url') and meta.get('scope') != 'site' and not meta.get('where'):
        raise ValueError('%s: frontmatter needs url: …, scope: site or where: …' % path)
    meta.setdefault('id', os.path.splitext(os.path.basename(path))[0])
    return meta, m.group(2)


def strip_old_lead(desc):
    """Drop leading empty paragraphs and an old lead line (URL / site sentence)."""
    body = LEAD_EMPTY.sub('', desc or '')
    while True:
        m = FIRST_P.match(body)
        if not m:
            return body
        text = TAG.sub('', m.group(1)).strip()
        if URL_ONLY.match(text) or text in SITE_SENTENCES.values() \
                or any(text in d.values() for d in SITE_SENTENCES_BY_CLASS.values()) \
                or text.startswith('Porušenie sa týka celého') \
                or text.startswith('Tento problém sa týka celého'):
            body = LEAD_EMPTY.sub('', body[m.end():])
            continue
        return body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--snapshot', required=True)
    ap.add_argument('--drafts', default='drafts')
    ap.add_argument('--out', default='out')
    ap.add_argument('--keep-rest', action='store_true',
                    help='append the old description body verbatim instead of '
                         'carrying over only the <bc-attachment> blocks')
    ap.add_argument('--lang', default='sk', choices=sorted(SITE_SENTENCES),
                    help='language of the whole-site lead sentence (the brief\'s `language`)')
    ap.add_argument('ids', nargs='*', help='todo ids to build (default: every draft)')
    args = ap.parse_args()

    by_id = {t['id']: t for t in
             json.load(open(args.snapshot, encoding='utf-8'))['data']}
    paths = sorted(glob.glob(os.path.join(args.drafts, '*.md')))
    if args.ids:
        want = set(args.ids)
        paths = [p for p in paths
                 if os.path.splitext(os.path.basename(p))[0] in want]
    if not paths:
        print('no drafts found in %s' % args.drafts)
        sys.exit(1)
    os.makedirs(args.out, exist_ok=True)

    print('%-12s %5s %5s %6s %8s  %s' % ('ID', 'SHOT', 'KEPT', 'TEXT', 'DROPPED', 'TITLE'))
    ok = True
    for path in paths:
        meta, md = parse_draft(path)
        tid = int(meta['id'])
        if tid not in by_id:
            print('%-12d  SKIP — id not in snapshot (%s)' % (tid, path))
            ok = False
            continue
        old = by_id[tid].get('description') or ''
        foot = footer_of(old)            # the finding-ID footer survives a rewrite, like the screenshots
        rest = strip_old_lead(without_footer(old))

        new = lead_para(meta, args.lang) + SPACER + render_body(md)
        dropped = 0
        if rest.strip():
            if args.keep_rest:
                new += SPACER + rest
            else:
                blocks = ATTACH.findall(rest)
                dropped = len(TAG.sub('', ATTACH.sub('', rest)).strip())
                if blocks:
                    new += SPACER + SPACER.join(blocks)
        new += foot

        shots_before = old.count('<bc-attachment')
        shots_after = new.count('<bc-attachment')
        with open(os.path.join(args.out, '%d.html' % tid), 'w',
                  encoding='utf-8') as f:
            f.write(new)
        with open(os.path.join(args.out, '%d.title' % tid), 'w',
                  encoding='utf-8') as f:
            f.write(meta['title'])

        flag = ''
        if shots_before != shots_after:
            ok = False
            flag = '  <-- ATTACHMENT LOST'
        print('%-12d %5d %5d %6d %8d  %s%s'
              % (tid, shots_before, shots_after,
                 len(TAG.sub('', new)), dropped, meta['title'][:58], flag))

    print('\nattachments preserved on all items: %s' % ok)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
