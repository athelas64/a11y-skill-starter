# -*- coding: utf-8 -*-
"""Legislation as Markdown for the accessibility skills (references/legal/): download the wording in force today
from Slov-Lex (static versions) and EUR-Lex (Slovak HTML), keep the parts an audit needs, write Markdown with the
source, the wording's validity and the download date.

    python legal_update.py [--date 2026-10-06] [--only sk-78-2020,eu-2016-2102] [--cache DIR]

Slov-Lex: https://static.slov-lex.sk/static/SK/ZZ/<year>/<number>/<YYYYMMDD>.html is one consolidated version; the
script starts at a known version and follows "účinná od … do …" to the version in force on --date. EUR-Lex:
https://eur-lex.europa.eu/legal-content/SK/TXT/HTML/?uri=CELEX:<celex> (the original act; amendments are not
consolidated — check EUR-Lex for corrigenda when quoting). Never edit the output by hand; rerun the script.
Downloads use curl (urllib is refused by Slov-Lex).
"""
import argparse, datetime, os, re, subprocess, sys
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'references', 'legal')

SOURCES = [
    {'key': 'sk-78-2020', 'file': 'sk-78-2020-standardy-itvs-pristupnost.md', 'kind': 'slovlex', 'path': '2020/78', 'start': '20260515',
     'title': 'Vyhláška č. 78/2020 Z. z. o štandardoch pre informačné technológie verejnej správy — štandardy prístupnosti a funkčnosti webových sídiel a mobilných aplikácií (§ 14 – § 18)',
     'select': 'group:standardy_pristupnosti', 'use': 'WAD regime in Slovakia: § 14 accessibility standard (WCAG 2.1 A/AA via STN EN 301 549), § 15 minimum content of a website (statement, operator, contacts, purpose, English version, …), §§ 16–18 components, layout, formats.'},
    {'key': 'sk-95-2019', 'file': 'sk-95-2019-itvs-pristupnost.md', 'kind': 'slovlex', 'path': '2019/95', 'start': '20260430',
     'title': 'Zákon č. 95/2019 Z. z. o informačných technológiách vo verejnej správe — ustanovenia, ktoré sa týkajú prístupnosti',
     'select': 'paragraphs:prístupn', 'use': 'WAD transposition: obligations of public bodies, standards, supervision (MIRRI), administrative offences. Only the sections that mention accessibility are kept; read the full act on Slov-Lex for context.'},
    {'key': 'sk-351-2022', 'file': 'sk-351-2022-pristupnost-vyrobkov-a-sluzieb.md', 'kind': 'slovlex', 'path': '2022/351', 'start': '20260530',
     'title': 'Zákon č. 351/2022 Z. z. o prístupnosti výrobkov a služieb pre osoby so zdravotným postihnutím (transpozícia EAA)',
     'select': 'article1+annexes', 'use': 'EAA regime in Slovakia: scope, requirements on services (incl. e-commerce, passenger transport), information about accessibility, market surveillance.'},
    {'key': 'eu-2016-2102', 'file': 'eu-2016-2102-wad.md', 'kind': 'eurlex', 'celex': '32016L2102',
     'title': 'Smernica (EÚ) 2016/2102 o prístupnosti webových sídiel a mobilných aplikácií subjektov verejného sektora (WAD)',
     'use': 'Web Accessibility Directive: scope, exceptions, accessibility statement (Art. 7), monitoring.'},
    {'key': 'eu-2019-882', 'file': 'eu-2019-882-eaa.md', 'kind': 'eurlex', 'celex': '32019L0882',
     'title': 'Smernica (EÚ) 2019/882 o požiadavkách na prístupnosť výrobkov a služieb (EAA)',
     'use': 'European Accessibility Act: scope (Art. 2), Annex I accessibility requirements, Annex V information on services.'},
    {'key': 'eu-2018-1523', 'file': 'eu-2018-1523-vzorove-vyhlasenie.md', 'kind': 'eurlex', 'celex': '32018D1523',
     'title': 'Vykonávacie rozhodnutie Komisie (EÚ) 2018/1523, ktorým sa stanovuje vzorové vyhlásenie o prístupnosti',
     'use': 'Model accessibility statement under the WAD (recitals: review at least once a year, statement on every page).'},
]


def curl(url):
    r = subprocess.run(['curl', '-sL', '--max-time', '90', '-A', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', '-w', '%{http_code}', url], capture_output=True)
    body, code = r.stdout[:-3], r.stdout[-3:].decode('ascii', 'replace')
    return body.decode('utf-8', 'replace') if code == '200' else None


def slovlex_current(path, start, on):
    d = start
    for _ in range(20):
        t = curl(f'https://static.slov-lex.sk/static/SK/ZZ/{path}/{d}.html')
        if not t:
            raise SystemExit(f'Slov-Lex: no version {path}/{d}')
        m = re.search(r'účinná od (\d\d)\.(\d\d)\.(\d{4})(?: do (\d\d)\.(\d\d)\.(\d{4}))?', t)
        valid = m.group(0) if m else 'účinnosť neuvedená'
        if m and m.group(4):
            nxt = datetime.date(int(m.group(6)), int(m.group(5)), int(m.group(4))) + datetime.timedelta(days=1)
            if nxt <= on:
                d = nxt.strftime('%Y%m%d')
                continue
        return t, d, valid
    raise SystemExit('Slov-Lex: version chain too long')


def clean(s):
    s = re.sub(r'\s+', ' ', s or '').strip()
    return re.sub(r'\s+([,.;:)])', r'\1', s)


def esc_num(s):
    return re.sub(r'^(\d+)\.', r'\1\\.', s)


def sl_block(el, depth, lines):
    """Render one Slov-Lex structural element (paragraf, odsek, pismeno, bod, oznacenaPolozka, priloha …)."""
    cls = el.get('class') or []
    kids = [k for k in el.find_all(recursive=False) if getattr(k, 'name', None)]
    ozn = next((k for k in kids if any(c.endswith('Oznacenie') for c in (k.get('class') or []))), None)
    nad = next((k for k in kids if any(c.endswith('Nadpis') for c in (k.get('class') or []))), None)
    txt = next((k for k in kids if 'text' in (k.get('class') or [])), None)
    o = clean(ozn.get_text(' ')) if ozn else ''
    n = clean(nad.get_text(' ')) if nad else ''
    t = clean(txt.get_text(' ')) if txt else ''
    if 'paragraf' in cls:
        lines += ['', f'### {o} {n}'.rstrip(), '']
        if t: lines.append(t)
    elif 'skupinaParagrafov' in cls or 'priloha' in cls or 'clanok' in cls or 'cast' in cls or 'hlava' in cls or 'diel' in cls:
        head = clean(' '.join(x for x in [o, n] if x))
        if head: lines += ['', f'## {head}', '']
        if t: lines.append(t)
    elif 'odsek' in cls:
        lines += ['', f'{o} {t}'.strip()]
    elif any(c in cls for c in ('pismeno', 'bod', 'oznacenaPolozka')):
        lines.append('  ' * max(depth - 1, 0) + '- ' + esc_num(f'{o} {t}'.strip()))
        depth += 1
    elif t:
        lines.append(t)
    for k in kids:
        kc = k.get('class') or []
        if k in (ozn, nad, txt) or not any(c in kc for c in ('Skupina', 'paragraf', 'odsek', 'pismeno', 'bod', 'oznacenaPolozka', 'priloha', 'skupinaParagrafov')):
            continue
        sl_block(k, depth if any(c in cls for c in ('pismeno', 'bod', 'oznacenaPolozka')) else (1 if any(c in kc for c in ('pismeno', 'bod', 'oznacenaPolozka')) else depth), lines)


def slovlex_md(html, select):
    s = BeautifulSoup(html, 'html.parser')
    lines = []
    if select.startswith('group:'):
        key = select.split(':', 1)[1]
        for g in s.select('div.skupinaParagrafov'):
            if key in (g.get('id') or ''):
                sl_block(g, 0, lines)
    elif select.startswith('paragraphs:'):
        word = select.split(':', 1)[1]
        for p in s.select('div.paragraf'):
            o = p.select_one('.paragrafOznacenie')
            if o and o.get_text(strip=True).startswith('§') and re.search(word, p.get_text(' '), re.I):
                sl_block(p, 0, lines)
    elif select == 'article1+annexes':
        c1 = s.select_one('div[id="predpis.clanok-1"]')
        if c1: sl_block(c1, 0, lines)
        for a in s.select('div.priloha'):
            sl_block(a, 0, lines)
    text = '\n'.join(lines)
    notes = []
    for nt in s.select('div.poznamka'):
        oz = nt.select_one('.poznamkaOznacenie'); tx = nt.select_one('.poznamkaText') or nt
        num = clean(oz.get_text(' ')).rstrip(')') if oz else ''
        if num and re.search(r'(?<!\d)' + re.escape(num) + r'\s?\)', text):
            notes.append(f'- {num}) {clean(tx.get_text(" ")).lstrip(num).lstrip(") ").strip()}')
    if notes:
        text += '\n\n## Poznámky pod čiarou (citované vyššie)\n\n' + '\n'.join(dict.fromkeys(notes))
    return re.sub(r'\n{3,}', '\n\n', text).strip()


def eu_table(tb, depth, out):
    for tr in tb.find_all('tr', recursive=False) or tb.select(':scope > tbody > tr'):
        cells = tr.find_all('td', recursive=False)
        parts, nested = [], []
        for td in cells:
            inner = td.find_all('table')
            if inner:
                for p in td.find_all('p', recursive=False):
                    parts.append(clean(p.get_text(' ')))
                nested += [t for t in td.find_all('table', recursive=False)]
            else:
                parts.append(clean(td.get_text(' ')))
        line = ' '.join(x for x in parts if x)
        if line:
            out.append('  ' * depth + '- ' + esc_num(line))
        for t in nested:
            eu_table(t, depth + 1, out)


def eurlex_md(html):
    s = BeautifulSoup(html, 'html.parser')
    roots = [c for c in s.select('div.eli-container') if not c.find_parent('div', class_='eli-container')] or [s.body or s]
    out, first = [], True
    for el in [e for r in roots for e in r.find_all(['p', 'table'])]:   # the act and every annex container
        if el.name == 'table':
            if el.find_parent('table'):
                continue
            eu_table(el, 0, out)
            continue
        if el.find_parent('table'):
            continue
        cls = el.get('class') or []
        t = clean(el.get_text(' '))
        if not t:
            continue
        if 'oj-doc-ti' in cls:
            out += ['', ('# ' if first else '## ') + t, '']; first = False
        elif 'oj-ti-section-1' in cls:
            out += ['', '## ' + t]
        elif 'oj-ti-section-2' in cls:
            out += ['## ' + t if not out or not out[-1].startswith('## ') else out.pop() + ' — ' + t, '']
        elif 'oj-ti-art' in cls:
            out += ['', '### ' + t]
        elif 'oj-sti-art' in cls:
            out[-1] = out[-1] + ' — ' + t; out.append('')
        elif 'oj-ti-grseq-1' in cls:
            out += ['', '#### ' + t, '']
        elif 'oj-note' in cls:
            out += ['', '> ' + t]
        elif any(c in cls for c in ('oj-signatory', 'oj-hd-date', 'oj-hd-lg', 'oj-hd-ti', 'oj-hd-oj', 'oj-separator')):
            continue
        else:
            out += ['', t]
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=datetime.date.today().isoformat())
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    on = datetime.date.fromisoformat(a.date)
    only = [x for x in a.only.split(',') if x]
    os.makedirs(OUT, exist_ok=True)
    today = datetime.date.today().isoformat()
    index = []
    for src in SOURCES:
        if only and src['key'] not in only:
            continue
        if src['kind'] == 'slovlex':
            html, ver, valid = slovlex_current(src['path'], src['start'], on)
            url = f"https://static.slov-lex.sk/static/SK/ZZ/{src['path']}/{ver}.html"
            body = slovlex_md(html, src['select'])
            meta = f'Znenie: {valid} (verzia {ver}), stav k {a.date}. Informatívne znenie Slov-Lex; právne záväzné je PDF vo Zbierke zákonov.'
        else:
            url = f"https://eur-lex.europa.eu/legal-content/SK/TXT/HTML/?uri=CELEX:{src['celex']}"
            html = curl(url)
            if not html:
                raise SystemExit('EUR-Lex: download failed for ' + src['celex'])
            body = eurlex_md(html)
            meta = f"Pôvodné znenie aktu (CELEX {src['celex']}), slovenská verzia; zmeny a korigendá over na EUR-Lex."
        head = (f"<!-- Generated by a11y-audit/scripts/legal_update.py on {today}. Do not edit by hand. -->\n\n"
                f"# {src['title']}\n\n- Zdroj: <{url}>\n- {meta}\n- Použitie v audite: {src['use']}\n\n---\n\n")
        open(os.path.join(OUT, src['file']), 'w', encoding='utf-8').write(head + body + '\n')
        print(f"{src['key']}: {len(body):>7} chars → references/legal/{src['file']}")
        index.append((src, url, meta))
    if not only:
        lines = ['# Legislation for accessibility audits (Markdown)', '',
                 f'Generated by `scripts/legal_update.py` on {today}; rerun it before an audit if the date is old. The texts are',
                 'informative copies — the binding versions are the PDFs in the Zbierka zákonov and the Official Journal of the EU.', '',
                 '| File | Act | Source and wording | Used for |', '|---|---|---|---|']
        for src, url, meta in index:
            lines.append(f"| [{src['file']}]({src['file']}) | {src['title']} | <{url}> — {meta} | {src['use']} |")
        lines += ['', 'Brief values (`audit.yaml` `legal:`): `WAD`, `SK-95/2019`, `SK-78/2020` (public sector) and `EAA`, `SK-EAA` (= 351/2022 Z. z.).',
                  'Enforcement: WAD — MIRRI SR (standard@mirri.gov.sk, see the MIRRI statement template); EAA — Slovenská obchodná inšpekcia.']
        open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
