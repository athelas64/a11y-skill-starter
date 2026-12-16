# Harness checks — what they cover and how to judge them

Engine output is a list of candidates. Each needs a human decision; this file collects the decision rules that
held up in practice.

## Engines

| Check | Criteria | Notes / false positives |
|---|---|---|
| axe (`axe.json`) | WCAG 2.0–2.2 A/AA + best practice | `color-contrast` "incomplete" on semi-transparent backgrounds — measure by hand. `region` floods when `<main>` is missing — one finding, not forty. `heading-order` counts hidden footer headings too. axe can crash the renderer on heavy iframes → `--no-frames`. |
| HTML_CodeSniffer (`htmlcs.json`) | WCAG2AA errors | Good second opinion on names (H91), labels (F68), forms without submit (H32 → check for `onchange` submits, 3.2.2), duplicate ids (F77 → do labels/ARIA reference them?). Empty links inside `display:none` containers are not reachable — not a finding. |
| IBM Equal Access (`ibm.json`) | WCAG_2_2 | Adds `label_name_visible` (2.5.3), `aria_*_label_unique`, `input_checkboxes_grouped`, `label_ref_valid` (label for= pointing nowhere), `svg_graphics_labelled`. "Potential" items are prompts. It can hang on some iframes — the harness gives it 90 s. |
| html-validate / Nu (`validate.py`) | structure | Only the a11y-relevant part counts: nesting (li/dt/dd, interactive in interactive), text-less buttons, heading levels, unique landmarks. |

## Harness checks the engines do not do

- **kbd** — every Tab stop with a screenshot; `noVisibleChange` = pixel-identical focused vs blurred (2.4.7).
  When the element itself shows no change (typical for visually hidden inputs — sr-only radios, checkboxes, file
  inputs), the harness diffs up to three visible wrappers (label, parents) and records `wrapper.visibleOnWrapper`;
  `noVisibleChange` in the summary counts only stops where neither the element nor a wrapper changed. **Such a stop
  is a 2.4.7 candidate, not a false positive** (a file input in a dashed drop zone with hover styles only)
  was exactly that. Confirm on the stop's screenshot and the wrapper shot (`NNN-w0.png`); dismiss only when a change
  is visible outside the three wrappers (rare). Transitions are switched off during the walk.
  `obscured` ≥ 50 % → 2.4.11 candidate (sticky headers, overlays). `end` = body/cycled is normal; `TRAP?` needs a
  manual check (2.1.2).
- **hover** — axe contrast in a forced `:hover` state (CDP), after waiting for transitions. Classic failure: hover
  colours *lighter* than the rest state (Tailwind `hover:bg-blue-500` on a `bg-blue-600` button).
- **borders** — 1.4.11 boundary of every text field, select, textarea and custom checkbox/radio indicator vs the
  background behind it (any colour syntax, computed via canvas). Focus is blurred first: an autofocused field shows
  its focus colour and hides the resting state. A field passes if its border OR its background reaches 3 : 1.
  Native checkboxes/radios drawn by the browser are not measured — judge them visually.
- **forcedstates** — pairs a stateful element with a stateless peer (current page in a `<nav>` — by `aria-current`
  or, if missing, by a link to the current path; checked radio/checkbox labels; selected tabs/options) and compares
  what can render in forced colours (borders, outlines, text weight/decoration, media; background-only tints and
  dots do not survive). `INDICATOR LOST in forced colours` → EN 301 549 11.7 finding (with screenshots in both
  modes). `no visual state indicator in either mode` → check 1.4.1/4.1.2 (e.g. a sign-in link that is the current
  page but never styled as such).
- **target** — 2.5.8 with the spec's rule (24 px circle free of other targets; inline links in sentences exempt).
- **reflow** — 320 × 640 CSS px: page-level horizontal scroll and the outermost offenders. Typical: long `<code>`
  strings, fixed-width tables, nav bars made "scrollable" with a hidden scrollbar.
- **spacing** — 1.4.12 override; reports elements that start clipping. Truncation (`truncate`) of non-essential
  text is not automatically a failure — is the full text available elsewhere?
- **textzoom** — root font-size 200 % at desktop width. Informative only: 1.4.4 is met when browser zoom to 200 %
  works without loss (technique G142); overlaps that appear only with text-only zoom are recommendations, unless
  the 640 px (= 200 % zoom) layout also loses content.
- **forced** — full-page screenshot in forced colours for visual review (icons as background images, invisible
  focus, missing borders).
- **csp** — one extra load per state **without** bypassing the site's Content-Security-Policy (all other checks
  bypass it so the engines can inject their scripts): `csp.json` lists `securitypolicyviolation` events and console
  CSP errors; `summary.cspViolations`. A blocked media file, script, font or frame is blocked for every user — a
  functional finding at least, and the reason a component "works in the harness but not for people".
- **botHiddenBanner** (summary) — a consent library hides its banner from automated browsers (vanilla-cookieconsent
  `hideFromBots`, default true): the ordinary states show the page after a choice. Add a state `{banner: true}` to
  test the banner; the cookie interaction unmasks `navigator.webdriver` by itself.
- **browser** (summary) — browser, version, headed or headless, and the user agent the site received
  (`lib/browsers.cjs`). Before judging any state, check that it rendered the page and not a refusal: an audited app
  answered `HeadlessChrome` with 403 and showed only an error alert, which the engines then graded. The default
  identity is a normal window's user agent; `--headed` runs the real browser.
- **console** (summary) — `Failed to load resource: net::ERR_FAILED` lines are often the harness's own doing: the
  interact check aborts every non-GET request from each fresh load, and overlay scripts are aborted too (`summary.overlaysBlocked`). Reproduce a load
  without blocking before calling a failed request a defect.
- **struct** — per page: title, lang, landmarks, headings, link/button names, fields with label/autocomplete,
  images, live regions, mouse-only click handlers (Alpine `@click` / Stimulus `click->` on non-focusable elements),
  pointer-cursor elements that are not focusable.

## Pattern heuristics (`patterns.json`, `aggregate.py patterns`)

Candidates with a class and a criterion; each is verified on the page before it becomes a finding. Proven on the
fixture suite (`tests/`), where every pattern reproduces an issue an audit once missed.

| Check | Criterion / class | How to judge |
|---|---|---|
| `nav-not-list`, `link-group-not-list`, `list-wraps-list` | 1.3.1, failure + remark *optional* | Navigation links not in `<ul>/<li>`; ≥ 3 sibling links in header/footer outside a list; a list item that only wraps another list (two groups nested as one). Reported with „Oprava je voliteľná, ale dôrazne odporúčaná.“ |
| `numbered-not-list` | 1.3.1 failure; **1.1.1 + 1.3.1, high** when the numbers are `aria-hidden` | ≥ 3 consecutively numbered blocks (1, 2, 3 / 01, 02 / Krok 1) without `<ol>`. Check the numbers are a real sequence the user follows, not prices or dates. House rule 2026-10-06: visible numbers hidden from AT are a high-severity failure. |
| `ordered-markers-hidden` | **1.1.1 + 1.3.1, high** (house rule) | an `<ol>`/`<ul>` without rendered markers (`list-style: none`, items `display: flex`) whose visible numbers are `aria-hidden` — the accessibility tree is the same as an unordered list. Confirm in the tree (`explore.cjs`): no numbers at all. An `<ol>` that shows its markers is fine. |
| `ordered-as-unordered` | 1.3.1, low–medium, never optional (house rule) | a `<ul>` whose items are visibly numbered 1, 2, 3 — ordered content as an unordered list. |
| `card-group-not-list` | 1.3.1 failure + remark *optional* | ≥ 3 parallel cards with headings in a grid/flex row, not a list; `variant` (article / div / section) — `aggregate.py patterns` prints the variants across pages: one finding for the inconsistent coding. Step blocks are reported separately (the ordered-list rules above). |
| `legend-swatch-hidden` | **1.1.1, medium** (house rule) | a colour legend whose swatches are empty boxes without a text alternative — the colour key is not conveyed, even when every item also states its status in text. |
| `status-label-outside-heading` | best-practice | a short status label beside a card heading, not part of it (heading navigation misses it). |
| `eyebrow-inventory` | info → NVDA planner | short uppercase labels above headings; the planner decides which carry information (a11y-nvda `references/scenarios.md` § 4). |
| `landmark-label-terms` | functional (terminology) | a landmark named with a non-standard term („Drobková navigácia“ → „Omrvinková navigácia“, ID-SK); more terms in `data/terminology.sk.json` (checked by `spelling.py`). |
| `link-purpose`, `button-purpose` | 2.4.4 (links) / 2.4.6 (buttons) failure | Same name, different targets, and no programmatic context (list item, table cell, sentence). Names extended with hidden context („Zobraziť : zmluva.pdf“) are skipped. Duplicates caused only by identical data (five documents with the same file name) are not a finding. |
| `link-purpose-only` | 2.4.9 best-practice | Same names but the context is programmatic — recommend distinct names. |
| `focusable-no-role`, `aria-disabled-non-widget` | 4.1.2 failure | A Tab stop with no widget role (e.g. `<label tabindex="0" aria-disabled>` around a disabled radio); `aria-disabled` on a non-widget. |
| `name-from-title-only` | 2.4.4 failure | Image/SVG-only link or button named only by `title`. |
| `link-to-nowhere` | functional | `href="#"`/`javascript:` with no handler in the markup — activate it to confirm. |
| `link-as-button`, `button-as-link` | 4.1.2 failure | A link that POSTs/DELETEs (`data-turbo-method`, `data-method`, `href="#"` + script) or a button that navigates. |
| `current-no-aria-current`, `current-colour-only` | 1.3.1; 4.1.2 / 1.4.1 failure | Link to the current page without `aria-current`; the current item differs from its peers only by colour. In-page `#anchor` links are ignored. |
| `asterisk-unexplained` / `asterisk-explained-after` | 3.3.2 failure / best-practice (house rule) | Labels ending in „*“ with no explanation on the page / explained only after the first marked field. |
| `password-rules-hidden`, `password-paste-blocked`, `password-autocomplete` | 3.3.2 / 3.3.8 / 1.3.5 | Constraints (pattern, minlength) with no rule text before the field; `onpaste` blocking; missing current-/new-password. |
| `autocomplete-missing`, `autocomplete-invalid` | 1.3.5 failure | Fields about the user (by type, label or name, whole words) without a valid token. Not for search, filters, sort selects. |
| `autofill.cjs`: `inferred` / `off` | 1.3.5 failure candidate | Chrome recognised personal data (its type is in the output) but the page declared no purpose: Chrome guessed, other agents and AT get nothing. A failure only if the field asks for information **about the user** with a purpose in WCAG section 7 — a recipient's or a colleague's e-mail, a search box or an invitation code is not. `off` is not an exemption. Evidence: the `_autofill.json` row (Chrome type + strategy). |
| `autofill.cjs`: `ignored` / `unfilled` | judge | `ignored`: a token is there but Chrome guessed anyway — on plain http Chrome disables card autofill (re-run on https); otherwise check the token's validity and the form structure. `unfilled`: the token has no persona value (`nickname`, `bday-*` …) or Chrome does not support it — not a finding by itself. |
| `overlay` | best-practice | Overlay script or widget detected — report as bad practice and repeat the audit with it blocked. |
| `lang-part-english` | 3.1.2 failure | Short English UI text on a page in another language without `lang`. A heuristic: confirm each hit (proper names and product names are exempt). The browser's own file-input label is not the site's text. |
| `skip-link-target-missing` | 2.4.1 failure | The first Tab stop is a skip link whose target id does not exist. |
| `media-no-captions`, `media-no-description`, `media-no-transcript` | 1.2.2 / 1.2.3; 1.2.5 / 1.2.1 failure | Video without a captions track, without audio description or a transcript after it; audio without a transcript. Verify: speech present? captions burnt in or offered by the player? Run `media_check.py`: a missing or silent audio track (max < −60 dB) makes the video **video-only** — then 1.2.1 applies, not 1.2.2. |
| `media-autoplay-sound`, `media-no-controls` | 1.4.2 / 2.1.1; 4.1.2 | Sound starts on load; media without native controls (test the custom player). |
| `moving-content`, `infinite-animation` | 2.2.2 failure | Carousels and endless CSS animations (spinners excluded) — pause/stop/hide needed. `media-inventory` lists every item; `aggregate.py media` says whether the media clauses apply. |
| `multiple-ways-info`, `nav-inventory` | 2.4.5, 3.2.3 info | Search and sitemap presence; navigation per page — compare with `aggregate.py nav` (variants, missing items). |

## Scripted interactions (`interact.json`, `aggregate.py interact`)

Run with every non-GET request aborted; buttons whose name sounds destructive even without a request (delete, send,
sign, pay, save, log out, download, share) are never clicked; each candidate starts from a fresh load.
`--interact-max N` caps the buttons per state, `--interact-skip disclosures,skiplink,cookie,keys` drops parts.

| Check | Criterion / class | What happened |
|---|---|---|
| `disclosure-no-expanded`, `disclosure-expanded-stale`, `disclosure-controls-missing` | 4.1.2 failure | Activating a button shows/hides content and `aria-expanded` is missing or does not change; `aria-controls` points nowhere. |
| `toggle-not-keyboard` | 2.1.1 failure | A mouse click opens/closes content, Enter on the focused control does nothing. |
| `escape-focus-lost`, `escape-focus-elsewhere` | 2.4.3 failure | Escape inside a popup closes it but focus drops to `<body>` or lands elsewhere. |
| `popup-escape-not-closing` | best-practice | Escape does not close a non-modal menu/popup. |
| `dialog-no-role`, `dialog-no-name`, `dialog-not-modal`, `dialog-focus-not-moved`, `dialog-focus-escapes`, `dialog-focus-not-returned` | 4.1.2 / 2.4.3 failure | The opened layer is not a named modal dialog, focus does not move in, Tab leaves it, focus does not return. |
| `dialog-escape-not-closing` | best-practice (house rule since 2026-11-23) | Escape does not close a modal. Not 2.1.2 when a close button or a choice leaves the dialog with Tab + Enter (verify it); a 2.1.2 failure only when no keyboard route leaves it. A dialog without a close button that asks for a choice (cookie consent) needs no finding. |
| `skip-link-no-focus`, `skip-link-unreliable`, `skip-link-invisible` | 2.4.1 / 2.4.7 failure | Enter on the skip link does not move focus into the target; fails on repeated use or after back-navigation (client-side routers); invisible when focused. |
| `cookie-not-keyboard`, `cookie-focus-lost`, `cookie-late-in-focus-order` | 2.1.1 / 2.4.3 failure, best-practice | Banner unreachable by Tab within 60 stops; focus lost when it closes; reached only after many stops. |
| `cookie-not-dismissable`, `cookie-choice-not-remembered` | functional | The choice does not close the banner / is not stored. |
| `cookies-before-consent`, `cookie-reject-ignored`, `cookie-no-reject` | other-legal | Tracking cookies before a choice or after reject; no reject option on the first layer. Not an accessibility failure — reported in its own class. |
| `key-handlers` | 2.1.4 info | Document-level key listeners exist — test single-key shortcuts by hand. |

## Coverage and code checks (`coverage.py`, `codecheck.py`)

- **coverage.py** fingerprints every Rails template by text unique to it (translation strings and literal text) and
  by REST naming of the captured URLs. *NOT RENDERED* = no state showed it: add a state, or record why it is out of
  scope (admin, error pages you cannot trigger, e-mail templates — test those as e-mails). *Seen in one role only*
  on a template that branches on the user = test the other role. Run it against the commit that was tested; a
  template whose text is mostly inside JSON attributes (widgets) or behind conditions may show as not rendered —
  check the page before adding a state.
- **codecheck.py** hits are candidates with file:line, confirmed on a page before writing up. `outline-removed` is a
  review prompt (a wrapper may draw the indicator); `outline-style-cancelled` is the Tailwind 4 trap behind a missing focus ring;
  `autofocus` and `native-alert` are prompts, not findings.

## Decision rules that recur

- **One finding per defect pattern**, listing every place it occurs (e.g. one `lang` finding for the whole site),
  but separate findings when the fix differs (component A vs component B) or the affected group differs.
- **Severity** follows the house scale (a11y-review `finding-structure.md`): *kritická* only when a user group
  cannot complete the task by any route; if a default path still works (e.g. stamp can be placed only at its default
  position), it is *vysoká*.
- **Don't duplicate** issues already reported by others — but **test those areas anyway**: record "covered by #N"
  with your own evidence, and note where your verification extends or limits them. At the end of the audit compare
  the other auditor's list with yours (miss review) and note every miss in the audit's `notes/skill-notes.md`; that
  is how the patterns above were found.
- **Every candidate keeps its class** (failure, best-practice, functional, other-legal) — functional and other-legal
  ones become drafts too, not list-description notes.
- **Re-run after fixes** with the same states files; the summary JSON per state makes before/after comparison easy.
