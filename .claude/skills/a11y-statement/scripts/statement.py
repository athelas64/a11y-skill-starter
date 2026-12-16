# -*- coding: utf-8 -*-
"""Accessibility statement checks (WAD / EAA).

    python statement.py check <site URL | -> [--statement URL|FILE] [--regime WAD|EAA] [--pages 8] [--json statement.json]
    python statement.py claims statement.json [--drafts drafts] [--reports reports] [--md claims.md]

check   presence (a link on the home page and on sampled internal pages), the statement's parts — WAD: the model of
        Commission Implementing Decision (EU) 2018/1523 as transposed in the MIRRI template; EAA: no prescribed form,
        the Annex V information plus the Nordic template as guidance — the last-review date (recital 3 of 2018/1523:
        "at least once a year"), the feedback mechanism and the enforcement procedure.
        --statement also takes a saved copy (HTML or Markdown) — a statement saved from a site that blocks scripts,
        or a drafted one; with `-` as the site the presence check is skipped.
claims  after the audit: the compliance status and the listed non-accessible content against the verified findings
        (drafts with class failure) or, before write-up, the engines' failures in reports/ (axe WCAG tags).
Static HTML only (no JavaScript) — when a site renders its footer with JavaScript, give --statement explicitly.
"""
import datetime as dt, html, json, os, re, sys, urllib.parse, urllib.request

sys.stdout.reconfigure(encoding='utf-8')
UA = {'User-Agent': 'Mozilla/5.0 (a11y-statement check)'}
LINK = re.compile(r'vyhlásenie o prístupnosti|prístupnosť webového sídla|accessibility statement|prohlášení o přístupnosti|erklärung zur barrierefreiheit|vyhlasenie-o-pristupnosti|accessibility-statement', re.I)
MONTHS = {m: i for i, ms in enumerate([('januára', 'január', 'january', 'ledna', 'januar'), ('februára', 'február', 'february', 'února', 'februar'),
    ('marca', 'marec', 'march', 'března', 'märz'), ('apríla', 'apríl', 'april', 'dubna'), ('mája', 'máj', 'may', 'května', 'mai'),
    ('júna', 'jún', 'june', 'června', 'juni'), ('júla', 'júl', 'july', 'července', 'juli'), ('augusta', 'august', 'srpna'),
    ('septembra', 'september', 'září'), ('októbra', 'október', 'october', 'října', 'oktober'), ('novembra', 'november', 'listopadu'),
    ('decembra', 'december', 'prosince', 'dezember')], 1) for m in ms}
# the compliance status as templates and real statements write it: „v čiastočnom súlade“ (template) and the adverb
# form „je čiastočne v súlade“ (an audited site 2026-10-05, reported as missing before this was added)
STATUS = (r'v (?:úplnom|čiastočnom) súlade|(?:úplne|čiastočne|plne) v súlade|nie (?:je|sú) v súlade|(?:fully|partially|not) compliant'
          r'|(?:plně|částečně) v souladu|není v souladu|(?:vollständig|teilweise) (?:konform|vereinbar)|nicht (?:konform|vereinbar)')
WAD_PARTS = [
    ('title', 'názov „Vyhlásenie o prístupnosti“', r'vyhlásenie o prístupnosti|accessibility statement|prohlášení o přístupnosti|erklärung zur barrierefreiheit'),
    ('scope', 'rozsah (na ktoré sídlo/aplikáciu sa vzťahuje)', r'vzťahuje na|applies to|vztahuje na|gilt für'),
    ('status', 'stav súladu (úplný / čiastočný / nesúlad)', STATUS),
    ('law', 'odkaz na zákon č. 95/2019 Z. z. / smernicu (EÚ) 2016/2102', r'95/2019|2016/2102'),
    ('noncompliant', 'časť „Neprístupný obsah“', r'neprístupný obsah|non-accessible content|nepřístupný obsah|nicht barrierefreie inhalte'),
    ('prepared', 'dátum vypracovania', r'vypracovan|prepared|vypracováno|erstellt'),
    # „treťou stranou“ is the template's spelling (mirri-wad-sk.md) — without the ť the drafted statement of 23. 10. 2026 was reported as lacking the method
    ('method', 'metóda (samohodnotenie / hodnotenie treťou stranou)', r'samohodnoten|tretej strany|tre[tť]ou stranou|self-assessment|third.party|vlastní(m)? posouzení|třetí stran|selbstbewertung|dritte'),
    ('reviewed', 'dátum poslednej kontroly', r'naposledy (skontrolované|prehodnotené|aktualizované)|posledn\w+ (kontrol|revízi|aktualizáci)|last (reviewed|updated)|naposledy přezkoumáno|zuletzt (überprüft|aktualisiert)'),
    ('feedback', 'spätná väzba a kontakt', r'spätn\w+ väzb|feedback|zpětn\w+ vazb|rückmeldung'),
    ('enforcement', 'vynucovacie konanie', r'vynucovac|enforcement|vynucovací|durchsetzungsverfahren'),
]
EAA_PARTS = [
    ('title', 'informácie o prístupnosti služby', r'prístupnos|accessibility|přístupnost|barrierefrei'),
    ('status', 'stav súladu / ako služba spĺňa požiadavky', r'súlad|spĺňa|conform|complian|meets|souladu|konform'),
    ('limitations', 'známe obmedzenia (neprístupný obsah)', r'neprístupn|obmedzen|limitation|known issues|nepřístupn|einschränkung'),
    ('feedback', 'spätná väzba a kontakt', r'spätn\w+ väzb|kontakt|feedback|contact|zpětn\w+ vazb|rückmeldung'),
    ('enforcement', 'orgán dohľadu (v SR Slovenská obchodná inšpekcia)', r'obchodn\w+ inšpekci|SOI\b|market surveillance|dozor|marktüberwachung'),
    ('date', 'dátum vypracovania / aktualizácie', r'\d{4}'),
]


def get(url):
    # a saved copy instead of a URL (the operator's statements saved on 21. 10. 2026 and the drafted statement of
    # 23. 10. 2026 were stripped of tags by hand because check took only URLs)
    if not re.match(r'https?://', url) and os.path.isfile(url):
        return 200, open(url, encoding='utf-8').read(), url
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
            return r.status, r.read(5_000_000).decode('utf-8', 'replace'), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, '', url
    except Exception as e:  # noqa: BLE001
        return None, str(e), url


def text_of(h):
    h = re.sub(r'<(script|style|noscript)\b.*?</\1>', ' ', h, flags=re.S | re.I)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


def links(h, base):
    out = []
    for m in re.finditer(r'<a\b([^>]*)>(.*?)</a>', h, re.S | re.I):
        href = re.search(r'href="([^"]+)"', m.group(1))
        if href:
            label = text_of(m.group(2)) + ' ' + ' '.join(re.findall(r'(?:aria-label|title)="([^"]*)"', m.group(1)))
            out.append((urllib.parse.urljoin(base, html.unescape(href.group(1))), label.strip()))
    return out


def dates(t):
    out = []
    for m in re.finditer(r'\b(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})\b', t):
        try: out.append((m.start(), dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))))
        except ValueError: pass
    for m in re.finditer(r'\b(\d{1,2})\.?\s+([A-Za-zÀ-ž]+)\s+(\d{4})\b', t):
        mo = MONTHS.get(m.group(2).lower())
        if mo:
            try: out.append((m.start(), dt.date(int(m.group(3)), mo, int(m.group(1)))))
            except ValueError: pass
    for m in re.finditer(r'\b(\d{4})-(\d{2})-(\d{2})\b', t):
        try: out.append((m.start(), dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))))
        except ValueError: pass
    return out


def check(a):
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    site = None if a[0] == '-' else a[0].rstrip('/') + '/'   # `-`: no site, only the statement given with --statement
    regime = opt('--regime', 'WAD').upper()
    res = {'site': site, 'regime': regime, 'candidates': []}
    C = lambda check, crit, cls, detail: res['candidates'].append({'check': check, 'criterion': crit, 'cls': cls, 'detail': detail})
    code, home, final = get(site) if site else (None, '', '')
    host = urllib.parse.urlparse(final).netloc
    hl = links(home, final) if code == 200 else []
    found = [(u, l) for u, l in hl if LINK.search(l) or LINK.search(u)]
    res['home_link'] = found[0] if found else None
    stmt = opt('--statement') or (found[0][0] if found else None)
    # presence on sampled internal pages
    pages = [u for u, _ in hl if urllib.parse.urlparse(u).netloc == host and u.rstrip('/') != final.rstrip('/') and not re.search(r'\.(pdf|docx?|xlsx?|zip|jpg|png)$|#', u, re.I)]
    pages = list(dict.fromkeys(pages))[:int(opt('--pages', 8))]
    missing = []
    for u in pages:
        c2, h2, f2 = get(u)
        if c2 == 200 and not any(LINK.search(l) or LINK.search(x) for x, l in links(h2, f2)):
            missing.append(u)
    res['pages_checked'] = len(pages); res['pages_without_link'] = missing
    if not stmt:
        C('statement-not-found', 'WAD čl. 7 / 2018/1523', 'failure' if regime == 'WAD' else 'other-legal', 'no link to an accessibility statement on the home page (static HTML) — give --statement if it is rendered by JavaScript')
        return res
    if missing:
        C('statement-not-on-every-page', '2018/1523 odôv. 4', 'best-practice', f'{len(missing)} of {len(pages)} sampled pages have no link to the statement, e.g. {missing[0]}')
    code, sh, sfinal = get(stmt)
    res['statement'] = sfinal; res['status_code'] = code
    if code != 200:
        C('statement-unreachable', '—', 'failure', f'statement {stmt} answers {code}'); return res
    t = text_of(sh); res['length'] = len(t)
    parts = WAD_PARTS if regime == 'WAD' else EAA_PARTS
    res['parts'] = {k: bool(re.search(rx, t, re.I)) for k, _, rx in parts}
    for k, label, _ in parts:
        if not res['parts'][k] and not (k == 'noncompliant' and re.search(r'v úplnom súlade|úplne v súlade|fully compliant', t, re.I)):
            C(f'statement-missing-{k}', '2018/1523 príloha' if regime == 'WAD' else 'EAA príloha V', 'failure' if regime == 'WAD' else 'best-practice', f'the statement lacks: {label}')
    # one status per object is possible (23. 10. 2026: an audited site in full compliance, an audited app and the apps partial):
    # claimed_status keeps the first, claimed_statuses all of them in order
    sts = list(dict.fromkeys(m.group(0).lower() for m in re.finditer(STATUS, t, re.I)))
    res['claimed_status'] = sts[0] if sts else None
    res['claimed_statuses'] = sts
    ds = dates(t); res['dates'] = sorted({d.isoformat() for _, d in ds})
    rev = None
    for m in re.finditer(WAD_PARTS[7][2] + '|' + WAD_PARTS[5][2], t, re.I):
        near = [d for p, d in ds if 0 <= p - m.end() < 160]
        if near: rev = max([rev] + near) if rev else max(near)
    rev = rev or (max(d for _, d in ds) if ds else None)
    res['last_review'] = rev.isoformat() if rev else None
    if not rev:
        C('statement-no-date', '2018/1523', 'failure' if regime == 'WAD' else 'best-practice', 'no date of preparation or last review found')
    elif (dt.date.today() - rev).days > 365:
        C('statement-outdated', '2018/1523 odôv. 3', 'failure' if regime == 'WAD' else 'best-practice', f'last review {rev.isoformat()} — more than 12 months ago (statements are to be reviewed at least once a year)')
    res['contacts'] = sorted(set(re.findall(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', t)))[:8]
    res['phones'] = sorted(set(re.findall(r'\+?421[\s\d]{8,13}|\b0\d{2,3}[\s/]?\d{3}[\s]?\d{3,4}\b', t)))[:4]
    if not res['contacts'] and not res['phones'] and not re.search(r'formulár|form', t, re.I):
        C('statement-no-contact', '2018/1523', 'failure' if regime == 'WAD' else 'best-practice', 'no e-mail, phone or form for feedback')
    if any('vicepremier.gov.sk' in c for c in res['contacts']):
        C('statement-old-enforcement-contact', '—', 'functional', 'the enforcement contact uses the former domain vicepremier.gov.sk (from the 2019 template) — check it still works')
    if regime == 'EAA' and not re.search(r'obchodn\w+ inšpekci', t, re.I):
        C('statement-no-soi', 'EAA', 'best-practice', 'the Slovak market surveillance authority (Slovenská obchodná inšpekcia) is not named')
    # „Neprístupný obsah“ can occur first in the statement's own table of contents („Obsah Stav súladu Neprístupný
    # obsah Vypracovanie vyhlásenia …“ — an audited site), where the segment ends at once: take the longest segment
    segs = []
    for m in re.finditer(WAD_PARTS[4][2], t, re.I):
        seg = t[m.end():m.end() + 6000]
        stop = re.search(WAD_PARTS[5][2] + '|' + WAD_PARTS[8][2], seg, re.I)
        segs.append(seg[:stop.start()] if stop else seg)
    if segs:
        seg = max(segs, key=lambda x: len(x.strip()))
        res['noncompliant_text'] = seg[:3000]
        # criteria as bare numbers or written out: „(kritérium 1.1.1)“, „kritériá 1.3.1 a 4.1.2“; not a version
        # glued to a letter („EN 301 549 V3.2.1“ — the line naming the standard, 23. 10. 2026, read as criterion 3.2.1)
        res['noncompliant_criteria'] = sorted(set(re.findall(r'(?<![\d.A-Za-z])[1-4]\.\d{1,2}\.\d{1,2}(?![\d.]*\d)', seg)))
    return res


def claims(a):
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    st = json.load(open(a[0], encoding='utf-8'))
    import glob, os
    found = {}
    for f in glob.glob(os.path.join(opt('--drafts', 'drafts'), '[0-9]*.md')):
        src = open(f, encoding='utf-8').read()
        if (re.search(r'(?m)^class:\s*(\S+)', src) or [None, 'failure'])[1] != 'failure': continue
        title = (re.search(r'(?m)^title:\s*(.+)$', src) or [None, ''])[1]
        head = re.match(r'^([\d.;\s]+)', title)
        for c in re.findall(r'\b[1-4]\.\d{1,2}\.\d{1,2}\b', head.group(1) if head else ''):
            found.setdefault(c, []).append(os.path.basename(f)[:-3])
    source = 'drafts'
    if not found and opt('--reports'):
        source = 'engines (axe WCAG tags, unverified)'
        for f in glob.glob(os.path.join(opt('--reports'), '*', 'axe.json')):
            for v in json.load(open(f, encoding='utf-8')).get('violations', []):
                for tg in v['tags']:
                    m = re.match(r'wcag(\d)(\d)(\d+)$', tg)
                    if m: found.setdefault(f'{m.group(1)}.{m.group(2)}.{m.group(3)}', []).append(v['id'])
    listed = set(st.get('noncompliant_criteria') or [])
    statuses = st.get('claimed_statuses') or ([st['claimed_status']] if st.get('claimed_status') else [])
    status = '; '.join(statuses) or '—'
    lines = [f'**Vyhlásenie:** {st.get("statement")} — stav: „{status}“, posledná kontrola: {st.get("last_review") or "—"}',
             f'**Zdroj zistení:** {source}; porušené kritériá: {len(found)}', '']
    if len(statuses) > 1:   # a status per object: the findings have to be matched to their object by hand
        lines.append(f'- Vyhlásenie uvádza viac stavov súladu (podľa objektu): {status} — zistenia porovnajte s objektom, ktorého sa týkajú.')
    elif re.search(r'úpln|plne v|fully|plně|vollständig', status):
        if found: lines.append(f'- Vyhlásenie uvádza úplný súlad, overené zistenia však porušujú {len(found)} kritérií: {", ".join(sorted(found))}.')
    elif not statuses:
        lines.append('- Vyhlásenie neuvádza stav súladu.')
    unlisted = sorted(c for c in found if c not in listed)
    stale = sorted(c for c in listed if c not in found)
    if unlisted: lines.append(f'- Porušené, ale vo vyhlásení neuvedené: {", ".join(unlisted)}.')
    if stale: lines.append(f'- Uvedené vo vyhlásení, no audit ich ako porušené nezistil: {", ".join(stale)} (overiť, či boli opravené).')
    if not listed and st.get('noncompliant_text'): lines.append('- Časť „Neprístupný obsah“ neuvádza čísla kritérií — porovnajte jej text so zisteniami ručne.')
    out = '\n'.join(lines)
    print(out)
    if opt('--md'): open(opt('--md'), 'w', encoding='utf-8').write(out + '\n')


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    if a[0] == 'check':
        res = check(a[1:])
        for c in res['candidates']: print(f"[{c['cls']}] {c['check']} ({c['criterion']}): {c['detail']}")
        print(json.dumps({k: v for k, v in res.items() if k not in ('candidates', 'noncompliant_text')}, ensure_ascii=False)[:1200])
        if '--json' in a: json.dump(res, open(a[a.index('--json') + 1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    elif a[0] == 'claims':
        claims(a[1:])
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
