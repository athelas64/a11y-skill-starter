# Evidence, redaction and hand-over

## Screenshots that prove the finding

- One folder per finding key: `shots/<key>/1-<what>.png`, `2-…` — the order is the order in the finding.
- Mark the offending element **at capture time** with `shots_lib.mark`: a two-colour ring (3 px white inside, 3 px
  black outside, 2 px from the element), drawn as an overlay so the element's own outline and shadows — focus
  rings — stay as they are. The marker must be visible on any background (it is a graphic with meaning, 1.4.11):
  one colour cannot guarantee that (red `#d00000` fell to about 1.3 : 1 on a blue panel), two can — for every
  background the better of white and black keeps at least 4.58 : 1. Other pairs via `A11Y_MARK_COLORS`; a pair
  that guarantees less than 3 : 1 is refused. If you call `page.screenshot` yourself, run `syncMarks(page)` first
  (`shotAround` does it); `unmark(page)` removes the marks between shots.
- Crop around the element with context (`shotAround`), or take the full viewport when the point is the page state.
- Alt text for published images names the marker by what it is: „… je označené bielo-čiernym rámikom“.
- For state comparisons take a pair: normal vs forced colours, unfocused vs focused, before vs after.
- Scroll the target into view before clipping or using the mouse — off-screen targets give wrong shots silently.
- Wait for canvases (pdf.js previews) to render; check the session matches the claim (logged-in sidebar vs
  anonymous).
- Review all images in a contact sheet before writing the finding text: `a11y sheet.cjs sheet.png 640 a.png b.png …`
  then look at it.

## Personal data and public outputs

Screenshots of a logged-in test account show its e-mail and name. For anything public (GitHub issues of a public
repo) capture a second set with redaction at render time:

```
A11Y_PUBLIC=1 A11Y_REDACT='jan\.novak@example\.com|jan\.novak|Ján Novák' a11y scripts/shots.cjs
```

`lib/redact.js` is injected into every frame and blurs matching text, input values and placeholders as they
appear; output goes to `shots-public/` with the same file names. Images that are not DOM (PDF renders, external
PNGs) are blurred with PIL (`ImageFilter.GaussianBlur` on the located box — PyMuPDF `search_for` gives the box in a
PDF). Originals stay in `shots/` for private outputs. Ask the user before publishing anything personal.

Captures hold typed secrets: Playwright's aria snapshot prints a password textbox's value in clear, and apps that
mirror the value into the attribute (React-style controlled inputs) put it into `dom.html` and every outerHTML
snippet. Since 2026-10-24 the harness and `explore.cjs` replace the values of `input[type=password]` fields and of
`A11Y_SECRET_*` variables with `[password]` in everything they write or print (`tests/fixtures/password-value.html`).
Ad-hoc probes do not inherit this — a probe that dumps `page.content()`, an accessibility tree or a CDP snapshot
masks `input[type=password]` values by selector and the known secrets before writing, because captures of a signed-in page can hold the password of the test
account. Before anything leaves the audit folder, grep the secret over `reports/`.

## Measurements

Quote measured values only: contrast via a11y-review's `scripts/contrast.py` (`'#D1D5DC' '#FFFFFF'` → `1,47 : 1`),
computed colours from the harness (the canvas conversion handles `oklch()`), sizes from bounding boxes, durations
from timed waits. Keep the raw logs in `reports/`.

## Hand-over to a11y-review

- `drafts/NN-key.md` per finding (frontmatter `key`, `group`, `severity`, `title`, `url`/`scope`, `shots`), body per
  the house finding structure; cross-references `[[key|label]]`.
- `reports/` stays — `check_quotes.py` verifies quoted interface texts against `aria.yml`/`dom.html` there.
- A list of what was **not** tested and why, and of functional bugs, for the list description.
- The test data created on the target, for cleanup.
