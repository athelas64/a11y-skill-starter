# Components and steps for planned NVDA runs

The planner picks from this catalogue every component the site has (the a11y-audit harness data tells: `struct.json`
landmarks/headings/fields, `patterns.json` eyebrow inventory, lists, legends, media, `interact.json` disclosures and
dialogs) and writes the steps into `nvda/scenario.yaml`. Keys only from `references/nvda/audit-keys.md` /
`keyCommands.md`; browser keys (`control+l`, `control+plus`, `alt+leftArrow`) are the browser's own. "Record" =
exact quote with the transcript line. Items marked **mandatory** are planned wherever the component exists
(user, 2026-10-06).

## 1. Page entry, title and language — mandatory

After load: `NVDA+t`; the first utterances. With the audit configuration (eSpeak NG, *Report language changes*)
every switch away from Slovak is spoken and marked `‹xx›`. Record:
- inappropriate switches — text in one language marked as another (Slovak text under `lang="en"`);
- missing switches — foreign text without `lang` (3.1.2): read with the Slovak voice, no mark;
- invalid codes — `cz`, `ua` → „… (not supported)“;
- the language switcher's own items (`lang` on each language name).
Say-all is bounded by content: `NVDA+downArrow`, then stop with `--until "<last sentence of the block>"` or `control`.

## 2. Skip link — mandatory, both directions

- forward: `control+home` — the caret lands on the first element; when that is the skip link, NVDA announces it here
  and the next `tab` already goes to the stop after it. Record the
  `control+home` announcement, then `tab` for the second stop; „first Tab stop“ itself is settled keyboard-only
  (protocol → *Unattended runs*);
- **reverse**: `tab` to the first control after the skip link, `shift+tab` back onto the skip link (record), then
  `shift+tab` once more (record where focus goes: address bar, nothing, or a page element);
- activation: `enter`, then `NVDA+tab` — focus/caret must be inside the main content; repeat after
  `alt+leftArrow` (back) and on a second page.

## 3. Landmarks and headings — mandatory

`d` through all landmarks (names, duplicates, non-standard names such as „Drobková navigácia“); `h` with
`--repeat 80` until „no next heading“ — record the count and every level; `1`–`6` where levels matter. Compare with
the visual structure the planner lists (e.g. FAQ questions at the same level as their category).

## 4. Eyebrows (short labels above headings) — mandatory where present

The planner lists each eyebrow/heading pair (`patterns.json` `eyebrow-inventory`) and marks it *informative*
(„Vyžaduje súhlas“, „Kategória“, „Real-time“) or *decorative* („O službe“, „Postup“). Steps: `h` to the heading,
`upArrow` (line before), `downArrow` back. Record order and wording. Informative eyebrows must be announced and
reachable from heading navigation (or be part of the heading); decorative ones should not add noise.

## 5. Navigation and menus — desktop — mandatory

`tab` through the header; the current page („current page“); every menu or disclosure button: state before,
`enter` / `space`, state after (`NVDA+tab`), `tab` / arrows inside. **Menu in menu**: open the submenu, go in,
`escape` — the innermost menu closes and focus returns to its own toggle; `escape` again; `tab` out of an open menu
(does it close, where is focus). Record every state and focus position.

## 6. The same in responsive mode — mandatory

Narrow layout: `launch … --window-size 400,900` (precise), or zoom with `nvda_drive.py zoom N` — the steps differ per browser (Chrome: 5 steps = 200 %, 8 steps = 400 %, i.e. ≈ 320 CSS px in a 1280 px window; Firefox, checked 19. 11. 2026: 10 % steps up to 200 %, then 20 % — 10 steps = 200 %, 15 steps = 300 %; it drops fast presses, so in a scenario step give zoom keys `wait: 1.1`, and check the result in a screenshot). The key is `control+numpadplus` (alias `control+plus`).
Hamburger: name vs visible label (2.5.3), state, nested menus, `escape`, focus return; sticky bars over the focused
element (screenshot: a fixed bar can hide focused links).

## 7. Collapsible content — mandatory

Accordions, disclosures, „show more“, tabs: name and state before / after (`collapsed` / `expanded` / `selected`),
name changes („Otvoriť“ → „Zatvoriť“), the revealed content reachable right after the control (`downArrow`),
„open all“, the state after reload (some accordions remember it), icon texts spoken or not („add“ / „remove“).

## 8. Dialogs and banners

Cookie banner, modals: announcement on open (role, name, description), focus (`NVDA+tab`), the whole `tab` cycle
to its end (record every stop), `escape`, focus return and what
NVDA re-reads; toggles with their states.

## 9. Frames and embedded objects — mandatory where present

`m` to every frame (title announced); **in and out**: `tab` into the frame, through its controls and out past the
last one, `shift+tab` back in and out again; `downArrow` across the frame boundary in browse mode; nested frames.
`o` to embedded objects (players, applications), `NVDA+control+space` to leave one; record control names and states.

## 10. Forms, autocomplete and autofill — mandatory where present

- `f` / `e` through the fields: label, role, required, invalid, description; focus mode (`NVDA+space`) in the field.
- **Leaving a field with an error**: type a wrong value, `tab` out, record whether the error is spoken **once** and
  where (with the field left, or after the next field's name); `shift+tab` back: „invalid entry“ + the reason. Chrome
  + NVDA read it twice when `aria-invalid` / the description changed while the field still had the focus.
- **Autocomplete widgets** (combobox, `aria-autocomplete`) — judge the communication as complete, not only present
  (an audited combobox said „3 položky“ and passed two runs, but a sighted user sees the three
  items and the highlighted one). Steps and what to record:
  - arrival both ways: `e`/`f` in browse mode **and** `tab` in focus mode — role, „has auto complete“, and whether
    anything says how to use it (type / arrows / Enter);
  - type two or three letters, wait without keys (`--wait 6`): is the count spoken, **are the suggestions spoken** (at
    least the first), and **which one is selected or active**? A count alone is incomplete — the user must arrow
    into the list blind to learn what it holds; record it as a finding (status message 4.1.3, best practice for the
    pattern) with the quote;
  - the same item twice (Chrome announces an option the moment it becomes `aria-selected`, even without
    `aria-activedescendant`, and then a live region may name it again) — record both lines;
  - type another letter while it is still reading: does the new result replace the old reading, or do stale counts
    queue up;
  - `downArrow` (the next option, „n of m“), `enter` (which value is committed), `escape`, `tab` out (does it commit
    anything); in a free-text combobox, `enter` on the user's own text must not replace it with a suggestion.
- **Browser autofill** in fields about the user (name, e-mail, phone, address) with the test persona
  (a11y-audit `assets/persona.json`, temporary profile): `downArrow` in the empty field — is the suggestion popup
  and its items announced; choose one and record the filled value.
- Never submit on a read-only target; client-side errors only.

## 11. Status messages and live regions

`NVDA+5` on (report dynamic content changes); trigger the update; record the speech with no focus move.

**Search and filter fields — mandatory where present** (an audited search filtered the page
silently). Type a query that finds several items, then one that finds nothing; wait without keys. Record: is the
number of results (and „no results“) spoken, once, after typing stops; is there a way from the field to the results
(Enter, a skip link, a results heading or region) and what NVDA reads on arrival; how many `tab` stops lie between
the field and the first result. A filter that changes the page without any announcement is a finding (4.1.3); results
reachable only by tabbing through the whole header and navigation are worth reporting (2.4.x, usability).

## 12. Tables

`t`; `control+alt+arrows`; are column and row headers announced (one audited table said only „column 2“).

## 13. Media

`o` to the player; control names and states; a captions control; after activating an overlay play button
`shift+tab` back into the player; record errors verbatim („cause not determined by this run“).

## 14. Documents

PDFs in Acrobat (paired session until the driver supports Acrobat) and in the browser viewer: `NVDA+t`, `h`, `t`,
`g`, language; record the window title (file name vs document title). Start NVDA before Acrobat and open the
document after it.

**Gate first (house rule, 2026-10-06): `python <skill>/scripts/pdf_gate.py FILE.pdf …` before planning any PDF.**
An untagged PDF never gets a scenario: it is an automatic failure (1.3.1 plus what the document check finds),
severity high, written from `pdfcheck.py` / veraPDF — the planner lists it under "not tested with NVDA, untagged".
Only tagged PDFs are tested. If Acrobat still shows „Prepare document for screen reader“ for a tagged PDF, quote
the dialog verbatim as evidence; what NVDA reads after *Continue* is Acrobat's inferred or AI preparation — not
reliable, not repeatable, context only, labelled „Acrobat-prepared, not repeatable“. Cloud auto-tagging stays on and
is recorded when it happens (protocol → *PDFs in Acrobat*).

## Second browser — when it is worth it (house rule 12. 11. 2026)

Chrome is primary: it runs every scenario (it is by far the most used browser, and Chrome for Testing is the
harness's browser too, so speech and DOM evidence come from the same engine). A second browser (Firefox) costs a
whole run; mark a scenario `second_browser: {run: true, benefit: "…"}` only when one of these applies, and say which:

- **mappings that differ between Chromium and Gecko**: select / combobox / listbox behaviour (opened list, commit,
  `change` per arrow), radio and checkbox groups, tables with spanned or multi-row headers, `aria-*` edge cases
  (`aria-owns`, `aria-activedescendant`, `aria-describedby` on non-form elements), elements without a role that act
  as controls (`<a>` without `href`, `div` with `onclick`) — NVDA may announce them differently;
- **new browsing contexts and focus**: popups and new windows/tabs, focus after a full reload or after AJAX, iframes
  in and out, dialogs;
- **language switching** when the site mixes languages or marks them wrongly (eSpeak voices per `lang`);
- **a Chrome result that contradicts the DOM or the harness** (the verdict would rest on one engine's quirk);
- **the severity depends on whether any route works** (a control unusable in Chrome but perhaps usable in Firefox);
- the brief's instructions or the user ask for both browsers in full — then every scenario gets `run: true`.

Not worth it: headings, landmarks, page titles, plain links and buttons with a text name, text that is simply read
— these are engine-independent in practice. The verifier reports per second-browser scenario whether it changed a
verdict; if a whole audit shows none, say so in REPORT.md (an earlier audit, 12. 11. 2026: 18 scenarios in both browsers, no
verdict changed; the differences were wording, table sizes and window names).
