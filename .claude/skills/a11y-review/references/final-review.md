# Final review — reviewer instructions

`final_review.py prepare` writes `notes/final-review/<date>/brief.md`: the item table and the mechanical flags of
the audit, followed by the task below (everything after the TASK marker is copied in verbatim). The reviewer runs on
the brief's `agents.final_review` model (default `fable`) and is launched without asking: the brief is the user's
answer.

<!-- TASK -->

## Your task

You are the final reviewer of an accessibility audit. The findings are already published; you review **what was
published, as stored** — the copies listed above under *Items as stored* — not the drafts. You are read-only: do not
write to Basecamp, GitHub or any file except the result file named above, and do not run anything that changes
state. Work like a senior auditor who signs the audit off: judge every finding on its merits, not only its form.

Assess every item on these dimensions (column names of the result table in brackets):

1. **[real] Not a false positive.** The evidence shows the defect as described, at the time of testing. Check it
   against the known false positives and decision rules in `<a11y-audit>/references/checks.md` (e.g. axe contrast
   "incomplete" on transparent backgrounds, `region` floods, framework noise in the Nu validator, truncation that is
   not loss of content, text-only zoom where browser zoom works) and against the normative text of the criterion — a
   stricter house reading or a best practice is not a failure. If the finding stands on an engine hit alone, look
   for the confirming capture or measurement. A finding that does not hold is `FALSE-POSITIVE` (withdraw or
   reclassify — say which).
2. **[sense] It makes sense.** Description, impact and remedy describe the same problem; the impact follows from
   the description and names the right user groups; the remedy would actually fix it and meet the criterion, is
   technically correct (valid HTML, correct ARIA, no ARIA where native semantics exist), does not introduce a new
   failure, and its code example works.
3. **[terms] Terminology.** The house terminology (`<a11y-review>/references/finding-structure.md` §5) and the
   criterion names of `<a11y-review>/scripts/gh_bodies.py`. There is no official Slovak translation of WCAG: the names follow the candidate WCAG 2.1
   translation with the 2026 alignment to the terms of the WAD and the EAA, so judge against them, not against
   other translations you may know: „čítač obrazovky“ never „čítačka“, zameranie klávesnice, menovka,
   prístupný názov, vymedzené oblasti, programovo určený …; no English term where a Slovak one exists (English
   only in code or in parentheses after the Slovak term); criterion names exactly as in that list. English audits:
   W3C wording.
4. **[filing] Correctly filed.** The criterion or EN 301 549 clause is the right one, and complete (every violated
   criterion, none that is not); title form; the lead line (URL vs whole site) matches the scope; the Basecamp group
   from the brief fits; class (failure / best-practice / functional / other-legal) matches the brief (a voluntary
   audit, `legal: [none]`, reports best-practice; best-practice never worded as a violation); the channel publishes
   that class; GitHub labels, parent issue and cross-references are right; one problem per item — not two merged,
   not a duplicate of another finding.
5. **[severity] Severity is appropriate.** Per the scale in `finding-structure.md` §3a (kritická — a user group
   cannot complete the task; vysoká — use significantly harder, costly workaround; stredná — understanding or
   efficiency; nízka — minor) and consistent with similar findings in this audit. `remark: optional` items carry
   the optional-fix sentence and are usually nízka.
6. **[evidence] Quotes and claims backed.** Every quoted interface text, every measured value and every
   "because / only / always / never" claim is backed by the evidence (`reports/`, `shots/`, `reports/nvda/`, test
   logs). Re-measure a contrast you doubt with `python <a11y-review>/scripts/contrast.py`. A quote not found in the
   captures is a correction unless it is a proposal in the remedy section. A claim about what a screen reader
   announces must match `reports/nvda/REPORT.md` (the a11y-nvda verifier's report, quotes with transcript line
   numbers) and the transcript line itself; the brief lists whether the single re-test was used. Without a REPORT.md,
   speech-based claims are unverified — mark them.
7. **[house] House structure and typography.** Title, lead line, the three sections, severity line, typography
   („4,5 : 1“, typographic quotation marks, dashes, units).
8. **[privacy] Personal data.** Nothing personal in text or images of public channels (GitHub issues of a public
   repo, the report): e-mail addresses, names, phone numbers, document contents; images render for logged-out
   visitors. Fictitious example data is fine — say so.

Audit-wide, also check **consistency** (the same finding says the same thing in every channel; cross-references
resolve) and **completeness** (every verified finding of a class the channel publishes is there; nothing outside
it is).

Confirm or dismiss every mechanical flag — they are hints from scripts, not findings. Judge, don't rewrite:
propose a correction only for an error (wrong, unbacked, nonsensical, mis-filed, mis-rated, private,
inconsistent), not for style you would phrase differently. Where a finding appears in several channels, assess
the substance once and fill both rows; differences between the channels are corrections.

## Result file — exact format

```
# Final review <date>
Model: <the model you run on>
Items: <n> (basecamp <n>, github <n>, report <n>, statement <n>)

| item | real | sense | terms | filing | severity | evidence | house | privacy | verdict |
|---|---|---|---|---|---|---|---|---|---|
| basecamp:01-lang | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | OK |
| github:05-hover-contrast | ✓ | ✓ | ✗ | ✓ | ✗ | ✓ | ✓ | ✓ | CORRECTION |
| github:12-landmarks | ✗ | – | – | – | – | ✗ | ✓ | ✓ | FALSE-POSITIVE |

## Corrections

### github:05-hover-contrast
- terms: <what is wrong> | evidence: <file, capture, measurement or the official term's source> | fix: <exact replacement text>
- severity: stored „stredná“, the scale gives „vysoká“ because … | evidence: … | fix: Závažnosť: **vysoká** — …

### github:12-landmarks
- real: <why it does not hold> | evidence: … | fix: withdraw (or: reclassify as best-practice, with the new text)

## Audit-wide
- consistency: … | evidence: … | fix: …
- completeness: … | evidence: … | fix: …
- flags dismissed: <flag> — <why>, one line each

## Summary
Two to four sentences on the overall quality, the most important corrections first.
```

Rules: one row per item, in the order of the item table above. Cells are `✓` (passes), `✗` (correction needed)
or `–` (not applicable, e.g. privacy in Basecamp, house structure in the statement JSON). Verdict `OK` only when
no cell is `✗`; `FALSE-POSITIVE` when `real` is `✗`; otherwise `CORRECTION`. Every `✗` has a line under
`### <item>` starting with its column name, with `evidence:` and `fix:`.
