# Mode C — mirror findings to GitHub issues

Use when the findings (already built for Basecamp, Mode A/B) should also become issues in the product's GitHub
repository.

## Decide with the user first (each changes what gets written)

- **Account:** `gh auth status` shows who issues will be created as — confirm it is the user's account. Note its
  permissions (`gh api repos/<repo> --jq .permissions`): labels and sub-issues need triage/write.
- **Title convention:** look at existing issues of the repo. Used so far: `(Claude) <finding summary>` — the
  Basecamp title without criterion numbers (the criterion is the first line of the body); an `Accessibility:`
  prefix becomes redundant once issues are sub-issues of an accessibility thread and carry the label.
- **Grouping:** sub-issues of a parent "Accessibility thread" issue (a sub-issue is an ordinary issue — own number,
  comments, labels — linked to one parent; up to 100 per parent) and/or a label (`accessibility`). A label is what
  shows in the flat issue list, notifications and filters; the parent link alone does not.
- **Other people's issues:** attaching them to the thread, labelling them or editing their titles touches issues
  you did not write — only with the user's explicit OK; `gh_apply.py existing` snapshots each to gh-backup.json first.
- **Personal data:** screenshots of a logged-in test account show its e-mail/name; public repos make them public.
  Default: blur (see below).
- **Back-links:** optionally a comment with the GitHub link on each Basecamp to-do (comments never touch
  descriptions or screenshots).

## Images

GitHub has no API for issue attachments. They are uploaded through the issue editor in a browser:

1. `node <skill>/scripts/gh_login.cjs` (with a11y-audit's NODE_PATH) opens Chrome with a dedicated profile kept
   outside a cloud-synced folder; the user signs in once (2FA included). Never copy cookies out of the user's own browser.
2. Redacted copies: capture the evidence a second time with `A11Y_PUBLIC=1` (a11y-audit's shots step injects
   `redact.js` into every frame and blurs the configured e-mail/name as they render; output goes to
   `shots-public/`). Non-DOM images (PDF renders, PNGs) are blurred with PIL. Originals stay for Basecamp.
3. `node <skill>/scripts/gh_upload.cjs` uploads every `shots-public/` image used by the findings and records the
   `https://github.com/user-attachments/assets/…` URL in `gh-images.json`. Nothing is submitted; the draft is
   cleared.
4. An uploaded image answers **404 to logged-out visitors until a published issue references it**, then 200. So:
   publish one issue with an image first (`gh_apply.py create --limit 2`), run `gh_apply.py images`, then the rest.

Every image needs a Slovak alt text describing what the screenshot proves (not the file name): `gh-alt.json`,
keyed `<shots folder>/<file>.png`. `gh_bodies.py` refuses to run while one is missing.

## Sequence

1. `python <skill>/scripts/gh_bodies.py` — writes `gh/<key>.title|.md`; fix anything it reports (missing alt texts,
   images not uploaded). Read two or three bodies.
2. `python <skill>/scripts/gh_apply.py existing` — finds the accessibility issues that exist **now** (title prefix,
   label, or already under the parent; never a list remembered from earlier), backs them up, strips the old prefix,
   labels and attaches them (only if the user agreed).
3. `python <skill>/scripts/gh_apply.py create --limit 2`, then `gh_apply.py images` (must report 0), then
   `gh_apply.py create`. Each issue: created, labelled, attached to the parent, stored title/body/label verified;
   stops at the first mismatch; resume never creates duplicates.
4. `python <skill>/scripts/gh_apply.py refs` — re-renders all bodies now that every number exists (fills the
   `[[key|label]]` cross-references) and lists the issues whose stored body differs (dry run). Update them with
   `refs <key> … --apply` (the live body is saved to `snapshots/` first). The same two steps publish later text
   corrections. Never apply to everything that differs without reading the list: a published body may carry
   edits made after the drafts (e.g. links added by hand), and re-rendering would silently revert them. If the
   draft should own such an edit, put it into the draft (`[[key|label]]`) so that the next render reproduces it.
5. Check as a logged-out visitor: the parent's sub-issue count, one issue per group opened in a browser (images
   render with alt text, links work), `gh_apply.py images` = 0.

## Body format (what gh_bodies.py produces)

```
*URL: [host/path](url)*            or   *Porušenie sa týka celého webového sídla.*
**Kritérium:** WCAG 2.2 [1.4.11 Kontrast netextových prvkov](Understanding URL) (úroveň AA)
**Závažnosť:** vysoká
## Popis problému / ## Dopad / ## Efektívne riešenie   (the draft text; #123 → link; [[key|label]] → label (#N))
## Snímky obrazovky                                     (![alt](user-attachments URL) …)
---
<sub>footer from the brief (github.footer)</sub>
```

EN 301 549 findings get `**Požiadavka:** STN EN 301 549 v3.2.1, [clause name](ETSI PDF)` plus the equivalent WCAG
criterion for clauses 9/10/11.x.y.z. Clause names renamed for documents/software (10.3.1.1 Jazyk dokumentu, …) are
listed in `EN_NAMES` in gh_bodies.py — extend it when a new renamed clause appears.
