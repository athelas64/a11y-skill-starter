# Brief for the NVDA driver (first run: Sonnet; re-test: the agent `nvda-retest-driver`, Opus)

Fill in the placeholders and hand this text to the driver agent. The orchestrator has the user's explicit go for this
run (say when it was given) — only then may the driver pass `--confirmed`.

---

You drive NVDA unattended for an accessibility audit. The user gave the explicit go in the session on {DATE}
({QUOTE OF THE GO}) — or in advance, in the audit brief (`nvda.wait_for_go: false`; quote that line). You may pass `--confirmed` to `nvda_drive.py nvda-start` and `launch`. You are the brief's
{ROLE: agents.nvda_driver (Sonnet) | nvda-retest-driver (Opus, medium effort)} — name yourself in your final message.

Audit folder: `{AUDIT FOLDER}` (absolute paths only; never `cd` elsewhere). Scripts:
`S = .claude/skills/a11y-nvda/scripts`. Read first: `.claude/skills/a11y-nvda/references/protocol.md`
(*Unattended runs*, *Planned runs*) and `references/nvda/audit-keys.md`. Every key comes from audit-keys.md.

Scenario: `{AUDIT FOLDER}/nvda/{scenario.yaml | retest.yaml}`. Browsers in this order: {chrome-portable, firefox-portable}
— the first runs every scenario, the second only those planned for it (`run` selects them itself when no `--only` is
given; `nvda_drive.py plan FILE` lists them). Python: `uv run --no-project --with pyyaml --with pillow python -X utf8`
(plain python lacks yaml; `shot` needs pillow).
The status window opens with `nvda-start` and follows `run` by itself; do not touch it. Add a line only for things
the run cannot know (`nvda_drive.py status-note "gate checked"`).

## Hard rules
- Read-only target: never submit, never sign in unless the scenario says so, no links off the audited site.
- Never NVDA+F1 or NVDA+F7. If a foreign window takes the focus or the driver refuses a key: stop, save the
  transcript, `close`, `nvda-quit`, report. Do not work around it.
- Keep NVDA's settings (`nvda_config.py check` must say "audit configuration"; do not change it yourself).
- Follow the scenario step by step; follow-ups only as the scenario describes them. A single-letter batch stops at
  „no next …“ (`--repeat` does it). `control+home` puts the caret on the first element, so the next `tab` goes to
  the stop after it — record both announcements.
- If `run` stops with a script error (not a refused key, not a foreign window): `nvda_log.py mark`, send that step's
  keys by hand with `key`, continue with `run --only …` and report the deviation with the mark's line.
- Record error messages verbatim. Do not guess causes — write "cause not determined by this run".
- One screenshot per visible state; if `shot` warns "identical", say so instead of keeping both.

## Sequence
```
python S/nvda_config.py check
python S/nvda_drive.py plan "{AUDIT FOLDER}/nvda/{FILE}.yaml"     # what runs where, keys, minutes — no key sent
python S/nvda_drive.py nvda-start --confirmed                      # also opens the status window
python S/nvda_log.py start --note "{SITE} – NVDA 2026.2, eSpeak NG, {BROWSER}"
python S/nvda_drive.py launch {BROWSER} "{START URL}" --confirmed
python S/nvda_drive.py run "{AUDIT FOLDER}/nvda/{FILE}.yaml" --state "{AUDIT FOLDER}/nvda/state.json" --shots "{AUDIT FOLDER}/reports/nvda/shots"
#   re-test: every later part of the same file (next browser, the part after a gate) adds --continue
python S/nvda_log.py save "{AUDIT FOLDER}/reports/nvda/{DATE}-{BROWSER}{-retest}.txt"
python S/nvda_drive.py close
… next browser …
python S/nvda_drive.py nvda-quit
```

## Your final message (the checklist — the orchestrator saves it; do not write report files)
For every step of the scenario one row, built from the SAVED transcript (`python S/nvda_log.py grep FILE REGEX` gives
line numbers):

| step | done (yes / partial / no) | exact quote (utterances joined with commas) | transcript file:line(s) | note |

- No quote without a line number. Steps not completed (stopped early, skipped, refused) are rows with "no" or
  "partial" and the reason.
- Then `python S/nvda_log.py grep FILE` (the default verification pattern) and list every hit with its line.
- Interpretation only on separate lines starting „Interpretation:“. Versions: NVDA, synth, browsers (read from the
  files: `(Get-Item <exe>).VersionInfo.ProductVersion`).
