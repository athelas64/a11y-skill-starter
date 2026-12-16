# Štruktúra zistenia — predloha textu nálezu

**verzia 0.2**

Táto predloha definuje jednotnú štruktúru textu jedného zistenia (nálezu) v audite prístupnosti,
vedeného ako to-do v Basecampe. Text je vždy **v slovenčine**, vecný a technicky konkrétny.
Porušenie sa priradí ku kritériu podľa bežných chýb, ktoré zverejnilo W3C (`../a11y-check/references/wcag.json`).
Text nálezu je vždy originál napísaný podľa tejto štruktúry.

---

## 1. Názov to-do (title)

```
<číslo kritéria / čísel kritérií> <jednovetné zhrnutie porušenia>
```

- Čísla kritérií vzostupne, viacero kritérií oddelených bodkočiarkou a medzerou.
- Zhrnutie je oznamovacia veta v slovenčine — pomenúva **čo je porušené**, nie kde; bez bodky na konci.
- Ustanovenia mimo WCAG (iba EN 301 549) sa uvádzajú číslom klauzuly s vysvetlením v zátvorke.

**Príklady:**

- `1.3.1 Položky zoznamu <li> nemajú povinnú rodičovskú značku (ul alebo ol)`
- `2.1.1; 4.1.2 Akordeón nie je ovládateľný pomocou klávesnice a nemá programovo určený stav`
- `11.7 (User preferences - STN EN 301 549) Vstupné pole vyhľadávania nereaguje na kontrastnú tému`

## 2. Úvodný riadok (celý kurzívou)

Prvý odsek opisu vymedzuje rozsah porušenia. Dve podoby:

- **Konkrétna stránka:** `URL: ` + hypertextový odkaz na stránku — celý riadok kurzívou,
  odkaz klikateľný. Zistenie na niekoľkých stránkach alebo dokumentoch (napr. dve PDF): v hlavičke
  `url: <prvá>, <druhá>` — riadok uvedie odkazy oddelené čiarkou.
- **Celé sídlo:** presne veta `Porušenie sa týka celého webového sídla.` — kurzívou (v anglickom
  výstupe *The issue affects the whole website.*, `build_new.py` ju volí podľa `language`). Odporúčanie
  (`class: best-practice`) nič neporušuje, preto má vetu `Odporúčanie sa týka celého webového sídla.`, funkčná chyba
  (`class: functional`) vetu `Zistenie sa týka celého webového sídla.` (vetu volí
  `build_notes.site_sentence()`).

## 3. Telo nálezu — tri povinné odseky + jeden voliteľný

Odseky sa neoznačujú nadpismi ani číslami; poradie a rola každého odseku je pevná.

### Odsek 1 — Zistenie (čo a kde, s dôkazom)

Vecný opis porušenia s konkrétnym technickým dôkazom. Vždy uveď:

- dotknutý prvok tak, ako je v zdrojovom kóde (`<li>`, `class="current"`, `aria-label="Next slide"`),
- namerané hodnoty, ak sú podstatou porušenia: farby (`#D1D1D1`), kontrastný pomer (**1,53 : 1**)
  a požadované minimum (**3 : 1** / **4,5 : 1**),
- viditeľný text rozhrania v úvodzovkách („Meno“, „O Univerzite“),
- pri responzívnych zisteniach presnú šírku zobrazovacej oblasti (320 CSS pixelov, zväčšenie na 400 %).

### Odsek 2 — Dôsledok (koho a ako porušenie poškodzuje)

Mechanizmus bariéry: ktorá skupina znevýhodnených používateľov a čo konkrétne sa jej neposkytuje.
Typické formulácie: *používatelia čítačov obrazovky nedostávajú informáciu o…*, *používatelia so
slabým zrakom nedokážu rozpoznať…*, *vzťah, ktorý je vidiacim používateľom sprostredkovaný
vizuálne, nie je možné programovo odvodiť*. Nepíš všeobecné frázy — dôsledok musí vyplývať
z konkrétneho zistenia v odseku 1.

### Odsek 3 — Náprava (ako porušenie odstrániť)

Začína ustálene: **„Pre splnenie kritéria úspešnosti je potrebné …“**. Kľúčový prvok nápravy
(element, atribút, hodnota, minimálny pomer) je **tučným písmom**. Ak existuje rovnocenná
alternatíva, uveď ju vetou *„Alternatívne je možné …“*. Kde náprava nesmie rozbiť vizuál,
doplň, ako zachovať vzhľad pomocou CSS.

### Odsek 4 (voliteľný) — Súvislosti a odporúčania nad rámec

Použi, len ak má zistenie presah:

- krížový odkaz na ďalšie dotknuté kritérium: *„… čo sa zároveň dotýka kritéria úspešnosti
  4.1.2 Názov, rola, hodnota.“*,
- odporúčanie nad rámec kritéria: začína *„Nad rámec kritéria úspešnosti odporúčame …“*.

## 3a. Sekciová štruktúra tela (verzia 0.2)

Tri odseky tela sa označujú **tučnými návestiami na samostatnom riadku** a druhý
odsek je rozšírený o dopad na skupiny používateľov a o závažnosť. Úvodný riadok (URL / veta o
celom sídle) zostáva. Poradie a názvy návestí sú pevné:

```
Popis problému:
<zistenie s dôkazom — obsah odseku 1 podľa bodu 3>

Dopad:
<mechanizmus bariéry; KOHO sa týka (skupiny používateľov); prečo je to problém>
Závažnosť: **kritická | vysoká | stredná | nízka** — <jedna veta zdôvodnenia>

Efektívne riešenie:
<náprava — obsah odseku 3 podľa bodu 3; krátka ukážka kódu, ak objasní riešenie>
```

- **Skupiny používateľov** (ustálené pomenovania): používatelia čítačov obrazovky (nevidiaci
  a ťažko slabozrakí používatelia); používatelia, ktorí ovládajú stránku iba klávesnicou
  (používatelia s motorickým znevýhodnením, používatelia prepínačov a alternatívnych vstupných
  zariadení); používatelia so slabým zrakom a so zníženou citlivosťou na kontrast; používatelia
  s poruchou vnímania farieb; používatelia s kognitívnym znevýhodnením alebo poruchami pozornosti;
  používatelia zväčšenia obrazovky; používatelia hlasového ovládania; používatelia mobilných
  zariadení; používatelia režimu vysokého kontrastu.
- **Stupnica závažnosti**: *kritická* — skupina používateľov úlohu nedokončí (neovládateľné prvky, pasce,
  polia a tlačidlá bez názvu, nečitateľný text primárneho obsahu); *vysoká* — použitie je výrazne
  sťažené, náhradná cesta je nákladná (kontrast textu a hraníc prvkov, neviditeľné zameranie,
  chýbajúca štruktúra nadpisov a oblastí, chýbajúci stav prvkov, chyby bez textu); *stredná* —
  sťažené pochopenie alebo efektivita (sémantika zoznamov, jazyk častí, kvalita alt textov,
  aria-current, kontext čísel); *nízka* — drobnosti bez vplyvu na dokončenie úlohy. Stupnica je pevná
  a má kódy nezávislé od jazyka: `SEV1` kritická · `SEV2` vysoká · `SEV3` stredná · `SEV4` nízka
  (`finding-id.md` § 3).
- **Pätička s ID nálezu** (od 2026-10-10): riadky `Finding-ID:`, `Search:` (kódy závažnosti, triedy,
  cieľa, zariadení, cyklu a pôvodu pre fulltextové vyhľadávanie v Basecampe), `Severity:`, `Target:`,
  `Origin:`, `Cycle:` a podľa potreby `Related:` a `External:`. Kam idú, určuje zadanie
  (`finding_ids.embed`, dohoda s klientom): `description` = na úplný koniec nálezu, za text aj za snímky;
  `comment` = jeden komentár k nálezu; `none` (predvolené) = ID je len v hlavičke draftu (`fid:`)
  a v evidencii auditu. Generuje sa z hlavičky draftu a z evidencie, nikdy sa nepíše ručne; formát,
  kódy a pravidlá: `finding-id.md`.
- V drafte sa návestia zapisujú ako `## Popis problému`, `## Dopad`, `## Efektívne riešenie`;
  `build_notes.py` ich vykreslí ako `<p><strong>Návestie:</strong></p>` bezprostredne pred
  obsahom sekcie. Ukážky kódu sa zapisujú ako ohradené bloky (```html / ```css) a vykreslia sa
  ako Basecamp `<pre>`; odrážky `- ` ako `<ul>`.
- Voliteľný odsek 4 (súvislosti, „Nad rámec kritéria úspešnosti odporúčame…“, poznámka o zmene
  kritéria oproti pôvodnému zisteniu) sa pripája na koniec sekcie *Efektívne riešenie*.

## 3b. Stručnosť

Nález číta vývojár, ktorý ho má opraviť, a správca, ktorý rozhoduje o poradí opráv. Každá veta nesie fakt, dôkaz
alebo pokyn; veta, ktorá opakuje inú, vypadne. Štruktúra (úvodný riadok, tri sekcie, riadok závažnosti) sa nemení.

- **Popis problému:** čo je zle, kde a dôkaz. Prvok, hodnotu aj text rozhrania uveď raz. Rozsah povedz súhrnne
  („všetky stránky verejného portálu“, „stránky rozhrania Študent“); jednotlivé stránky vymenuj, len ak sa správajú
  rozdielne. Jedna ukážka kódu na jeden vzor — najkratšie riadky, ktoré chybu dokazujú. Pri čítači obrazovky rozhodujúce
  oznámenie, verziu a prehliadač raz; druhý prehliadač len vtedy, keď sa správa inak.
- **Dopad:** dve až štyri vety — kto a čo nedokáže. Neopakuj popis, nepíš všeobecné vety o prístupnosti. Závažnosť:
  jedna veta zdôvodnenia.
- **Efektívne riešenie:** ustálená úvodná veta, potom náprava — odrážky alebo krátky odsek a jedna ukážka kódu.
  Problém znova neopisuj. Alternatívu uveď, len ak je rovnocenná; „Nad rámec kritéria úspešnosti odporúčame…“ najviac
  jeden odsek.
- **Výplň, ktorá vypadne:** „Ide o…“, „Je potrebné poznamenať, že…“, „v rámci“, „taktiež“, „zároveň“ a „navyše“ bez
  nového faktu, „čo znamená, že…“, vysvetlenie povedané druhý raz, priebeh testu bez dôkaznej hodnoty (opakovaná
  kontrola zostane, len ak mení verdikt), domnienka tam, kde je dôkaz.
- **Vypadne aj to, čo len vyzerá ako dôkaz:** cesty k internej evidencii auditu (`reports/…`, `notes/…`, `docs/…`,
  `statement.json`) — čitateľ ich neotvorí, dôkaz je citácia, hodnota, kód a snímka; adresy, ktoré už uvádza úvodný
  riadok; právne pozadie nad rámec ustanovenia alebo kritéria v názve (smernica, zákon, čo má vyhlásenie obsahovať);
  dokumentácia nástrojov (výklad čísel pravidiel validátora, názvy pravidiel engine) — nástroj a jeho verdikt stačí
  v jednej vedľajšej vete; druhý a tretí príklad toho istého vzoru; zdôvodnenia v sekcii Efektívne riešenie; poznámky
  bokom, ktoré nie sú súčasťou tohto porušenia.
- **Nikdy nevypadne:** namerané hodnoty, citácie rozhrania a čítača obrazovky, ukážka kódu, ktorá chybu dokazuje,
  názov kritéria, krížové odkazy na iné zistenia, obmedzenia testu (čo sa netestovalo) a riadok závažnosti. Stručnosť
  nesmie zmeniť tvrdenie: bez nového faktu, bez nového zovšeobecnenia („vždy“, „všetky“), ktoré dôkaz nepokrýva.
- **Dĺžka tela** bez ukážok kódu: jednoduché zistenie do 900 znakov, zistenie s viacerými stránkami alebo stavmi do
  1 400, najzložitejšie do 1 800. `build_new.py` dlhšie telo (nad 1 800) hlási ako upozornenie; dlhšie zostane len so
  zdôvodnením.

## 4. Formátovanie a typografia

| Prvok | Zápis |
|---|---|
| kód (element, atribút, selektor, hodnota CSS, farba, názov súboru) | `kód` (v Basecampe `<code>`) |
| kľúčová hodnota alebo prvok nápravy, normatívne minimá pomerov | **tučné** (`<strong>`) |
| kurzíva | výlučne úvodný riadok (URL / veta o celom sídle) |
| kontrastné pomery | desatinná čiarka, medzery okolo dvojbodky: **4,5 : 1** |
| úvodzovky pri texte rozhrania | slovenské „…“ |
| pomlčka vo vete | dlhá pomlčka s medzerami — takto |
| percentá, jednotky | medzera pred % a jednotkou: 400 %, 320 CSS pixelov |

## 5. Terminológia

Záväzné termíny (podľa kandidátskeho slovenského prekladu WCAG 2.1 a smerníc EÚ):

- **čítač obrazovky** (nikdy „čítačka“ — tá označuje hardvér),
- asistenčná technológia, kritérium úspešnosti, webové sídlo vs. webová stránka,
- zameranie klávesnice (focus), menovka (label), vstupné pole, prístupný názov,
- **zamerateľný** prvok (nikdy „zameriteľný“; `build_new.py` a `final_review.py` ho hlásia),
- začiarkavacie pole (checkbox), prepínač (radio button),
- vymedzené oblasti (landmarks), živá oblasť (`aria-live`), zástupný text (placeholder),
- programovo určený / programovo odvodený.

## 6. Vzorový nález (kritérium 1.3.1)

> *URL:* [*www.example.sk*](https://www.example.sk)
>
> Na webovej stránke sa pod hlavnou navigáciou nachádza skupina navigačných položiek, ktoré sú
> v zdrojovom kóde vytvorené pomocou elementov `<li>`. Tieto elementy však nie sú vnorené do
> nadradeného elementu zoznamu `<ul>` alebo `<ol>` — ich priamym rodičom je element
> `<div class="flex">`.
>
> Element `<li>` je bez nadradeného elementu zoznamu neplatný a asistenčné technológie ho
> nevyhodnotia ako položku zoznamu. Používatelia čítačov obrazovky preto nedostávajú informáciu
> o tom, že navigačné položky tvoria jednu súvisiacu skupinu, ani o ich počte. Vzťah medzi
> jednotlivými položkami, ktorý je vidiacim používateľom sprostredkovaný vizuálne, tak nie je
> možné programovo odvodiť.
>
> Pre splnenie kritéria úspešnosti je potrebné položky navigácie vnoriť do nadradeného elementu
> zoznamu — **`<ul>`** pre neusporiadaný zoznam alebo **`<ol>`** pre usporiadaný zoznam, ak na
> poradí položiek záleží. Element `<li>` môže byť priamym potomkom výlučne elementov `<ul>`,
> `<ol>` alebo `<menu>`. Vizuálne rozloženie pomocou CSS (napríklad `display: flex`) je možné
> zachovať aplikovaním príslušných štýlov priamo na element zoznamu.
>
> Aktuálne zvolená položka je v zdrojovom kóde označená iba triedou `class="current"`, ktorá má
> výlučne vizuálny účinok. Aktuálnu položku je preto potrebné programovo označiť aj pomocou
> atribútu **`aria-current="page"`** — čo sa zároveň dotýka kritéria úspešnosti 4.1.2 Názov,
> rola, hodnota.

## 7. Triedy zistení (`class` v hlavičke návrhu)

| Trieda | Kedy | Ako sa píše |
|---|---|---|
| `failure` | porušenie kritéria úspešnosti alebo požiadavky EN 301 549 v rozsahu úrovne zo zadania | štruktúra podľa tohto dokumentu |
| `best-practice` | odporúčanie nad rámec úrovne AA (súbor AAA zo zadania: 2.4.9, 2.4.10, 2.4.13, 3.3.6, 2.2.6, 2.3.3) alebo pravidlo domu | riadok **Kritérium** uvádza „odporúčanie nad rámec úrovne AA“ (príp. kritérium AAA); text formuluje odporúčanie („Odporúčame …“), nikdy ako porušenie |
| `functional` | funkčná chyba bez porušenia kritéria (nefunkčný odkaz, preklep, chybný preklad, chyba servera) | rovnaká štruktúra; riadok **Kritérium**: „bez porušenia kritéria úspešnosti — funkčná chyba“, v dopade, koho a ako zasahuje |
| `other-legal` | zistenie z inej právnej oblasti (súhlas s cookies, GDPR) | rovnaká štruktúra; uvedie oblasť, nehodnotí právne dôsledky |

Ktoré triedy sa kam publikujú, určuje `publish_classes` v zadaní (`audit.yaml`).

**Voliteľná oprava (`remark: optional`).** Niektoré zistenia sú v podstate dobrou praxou, ale dom ich vykazuje ako
`failure` — napríklad navigácia alebo skupina odkazov, ktorá nie je označená ako zoznam (1.3.1). Takýto návrh má
v hlavičke `remark: optional` a text za riadkom „Závažnosť: …“ v časti *Dopad* doplní vetu
**„Oprava je voliteľná, ale dôrazne odporúčaná.“** Závažnosť je spravidla *nízka*.

**Escape nezatvára modálne okno** je podľa pravidla domu `best-practice`, závažnosť nízka: ak sa z okna dá odísť klávesnicou — zatváracím tlačidlom alebo voľbou, ktorú možno
zamerať klávesom Tab a aktivovať klávesom Enter —, pasca klávesnice nevzniká a kritérium 2.1.2 je splnené, aj keď okno
drží zameranie. Odporúčanie sa opiera o vzor dialógového okna ARIA APG a text uvedie, že kritérium splnené je. Okno bez
zatváracieho tlačidla, ktoré vyžaduje voľbu (napr. súhlas s cookies), Escape zatvárať nemusí — zistenie sa nepíše.
`failure` 2.1.2 je iba okno, z ktorého sa klávesnicou odísť nedá vôbec (overiť zatváracie tlačidlo aj voľby klávesmi
Tab a Enter); obsah zobrazený pri umiestnení kurzora alebo zameraní, ktorý nemožno zrušiť bez presunu kurzora alebo
zamerania, je `failure` 1.4.13.

### Rozhodnutia domu z auditov (záväzné pre klasifikáciu a závažnosť)

Platia aj pre anglický výstup.

| Situácia | Trieda a kritérium | Závažnosť |
|---|---|---|
| Viacjazyčné sídlo so skrytým alebo chýbajúcim prepínačom jazyka | `functional` | vysoká |
| Vizuálna informácia sa neprenáša — napr. farebná legenda s prázdnymi štvorčekmi bez textovej alternatívy (aj keď každá položka uvádza stav aj textom) | `failure`, 1.1.1 | stredná |
| Usporiadaný obsah (viditeľne očíslované kroky) označený ako nečíslovaný zoznam `<ul>` | `failure`, 1.3.1 — nikdy `remark: optional` | nízka až stredná |
| Viditeľné čísla krokov skryté pred asistenčnými technológiami (`aria-hidden`, zoznam bez vykreslených značiek) — v strome prístupnosti ostane nečíslovaný zoznam | `failure`, 1.1.1 + 1.3.1 | vysoká |
| Rovnaké skupiny kariet kódované na rôznych stránkach rôzne (`article` / `div` / `section`, raz zoznam, raz nie) | `failure`, 1.3.1, `remark: optional` — samostatné zistenie, oddelené od problému usporiadaného zoznamu | nízka |
| Neoznačkovaný (netagovaný) PDF — chýba `/StructTreeRoot`, `/MarkInfo /Marked` nie je `true` alebo žiadna strana nemá označkovaný obsah (a11y-nvda `pdf_gate.py`, `pdfcheck.py`) — rozhodnutie z 2026-10-06 | `failure` automaticky: 1.3.1 a ďalšie kritériá, ktoré zistí kontrola dokumentu (1.3.2, 3.1.1 …); **netestuje sa čítačom obrazovky** | vysoká |
| Nefunkčný odkaz na dokument (PDF, DOC/DOCX, RTF, ODT, XLS/XLSX, PPT/PPTX …) — rozhodnutie z 2026-10-09; a11y-audit `links.py` ho označí `broken-document` | `functional` | vyššia ako pri nefunkčnom odkaze na stránku (návrh `links.py`: vysoká) |
| Chýbajúce médium, ktoré stránka zobrazuje — obrázok, video, zvuk, vložený rámec (iframe, YouTube) — bez ohľadu na to, odkiaľ sa načítava (S3, CloudFront, YouTube …); rozhodnutie z 2026-10-09; a11y-audit `links.py` ho označí `broken-media` / `broken-frame` | `functional` | vysoká |
| Chýbajúca stopa titulkov (`<track kind="captions">` vráti chybu, aj 403 zo S3) — a11y-audit `links.py` `broken-track` | `failure`, 1.2.2 | vysoká |

Neoznačkovaný PDF sa čítačom obrazovky netestuje vôbec — zistenie vychádza z vlastností dokumentu, ako ho dodal
prevádzkovateľ. Príprava dokumentu Acrobatom („Prepare document for screen reader“: odvodené alebo AI značkovanie,
lokálne alebo v cloude Adobe) nie je náprava: nie je spoľahlivá a jej výsledok nie je opakovateľný, preto závažnosť
nikdy neznižuje. Ak sa toto dialógové okno objaví pri označkovanom PDF, cituje sa z prepisu NVDA ako dôkaz; to, čo
čítač obrazovky prečíta po *Continue*, je len kontext s označením „pripravené Acrobatom, neopakovateľné“.

**Doplnené zistenia — značka (M).** Zistenie, ktoré doplnil používateľ po prvom spracovaní (prehliadol ho nástroj aj
prvý návrh), alebo zistenie, ktoré sa na jeho podnet podstatne zmenilo, má na konci názvu ` (M)`:
`1.3.1 Kroky nákupu sú nečíslovaný zoznam (M)`. Značka zostáva aj po oprave; slúži na prehľad chýb nástrojov
(`notes/skill-notes.md`, „miss review“).

**Krížové odkazy** `[[kľúč|popis]]` sa po vytvorení cieľového to-do zobrazia ako odkaz naň (Basecamp) — postup v
`new-audit.md`, krok 7.
