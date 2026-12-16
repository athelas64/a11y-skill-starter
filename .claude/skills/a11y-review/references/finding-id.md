# Finding IDs, the fixed severity scale and the footer

**Version 1.0** · 2026-10-10 · for audits that cover several products (websites, an Android and an iOS app) and several sources.

Every finding gets an ID that is unique across projects, readable on its own (in a chat, a commit message, a client's
AI prompt), and never changes. Everything that can change — severity, class, relations, retest results — lives in a
record next to it and in a footer at the bottom of the published finding, written so that Basecamp's full-text
search finds it.

## 1. The ID

```
SHP-APK-261007-H05          initial audit
SHP-WAP-R1-261017-X02       first recorded during retest 1
 │   │   │   │     │└ sequence: per project + target + day, shared by all origins, 2 digits (3 above 99)
 │   │   │   │     └ origin (§ 2)
 │   │   │   └ date first recorded, YYMMDD
 │   │   └ cycle: absent = initial audit; R1, R2 … = the retest in which the finding was first recorded
 │   └ target code (§ 5), registered per project
 └ project code (§ 5)
```

Regex: `\b[A-Z]{3}-[A-Z]{3}(?:-R[1-9])?-\d{6}-[AXHM]\d{2,3}\b`

- **Immutable.** Re-rating, re-classifying, rewriting, verifying or retesting never changes the ID. An ID is never
  reused or renumbered; a finding that is merged or withdrawn keeps its ID with a status in the ledger (§ 7).
- **Date first recorded:** the day the draft was created or the to-do appeared in Basecamp, whichever came first.
  A backfill uses the to-do's `created_at`.
- Uppercase ASCII letters, digits and hyphens only — no `_` `#` `@` `~`, which Basecamp and GitHub reformat.
- Phone and tablet are not part of the ID: the same binary usually has the problem on both. The footer says which.

## 2. Origin

How the finding was **first** raised. It is provenance, so it never changes; a later human check or rewrite is
history in the ledger, not a new origin.

| Letter | Origin | Meaning |
|---|---|---|
| `A` | automated check | a deterministic rule raised it: an engine (axe, HTML_CodeSniffer, IBM), a validator, or a harness script (links, keyboard walk, reflow, target size, the Android tree checks) — verified before it was written up |
| `X` | AI-run test | an AI agent's judgement during interactive testing raised it: NVDA, TalkBack or VoiceOver runs, flows explored by Claude |
| `H` | hybrid | a human found it — an auditor, a colleague's intake note, a tester's report, the user's own observation — and AI wrote it up in the house format |
| `M` | manual | a human auditor found it and wrote it |

The title marker **(M)** (`finding-structure.md` § 7) is independent: it records the user's later involvement, not the
origin. A finding the user added is `H`.

## 3. The fixed severity scale

Four levels — the house scale of `finding-structure.md` § 3 with fixed, language-neutral codes. Exactly one per
finding.

| Code | sk | en | Tag | Definition |
|---|---|---|---|---|
| `SEV1` | kritická | critical | 🔴 | a user group cannot complete the task by any route: uncontrollable controls, traps, unnamed fields and buttons, unreadable primary content, a dialog the screen reader cannot close |
| `SEV2` | vysoká | high | 🟠 | use is seriously hindered and the alternative route is costly or unknown to most users: text and border contrast, invisible focus, missing heading and landmark structure, missing state, errors without text; house rules: missing displayed media, a missing caption track, a broken link to a document |
| `SEV3` | stredná | medium | 🟡 | harder to understand or slower to use: list semantics, language of parts, quality of alternative text, `aria-current`, context of numbers |
| `SEV4` | nízka | low | ⚪ | minor, with no effect on completing the task; optional fixes (`remark: optional`) usually sit here |

- Rate for the worst-affected user group on the path where the problem occurs.
- A re-rating changes the footer code and the Basecamp tag (`boost_tags.py`), never the ID.
- An outside scale (a tester's priorities) enters through a mapping table stated in the list notes; the Android
  blind-test list is the precedent.

## 4. Class codes

| Code | Class | sk |
|---|---|---|
| `CLF` | failure | porušenie |
| `CLR` | recommendation (best-practice) | odporúčanie |
| `CLD` | defect (functional) | funkčná chyba |
| `CLL` | other-legal | iná právna oblasť |

They let a search count conformance (failures only — what the statement and the report's status rest on) and hand
lists to their recipients (defects to development, other-legal to the owner's legal side).

## 5. Codes and the search rule

Basecamp's search, measured: several words are combined with
**AND**; a query word matches **every word that begins with it** (`nvd` finds "NVDA", `1.4`
finds "1.4.11"); hyphens split words. Natural words therefore fail as codes — `AND` (453 hits), `WEB` (319), `IOS`
(102), `SEV` (197), `TAB` (151), `AUTO` (80) — and **every target, device, cycle and origin code must have zero hits
in the project's Basecamp before its first use** (`basecamp search <code> -p <project> --all`). `finding_ids.py
codes` runs that check. The project code is the exception: Basecamp search is filtered by project and GitHub by
repository, so it only has to be unique among projects.

| Facet | Codes |
|---|---|
| severity | `SEV1` `SEV2` `SEV3` `SEV4` |
| class | `CLF` `CLR` `CLD` `CLL` |
| target | registered per project; for example `WEB` website · `WAP` web app · `APK` Android app · `IPA` iOS app |
| device | `FFP` phone · `FFT` tablet — app targets only, and only when the form factor is known |
| cycle | `R0` initial audit · `R1`, `R2` … retests |
| origin | `OGA` `OGX` `OGH` `OGM` (§ 2) |

The registry is audits/_projects/projects.yaml: project code, name, Basecamp project,
targets (code → kind, URL or package, audit folder), cycles with dates. Only this computer writes it.

## 6. The footer and how it is embedded

**Embedding is a per-audit decision agreed with the client** — the brief's `finding_ids.embed`:

| `embed` | Where the footer goes | Trade-off |
|---|---|---|
| `none` (default) | nowhere outside: `fid:` in the drafts and the audit folder's ledger only | nothing changes for the client; IDs work internally (cross-references, retest planning, reports) |
| `description` | the very end of each published finding, after the text and the screenshots | an edit, no notification; travels with the finding (copy, export, GitHub mirror); rewrites keep it |
| `comment` | one comment per finding | Basecamp notifies every subscriber of the to-do (one notification per finding); the description stays untouched; searchable in Basecamp like the description |

GitHub issues get the footer at the end of the body whenever `embed` is not `none` (an issue body edit notifies
nobody).

The footer itself is one spacer and one paragraph of fixed `Key: value` lines (keys always English; the severity and
class words in the brief's language):

```
Finding-ID: SHP-APK-261007-H05
Search: SEV1 CLF APK R0 OGH
Severity: critical · Class: failure
Target: Android app com.example.app (production) · TalkBack
Origin: hybrid — blind tester's report, written up by AI
Cycle: initial audit, October 2026
Related: SHP-IPA-261009-H04 (counterpart)
External: PROJ-123
```

- `Search:` carries the codes in a fixed order — severity, class, target, devices, cycle, origin — so a person or an
  AI can parse it with one regex. `Related:` and `External:` (the client's tracker keys, e.g. Jira) appear only when
  there is something to say.
- Example searches: `SEV1 CLF APK` (critical Android failures), `CLD WAP`,
  `"SHP-APK-261007-H05"` (one finding). Because of AND, `SEV1 SEV2` finds nothing — search each level.
- In Basecamp the block is `<p dir="auto"><br></p><p dir="auto">Finding-ID: …<br>Search: …<br>…</p>` — the house
  markup, nothing for Basecamp to normalise; as a comment, the same paragraph without the spacer. On GitHub
  `gh_bodies.py` ends the body with the same lines after a rule. **Labels** (`sev1`, `clf`, the target code in lower
  case, the cycle `r1`) are planned, not built yet.
- Generated, never typed: from the draft's front matter and the ledger, so the two cannot drift.

## 7. Records

- **Draft front matter** `fid: SHP-WAP-261008-X05`. (Not `id:` — in intake drafts `id:` is the Basecamp to-do id.)
  Optional, read by `assign` and the footer: `origin: A|X|H|M` (who first raised it — write it when drafting; without
  it `assign` takes the target's registered origin or infers one and flags it), `devices: FFP, FFT`,
  `related: SHP-IPA-261009-H04 counterpart; SHP-WAP-261008-X16 see-also`, `external: PROJ-123`.
- **Ledger** `finding-ids.json` in each audit folder — `fid` → to-do id, draft key, created, origin, target,
  devices, cycle, related, external, status, history. **One writer per audit folder:** the computer that runs an
  audit allocates its IDs, so two computers can never hand out the same number (the iOS audit on another computer
  writes only its own folder).
- **Index across targets** — generated on demand by `finding_ids.py`, kept outside a cloud-synced folder; never edited.

Relations (typed): `counterpart` (the same problem on another target), `same-root` (one cause, e.g. a design-system
colour), `regression-of`, `remainder-of` (the unfixed part of a partial fix), `duplicate-of`, `see-also`.

## 8. Retests

- A retested finding **keeps its ID** and gets a history entry: cycle, date, result, tested version or build, who
  checked, evidence. In Basecamp a comment and the to-do's status; on GitHub a comment and close or reopen.
- A problem first seen in a retest gets a new ID with its cycle (`SHP-WAP-R1-…`) and a typed relation to the finding
  it came from.
- Result codes for the footer (`Retest: R1 …`) are settled at the first retest, tested against Basecamp search like
  the others.

## 9. Backfill of published findings — non-destructive

`scripts/finding_ids.py` (run from the project folder `_projects/<CODE>/`):

1. `collect` — read-only: every to-do of every target's list (all groups, open and completed) and their comments;
   the client's tracker keys and fix reports come from the comments.
2. `propose [--cycle R1]` — IDs, footers and relation candidates as `proposal.md` for sign-off; nothing is written
   into `overrides.yaml` in the project folder, keyed by to-do id: `origin: {<to-do>: A|X|H|M}`,
   `relations: [[<to-do>, <to-do>, counterpart]]`, `drop_relations: [[<to-do>, <to-do>]]`; then `propose` again.
3. `freeze` — after the user's sign-off: `approved.json` and every ID reserved in its audit folder's ledger. A later
   `propose` keeps reserved IDs (and their origin); `freeze` refuses a proposal that would move an approved ID, and
   `apply --go` refuses any ID that is not the approved one.
4. `apply` — dry run by default; `--go` writes. Per to-do: fresh read, stop if it changed since `collect`, snapshot,
   append the footer (or replace an existing one) without touching anything before it, PUT with **every** field
   resent (title, description, assignees, completion subscribers, dates; `notify` false — a field left out may be
   cleared), verify (old visible text intact as a prefix, attachment count, assignees, footer present), then write
   the ledger and the draft's `fid:` (into the `_batch` section when the draft is split from one). The first failure
   stops the run and prints the restore command.
5. **Pilot acceptance** on the first few to-dos before the rest: look at them in Basecamp; `check --todo … --search`
   (the quoted ID and `SEVn <target>` must find each one — proof that Basecamp indexes the edited description); and
   `apply --todo …` again as a dry run, which must say `SAME` for each (proof that the stored footer is recognised,
   so a second run can never add a second footer).
6. `restore SNAPSHOT` puts a to-do back exactly as snapshotted; `check` compares every stored footer with the proposal.

With `--via description` the steps above edit the descriptions; with `--via comment` they post (or update) one
comment per to-do and leave the description alone — `restore` then trashes the comment it created or puts back the
old comment text. `apply --go` refuses to run without `--via`: the choice is agreed with the client (§ 6). Either way
pilot on three or four to-dos of different shapes (screenshots, assignees, a colleague's to-do) first.

**Later rewrites keep the footer.** `create_todos.py update` and `build_notes.py` carry a stored footer over exactly
as they carry over the screenshots, and `boost_tags.py --from-text` reads the finding's text without it (its
"Severity:" line would otherwise compete with the body's). A re-rating or re-classification is published by running
`propose` and `apply` again — the footer is replaced, the ID stays.

## 10. New audits — IDs from the start

1. The brief: `finding_ids: {project, target, cycle, embed}`; the project and target are registered first
   (`projects.yaml`, codes checked with `finding_ids.py codes`). `audit_config.py check` validates the block.
2. Drafts as usual, with `origin:` when you know it.
3. In the audit folder, when the drafts are final: `finding_ids.py assign` (dry run), then `assign --go` — `fid:`
   into every draft without one (today's date, Bratislava time; the `_batch` section when a draft is split from
   one) and the IDs reserved in the folder's ledger.
4. `build_new.py` refuses a draft without `fid:` when `embed` is not `none`, and writes the footer lines into
   `out/<key>.meta.json`; `create_todos.py todos` ends the description with the footer (`description`) or posts it as
   a comment (`comment`); `create_todos.py update` keeps it; `gh_bodies.py` ends the issue body with it.
5. A retest: add `R1` to the registry, set `finding_ids.cycle: R1` in the retest's brief, and its new findings get
   `SHP-WAP-R1-…` IDs.
