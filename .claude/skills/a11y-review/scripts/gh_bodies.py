# -*- coding: utf-8 -*-
"""Render GitHub issue titles and bodies (GitHub Markdown) from the finding drafts.

Run in the audit folder (the brief's github block: audit.yaml, or audit.json in older folders). Writes gh/<key>.title and gh/<key>.md.
  * title: github.title_prefix + the finding title without its criterion numbers
  * body: lead line, criterion line (Slovak names as in the templates, linked to W3C Understanding / ETSI), severity,
    the three sections, screenshots, footer (github.footer)
  * screenshots: URLs from gh-images.json (uploaded redacted copies from shots-public/), alt texts from
    gh-alt.json — every image needs an alt text; the script stops and lists the missing ones
  * cross-references [[key|label]] become "label ([#N](url))" from gh-state.json; existing issue numbers
    written as "#123" become explicit links
Unresolved cross-references (issue not created yet) render as the label only and are listed; run gh_apply.py
refs after all issues exist.

Usage: python gh_bodies.py [key ...]
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_common import bn, language, load_config, resolve_refs, publishable  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
U = 'https://www.w3.org/WAI/WCAG22/Understanding/'
EN_PDF = 'https://www.etsi.org/deliver/etsi_en/301500_301599/301549/03.02.01_60/en_301549v030201p.pdf'
# WCAG 2.2 A + AA: (Slovak name, Understanding slug, level). There is no official Slovak translation of WCAG: the names
# follow the candidate WCAG 2.1 translation (2021) with the changes proposed in "Zosúladenie slovenského prekladu
# WCAG 2.1 s terminológiou smerníc EÚ (WAD, EAA)" (2026).
# Criteria new in 2.2 (2.4.11, 2.5.7, 2.5.8, 3.2.6, 3.3.7, 3.3.8) are not in the candidate translation - working translations.
WCAG = {
    '1.1.1': ('Netextový obsah', 'non-text-content', 'A'),
    '1.2.1': ('Samostatný zvukový a samostatný video záznam (vopred zaznamenaný)', 'audio-only-and-video-only-prerecorded', 'A'),
    '1.2.2': ('Titulky (pre vopred zaznamenané médiá)', 'captions-prerecorded', 'A'),
    '1.2.3': ('Audio komentár alebo alternatíva médií založených na čase (pre vopred zaznamenané médiá)', 'audio-description-or-media-alternative-prerecorded', 'A'),
    '1.2.4': ('Titulky (pre živé médiá)', 'captions-live', 'AA'),
    '1.2.5': ('Audio komentár (pre vopred zaznamenané médiá)', 'audio-description-prerecorded', 'AA'),
    '1.3.1': ('Informácie a vzájomné vzťahy', 'info-and-relationships', 'A'),
    '1.3.2': ('Zmysluplné poradie', 'meaningful-sequence', 'A'),
    '1.3.3': ('Charakteristiky na základe zmyslového vnemu', 'sensory-characteristics', 'A'),
    '1.3.4': ('Orientácia', 'orientation', 'AA'),
    '1.3.5': ('Identifikácia účelu vstupu', 'identify-input-purpose', 'AA'),
    '1.4.1': ('Používanie farieb', 'use-of-color', 'A'),
    '1.4.2': ('Ovládanie zvuku', 'audio-control', 'A'),
    '1.4.3': ('Kontrast (minimálny)', 'contrast-minimum', 'AA'),
    '1.4.4': ('Zmena veľkosti textu', 'resize-text', 'AA'),
    '1.4.5': ('Text vo forme obrázkov', 'images-of-text', 'AA'),
    '1.4.10': ('Zmena usporiadania obsahu (reflow)', 'reflow', 'AA'),
    '1.4.11': ('Kontrast netextových prvkov', 'non-text-contrast', 'AA'),
    '1.4.12': ('Rozstupy medzi textom', 'text-spacing', 'AA'),
    '1.4.13': ('Obsah pri umiestnení kurzora alebo zameraní klávesnicou', 'content-on-hover-or-focus', 'AA'),
    '2.1.1': ('Klávesnica', 'keyboard', 'A'),
    '2.1.2': ('Žiadna pasca na klávesy', 'no-keyboard-trap', 'A'),
    '2.1.4': ('Jednoznakové klávesové skratky', 'character-key-shortcuts', 'A'),
    '2.2.1': ('Nastaviteľné načasovanie', 'timing-adjustable', 'A'),
    '2.2.2': ('Pauza, zastavenie, skrytie', 'pause-stop-hide', 'A'),
    '2.3.1': ('Tri záblesky alebo pod prahovými hodnotami', 'three-flashes-or-below-threshold', 'A'),
    '2.4.1': ('Preskočenie blokov', 'bypass-blocks', 'A'),
    '2.4.2': ('Každá stránka má názov', 'page-titled', 'A'),
    '2.4.3': ('Poradie prechádzania prvkami', 'focus-order', 'A'),
    '2.4.4': ('Účel odkazu (v kontexte)', 'link-purpose-in-context', 'A'),
    '2.4.5': ('Viacero spôsobov', 'multiple-ways', 'AA'),
    '2.4.6': ('Nadpisy a menovky', 'headings-and-labels', 'AA'),
    '2.4.7': ('Viditeľné zameranie', 'focus-visible', 'AA'),
    '2.4.11': ('Zameranie nie je zakryté (minimálne)', 'focus-not-obscured-minimum', 'AA'),
    '2.5.1': ('Gestá ukazovateľa', 'pointer-gestures', 'A'),
    '2.5.2': ('Zrušenie ukazovateľom', 'pointer-cancellation', 'A'),
    '2.5.3': ('Menovka v názve', 'label-in-name', 'A'),
    '2.5.4': ('Aktivácia pohybom', 'motion-actuation', 'A'),
    '2.5.7': ('Pohyby ťahania', 'dragging-movements', 'AA'),
    '2.5.8': ('Veľkosť cieľa (minimálna)', 'target-size-minimum', 'AA'),
    '3.1.1': ('Jazyk stránky', 'language-of-page', 'A'),
    '3.1.2': ('Jazyk jednotlivých častí', 'language-of-parts', 'AA'),
    '3.2.1': ('Zameranie', 'on-focus', 'A'),
    '3.2.2': ('Vstup používateľa', 'on-input', 'A'),
    '3.2.3': ('Konzistentná navigácia', 'consistent-navigation', 'AA'),
    '3.2.4': ('Konzistentné označenie', 'consistent-identification', 'AA'),
    '3.2.6': ('Konzistentná pomoc', 'consistent-help', 'A'),
    '3.3.1': ('Identifikácia chýb', 'error-identification', 'A'),
    '3.3.2': ('Menovky alebo pokyny', 'labels-or-instructions', 'A'),
    '3.3.3': ('Návrh na opravu chyby', 'error-suggestion', 'AA'),
    '3.3.4': ('Predchádzanie chybám (právne, finančné, dátové)', 'error-prevention-legal-financial-data', 'AA'),
    '3.3.7': ('Nadbytočné zadávanie', 'redundant-entry', 'A'),
    '3.3.8': ('Prístupná autentifikácia (minimálna)', 'accessible-authentication-minimum', 'AA'),
    '4.1.2': ('Názov, rola, hodnota', 'name-role-value', 'A'),
    '4.1.3': ('Stavové správy', 'status-messages', 'AA'),
}
# EN 301 549 clause names. 9.x/10.x/11.x mirror WCAG and borrow its name, EXCEPT where EN renames the clause for
# non-web documents/software ("page" -> "document"/"software") — those, and clauses with no WCAG counterpart, are here.
EN_NAMES = {'11.7': 'Používateľské preferencie', '11.8.1': 'Interoperabilita s asistenčnými technológiami',
            '5.2': 'Aktivácia prístupnostných funkcií', '12.1.1': 'Prístupnostné a kompatibilné funkcie (dokumentácia)',
            '10.2.4.2': 'Dokument má názov', '10.3.1.1': 'Jazyk dokumentu', '11.3.1.1': 'Jazyk softvéru'}


def wlink(c):
    name, slug, lvl = WCAG[c]
    return f'[{c} {name}]({U}{slug}.html) (úroveň {lvl})'


NO_CRIT = {'functional': 'bez porušenia kritéria úspešnosti — funkčná chyba',
           'other-legal': 'bez porušenia kritéria úspešnosti — zistenie z inej právnej oblasti',
           'best-practice': 'odporúčanie nad rámec úrovne AA'}


def criterion_line(title, cls='failure'):
    """'11.7 (User preferences - STN EN 301 549) Summary' or '1.3.1; 4.1.2 Summary' -> (markdown line, summary).
    Findings without a criterion in the title (class functional / other-legal / best-practice, finding-structure §7)
    get the house line instead of a criterion link."""
    if cls in NO_CRIT and not re.match(r'^\d+\.\d+', title):
        return f'**Kritérium:** {NO_CRIT[cls]}', title
    m = re.match(r'^(\d+(?:\.\d+)+)\s+\((.*?STN EN 301 549)\)\s+(.*)$', title)
    if m:
        clause = m.group(1)
        parts = clause.split('.')
        eq = '.'.join(parts[1:]) if parts[0] in ('9', '10', '11') and len(parts) == 4 and '.'.join(parts[1:]) in WCAG else None
        name = EN_NAMES.get(clause) or (WCAG[eq][0] if eq else m.group(2).split(' - ')[0])
        line = f'**Požiadavka:** STN EN 301 549 v3.2.1, [{clause} {name}]({EN_PDF})'
        return (line + (f' — zodpovedá WCAG 2.2 {wlink(eq)}' if eq else '')), m.group(3)
    m = re.match(r'^((?:\d+\.\d+\.\d+)(?:;\s*\d+\.\d+\.\d+)*)\s+(.*)$', title)
    if not m:
        raise SystemExit(f'cannot parse criteria from title: {title}')
    crits = [c.strip() for c in m.group(1).split(';')]
    unknown = [c for c in crits if c not in WCAG]
    if unknown:
        raise SystemExit(f'criteria not in the WCAG table: {unknown} ({title})')
    return ('**Kritérium:** ' if len(crits) == 1 else '**Kritériá:** ') + 'WCAG 2.2 ' + '; '.join(wlink(c) for c in crits), m.group(2)


def main():
    cfg = load_config()
    if language(cfg) != 'sk':
        print('WARNING: the brief says language: %s, but GitHub bodies are still Slovak (criterion names, "Kritérium", '
              '"Závažnosť", the whole-site lead line)'
              % language(cfg), file=sys.stderr)
    g = cfg['github']
    issue_url = f'https://github.com/{g["repo"]}/issues/'
    images = json.load(open('gh-images.json', encoding='utf-8')) if os.path.exists('gh-images.json') else {}
    alts = json.load(open('gh-alt.json', encoding='utf-8')) if os.path.exists('gh-alt.json') else {}
    state = json.load(open('gh-state.json', encoding='utf-8')) if os.path.exists('gh-state.json') else {}
    num = {k: v['number'] for k, v in state.get('issues', {}).items() if v.get('number')}
    order = [k for k in json.load(open(os.path.join('out', '_order.json'), encoding='utf-8')) if publishable(k, 'github')]
    keys = sys.argv[1:] or order
    os.makedirs('gh', exist_ok=True)
    unresolved, no_alt, no_upload = [], [], []
    for key in keys:
        meta, md = bn.parse_draft(os.path.join('drafts', key + '.md'))
        crit, summary = criterion_line(meta['title'], meta.get('class', 'failure'))
        md, unres = resolve_refs(md, lambda k: f'[#{num[k]}]({issue_url}{num[k]})' if k in num else None)
        unresolved += [(key, k) for k in unres]
        parts = re.split(r'(```.*?```|`[^`\n]*`)', md, flags=re.S)   # never touch code
        md = ''.join(p if p.startswith('`') else
                     re.sub(r'(?<![\w/\[])#(\d{1,6})\b', lambda m: f'[#{m.group(1)}]({issue_url}{m.group(1)})', p)
                     for p in parts)
        urls = [u for u in re.split(r'[\s,]+', meta.get('url', '').strip()) if u]     # several URLs: url: <a>, <b>
        lead = ('*URL: ' + ', '.join(f'[{re.sub(r"^https?://", "", u).rstrip("/")}]({u})' for u in urls) + '*'
                if urls and meta.get('scope') != 'site' else '*' + bn.site_sentence(meta, 'sk') + '*')
        out = [lead, '', crit + '  ', f'**Závažnosť:** {meta["severity"]}', '', md.strip()]
        shots = json.load(open(os.path.join('out', key + '.meta.json'), encoding='utf-8'))['shots']
        if shots:
            out += ['', '## Snímky obrazovky', '']
            for s in shots:
                rel = s.replace('\\', '/').split('shots/', 1)[1]
                pub = 'shots-public/' + rel
                if pub not in images: no_upload.append(pub)
                if rel not in alts: no_alt.append(rel)
                out += [f'![{alts.get(rel, "")}]({images.get(pub, "")})', '']
        idf = json.load(open(os.path.join('out', key + '.meta.json'), encoding='utf-8')).get('footer') or []
        if idf:              # the finding-ID footer (references/finding-id.md) whenever the brief embeds IDs
            out += ['', '---', ''] + [line + '  ' for line in idf[:-1]] + idf[-1:]
        if g.get('footer'):
            out += ['---', f'<sub>{g["footer"]}</sub>']
        open(os.path.join('gh', key + '.title'), 'w', encoding='utf-8').write(g.get('title_prefix', '') + summary)
        open(os.path.join('gh', key + '.md'), 'w', encoding='utf-8').write('\n'.join(out).rstrip() + '\n')
    print(f'{len(keys)} bodies written to gh/')
    if no_alt: print('MISSING alt texts in gh-alt.json:', *no_alt, sep='\n  ')
    if no_upload: print('NOT UPLOADED yet (run gh_upload.cjs):', *no_upload, sep='\n  ')
    print('unresolved cross-references:', unresolved or 'none')
    sys.exit(1 if (no_alt or no_upload) else 0)


if __name__ == '__main__':
    main()
