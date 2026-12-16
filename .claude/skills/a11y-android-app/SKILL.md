---
name: a11y-android-app
description: >-
  Accessibility testing of Android apps on emulators (AVDs), phone and tablet, with and without TalkBack — set up a
  new AVD for testing (developer options, TalkBack's verbose speech log, permissions, speech rate), test with
  TalkBack off (accessibility tree, automated candidates, hardware keyboard, font scale, orientation, dark and
  contrast settings), then plan and drive TalkBack runs through the emulator console, read what TalkBack says from
  its log, verify the transcripts, run at most one re-test, and hand evidenced candidates to a11y-review. Use
  whenever the user asks to test, audit or check an Android app or its tablet version, test with TalkBack, drive or
  set up an Android emulator/AVD for accessibility, check how an app screen is announced, or when an a11y-audit
  brief has object: mobile — even if they only name the app.
---

# a11y-android-app — Android apps, phone and tablet, with and without TalkBack

> **For any agent (Claude Code, Antigravity CLI and others).** Paths start at the project folder; `S` and `<skill>` stand
> for this skill's folder in `.claude/skills/`. Where a step names a sub-agent or a model (Opus, Sonnet, Fable) and your
> tool has none, do the step yourself, in the same order. "Ask the user" and "wait for the go" always mean: stop and wait
> for an answer.

The output is evidence in the audit folder: screenshots and accessibility trees of every screen per device,
automated candidates, keyboard and device-setting screenshots, TalkBack transcripts (`reports/talkback/*.txt`, one
line per action and per spoken fragment), a verified checklist and `reports/talkback/REPORT.md`, then drafts.
Findings are written and published by **a11y-review**; the brief and the overall audit are **a11y-audit**
(`object: mobile`, the `mobile:` block). `S` = this skill's `scripts`.

## Modes

| Situation | What to do |
|---|---|
| **Setup** — a new or wiped AVD | `references/device-setup.md`: the user creates and starts the AVD, signs in to Play, installs the app; you run `android_setup.py check / apply`, then the TalkBack settings adb cannot change |
| **Inside an audit** (a11y-audit, `object: mobile`) | read `audit.yaml` (`mobile:`, `agents.talkback_*`), then `references/protocol.md`: devices → Phase A (TalkBack off) → Phase B (TalkBack runs) → drafts |
| **Standalone** — one screen, one fix, a re-check | ask which app, device and screen; a short scenario (same template), run, verify, report into the folder the user names (default: a new folder under `audits/`) |

The skill never creates, starts, wipes or reinstalls an AVD, and never changes a device the brief does not name.

## The sequence (details: `references/protocol.md`)

1. **Devices** — `python S/android_drive.py devices`; for each device `python S/android_setup.py check <dev> --probe`;
   `apply` what is missing (say what it sets); `info --json > android/device-<form>.json`. Tell the user the runs
   drive the emulators only, and that touching an emulator window during a run spoils it.
2. **Phase A — TalkBack off** (`talkback off`): screen inventory (`shot` + `tree` per screen), `android_check.py`
   candidates, hardware keyboard (`key TAB …`, screenshot per step), the brief's `mobile.states` (`set`, restart the
   app, screenshots, `reset`), contrast from the screenshots with a11y-review's `contrast.py`. `talkback on` at the end.
3. **Plan** (`agents.talkback_planner`, default Fable) — `talkback/scenario.yaml` (`assets/scenario.template.yaml`)
   from the catalogue `references/scenarios.md`, Phase A's evidence and existing findings for the app.
4. **Go** — show the scenario list and wait for the user's go, unless the brief says `mobile.talkback.wait_for_go:
   false` (the go given in advance — quote it in the report).
5. **Drive** (`agents.talkback_driver`, default Sonnet) — `references/driver-brief.md` filled in; `android_drive.py run
   talkback/scenario.yaml`; the driver returns the checklist as text.
6. **Verify** (the planner's model) — every checklist row against the transcript (`grep -n`): confirmed / wrong step /
   missing information.
7. **One re-test, never more** (`agents.talkback_retest`, default Opus) — `talkback/retest.yaml`, `round: retest`; the
   lock in `talkback/state.json` refuses a second one.
8. **Report and drafts** — `reports/talkback/REPORT.md`; drafts with `where:` (no URL), `devices: FFP, FFT`, WCAG
   numbering as in web audits, quotes with file:line; then a11y-review.

## Rules learned the hard way (2026-10-10 spike and build)

- **`adb shell input` never reaches TalkBack**, and a plain `input tap` clicks straight through it. TalkBack sees only
  the emulator console's virtual touchscreen — the `next`, `prev`, `activate`, `touch` commands. The driver refuses
  `tap` / `text` while TalkBack is on.
- **`uiautomator dump` unbinds TalkBack** — trees come from Phase A; `tree` and `tapt` refuse while TalkBack is on.
- **Speech comes from TalkBack's verbose log**, not from the screen: log level VERBOSE is a one-time UI step in
  setup. `locale=null` = the system voice reads it — a Slovak app on an English device is then read by the English
  voice (confirm by ear before reporting 3.1.1).
- **Restart the app after every device-setting change** — the audited app showed font scale 2.0 only after a restart.
- **Turn TalkBack off by removing its entry only** — writing an empty service list switches off the others too.
- TalkBack's own notification permission must be granted (setup does it), or a dialog appears after every TalkBack
  restart and takes the focus.
- *Display speech output* covers the bottom of every screenshot and swallows touches there — off for runs, after
  agreeing it with the user.
- Phone and tablet AVDs report identical model strings — address devices by AVD name or by `phone` / `tablet`.
- Read-only on production: no payment, no messages, no new accounts unless the brief says so; the test account only.

## Scripts

| Script | Purpose |
|---|---|
| `android_drive.py` | `devices`, `info`, `shot`, `tree`, `talkback on/off/status`, `launch/stop/restart`; TalkBack gestures `next`, `prev`, `activate`, `touch`, `swipe`, `angle`, `said`, `step --log`; network `offline` / `online`; plain input `tap`, `tapt`, `text`, `key`, `sh`; states `set …` / `reset`; `run SCENARIO.yaml` (transcripts, re-test lock) |
| `android_setup.py` | `check` (with `--probe`), `apply` (developer options, stay awake, notification permissions, speech rate), `talkback-settings` |
| `android_check.py` | Phase A candidates from trees: unlabelled controls, field labels, same names, 2.5.8 with the spacing exception, the 48 dp guideline, focusable images |
| `tests/test_android_check.py` | fixture test of the checker |

## References

| File | When |
|---|---|
| `references/protocol.md` | before any audit work: folder layout, Phase A, Phase B, gates, drafts |
| `references/driving.md` | before driving: what works and what does not, each marked verified or not |
| `references/device-setup.md` | setup mode, and whenever `android_setup.py check` reports something missing |
| `references/scenarios.md` | when planning: the component catalogue and the re-test rules |
| `references/driver-brief.md` | the brief handed to the driver and the re-test driver |
| `assets/scenario.template.yaml` | scenario and re-test files |

