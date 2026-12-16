# Protocol — an Android app audit, phone and tablet

`S` = this skill's `scripts`. Commands run **from the audit folder** (they read `audit.yaml` and write relative to it).
`<dev>` = `phone`, `tablet`, or an AVD name. Every phase runs on every device in `mobile.devices`; a finding that
holds on both is one finding (front matter `devices: FFP, FFT`), not two.

## Folder layout

| Path | What |
|---|---|
| `android/device-<form>.json` | `android_drive.py <dev> info --json` at the start — app version, TalkBack, Android, screen, language |
| `android/baseline-<serial>.json` | device settings before the first `set` (renamed `…-restored-…` after `reset`) |
| `reports/android/<form>/NN-<screen>.png/.xml` | Phase A: screenshot and tree of every screen |
| `reports/android/<form>/candidates.json` | `android_check.py` output |
| `reports/android/<form>/keyboard/`, `states/` | Phase A keyboard and state screenshots |
| `talkback/scenario.yaml`, `talkback/retest.yaml`, `talkback/state.json` | Phase B plan, the one re-test, the lock |
| `reports/talkback/<scenario>-<form>.txt` | transcripts (actions and speech, one line each; quote them as `file:line`) |
| `reports/talkback/checklist.md`, `REPORT.md` | the driver's checklist (written by the verifier from the driver's text), the report |
| `shots/talkback/` | screenshots taken during runs (TalkBack's green focus box is visible in them) |
| `notes/candidates.md` | every candidate with its source, verdict and class |

## 0. Brief and devices

1. `python <a11y-audit>/scripts/audit_config.py check` — the `mobile:` block, the `agents.talkback_*` roles.
2. `python S/android_drive.py devices` — every device of the brief is running. A missing one: ask the user to start
   it; never start, create or wipe an AVD.
3. For each device: `python S/android_setup.py check <dev> --probe`. Missing items: `apply` (say what it sets), the
   UI-only steps in `device-setup.md`. **Display speech output** off for runs — agree with the user first; they may
   want to watch it.
4. `python S/android_drive.py <dev> info --json > android/device-<form>.json`. The app version must be the same on
   all devices; note it in the report.
5. Tell the user, before the first gesture: the runs drive the emulators only (no keys or mouse on the desktop), but
   a touch in an emulator window during a run spoils it.

## Phase A — TalkBack off

`android_drive.py <dev> talkback off` (it changes only TalkBack's entry). Then per device:

1. **Screen inventory.** Walk the app's screens the brief allows (read-only on production): for each screen
   `shot reports/android/<form>/NN-<screen>` and `tree reports/android/<form>/NN-<screen>`. Move with `tapt "<label>"`,
   `tap X Y`, `key BACK`. Note screens that need sign-in, network or data you must not create.
2. **Candidates.** `python S/android_check.py reports/android/<form>/*.xml --device <dev> --json
   reports/android/<form>/candidates.json`. Verify each on its screenshot before it goes into `notes/candidates.md`.
3. **Keyboard.** From the top of each main screen: `key TAB` (and `DPAD_DOWN`, `ENTER` on a control), one screenshot
   per step into `keyboard/` — visible focus (2.4.7, contrast of the indicator 1.4.11), order (2.4.3), traps (2.1.2),
   everything operable (2.1.1). Hardware-keyboard support is part of the test for apps (EN 301 549 11.2.1.1).
4. **States** from `mobile.states`: for each, `set …`, `restart`, screenshot (and tree where layout matters) of the
   main screens into `states/`, then the next state; `reset` at the end and `restart`. Font scale: text that does not
   grow, is clipped or overlaps (1.4.4); orientation: `dumpsys activity activities | grep -E "Letterbox|letterbox"`
   on the tablet, and whether the phone rotates at all (1.3.4); dark and high-contrast text: what disappears.
5. **Contrast** of texts and controls: read the text and background colours from the full-resolution screenshot
   (PIL `getpixel` inside the node's `bounds`; avoid anti-aliased edge pixels) and compute the ratio with
   a11y-review's `contrast.py '#rrggbb' '#rrggbb'` — never by eye.
6. `android_drive.py <dev> talkback on` — confirm "TalkBack on" in the output.

## Phase B — TalkBack runs (when `mobile.talkback.enabled`)

1. **Plan** (`agents.talkback_planner`, default Fable) — `talkback/scenario.yaml` from `assets/scenario.template.yaml`,
   the catalogue in `scenarios.md`, Phase A's evidence and existing findings for the app. Each scenario: `id`, `why`
   (catalogue number / candidate / existing finding), `devices`, `start`, steps with `do`, `record`, `expect`,
   `repeat`/`stop_on`, `shot`. Coordinates from Phase A's trees, per device.
2. **Go.** Show the user the scenario list (ids, why, devices, expected duration) and wait for the go — unless the
   brief says `mobile.talkback.wait_for_go: false`, which is the go in advance; quote it in REPORT.md.
3. **Drive** (`agents.talkback_driver`, default Sonnet) — the driver gets `driver-brief.md` filled in and runs
   `python S/android_drive.py run talkback/scenario.yaml` (or `--only` parts, or step by step with `step --log`). It
   returns the checklist **as text**: one row per step — done yes/partial/no, the exact quote, transcript file:line,
   note. No interpretation.
4. **Verify** (the planner's model) — read every transcript (`grep -n "" reports/talkback/*.txt`), check every checklist
   row against it: *confirmed*, *wrong step*, *missing information*. Write `reports/talkback/checklist.md`.
5. **One re-test, never more** (`agents.talkback_retest`, default Opus) — `talkback/retest.yaml` with `round: retest`
   for the rows that matter for a finding (`scenarios.md` → Re-test). `run` marks `talkback/state.json` "used" before
   the first gesture and refuses a second re-test; later parts of the same file run with `--continue`. What stays
   unresolved is reported as "not confirmed with TalkBack".
6. **Report** — `reports/talkback/REPORT.md`: models used per role, devices (`android/device-*.json`), TalkBack version
   and speech rate, per scenario the quotes with file:line, the re-test (used or not, for what), what was not covered.

## From candidates to drafts (hand-over to a11y-review)

Drafts in `drafts/NN-key.md`, house structure (`finding-structure.md` / `-en.md`), with:

- `where: Android app <version> (production), TalkBack — <screen>` instead of `url:` (the italic lead line), or
  `where: Android app <version> (production) — <screen>` for findings without TalkBack. Name the device form in the
  text when it matters ("on the tablet in landscape").
- `devices: FFP, FFT` (phone, tablet — finding-id.md § 7) when the form factor is known.
- Criteria: WCAG numbers as in web audits (house practice), EN-only clauses as `11.7 (User preferences - EN 301
  549) …`. `python <a11y-audit>/scripts/clauses.py report --object mobile` builds the clause table (Annex A Table A.2).
- Evidence: the transcript quote with file:line, the screenshot (`shots/…`), the tree node (`bounds`, `resource-id`).
- An existing finding for the same problem (an intake list, another report): `related:` and a sentence in the text;
  never a duplicate to-do — the user decides between a new to-do and a comment on the existing one.

Then a11y-review publishes and runs the final review, as for any audit.

## Rules

- Read-only on production: no payment, no message to a real person, no new account unless the brief says so; sign in
  only with the test account. Stop before the last step and record what the last screen shows.
- TalkBack off for the tree, on for Phase B — `tree` and `tapt` refuse otherwise. `talkback off` never writes an empty
  service list over other services.
- Restart the app after every device-setting change; `reset` at the end of Phase A, and before handing the devices
  back.
- Record error messages and announcements verbatim; causes are the verifier's job.
- Screenshots of personal data (the test account's name, e-mail) are redacted for public outputs (a11y-audit
  `evidence.md`).
