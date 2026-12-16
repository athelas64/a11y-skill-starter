---
name: a11y-review
description: >-
  Write up, verify and publish web-accessibility audit findings: verify raw findings (screenshot + note) against the
  live site, map them to WCAG 2.x / EN 301 549, write the finding text (Slovak or English) in the house structure, and publish —
  either into existing Basecamp to-dos (preserving every screenshot), as a brand-new Basecamp audit list with groups
  and one to-do per finding, or mirrored to GitHub issues (labels, sub-issues, redacted images, live cross-links).
  Use this whenever the user mentions an accessibility audit in Basecamp or GitHub, rewriting/expanding/verifying
  audit findings or to-dos, prístupnosť, WCAG violations, "napíš zistenie", "over nález", audit notes, putting audit
  results into Basecamp, mirroring findings to GitHub issues, or turning a raw accessibility observation into a proper
  finding text — even if they don't say "Basecamp" or name this skill. For running the automated/manual tests that
  produce findings, use the a11y-audit skill first.
---

# a11y-review — verify, write up and publish accessibility findings

> **For any agent (Claude Code, Antigravity CLI and others).** Paths start at the project folder; `S` and `<skill>` stand
> for this skill's folder in `.claude/skills/`. Where a step names a sub-agent or a model (Opus, Sonnet, Fable) and your
> tool has none, do the step yourself, in the same order. "Ask the user" and "wait for the go" always mean: stop and wait
> for an answer.

Findings are written in the brief's language (Slovak by default, English with `language: en`) in a fixed house
structure and published to Basecamp (and optionally GitHub). **Read `references/finding-structure.md` before
drafting anything** — it is the contract for titles, the italic lead line, the sectioned body (Popis problému /
Dopad + Závažnosť / Efektívne riešenie), typography, terminology and the house decisions on classification and
severity (§7); `finding-structure-en.md` is the English counterpart.

## Pick the entry point

| Situation | Go to |
|---|---|
| A Basecamp list already holds raw intake notes (shorthand title, pasted screenshots) to verify and rewrite | **Mode A** below |
| A new audit: findings come from testing (usually the a11y-audit skill) and nothing exists in Basecamp yet | **Mode B** — `references/new-audit.md` |
| Findings already in Basecamp should also become GitHub issues | **Mode C** — `references/github-mirror.md` |

Modes B and C run in the audit's own folder and read its brief, **`audit.yaml`** and `instructions.md` (Basecamp ids, groups, metadata
table, GitHub repo and conventions, output language, publish classes) through a11y-audit's `audit_config.py`; older
folders still have `audit.json` (`assets/audit.example.json`), which the scripts read when there is neither `audit.yaml` nor an older `AUDIT.md`.
Nothing project-specific lives in the scripts.

Every finding has a **class** in its draft front matter — `failure` (violates a criterion), `best-practice`
(the brief's AAA set or a house rule; written as a recommendation, never as a violation), `functional` (a defect
that is not an accessibility failure) or `other-legal` (e.g. consent/GDPR). The brief's `publish_classes` says which
classes each channel gets. Functional findings are published like the others — not buried in a list description.

**Last step of every audit: the final review** (section below), after everything is published.

## Rules that every mode follows (each one was learned the hard way)

1. **Verify before writing up.** An intake note or an engine hit is a claim. Confirm it on the live site, quote
   real markup and measured values only (`scripts/contrast.py` for ratios). Not reproducible → don't write it up,
   report it. Different criterion than assumed → write it under the right one and say so.
2. **Every quoted UI text and every causal claim must be backed by a capture or a test.** Run
   `scripts/check_quotes.py` before sign-off (it looks up each „…“ quotation of the *Popis problému* sections in
   the captured pages) and re-read each "because"/"only"/"always" sentence against your test log. In the first
   audit this caught step names written as if they were headings, a shortened label, and a claim ("only dragging
   fixes it") that the tester's own resize test had already disproved.
3. **Re-read external state immediately before every write.** Lists you fetched earlier go stale — another
   auditor kept filing issues while the first audit ran, and three were missed because a list from the start of the
   session was reused. Never hard-code ids from an earlier listing; discover at write time and check that "all"
   really is all, not just that what you processed was processed correctly.
4. **Snapshot before you overwrite, and verify content, not bytes.** Basecamp's `--description` replaces the whole
   field including `<bc-attachment>` screenshots (and still answers `ok: true`); always snapshot and write rich
   text through the raw API. Basecamp then normalises links (target/rel, autolinked URLs and e-mail addresses) and
   list whitespace, so compare visible text + links + attachment count (`scripts/bcverify.py`), never raw bytes —
   byte comparison raised false alarms on correct to-dos.
5. **A resume re-checks, it never re-posts.** If a create call returned but verification failed, fetch the stored
   record and verify it; posting again makes duplicates.
6. **Sign-off before outward writes.** Basecamp and GitHub notify people and GitHub issues of public repos are
   public. Show the drafts (or titles + one full text) and get an explicit go-ahead; ask about personal data visible
   in screenshots before anything goes public.

**Before the first Basecamp write of a session read `references/basecamp.md`**: setup, and the rules that prevent lost
screenshots, duplicates and unwanted notifications.

## Mode A — verify and rewrite existing intake to-dos

Workspace in the audit's folder: `snapshots/` (raw list JSON, the recovery path), `shots/<id>/` (evidence),
`drafts/<id>.md` (your text), `out/<id>.html|.title` (payloads).

1. **Snapshot the list:** `python <skill>/scripts/snapshot.py --list <todolist_id> --project <project_id>` — fetches
   with `--all` (a plain list is capped at 100 items) and refuses to write an empty snapshot. The CLI `title` is a
   truncated display form; the full text is `content`.
2. **Gather evidence:** raw title, description, URL and `description_attachments` (download into `shots/<id>/` and
   look at them).
3. **Verify** against the live site (rule 1). Static fetch where enough; browser tooling for responsive, keyboard
   and screen-reader behaviour — otherwise rely on the screenshots and say what could not be reproduced.
4. **Classify:** find the criterion in `../a11y-check/references/wcag.json`: it lists the common failures
   published by W3C (F65, F68 …). Link the failure that matches and the Understanding page. Never force a match.
5. **Draft** `drafts/<todo_id>.md` (frontmatter `id`, `title`, `url:` or `scope: site`; body per
   `finding-structure.md` v0.2 with `## Popis problému`, `## Dopad`, `## Efektívne riešenie`). Block markup:
   `## Label`, fenced ```html / ```css blocks, `- ` bullets; inline: `` `code` ``, `**bold**`, `[text](url)`.
6. **Build:** `python <skill>/scripts/build_notes.py --snapshot snapshots/raw-….json [ids…]` — renders house HTML,
   writes the lead line, carries over the old `<bc-attachment>` blocks (old placeholder text dropped; `--keep-rest`
   keeps it). Read the manifest: a large DROPPED value means the old note held real content; any
   `ATTACHMENT LOST` stops the workflow.
7. **Sign-off** (rule 6). If a to-do has comments, prefer proposing a comment over rewriting its description.
8. **Apply:** `python <skill>/scripts/apply_notes.py --snapshot snapshots/raw-….json <ids…>` — sends title and
   description via `basecamp api put` and verifies with `bcverify` (OK may say "server-normalised"; that is fine).
   Undo: `--restore <id>` puts back the snapshotted state.
9. **Tags:** `python <skill>/scripts/boost_tags.py --intake <drafts dir> --dry-run`, then without `--dry-run` — the
   severity dot and 🐞 / 🚨 as boosts (section *Tags* below).

## Tags — boosts on Basecamp to-dos

Basecamp to-dos have no tags; boosts (≤ 16 characters, shown under the to-do) stand in for them. `scripts/boost_tags.py` gives every open to-do of the list exactly one severity dot —
`🔴 critical`, `🟠 high`, `🟡 medium`, `⚪ low` (Slovak: `🔴 kritická`, `🟠 vysoká`, `🟡 stredná`, `⚪ nízka`) — plus
`🐞 bug` / `🐞 chyba` for `class: functional`, plus what the draft's `tags:` line asks for (`tags: security` →
`🚨 security` / `🚨 bezpečnosť`, the user wanted something more serious than ⚠️ there). It only adds, replaces a stale
dot, verifies by re-listing and never touches other people's boosts; a tag no longer wanted is reported (`--prune`
removes it). To-dos without a draft of ours — another auditor's, written in the house format — get their dot from the
stored "Severity:" line with `--from-text` (ask first: boosting their to-dos may notify them). **Basecamp only** — GitHub issues keep their labels, boosts are not mirrored (user, 9.10.2026). Run it
after every publish or update that changes severity, class or tags (after the sign-off, rule 6); `final_review.py`
lists differences once tags exist. Boosts are posted as the CLI user, and boosting someone else's to-do may notify
its creator.

## Final review — the last step of every audit

When the findings are published (Basecamp list, GitHub issues, report, statement results — whatever the brief's
`output` names), one sub-agent reviews **what was published**, not the drafts. It runs on the brief's
`agents.final_review` model (default `fable`) without asking — the brief is the user's answer.

1. `python <skill>/scripts/final_review.py prepare` in the audit folder — fetches every published item as stored
   (read-only), runs the mechanical checks (quotes vs captures, terminology, notation, house sections, personal data,
   links/images logged out, titles vs what was sent, completeness per publish class) and writes
   `notes/final-review/<date>/brief.md`, the reviewer's whole task (`references/final-review.md`). It prints the
   model and the prompt.
2. Launch **one** sub-agent (Agent tool, `model` = that value) with the printed prompt. It is read-only and writes
   only `notes/final-review-<date>.md`.
3. `python <skill>/scripts/final_review.py check` — one row per item, a verdict that follows from the marks, a
   correction line with evidence and the exact fix for every ✗, the model named.

The reviewer judges every item as stored, on its merits, not only its form — eight dimensions, one mark each:

1. **real** — not a false positive: the evidence shows the defect, it is not a known false positive
   (a11y-audit `references/checks.md`) and it fails the criterion's normative text, not a stricter house reading.
2. **sense** — description, impact and remedy fit together; the remedy would fix it, is technically correct and
   introduces no new failure.
3. **terms** — the house Slovak terminology (`finding-structure.md` §5) and criterion names as in
   `scripts/gh_bodies.py` (there is no official Slovak WCAG translation: the candidate 2.1 translation with the 2026
   alignment to WAD/EAA terms); no English term where a Slovak one exists.
4. **filing** — right and complete criterion/clause, title, scope line, Basecamp group, class, channel, GitHub
   labels and parent; one problem per item, no duplicates.
5. **severity** — fits the scale in `finding-structure.md` §3a and is consistent across similar findings.
6. **evidence** — quotes, measurements and "because/only/always" claims backed (`check_quotes.py`, `contrast.py`).
7. **house** — structure and typography.
8. **privacy** — no personal data in public channels; images render logged out.

Audit-wide also consistency across channels and completeness per publish class. The result,
`notes/final-review-<date>.md`, is a table — one row per item, ✓ / ✗ / – per dimension, verdict OK / CORRECTION /
FALSE-POSITIVE — plus a correction line with evidence and the exact fix for every ✗, and the model that did the
review. You verify each proposed correction yourself before showing it; a FALSE-POSITIVE is withdrawn or reclassified
only with the user's agreement. Corrections go out only after the user's sign-off (rule 6), through the normal update
paths (`apply_notes.py`, `gh_apply.py refs`).

## Language rules (non-negotiable)

- Finding text in the brief's `language` — Slovak (`finding-structure.md`) or English (`finding-structure-en.md`); UTF-8 end to end; the
  scripts pass payloads as argv lists (no shell quoting, no Git Bash path rewriting).
- „čítač obrazovky“ for a software screen reader, never „čítačka“ (hardware).
- Terminology, typography and structure per `references/finding-structure.md`; when unsure about a term, check the
  criterion's failures in `../a11y-check/references/wcag.json`.
- **Brevity**: every sentence carries a fact, evidence or an
  instruction; no internal evidence paths, repeated URLs, legal or tool background, test history or second examples in
  the published text. Prose (without code blocks) up to 900 characters for a simple finding, 1 400 for several pages
  or states, 1 800 at most — `build_new.py` warns above that.

## Scripts

| Script | Mode | Purpose |
|---|---|---|
| `snapshot.py` | A, B | timestamped JSON snapshot of a to-do list |
| `build_notes.py` | A | drafts → house HTML merged into existing to-dos + manifest |
| `apply_notes.py` | A | raw-API write with semantic verification, `--restore` |
| `contrast.py` | all | WCAG contrast in house notation (`4,5 : 1`), PASS/FAIL per threshold; hex, rgb(a), oklch, oklab, background stacks with transparency, `--opacity` |
| `bcverify.py` | all | what Basecamp stored vs what was sent: visible text, links, attachments (self-test included) |
| `check_quotes.py` | all | every „…“ (Slovak) or “…” (English) quote in the problem description must occur in the captures: pages with attribute texts and inline scripts, NVDA transcripts (`reports/nvda/*.txt`), CSP output, PDF text/metadata/tags; proposed forms ("correctly …") skipped |
| `build_new.py` | B | drafts/`NN-key.md` → payloads, delivery order (group, then severity in either language), structural checks; lead line in the brief's language, several URLs; cross-references become to-do links once `bc-state.json` has them |
| `create_todos.py` | B | `setup` (list + description + groups), `listdesc`, `todos` (attach + create + verify), `links` and `update <key>…` (snapshot, keep screenshots, verify; `--dry-run`), `restore <snapshot>`, `status` |
| `boost_tags.py` | A, B | Basecamp tags as boosts: severity dot, 🐞 for functional, `tags:` (🚨 security); add/replace + verify, `--dry-run`, `check`, `--prune`, `--intake DIR` for Mode A drafts, `--from-text` for to-dos without a draft; not for GitHub |
| `gh_bodies.py` | C | GitHub titles and bodies (criterion links, alt texts, live cross-references) |
| `gh_apply.py` | C | `existing` (live discovery), `create`, `refs` (dry run; `refs <key> … --apply` updates), `images`, `status` |
| `gh_login.cjs`, `gh_upload.cjs` | C | one-time GitHub sign-in in a dedicated profile; image upload through the issue editor |
| `report.py` | all | audit report from the brief and drafts: Markdown, `--docx` via pandoc (styles from the brief's `template:<path>` .docx); summary by class × severity, findings by class/group/severity, EN 301 549 clause annex, statement, search/sitemap/links, methodology |
| `final_review.py` | all | last step: `prepare` (published items as stored + mechanical checks + the a11y-nvda REPORT.md and re-test state + Basecamp tags vs drafts → the reviewer's brief), `check` (validates the reviewer's result; counts from the table, never from the reviewer's prose summary) |
| `audit_common.py` | B, C | shared helpers (config, drafts, cross-references, basecamp CLI, `publishable()` — the brief's publish classes per channel) |
| `finding_ids.py` | all | finding IDs and the footer (`finding-id.md`): `codes` (search check for new codes), `collect` (read-only), `propose` (IDs, footers, relation candidates → `proposal.md` for sign-off; `overrides.yaml` for the user's corrections; `--cycle R1` for a retest), `freeze` (after sign-off: IDs reserved in the ledgers), `apply` (dry run; `--go --via description` appends the footer non-destructively, every field resent, verified; `--via comment` posts it as one comment; then ledger + draft `fid:`), `restore`, `check [--search]`, `selftest`; in an audit folder `assign [--go]` gives new drafts their IDs (the brief's `finding_ids` block; `embed: none` by default — how IDs reach the client is agreed with them) |

## Reference files

| File | When to read |
|---|---|
| `references/finding-structure.md` | always, before drafting — the output contract |
| `references/finding-structure-en.md` | when the brief says `language: en` — the same contract in English |
| `references/finding-id.md` | before publishing or retesting — finding IDs, the fixed severity scale, search codes, the footer, ledgers, the non-destructive backfill |
| `references/new-audit.md` | Mode B: folder layout, the brief (`audit.yaml`; `AUDIT.md` or `audit.json` in older folders), draft conventions, the full sequence |
| `references/github-mirror.md` | Mode C: conventions, image upload, redaction, verification |
| `references/final-review.md` | the final reviewer's instructions and result format (copied into its brief by `final_review.py`) |
| `../a11y-check/references/wcag.json` | classifying: WCAG 2.2 criteria and the common failures from W3C |
| `assets/list-notes.example.md` | starting point for the Basecamp list description |
| `assets/audit.example.json` | the oldest brief format; new audits start from a11y-audit's `assets/audit.template.yaml` |


