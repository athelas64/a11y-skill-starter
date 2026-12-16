# Mode B — a new audit straight into Basecamp

Use when the findings come from your own testing (normally the **a11y-audit** skill) and the Basecamp list does not
exist yet. Mode A (existing intake to-dos) is in SKILL.md.

## Folder layout (the audit folder is the working directory for every script)

```
audit.yaml            the settings of the brief (a11y-audit's assets/audit.template.yaml) — the only place for ids and
                      conventions; older folders: AUDIT.md, or audit.json (below)
instructions.md       the user's own words — the other half of the brief
list-notes.md         text under the metadata table of the list description
drafts/NN-key.md      one finding per file (or drafts/_batch*.md, split automatically)
shots/<key>/*.png     evidence screenshots, offending element marked with a white + black ring (a11y-audit's shots step)
shots-public/<key>/   redacted copies for public outputs (Mode C)
reports/              the harness output (check_quotes.py reads it)
out/                  built payloads: <key>.html|.title|.meta.json, _order.json
snapshots/            list snapshots before every description rewrite
bc-state.json         ids of the list, groups and created to-dos (resume state)
```

## The brief: audit.yaml (older folders: AUDIT.md or audit.json)

New audits keep these settings in the `basecamp:` and `github:` blocks of `audit.yaml` (groups, metadata, fill and
list_notes sit inside `basecamp:`); `audit_config.py migrate` converts an existing `audit.json`. The scripts see
the same shape either way. The older format:


```json
{
  "title": "an earlier audit",
  "basecamp": {"project": 12345678, "todoset": 1234567890, "list_name": "Úvodný audit"},
  "groups": ["Celé sídlo", "Podpisovanie dokumentu", "E-mailové notifikácie"],
  "metadata": [["Webové sídlo", "…"], ["URL", "[https://…](https://…)"], ["Legislatívny rámec", "{{LEGAL}}"]],
  "fill": {"LEGAL": "WAD, 78/2020 Z. z., 95/2019 Z. z.", "END": "na doplnenie"},
  "list_notes": "list-notes.md",
  "github": {"repo": "owner/repo", "parent": 194, "label": "accessibility", "title_prefix": "(Claude) ",
             "strip_prefix": "Accessibility: ", "footer": "…"}
}
```

- `groups` — portal areas in display order; findings are created in this order, inside each group by severity
  (kritická → nízka). Ask the user how to group (by area has been the house choice; by severity was used once).
- `metadata` — the rows of the list description table (header column, Lexxy markup). Rows used so far: Webové
  sídlo, URL, Typ, Druh auditu, Spôsob testovania, Operačný systém, Prehliadač, Asistenčné technológie, Aplikovaný
  štandard, Legislatívny rámec, Stav, Dátum začiatku, Predpokladaný dátum ukončenia. Write only what was really
  done — e.g. "manuálny test s NVDA je naplánovaný", not "NVDA", if no screen reader ran. Dates as `2.10.2026`
  (the Lexxy editor turns a cell starting with `2. 10.` into a numbered list).
- `fill` — values for `{{PLACEHOLDERS}}` in metadata and list-notes (ask the user for legal frame and end date).

## Draft conventions (on top of finding-structure.md)

```markdown
---
key: 21-turbo-focus            # = file name; NN = creation order hint, key = stable id used everywhere
fid: SHP-WAP-261008-X05        # finding ID across projects and platforms (finding-id.md); set by finding_ids.py assign
origin: X                      # optional: A tool rule · X AI-run test · H human finding, AI-written · M human-written
group: Podpisovanie dokumentu  # one of the brief's basecamp groups
class: failure                 # failure | best-practice | functional | other-legal (default failure)
severity: vysoká               # must match "Závažnosť: **…**" in the text
title: 2.4.3 Po prechode na ďalší krok podpisovania sa stratí zameranie klávesnice
url: https://…                 # or: scope: site
shots: turbo-focus             # folder under shots/ (omit when there is no screenshot)
tags: security                 # optional, Basecamp boosts besides the severity dot and 🐞 (boost_tags.py)
---
## Popis problému
…
```

- Cross-reference another finding with `[[07-titles|zistenie k názvom stránok]]` — Basecamp shows the label, GitHub
  shows the label plus a live `#N` link. Refer to existing GitHub issues as `#12` (becomes a link on GitHub).
- Findings that are not accessibility failures (functional bugs, broken links, translations) get their own draft
  with `class: functional` (consent/GDPR and similar: `other-legal`); the brief's `publish_classes` decides which
  channels carry them. They used to go only into `list-notes.md` — that is how two of them never reached GitHub.
  Best-practice recommendations (`class: best-practice`) are worded as recommendations („Odporúčame …“), never as
  violations. The publishing scripts filter by class (`publishable()`: the brief's `publish_classes` per channel).
- House decisions on classification and severity, the **(M)** title marker for findings the user added or had
  substantially changed, and the several-URL lead line (`url: <a>, <b>`): `finding-structure.md` §2 and §7.
- **Findings taken over from someone else's report** (the audited app Android, 2026-10-07: a blind tester's TalkBack notes into
  an existing list, no testing of our own): `where: Android app (production), TalkBack — <screen>` replaces `url:`
  as the lead line; the title starts with the report's number in brackets (`[2.4] …`) and names no criterion the
  report does not state; the tester's priorities are converted to severities and the conversion is explained in the
  list notes; `basecamp.order: key` in the brief keeps the report's order inside each group (keys `2-4-…`); a finding
  for which the report proposes no fix says "The test report proposes no remedy for this finding." instead of
  inventing one. To fill an existing empty list, seed `bc-state.json` with `{"list": <id>}` and keep its exact name in
  `list_name` (the description write sends the name too).
- **Our own app audits** (a11y-android-app, `object: mobile`, 2026-10-10): `where: Android app <version> (production),
  TalkBack — <screen>` (or without ", TalkBack" for findings from Phase A) as the lead line, `devices: FFP, FFT` for the
  form factors (finding-id.md § 7), WCAG numbering in the title as in web audits, evidence quoted from the TalkBack
  transcripts as file:line. A finding that matches an intake to-do links it (`related:`) instead of duplicating it.
  `build_new.py` builds such drafts unchanged (dry run 2026-10-10).
- With `language: en` the drafts use `## Problem description` / `## Impact` / `## Effective remediation`, English
  severities (critical/high/medium/low — sorted on the same scale) and “…” quotes (`finding-structure-en.md`).
- Things already reported elsewhere (e.g. GitHub issues by another auditor) are listed in `list-notes.md` with
  your verification status and are not duplicated — unless the user says otherwise. Test those areas anyway and
  record "covered by #N" with your own evidence; at the end compare the other auditor's list with yours (miss
  review) and note every miss in `notes/skill-notes.md`.

## Sequence

1. **Collect and verify findings** (a11y-audit skill: harness, interaction tests, evidence shots). Verify each
   one (SKILL.md rule 1) — engine hits include false positives (text-only zoom, partial frames, sr-only inputs).
2. **Draft** all findings, then `python <skill>/scripts/build_new.py` until it prints `checks OK`.
3. **Check quotations and claims:** `python <skill>/scripts/check_quotes.py` (both quote styles; corpus: captured
   pages with attribute texts and inline scripts, NVDA transcripts, CSP output, PDF text, metadata and tags). Each
   reported quote is either outside the corpus (e-mail, transient state, CSS `text-transform`, an external source —
   confirm from your notes) or wrong — fix it. Re-read every causal claim against the test log. Speech-based claims
   go in only after the a11y-nvda `reports/nvda/REPORT.md` exists.
4. **Look at every screenshot** (contact sheets from a11y-audit's `sheet.cjs`): framing, the marker ring on the
   right element and visible against its background, nothing personal that should not be there.
5. **Sign-off:** show the user the manifest (titles by group and severity), one representative full text and the
   list description; ask for legal frame / end date if missing.
6. **Publish:** `python <skill>/scripts/create_todos.py setup`, then `create_todos.py todos`. The todos phase stops
   at the first verification failure; read `bc-apply.log`, fix, re-run (resume re-verifies instead of re-posting).
7. **Cross-references as links:** once every to-do exists, run `build_new.py` again — `[[key|label]]` now renders
   as a link to the target to-do (URLs from `bc-state.json`) — then `create_todos.py links --dry-run` and
   `create_todos.py links`. Each to-do is snapshotted first, its screenshots are kept, the links are verified.
8. **Tags:** `python <skill>/scripts/boost_tags.py --dry-run`, then `boost_tags.py` — one severity dot per to-do,
   `🐞` on functional findings, the drafts' `tags:` (SKILL.md, *Tags*). Basecamp only; nothing goes to GitHub.
   **Final snapshot:** `python <skill>/scripts/snapshot.py --list <id> --project <id>` — record count, attachments,
   order per group, no duplicate titles.
9. **Final review** (SKILL.md), then **corrections** after the user's sign-off: edit the draft (or its `_batch`
   source), `build_new.py`, `create_todos.py update <key> … --dry-run`, then `create_todos.py update <key> …` —
   snapshot, stored screenshots kept, title + text + links verified, stops at the first failure; undo with
   `create_todos.py restore snapshots/todo-<key>-<time>.json`. To-dos with comments are skipped — post a comment
   instead. New findings: add a draft, `build_new.py`, `create_todos.py todos` (appends to the group), then
   `basecamp todos position <id> --to <n> --in <project>` to put it in severity order. After either, `boost_tags.py`
   (a changed severity replaces the dot). List description changes:
   edit list-notes.md / audit.yaml, `create_todos.py listdesc` (snapshots first). No per-audit apply scripts are needed
   any more.
