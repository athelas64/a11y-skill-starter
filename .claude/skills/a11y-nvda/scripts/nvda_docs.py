#!/usr/bin/env python3
"""Convert the documentation installed with NVDA into Markdown references for this skill.

    python nvda_docs.py [--src "C:/Program Files/NVDA/documentation"] [--langs en sk] [--out DIR]

DIR defaults to ../references/nvda next to this script. Per language it writes
  <lang>/userGuide/NN-<slug>.md  one file per chapter; NVDA's anchor ids kept as <a id="…">,
                                 section numbers as in NVDA's own table of contents, links
                                 between chapters rewritten to the right file
  <lang>/keyCommands.md          the Commands Quick Reference, one file
and for all languages together
  index.md                       chapters and sections side by side (ids are shared between
                                 languages, so one id finds the passage in every language)
  audit-keys.md                  commands an accessibility audit uses, taken row by row from the
                                 quick-reference tables (English key names as NVDA logs them)
Needs pandoc and beautifulsoup4. Re-run after every NVDA update; the files are generated, do not
edit them by hand.
"""
import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString

HEAD = re.compile(r'^h([1-6])$')
ANCH = re.compile(r'^(#+ )QQANCHOR(.+?)QQ ?', re.M)
VERSION = re.compile(r'NVDA (\d{4}\.\d+(?:\.\d+)?)')
LANG_NAME = {'en': 'English', 'sk': 'Slovenčina', 'cs': 'Čeština', 'de': 'Deutsch'}

# Commands for audits: (section id in keyCommands, English row name, what it is good for).
AUDIT = [
    ('Session control', [
        ('BasicNVDACommands', 'Stop speech', 'silence NVDA between steps'),
        ('BasicNVDACommands', 'Toggle Input Help Mode', 'press keys to hear what they do, without running them'),
        ('BasicNVDACommands', 'Pass next key through', "send the next key to the page (test the site's own shortcuts)"),
        ('BasicNVDACommands', 'Repeat last spoken information', ''),
        ('LogViewer', 'Open log viewer', 'also writes developer info about the navigator object to the log '
                                         '(name, role, states, IA2/ARIA attributes): evidence for 4.1.2'),
        ('LogViewer', 'Copy a fragment of the log to the clipboard', 'first press sets a start point, second copies the log since then'),
    ]),
    ('Page and focus', [
        ('SystemFocus', 'Report title', '2.4.2 page title'),
        ('SystemFocus', 'Report current focus', '4.1.2 name, role, state of the focused element; 2.4.3 where focus landed'),
        ('SystemFocus', 'Read active window', 'reads the dialog or window that has focus'),
        ('SystemCaret', 'Say all', '1.3.2 reading order; content hidden from or only visible to assistive technology'),
        ('SystemCaret', 'Read current line', ''),
        ('SystemCaret', 'Report text formatting', '1.3.1 meaning carried by formatting'),
        ('SystemCaret', 'Report language', '3.1.1 / 3.1.2 language of the page and of parts'),
        ('SystemCaret', 'Report link destination', '2.4.4 where a link goes'),
    ]),
    ('Browse mode', [
        ('BrowseMode', 'Toggle browse/focus modes', 'focus mode sends keys to the control (custom widgets)'),
        ('BrowseMode', 'Exit focus mode', ''),
        ('BrowseMode', 'Refresh browse mode document', 'when the browse-mode copy of the page misses a dynamic update'),
        ('ElementsList', 'Browse mode elements list', 'links, headings, form fields, buttons, landmarks as lists: 1.3.1, 2.4.1, 2.4.4, 2.4.6'),
        ('SingleLetterNavigation', 'Move to start of container', 'start of the list or table'),
        ('SingleLetterNavigation', 'Move past end of container', 'end of the list or table'),
        ('SearchingForText', 'Find text', ''),
    ]),
    ('Tables (1.3.1: headers announced when moving between cells)', [
        ('SystemCaret', n, '') for n in (
            'Move to previous column', 'Move to next column', 'Move to previous row', 'Move to next row',
            'Move to first column', 'Move to last column', 'Move to first row', 'Move to last row',
            'Say all in column', 'Say all in row', 'Read entire column', 'Read entire row')
    ]),
    ('Object navigation and review (what browse mode does not show)', [
        ('ObjectNavigation', 'Report current object', ''),
        ('ObjectNavigation', 'Move to containing object', ''),
        ('ObjectNavigation', 'Move to previous object', ''),
        ('ObjectNavigation', 'Move to next object', ''),
        ('ObjectNavigation', 'Move to first contained object', ''),
        ('ObjectNavigation', 'Move to focus object', 'navigator object back to the focus'),
        ('ReviewModes', 'Switch to next review mode', 'screen review: text drawn on screen vs. text exposed to assistive technology'),
        ('NavigatingWithTheMouse', 'Navigate to the object under the mouse', 'what NVDA reports for something you can see'),
    ]),
    ('Settings that change what is spoken', [
        ('SpeechSettings', 'Punctuation/Symbol Level', 'note the level when quoting speech'),
        ('ObjectPresentationSettings', 'Report dynamic content changes', 'must be on to test live regions (4.1.3)'),
        ('BrowseModeSettings', 'Use screen layout', 'whether links and controls stay inline or get their own line'),
    ]),
]


def load(path):
    soup = BeautifulSoup(Path(path).read_text(encoding='utf-8'), 'html.parser')
    for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
        c.extract()                       # <!-- KC:… --> build directives; str() would leak their text
    return soup


def slugify(text):
    return re.sub(r'[^A-Za-z0-9]+', '-', text).strip('-').lower()


def headings(soup):
    """Headings in document order with NVDA's TOC numbering (h2 = 1, h3 = 1.1 …; h1 unnumbered)."""
    counters, out = [0] * 7, []
    for h in soup.find_all(HEAD):
        lvl = int(h.name[1])
        num = ''
        if lvl >= 2:
            counters[lvl] += 1
            for k in range(lvl + 1, 7):
                counters[k] = 0
            num = '.'.join(str(counters[k]) for k in range(2, lvl + 1))
        out.append({'tag': h, 'level': lvl, 'id': h.get('id'), 'title': h.get_text(' ', strip=True), 'num': num})
    return out


def mark(heads):
    """Number the headings and prefix an anchor marker (pandoc's gfm drops ids); finish() turns the
    marker into an <a id> line above the heading."""
    for h in heads:
        tag = h['tag']
        prefix = (f"QQANCHOR{h['id']}QQ " if h['id'] else '') + (h['num'] + ' ' if h['num'] else '')
        if prefix:
            tag.insert(0, NavigableString(prefix))
        if h['id']:
            del tag['id']


def pandoc(html, shift=0):
    cmd = ['pandoc', '-f', 'html', '-t', 'gfm', '--wrap=none']
    if shift:
        cmd.append(f'--shift-heading-level-by={shift}')
    r = subprocess.run(cmd, input=f'<html><body>{html}</body></html>'.encode('utf-8'),
                       capture_output=True, check=True)
    return r.stdout.decode('utf-8').replace('\r\n', '\n')


def finish(md, here, where, missing):
    md = ANCH.sub(lambda m: '<a id="%s"></a>\n%s' % (m.group(2).replace('\\', ''), m.group(1)), md)

    def fix(m):
        target = m.group(2)
        f = where.get(target)
        if f is None:
            missing.add(target)
            return m.group(0)
        return m.group(1) + ('' if f == here else f) + '#' + target
    md = re.sub(r'(\]\()#([A-Za-z0-9_-]+)', fix, md)
    return re.sub(r'(href=")#([A-Za-z0-9_-]+)', fix, md)


def toc(heads, top):
    lines = []
    for h in heads:
        if h['level'] <= top or not h['id']:
            continue
        title = (h['num'] + ' ' + h['title']).replace('[', '\\[').replace(']', '\\]')
        lines.append('  ' * (h['level'] - top - 1) + f"- [{title}](#{h['id']})")
    return '\n'.join(lines)


def insert_after_h1(md, block):
    m = re.search(r'^# .*$', md, re.M)
    return md[:m.end()] + '\n\n' + block + '\n' + md[m.end():] if m else block + '\n\n' + md


def stamp(src, version, lang):
    return (f'<!-- Generated by a11y-audit/scripts/nvda_docs.py from {src} (NVDA {version}, {lang}) on '
            f'{datetime.date.today().isoformat()}. Do not edit by hand; regenerate after an NVDA update. -->\n')


def guide(src_dir, lang, out_dir, en_slugs=None):
    path = Path(src_dir, lang, 'userGuide.html')
    soup = load(path)
    version = VERSION.search(soup.title.get_text()).group(1)
    for div in soup.find_all('div', class_='toc'):
        div.decompose()
    heads = headings(soup)
    chapters, cur = [], None
    for node in list(soup.body.children):
        if getattr(node, 'name', None) == 'h2':
            cur = {'nodes': [], 'heads': []}
            chapters.append(cur)
        if cur is not None:
            cur['nodes'].append(node)
    # chapter of every heading, and its file name (English slugs, so file names match across languages)
    ci = -1
    for h in heads:
        if h['level'] == 2:
            ci += 1
        if ci >= 0:
            chapters[ci]['heads'].append(h)
    for i, ch in enumerate(chapters):
        h2 = ch['heads'][0]
        slug = en_slugs[i] if en_slugs and i < len(en_slugs) else slugify(h2['title'])
        ch.update(num=h2['num'], id=h2['id'], title=h2['title'], slug=slug, file=f'{int(h2["num"]):02d}-{slug}.md')
    where = {h['id']: ch['file'] for ch in chapters for h in ch['heads'] if h['id']}
    mark(heads)
    target = Path(out_dir, lang, 'userGuide')
    target.mkdir(parents=True, exist_ok=True)
    for old in target.glob('*.md'):
        old.unlink()
    missing = set()
    for ch in chapters:
        md = pandoc(''.join(str(n) for n in ch['nodes']), shift=-1)
        md = finish(md, ch['file'], where, missing)
        md = insert_after_h1(md, toc(ch['heads'], 2))
        text = stamp(path, version, lang) + md.strip() + '\n'
        Path(target, ch['file']).write_text(text, encoding='utf-8', newline='\n')
        ch['lines'] = text.count('\n')
    return {'version': version, 'chapters': chapters, 'heads': heads, 'missing': missing, 'where': where}


def keycommands(src_dir, lang, out_dir, guide_where):
    path = Path(src_dir, lang, 'keyCommands.html')
    soup = load(path)
    version = VERSION.search(soup.title.get_text()).group(1)
    raw = load(path)                      # untouched copy for the audit table
    for div in soup.find_all('div', class_='toc'):
        div.decompose()
    heads = headings(soup)
    mark(heads)
    missing = set()
    where = {i: 'userGuide/' + f for i, f in guide_where.items()}   # sections only the guide has
    where.update({h['id']: 'keyCommands.md' for h in heads if h['id']})
    md = finish(pandoc(''.join(str(n) for n in soup.body.children)), 'keyCommands.md', where, missing)
    md = insert_after_h1(md, toc(heads, 1))
    Path(out_dir, lang).mkdir(parents=True, exist_ok=True)
    Path(out_dir, lang, 'keyCommands.md').write_text(stamp(path, version, lang) + md.strip() + '\n',
                                                    encoding='utf-8', newline='\n')
    return {'version': version, 'soup': raw, 'missing': missing}


def kc_rows(soup):
    """section id -> list of rows (dict header->cell text) over all tables of that section."""
    rows = {}
    for t in soup.find_all('table'):
        h = t.find_previous(HEAD)
        hdr = [c.get_text(' ', strip=True) for c in t.find('tr').find_all(['th', 'td'])]
        for tr in t.find_all('tr')[1:]:
            cells = [c.get_text(' ', strip=True) for c in tr.find_all(['td', 'th'])]
            rows.setdefault(h.get('id'), []).append(dict(zip(hdr, cells)) | {'_cells': cells})
    return rows


def quicknav(soup):
    h = soup.find(id='SingleLetterNavigation')
    ul = h.find_next('ul')
    return [li.get_text(' ', strip=True) for li in ul.find_all('li')]


def audit_keys(kc, langs, out_dir, guides):
    en = kc_rows(kc['en']['soup'])
    others = {lg: kc_rows(kc[lg]['soup']) for lg in langs if lg != 'en'}
    where = guides['en']['where']
    numbers = {h['id']: h['num'] for h in guides['en']['heads'] if h['id']}
    lines = [stamp('the Commands Quick Reference tables', kc['en']['version'], ', '.join(langs)).rstrip(), '',
             f"# NVDA {kc['en']['version']} — commands for accessibility audits", '',
             'Rows are copied from the quick-reference tables (`keyCommands.html`), not typed by hand. Keys are',
             "NVDA's English key names, the same as in the log (`Input: kb(desktop):NVDA+f7`); the NVDA key is",
             'Insert / numpad Insert, or Caps Lock if enabled. Translated key names are in `<lang>/keyCommands.md`.',
             '§ = section of the User Guide (`<lang>/userGuide/`).', '']
    missing = []
    for group, items in AUDIT:
        cols = ['Command'] + [LANG_NAME.get(lg, lg) for lg in others] + ['Desktop', 'Laptop', '§', 'Use in an audit']
        lines += [f'## {group}', '', '| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
        for sec, name, use in items:
            rows = en.get(sec, [])
            idx = next((i for i, r in enumerate(rows) if r['_cells'][0] == name), None)
            if idx is None:
                missing.append(f'{sec}: {name}')
                continue
            r = rows[idx]
            desk = r.get('Desktop key') or r.get('Key') or r.get('key') or ''
            lap = r.get('Laptop key') or desk
            tr = [others[lg][sec][idx]['_cells'][0] for lg in others]
            ref = f"[{numbers.get(sec, sec)}](en/userGuide/{where[sec]}#{sec})" if sec in where else ''
            cells = [name] + tr + [f'`{desk}`', f'`{lap}`', ref, use]
            lines.append('| ' + ' | '.join(c.replace('|', '\\|') for c in cells) + ' |')
        lines.append('')
    # single letter navigation, paired by position
    qn = {lg: quicknav(kc[lg]['soup']) for lg in langs}
    sec = 'SingleLetterNavigation'
    lines += [f"## Single letter navigation in browse mode ([{numbers.get(sec, '')}](en/userGuide/{where.get(sec, '')}#{sec}))", '',
              'The key alone moves to the next element, with shift to the previous one.', '',
              '| ' + ' | '.join(LANG_NAME.get(lg, lg) for lg in langs) + ' |', '|' + '---|' * len(langs)]
    for i in range(len(qn['en'])):
        lines.append('| ' + ' | '.join(qn[lg][i] if i < len(qn[lg]) else '' for lg in langs) + ' |')
    Path(out_dir, 'audit-keys.md').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    return missing


def index(guides, langs, out_dir, src):
    g0 = guides['en']
    lines = [stamp(src, g0['version'], ', '.join(langs)).rstrip(), '',
             f"# NVDA {g0['version']} documentation — index", '',
             'Anchor ids are the same in every language (`<a id="SpeechViewer">`), so an id found in one',
             'language finds the passage in the others: `grep -rn \'id="SpeechViewer"\' */userGuide`.',
             'Section numbers follow the table of contents of the original HTML.', '',
             '## Chapters', '',
             '| § | ' + ' | '.join(LANG_NAME.get(lg, lg) for lg in langs) + ' | File | Lines (' + '/'.join(langs) + ') |',
             '|---|' + '---|' * len(langs) + '---|---|']
    for i, ch in enumerate(g0['chapters']):
        titles = [guides[lg]['chapters'][i]['title'] for lg in langs]
        files = ' · '.join(f"[{lg}]({lg}/userGuide/{guides[lg]['chapters'][i]['file']})" for lg in langs)
        nlines = '/'.join(str(guides[lg]['chapters'][i]['lines']) for lg in langs)
        lines.append(f"| {ch['num']} | " + ' | '.join(titles) + f' | {files} | {nlines} |')
    lines += ['', '## Sections (levels 2 and 3; deeper ones are in each chapter\'s contents)', '',
              '| § | id | ' + ' | '.join(LANG_NAME.get(lg, lg) for lg in langs) + ' |',
              '|---|---|' + '---|' * len(langs)]
    for i, h in enumerate(g0['heads']):
        if h['level'] not in (3, 4):
            continue
        titles = [guides[lg]['heads'][i]['title'] for lg in langs]
        f = g0['where'].get(h['id'], '')
        lines.append(f"| {h['num']} | [{h['id']}](en/userGuide/{f}#{h['id']}) | " + ' | '.join(titles) + ' |')
    lines += ['', '## Commands', '', ' · '.join(f'[{lg}/keyCommands.md]({lg}/keyCommands.md)' for lg in langs)
              + ' — the Commands Quick Reference; [audit-keys.md](audit-keys.md) — the subset for audits.', '']
    Path(out_dir, 'index.md').write_text('\n'.join(lines), encoding='utf-8', newline='\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default='C:/Program Files/NVDA/documentation')
    ap.add_argument('--langs', nargs='+', default=['en', 'sk'])
    ap.add_argument('--out', default=str(Path(__file__).resolve().parent.parent / 'references' / 'nvda'))
    a = ap.parse_args()
    if 'en' not in a.langs:
        a.langs.insert(0, 'en')           # English drives file names and the audit table
    a.langs = ['en'] + [lg for lg in a.langs if lg != 'en']
    out = Path(a.out)
    guides, kc = {}, {}
    for lg in a.langs:
        guides[lg] = guide(a.src, lg, out, en_slugs=[c['slug'] for c in guides['en']['chapters']] if lg != 'en' else None)
        kc[lg] = keycommands(a.src, lg, out, guides[lg]['where'])
        g = guides[lg]
        print(f"{lg}: NVDA {g['version']}, {len(g['chapters'])} chapters, {len(g['heads'])} headings, "
              f"unresolved links: {sorted(g['missing'] | kc[lg]['missing']) or 'none'}")
    for lg in a.langs[1:]:
        a_ids = [h['id'] for h in guides['en']['heads']]
        b_ids = [h['id'] for h in guides[lg]['heads']]
        diff = [(x, y) for x, y in zip(a_ids, b_ids) if x != y]
        same_shape = len(a_ids) == len(b_ids)
        print(f'{lg} vs en: same heading count: {same_shape}; differing ids: {diff}')
        if not same_shape:
            print(f'  WARNING: {lg} guide has a different structure; index pairs titles by position', file=sys.stderr)
    index(guides, a.langs, out, a.src)
    miss = audit_keys(kc, a.langs, out, guides)
    print('audit-keys: all rows found' if not miss else f'audit-keys: NOT FOUND {miss}')
    print(f'written to {out}')


if __name__ == '__main__':
    main()
