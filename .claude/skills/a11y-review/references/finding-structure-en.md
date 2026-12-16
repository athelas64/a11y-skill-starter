# Finding structure — English (brief `language: en`)

The English counterpart of `finding-structure.md` (Slovak, the original). Same contract, same order, same rigour;
only the language and the fixed phrases differ. Use it when the brief says `language: en`. Terms follow the W3C
wording of WCAG 2.2 and the EN 301 549 English text.

## Title

`<criterion numbers> <statement of what is wrong>` — criteria ascending, separated by "; ", no full stop:
`1.3.1; 4.1.2 Navigation links are not marked up as a list`. EN-only clauses: `11.7 (User preferences - EN 301 549)
Selected option is not distinguishable in forced colours`.

## Lead line (italic)

*URL: host/path* — or *The issue affects the whole website.* (`scope: site`; `build_new.py` writes the English
sentence when the brief says `language: en`; a `best-practice` item says *The recommendation applies to the whole
website.* and a `functional` one *The finding affects the whole website.*, since neither violates a criterion). A
finding on several pages or documents lists them in the front matter
as `url: <first>, <second>`; the lead line links each, separated by commas.

## Body — three required sections

```markdown
## Problem description
What is wrong and where, with evidence: real markup in `code`, measured values (**2.16 : 1**, minimum **4.5 : 1**),
interface text in quotation marks, the viewport width for responsive issues.

## Impact
Who is affected and how — follows from the description (screen reader users do not learn …; keyboard users cannot …).

Severity: **high** — one sentence why.

## Effective remediation
To meet the success criterion, … — the fix, the key element/attribute/minimum in **bold**, a short code example.
"Alternatively, …" for an equivalent solution. Notes beyond the criterion start "Beyond the success criterion, …".
```

### Brevity

The reader is the developer who fixes it and the owner who orders the fixes. Every sentence carries a fact, evidence
or an instruction; a sentence that repeats another goes. The structure stays.

- **Problem description:** what, where, the evidence. Name an element, value or interface text once. State the scope as
  a whole ("all pages of the public portal"); list pages only where they behave differently. One code example per
  pattern — the shortest lines that prove it. Screen reader: the decisive announcement, version and browser once; the
  second browser only where it behaves differently.
- **Impact:** two to four sentences — who cannot do what. No restating, no general statements. Severity: one sentence.
- **Effective remediation:** the house opening, then the fix — bullets or a short paragraph and one code example. Do not
  describe the problem again; an alternative only when equivalent; "Beyond the success criterion…" one paragraph at most.
- **Fillers that go:** "It should be noted that…", "in terms of", "also"/"moreover" without a new fact, "which means
  that…", an explanation given twice, test history unless it changes the verdict, guesses where there is evidence.
- **What only looks like evidence goes too:** paths to the audit's internal evidence (`reports/…`, `notes/…`, `docs/…`)
  — the reader cannot open them; addresses the lead line already gives; legal background beyond the provision or
  criterion in the title; tool documentation (glosses of validator rule numbers, engine rule names) — the tool and its
  verdict in one clause is enough; second and third examples of one pattern; reasons in the remediation; side remarks
  outside this defect.
- **Never cut:** measured values, interface and screen-reader quotes, the code that proves the defect, the criterion
  name, cross-references, limits of the test, the severity line. Shortening must not change a claim — no new fact, no new
  generalisation ("always", "all") the evidence does not cover.
- **Length** (body without code blocks): a simple finding up to 900 characters, one with several pages or states up to
  1,400, the most complex up to 1,800. `build_new.py` warns above 1,800; a longer body needs a reason.

Severity values: `critical` (a user group cannot complete the task by any route), `high`, `medium`, `low` — the same
scale as the Slovak kritická / vysoká / stredná / nízka. Front matter `severity:` uses the English words. The scale is
fixed and has language-neutral codes: `SEV1` critical · `SEV2` high · `SEV3` medium · `SEV4` low (`finding-id.md` § 3).

## Footer with the finding ID

Since 2026-10-10 a finding can carry the lines `Finding-ID:`, `Search:` (codes for severity, class, target, devices,
cycle and origin, for Basecamp's full-text search), `Severity:`, `Target:`, `Origin:`, `Cycle:` and, when there is
something to say, `Related:` and `External:`. Where they go is the brief's `finding_ids.embed`, agreed with the
client: `description` = the very end of the finding, after the text and the screenshots; `comment` = one comment on
the finding; `none` (default) = the ID stays in the draft's front matter (`fid:`) and the audit's ledger. Generated
from the draft and the ledger, never typed; format, codes and rules: `finding-id.md`.

## Classes and remarks

As in Slovak section 7: `failure`, `best-practice` (worded as a recommendation: "We recommend …", criterion line "a
recommendation beyond level AA"), `functional` ("no success criterion is violated — functional defect"),
`other-legal`. `remark: optional` adds "The fix is optional but highly recommended." after the severity line.

House decisions on classification and severity — the table in `finding-structure.md` §7 ("Rozhodnutia domu z
auditov") applies unchanged: a hidden or missing language switcher on a multilingual site is functional, high;
visual information not conveyed (empty colour-legend swatches) is 1.1.1, medium; ordered content as `<ul>` is 1.3.1,
low to medium, never optional; visible step numbers hidden from assistive technology are 1.1.1 + 1.3.1, high;
inconsistently coded card groups are 1.3.1, low, `remark: optional`, a finding of its own; an untagged PDF (no
`/StructTreeRoot`, `/MarkInfo /Marked` not true, or no marked content — a11y-nvda `pdf_gate.py`) is an automatic
failure of 1.3.1 plus whatever the document check finds (1.3.2, 3.1.1 …), severity high, and is never tested with a
screen reader. Acrobat's "Prepare document for screen reader" (inferred or AI tagging, not reliable, not repeatable)
never lowers a severity; if the dialog appears for a tagged PDF, it is quoted as evidence and what is read after
*Continue* is context only. A broken link to a document (PDF, DOC/DOCX, RTF, ODT, XLS/XLSX, PPT/PPTX …; `links.py`
`broken-document`) is functional with a higher severity than a broken link to a page (decision of 2026-10-09).
Escape not closing a modal dialog is `best-practice`, low: when a close button or a choice can be reached with Tab and activated with Enter, there is no keyboard trap and
2.1.2 is met even though the dialog holds focus; the recommendation rests on the ARIA APG dialog pattern and says that
the criterion is met. A dialog without a close button that asks for a choice (e.g. cookie consent) need not close on
Escape — no finding. 2.1.2 fails only when no keyboard route leaves the dialog at all; content shown on hover or focus
that cannot be dismissed without moving the pointer or focus fails 1.4.13.
Missing media the page displays — an image, video, audio or embedded frame (iframe, YouTube), wherever it is hosted
(S3, CloudFront, YouTube …; `links.py` `broken-media` / `broken-frame`) — is functional, severity high (decision of
2026-10-09); a missing caption track (`broken-track`, including a 403 from S3) is a failure of 1.2.2, severity high.

Findings the user added after the first write-up — or substantially changed on the user's input — end their title
with ` (M)`. Cross-references `[[key|label]]` become links to the target to-do once it exists (`new-audit.md`).

## Typography and terms

- Contrast ratios with a decimal point and spaced colon: **4.5 : 1**; units with a space: 320 CSS pixels, 400 %.
- Interface text in typographic quotation marks “…” (Slovak interface text may keep „…“); code in backticks.
  `check_quotes.py` looks up both styles in *Problem description*; a quote after "correctly" or "should read" is
  taken as a proposal and skipped, so name the wrong form first and the correct one after it.
- Terms: screen reader (software), assistive technology, success criterion, keyboard focus, accessible name, label,
  placeholder, landmark, live region, programmatically determined.
- Plain, direct sentences; no hedging where the evidence is clear; no "simply"/"just".
