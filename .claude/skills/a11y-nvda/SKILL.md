---
name: a11y-nvda
description: Screen-reader testing with NVDA for accessibility audits — plan a scenario from the audit's evidence, drive NVDA unattended (or paired with the user) in Firefox and Chrome, verify the transcripts, run at most one narrow re-test, and hand quoted, line-numbered evidence to the findings. Use whenever the user asks to test with NVDA or a screen reader (čítač obrazovky), re-test a component with NVDA, check how something is announced, check language switching, skip links, menus, dialogs, iframes, autofill or PDFs with a screen reader — inside a full audit (called by a11y-audit, reads audit.yaml) or on its own for a page, a component or a fix, without the full review.
---

# a11y-nvda — screen-reader tests with NVDA

> **For any agent (Claude Code, Antigravity CLI and others).** Paths start at the project folder; `S` and `<skill>` stand
> for this skill's folder in `.claude/skills/`. Where a step names a sub-agent or a model (Opus, Sonnet, Fable) and your
> tool has none, do the step yourself, in the same order. "Ask the user" and "wait for the go" always mean: stop and wait
> for an answer.

## Quick start: the sample test

Windows only. `demo/nvda-scenario.json` is a sample test of the practice page, with an explanation of every field.

```
python .claude/skills/a11y-nvda/scripts/nvda_drive.py plan demo/nvda-scenario.json
```

`plan` presses no key. Tell the user the number of keys and the minutes it prints, and that they must not touch the keyboard
or mouse until it ends; clicking another window stops it. **Wait for a clear yes.** Then, in this order:

```
python .claude/skills/a11y-nvda/scripts/nvda_drive.py launch chrome demo/broken.html --confirmed
python .claude/skills/a11y-nvda/scripts/nvda_drive.py nvda-start --confirmed
python .claude/skills/a11y-nvda/scripts/nvda_log.py start --note "Campus Bikes"
python .claude/skills/a11y-nvda/scripts/nvda_drive.py run demo/nvda-scenario.json
python .claude/skills/a11y-nvda/scripts/nvda_log.py save reports/nvda/campus-bikes.txt
python .claude/skills/a11y-nvda/scripts/nvda_drive.py close
python .claude/skills/a11y-nvda/scripts/nvda_drive.py nvda-quit
```

Always run the last two, also after an error. (`launch edge` uses Microsoft Edge.) Then compare the transcript with `expect`
in the scenario, step by step: heard, partly heard or not heard, each with the exact words of NVDA.

On a Mac, NVDA does not run. The user can do the steps in `do` by hand with VoiceOver and tell you what they hear.

The output is evidence: NVDA transcripts (`reports/nvda/*.txt`, keys and speech from NVDA's own log), a line-numbered
checklist per scenario, screenshots, and `reports/nvda/REPORT.md` with the interpretation. Findings are written by
a11y-review; the automated audit is a11y-audit, which calls this skill when its brief has `nvda.enabled`.

## Modes

| Situation | What to do |
|---|---|
| Inside an audit (a11y-audit § 4, after the harness and the verification of candidates) | read the audit folder's `audit.yaml` (`nvda:` block, `agents:` roles), plan from its `reports/` and `notes/candidates.md`, then the full sequence below |
| Standalone: one page, a component, a fix, a re-check | ask for the URL(s) and what to test, write a short scenario (same template), run it, verify, report — no brief needed; results go to the folder the user names (default: a new folder under `audits/`) |
| Retest of published findings after fixes | a new first run in the retest folder (`round: first` — `round: retest` is only the escalation below), `run --only` for the subset: the to-dos whose verdict depends on speech, the components the fixes added, documents only where the developer asked. Acrobat stays a paired step |
| Paired session (the user drives NVDA, you write the steps and read the log) | `references/protocol.md` → *Paired sessions* |

## The sequence (planner → driver → verifier, one re-test at most)

1. **Configuration** — nothing to set. `nvda-start` runs NVDA with its own temporary settings (English, eSpeak NG, log
   level Input/output, no add-ons), so the settings of the person's own NVDA are never touched. It refuses to start
   while another NVDA is running: that person may need it. `nvda-start --own-settings` uses their settings instead;
   `nvda_config.py check` then says whether they fit.
2. **Plan** (`agents.nvda_planner`, default Fable; Opus allowed) — from the audit's evidence write
   `nvda/scenario.yaml` (`assets/scenario.template.yaml`): which pages and components, why (candidate / finding /
   mandatory component), exact keys from `references/nvda/audit-keys.md`, stop conditions, what to record, the
   expected result, follow-ups. The mandatory components are in `references/scenarios.md` (page entry and language,
   skip link forward and reverse, landmarks and headings, eyebrows, menus incl. menu in menu in desktop and
   responsive mode, collapsible content, dialogs and banners, iframes in and out, forms with autocomplete and
   autofill, live regions, tables, media, documents).
   **Browsers (house rule 12. 11. 2026): Chrome is primary.** The first entry of `browsers:` (Chrome — by far
   the most used browser) runs every scenario; a second browser runs only the scenarios the planner marks
   `second_browser: {run: true, benefit: "…"}`, where it can add evidence (`references/scenarios.md` → *Second
   browser*). The brief's `nvda.browsers` gives the order; when the brief's instructions or the user ask for both
   browsers in full, the planner marks every scenario `run: true`.
   `nvda_drive.py plan nvda/scenario.yaml` prints per browser the scenarios, keys and estimated minutes — the
   duration you tell the user in step 3.
3. **Go** — an unattended run sends real keys: tell the user what runs, for how long, that keyboard and mouse stay
   untouched and nothing may take the focus; wait for an explicit go in the session. `nvda-start` and `launch`
   refuse without `--confirmed`. **Go in advance:** a brief with `nvda.wait_for_go: false` is the user's go for
   every unattended run of that audit, the one re-test included — do not stop to ask; run from the audit folder
   (`nvda_drive.py` reads the brief) and quote the brief as the go in the driver brief and in REPORT.md.
4. **Drive** (`agents.nvda_driver`, default Sonnet) — the driver gets `references/driver-brief.md` filled in, runs
   the scenario (`nvda_drive.py run nvda/scenario.yaml`, or step by step), saves the transcripts and returns
   `nvda/checklist.md` **as text** (sub-agents cannot write report files): one row per step — done yes/partial/no,
   exact quote, transcript line(s), note. No interpretation in the checklist.
   **Status window:** `nvda-start` opens a compact window that never takes the focus (second screen top-right, else
   bottom-right of the primary screen; hidden for the moment of every `shot`), and `run` keeps it current —
   browser n/m, part, scenario n/m, step, keys done / planned, estimated end, the last NVDA utterances. The user sees
   what runs and when it ends without touching anything. `status-note TEXT` adds a line; `--no-status-window` switches it off.
5. **Verify** (the planner's model) — `nvda_log.py grep <transcript>` first (every hit accounted for), then every
   checklist row against the transcript: *confirmed*, *wrong step* or *missing information*.
6. **One re-test, never more** — if a wrong or missing row matters for a finding, write `nvda/retest.yaml`
   (`round: retest`; only the affected elements, each with `reason`, exact steps, start point, expected evidence,
   stop condition). It is an escalation: the agent `nvda-retest-driver` (Opus, medium effort) runs it, after the
   user's go. `nvda_drive.py run` marks `nvda/state.json` as "retest used" before the first key and refuses a second
   re-test; its later parts (the second browser, the part after a gate) run with `--continue`, which accepts only the
   same, unchanged file (sha256 in the state). A technical abort is not retried. What stays unresolved is reported as „not confirmed with a screen
   reader“ (with the evidence that exists) or offered for a paired session.
7. **Report** — the verifier writes `reports/nvda/REPORT.md` (model names, NVDA/browser/synth versions, per scenario
   the quotes with line numbers, whether the re-test loop was used and for what), updates the candidates and
   drafts. Only now do speech-dependent findings move to the write-up. For every scenario that also ran in the
   second browser the report says whether it changed a verdict — the benefit actually realised, the record that
   keeps the browser policy honest (an earlier audit, 12. 11. 2026: both browsers in full, no verdict changed; the differences
   were wording, table sizes and window names).

## Rules learned the hard way

- Keys only from `references/nvda/audit-keys.md` / `keyCommands.md`; never NVDA+F1 or NVDA+F7 in unattended runs
  (their windows cannot be closed by injected keys); the welcome dialog off for the run (`nvda_config.py check`).
- NVDA tabs from the browse caret, and `control+home` puts the caret *on* the first element — when that is the skip
  link, the next `tab` goes past it. The announcement
  after `control+home` is the skip-link evidence, `tab` then tests the second stop and `shift+tab` the way back onto
  it; "first Tab stop" itself is settled keyboard-only (protocol → *Unattended runs*).
- Judge what was said against what a sighted user gets, not against "something was announced": an autocomplete that
  says only „3 položky“, a search that filters silently, are incomplete. `references/scenarios.md` §10–11 list the information each component owes.
- Launch the browser before NVDA and check `NVDA+t` before the first key (other apps can hold NVDA's focus); a `goto`
  away from a page with typed data may raise the browser's leave dialog — answer it on purpose (protocol →
  *Unattended runs*).
- When `run` itself fails (a script error — not a refused key, not a foreign window): `nvda_log.py mark`, send that
  step's keys by hand with `key`, go on with `run --only` for the remaining scenarios and report the deviation with the
  mark's line (R1, S04: a bare YAML key `3` arrived as an integer; fixed in `press()`).
- Nobody types anywhere during a run, not even in the orchestrator's terminal: a focus change while `goto` types
  the address sends the letters into the page as quick-navigation keys, and Enter then follows a link. Stop the browser's run at any foreground change during a `goto`; the
  check in the script itself is planned. The status window exists so the user never has to ask.
- A single-letter batch stops at the first „no next …“ (`--repeat` does it by default); say-all is bounded by content
  (`--until`), not seconds — with eSpeak at high rate the same seconds read much more.
- A step with `until` is a precondition: `run` stops the scenario when its target is not heard and skips the
  continuation scenarios (no `page:`) after it. Before that guard, a missed `until` let the next Enter activate a
  button the scenario forbade. Still: an
  Enter on anything that opens, sends or deletes is driven by hand once the speech is checked.
- Zoom: `zoom N` uses numpad + one key per second. Firefox drops faster presses and now steps 10 % up to 200 %
  (10 = 200 %, 15 = 300 %); it announces nothing, so check the zoom in a screenshot. Chrome says „Lupa: N %“.
- The scripts need PyYAML, unless the scenario is a `.json` file.
- Record error messages verbatim and write "cause not determined by this run"; causes are the verifier's job.
- One screenshot per visible state; `shot` warns when an image is identical to the previous one.
- Privacy: at log level Input/output NVDA writes every key in every application to `%TEMP%\nvda.log`. No real
  passwords; only the saved transcript goes to the audit folder.
- PDFs: `pdf_gate.py` first — an untagged PDF is never tested with NVDA; it is an automatic failure (1.3.1 …, high).
  Acrobat's „Prepare document for screen reader“ is not a remediation; cloud auto-tagging stays on and is recorded
  when it happens (protocol → *PDFs in Acrobat*).

## Scripts

| Script | Purpose |
|---|---|
| `nvda_config.py` | `check` / `apply` (backup first) / `restore` the audit configuration in nvda.ini |
| `nvda_drive.py` | unattended runs: `nvda-start` (opens the status window), `launch` (portable browsers from a11y-audit `tools/browsers`, `--window-size`), `key` (`--repeat`, `--stop-on`, `--until`), `goto`, `zoom`, `type`, `read`, `shot` (hides the status window), `plan SCENARIO.yaml` (per browser: scenarios, keys, minutes — no key sent), `run SCENARIO.yaml` (re-test lock; Chrome-primary browser policy; progress to the status window), `status-window start\|stop`, `status-note TEXT`, `close`, `nvda-quit` |
| `status_window.ps1` | the status window: compact, never activated (WS_EX_NOACTIVATE), double-buffered lines redrawn only on change, red while NVDA runs; reads `~/.cache/a11y-nvda/run/status.json` and the speech lines of NVDA's log; closes 15 min after „done“ |
| `nvda_log.py` | transcripts from NVDA's log: `start`, `mark`, `show --step`, `save`, `grep` (numbered, the verifier's first pass), `parse`, `follow`, `status` |
| `pdf_gate.py` | before any NVDA test of a PDF: TAGGED (`/StructTreeRoot`, `/MarkInfo /Marked`, marked content) or UNTAGGED → no NVDA test, automatic failure; exit 1 on untagged |
| `nvda_docs.py` | regenerate `references/nvda/` from the documentation installed with NVDA (after every NVDA update) |
| `test_nvda_log.py` | tests of the transcript parser |
| `test_nvda_drive_plan.py` | tests of the plan logic: browser policy (primary all, second browser only `second_browser.run`, `parts:` per browser, legacy files), key count, ETA |

## References

| File | When |
|---|---|
| `references/protocol.md` | before any session: configuration, paired and unattended runs, reading and quoting transcripts, checklist, verification, the re-test loop |
| `references/scenarios.md` | when planning: the catalogue of components and steps |
| `references/driver-brief.md` | the brief handed to the driver (and to the re-test driver) |
| `references/nvda/` | NVDA 2026.2 User Guide and Commands Quick Reference, en + sk; start at `audit-keys.md` |
| `assets/scenario.template.yaml` | scenario and re-test files |
| `tests/fixtures/lang-switch.html` | language-switch check after NVDA/engine changes |

