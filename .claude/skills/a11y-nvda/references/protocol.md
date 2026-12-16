# Screen-reader checks with NVDA

The accessibility tree (`explore.cjs`, `computedName`/`computedRole`) shows what a browser exposes. It does not
show what a screen reader makes of it: browse-mode rendering, what is announced on focus change, whether a live
region is spoken, what happens in focus mode. For those, the user drives NVDA and you read what NVDA said from
its log. The transcript is the evidence; a quote from it goes into the finding ("NVDA oznámi „…“").

## What is where

| File | Use |
|---|---|
| `references/nvda/audit-keys.md` | the commands an audit uses, English and Slovak names, desktop and laptop keys, § links. Start here when writing steps for the user |
| `references/nvda/index.md` | every chapter and section (§ number, id, English and Slovak title). Find the section, then open its chapter file |
| `references/nvda/<lang>/userGuide/NN-*.md` | the User Guide, one file per chapter, `en` and `sk` (same file names, same anchor ids) |
| `references/nvda/<lang>/keyCommands.md` | the Commands Quick Reference; Slovak key names ("numerická 5") are only here |
| `scripts/nvda_log.py` | turns NVDA's log (or a Speech Logger file) into a transcript |
| `scripts/nvda_docs.py` | regenerates `nvda/` from `C:\Program Files\NVDA\documentation` after an NVDA update |

Lookups: `grep -rn 'id="ElementsList"' nvda/*/userGuide` finds a section in both languages;
`grep -n -i 'zoznam prvkov' nvda/sk/userGuide/*.md` finds a Slovak term. Cite sections as
"Používateľská príručka NVDA 2026.2, časť 6.2 Zoznam prvkov" — the § numbers follow NVDA's own contents.
Never write a key binding from memory: take it from `audit-keys.md` or `keyCommands.md`.

## Configuration for audits (2026-10-06)

`python scripts/nvda_config.py check` shows it; `apply` sets it after a backup (`nvda.ini.bak-<date>-<synth>`),
only while NVDA is not running (NVDA rewrites nvda.ini on exit). Agree with the user before changing their NVDA.

| Setting (nvda.ini `[speech]`) | Audit value | Why |
|---|---|---|
| `synth` | `espeak` (eSpeak NG, bundled) | voices for sk, en, cs, uk, de, hu …, so automatic switching really happens; very high rates |
| `[[espeak]] voice / rate / rateBoost` | `sk` / `100` / `True` | Slovak default; maximum rate (raised from 60 by the user, 21. 10. 2026) — only the text output in the log is evidence |
| `autoLanguageSwitching`, `autoDialectSwitching` | `True` | the page's `lang` drives the voice; marks `‹xx›` in the transcript |
| `reportLanguage` | `True` | NVDA *speaks* every switch away from the default language — an inappropriate switch (Slovak text marked `lang="en"`) appears in the transcript as speech, not only as a mark |
| `reportNotSupportedLanguage` | `speech` | invalid codes (`ua`, `cz`) stay audible as „… (not supported)“ |
| `[general] loggingLevel` | `IO` | keys and speech in `%TEMP%\nvda.log` |

With RHVoice (until 2026-10-05) only Slovak existed: NVDA said „English (not supported)“ and kept the Slovak
voice. With eSpeak NG that annotation disappears for supported languages — the evidence is the spoken language
name plus the `‹xx›` mark. NVDA logs speech when it is queued, not when it is spoken, so the engine does not change
key-by-key timing; it changes say-all (paced by real speech). Run `tests/fixtures/lang-switch.html` after any NVDA
or engine change: correct switches, Slovak text marked `en`, English without `lang`, invalid `cz`/`ua`, dialects,
a language switcher — each case must be visible in the transcript.

## Planned runs: planner → driver → verifier (one re-test at most)

1. **Planner** (`agents.nvda_planner`, Fable by default; Opus allowed) writes `nvda/scenario.yaml` from the audit's
   evidence: candidates whose verdict depends on speech, every component class of `references/scenarios.md` the
   site has, one representative page per template; exact keys, stop conditions, what to record, the expected
   result, follow-ups ("if the first stop is not the skip link: …"). Browsers: the first entry of `browsers:` is
   primary (Chrome) and runs everything; every scenario gets `second_browser: {run: true|false, benefit: "…"}` —
   `run: true` only where `scenarios.md` → *Second browser* names a reason. Then `nvda_drive.py plan` for the
   duration; the orchestrator tells the user that figure with the go request.
2. **Driver** (`agents.nvda_driver`, Sonnet) gets `references/driver-brief.md` with the paths filled in, runs the
   scenario (`nvda_drive.py run`) and returns `nvda/checklist.md` as its final message — one row per step:
   `step | done (yes/partial/no) | exact quote | transcript line(s) | note`, written after `nvda_log.py save` from the
   saved file (`nvda_log.py grep FILE REGEX` gives line numbers). A quote without a line number is not accepted;
   interpretation only on lines starting „Interpretation:“. Sub-agents cannot write report files — the
   orchestrator saves what they return.
3. **Verifier** (the planner's model): `nvda_log.py grep FILE` (default pattern: not supported, unavailable, no next,
   errors, language marks) — account for every hit; then each checklist row against the transcript: **confirmed**,
   **wrong step** (the driver did something else, or the step could not show what it should — e.g. Tab from a caret
   that skipped the skip link), **missing information** (not done, stopped early, no line number, one more key
   needed).
4. **Re-test — once per audit.** Only if a wrong/missing row matters for a finding: `nvda/retest.yaml` with
   `round: retest`, only the affected elements, each with `reason`, start point, exact steps, expected evidence and
   stop condition; no new scope (an element the first run never touched only if a verified finding depends on it).
   Escalation: the agent `nvda-retest-driver` (Opus, medium effort) runs it after the user's go (in the session,
   or in advance with the brief's `nvda.wait_for_go: false`). `nvda_drive.py run`
   sets `nvda/state.json` → `"retest": "used"` before the first key and refuses a second re-test file; the parts of
   the one re-test (per browser, after a gate) run with `--continue`, which accepts only the same, unchanged file
   (its sha256 is stored with the first part). A technical abort (foreign window, NVDA crash) is not retried. Unresolved items: „not confirmed with a screen reader“ with the
   evidence that exists, or a paired session with the user — a claim resting only on speech is not published as
   confirmed.
5. **REPORT.md** by the verifier: models, NVDA/synth/browser versions, per scenario the quotes with transcript line
   numbers, what could not be done, whether the re-test loop was used and for which elements. Findings that depend
   on speech move to the write-up only after this. a11y-review's final review reads `nvda/state.json` and REPORT.md.

What the first runs taught: the driver misses things in its own transcript, guesses causes and leaves observations
out. So the verifier reads the whole transcript, not only the checklist.

## When NVDA is worth the time

- A finding depends on what is announced: name/role/state of custom widgets (4.1.2), status messages and
  live regions (4.1.3), focus after AJAX/Turbo updates or dialogs (2.4.3), errors (3.3.1), reading order (1.3.2),
  language of parts (3.1.2 — with automatic language switching, on by default, the transcript marks the switch as
  `‹en›`).
- An engine hit is borderline and the real impact decides severity.
- The user disputes a finding, or another auditor reported something you could not reproduce in the tree.

Not for counting things the engines already list (missing alt, contrast).

## The session

**Before** (the user does this; NVDA settings are the user's machine):

- NVDA menu → Preferences → Settings → *General* → **Logging level: Input/output** (sk: *Všeobecné* →
  *Úroveň záznamu* → *Vstup a výstup*). `python nvda_log.py status` shows the saved level; the first
  `show` after a test key confirms that keys and speech really arrive.
- **Privacy, said plainly to the user:** at this level NVDA writes every key and every typed word, in every
  application, in plain text to `%TEMP%\nvda.log` — including text typed into this terminal and what NVDA reads
  from it. No real passwords during a session; use test accounts. Set the level back to *Info* afterwards.
- Note the browser (Chrome is primary; Firefox where the planner names a benefit — `scenarios.md` → *Second
  browser*), the NVDA
  version and the synthesizer/voice (the saved transcript records NVDA version and synthesizer from the log).
- Keep NVDA's defaults unless a test needs otherwise, and say so in the finding when you changed one
  (`audit-keys.md` → *Settings that change what is spoken*).

**During** — you write the steps, the user performs them, you read:

```
python scripts/nvda_log.py start --note "Aplikácia – nahratie dokumentu, Firefox 150"
#   step text for the user, in Slovak, with Slovak command names and keys from audit-keys.md
python scripts/nvda_log.py show --step        # after the user says "hotovo"
python scripts/nvda_log.py mark "krok 2: výber súboru"
...
python scripts/nvda_log.py save reports/nvda/2026-10-03-nahratie-firefox.txt
```

- One step = one action and what it should produce ("Stlačte Tab na tlačidlo Nahrať dokument a potom Enter").
  Short steps keep the transcript readable and make it obvious which key caused which speech.
- To get the facts about a control, ask the user to press **NVDA+F1** on it (*Zobraziť záznam*): NVDA writes the
  navigator object's developer info into the log (name, role, states and, for web content, the IAccessible2
  attributes), and the transcript shows it under `info`. They can close the log viewer that opens.
- Expect noise: when the user switches to the terminal to talk to you, the transcript shows `alt+tab` and NVDA
  reading the terminal. Read a step up to that point.
- Typing is collapsed to `[typing: N keys]`. Use `--typing` only when the typed test data matters, and never
  copy typed content from someone's real data into the audit folder.
- `follow` prints entries live (each typing entry masked as `•`) — useful with a monitor when you want to react
  during a longer step.
- If NVDA restarts mid-session, `show` continues from `nvda-old.log` automatically (it says so).

**After:** only the saved transcript goes into the audit folder (`reports/nvda/…txt`), never `nvda.log` itself,
and the raw log stays in `%TEMP%`. Remind the user to set the logging level back.

## Reading the transcript

```
10:15:02.123  key   NVDA+f7
10:15:02.300  say   Zoznam prvkov | dialóg
10:15:05.010  key   tab
10:15:05.100  say   Nahrať dokument | tlačidlo | ‹en› Drop files here
10:15:09.400        [typing: 12 keys]
10:15:11.000  info  Developer info for navigator object:
                    name: 'Nahrať dokument'
                    role: Role.BUTTON
```

- `key` = NVDA's key name (desktop layout unless it says `kb(laptop)`), same spelling as in `audit-keys.md`.
- `say` = one speech sequence; `|` separates the utterances NVDA spoke with pauses; `↵` is a line break inside
  one utterance; `‹xx›` = NVDA switched the voice to language xx (from the page's `lang`).
- Silence after a key is a result too (nothing announced after an update = no live region, no focus move).
- In a finding quote it in Slovak style: NVDA oznámi „Nahrať dokument, tlačidlo“ — utterances joined with commas,
  exactly as spoken (the voice may mispronounce, the text is what counts). Add the environment line: NVDA version,
  browser and version, synthesizer.

## PDFs in Acrobat

Rules of 2026-10-06:

1. **Gate:** `python <skill>/scripts/pdf_gate.py FILE.pdf` before any screen-reader test of a PDF, in Acrobat or a
   browser viewer. UNTAGGED (no `/StructTreeRoot`, `/MarkInfo /Marked` not true, or no marked content on any page) →
   no NVDA test at all; the finding is an automatic failure of 1.3.1 (plus what `pdfcheck.py` / veraPDF find),
   severity high. Only TAGGED files go on.
2. **Order:** NVDA first, then Acrobat, then the document — Acrobat decides at opening time whether a screen reader
   runs. Acrobat must not be running with the user's own documents (single instance: a new file opens as a tab).
3. **The prepare dialog:** if Acrobat shows „Prepare document for screen reader“ for a tagged file, quote it verbatim
   (it is evidence that Acrobat will not use the document's structure). Anything read after *Continue* is context
   only, labelled „Acrobat-prepared, not repeatable“, never evidence that the document works.
4. **Cloud auto-tagging is left on** (user decision; `HKCU\Software\Adobe\Adobe Acrobat\DC\Access\bEnableCloudBasedAT`).
   Record `Access\iCloudATSuccessFulRuns` before opening the document and after closing Acrobat:
   `reg query "HKCU\Software\Adobe\Adobe Acrobat\DC\Access" /v iCloudATSuccessFulRuns`. When it rose, Acrobat sent
   the document to Adobe's cloud to tag it — write that in the transcript notes and REPORT.md („cloud auto-tagging
   used: <file>, counter <before> → <after>“), together with the setting. (The counter is the only signal found so
   far; whether every cloud run raises it is not proven.)
5. **Header line:** Acrobat version (file version of `Acrobat.exe`), Protected Mode, reading mode, the cloud setting,
   the gate result.

## Paired sessions

The section *The session* above is the paired mode: the user drives NVDA, you write one step at a time and read
the log. Use it for Acrobat (the driver launches only browsers), for anything that needs NVDA's own dialogs
(elements list, log viewer), and for items the single re-test could not resolve.

## Unattended runs (`nvda_drive.py`)

When the user hands over the machine, you can drive the whole session yourself: start NVDA, launch a browser
with a temporary profile, send real keys (SendInput — NVDA's hook sees them as a user's while *Handle keys
from other applications* is on, the default), read the speech after every key, take screenshots, and clean up.
You act as the screen-reader user: decide the next key from what NVDA said.

**Ask first, then wait for the go.** Whether to use NVDA at all is asked in every audit (the audit brief, `audit.yaml` `nvda.enabled`; standalone: the user's request). When
the user opted in, prepare everything that does not touch the desktop (links, test data, NVDA settings while it
is closed), then stop and ask for an explicit go before the first `nvda-start` or `launch`: what will happen, for
how long, that keyboard and mouse must stay untouched, and that nothing else may take the focus — update or
installer dialogs, notifications, other agents or sessions, scheduled jobs. Real keystrokes go to whatever has the
focus; the driver checks the window before every key, but a foreign window still ends the run. Wait for the
answer even if the NVDA step was agreed earlier; both commands refuse to run without `--confirmed`. The one
exception is a go given in advance: an audit brief with `nvda.wait_for_go: false` (for audits that run while the
user is away) — then do not stop; `nvda_drive.py`, run from the audit folder, reads the brief, and the report
quotes it as the go. The preparations above still apply, done by you: desktop unlocked, no screensaver or
Dynamic Lock, nothing scheduled that takes the focus.

```
python nvda_config.py check                                      # audit configuration, welcome dialog off
python nvda_drive.py nvda-start --confirmed                      # only after the user said go
python nvda_drive.py launch firefox "<magic link or URL>" --confirmed   # or chrome
python nvda_log.py start --note "…"; python nvda_log.py mark "FF 18: …"
python nvda_drive.py goto "https://…" --title "…"                # ctrl+L, type, enter, NVDA+t, title check
python nvda_drive.py key tab --repeat 30 --until "Preskočiť"     # stops at the target or at „no next …“
python nvda_drive.py key h --repeat 60                           # headings until „no next heading“
python nvda_drive.py run nvda/scenario.yaml                      # the planned scenario, step by step
python nvda_drive.py shot reports/nvda/shots/ff-18-1.png
python nvda_log.py save reports/nvda/<date>-<topic>.txt
python nvda_drive.py close; python nvda_drive.py nvda-quit
```

**Launch order on a desktop with other apps open** (NVDA's focus can stay in another app): `launch` the browser **first**, then `nvda-start`, then `key NVDA+t` — the
title must name the browser before the first browse-mode key. If it names another app, stop; do not send keys to find
the browser.

**Pages that warn before leaving** (forms with unsaved-data or autosave warnings): `goto` from a page where the run
typed something raises the browser's own leave dialog („Chcete odísť z tohto webu?“ / „Leave site?“). It belongs to
the browser, so the per-key window check accepts it, and the next keys go into it — an Enter meant for the page
answers „Odísť“. `goto` now stops when the dialog appears; answer it on
purpose (`key enter` = leave, `key escape` = stay) and note it, or clear the form before leaving it.

Before you start, check and agree with the user:

- **The session must stay live.** Over Remote Desktop the client window must stay open and not minimised
  (otherwise no input, black screenshots). `GetSystemMetrics(SM_REMOTESESSION)` tells you it is RDP.
- **No NVDA window may need keys.** NVDA runs with uiAccess; Windows drops injected keys and window messages
  sent to its windows (UIPI) and will not move focus away from them. So: turn the welcome dialog off for the run
  (`showWelcomeDialogAtStartup = False` in `%APPDATA%\nvda\nvda.ini` while NVDA is closed — back up the file;
  NVDA rewrites it on exit), and do not press NVDA+F1 or NVDA+F7 — the log viewer or
  elements list they open can only be closed by `nvda-quit`. If it happens: save the transcript, quit, restart.
  The Speech Viewer opening at startup does not take focus and is useful in screenshots.
- Logging level Input/output (and Speech Logger, if wanted — `logAtStartup = 1` makes it log from start; set
  it back afterwards). Save and restore the clipboard if a test copies something.
- Magic-link sign-in: request the link headless, read it from the mailbox, pass it as the browser's start URL.

Pitfalls met: file choosers are opened by a browser helper process (the driver accepts a dialog owned by the
browser's window); `chrome.exe --version` on Windows starts the browser — read the version from the file
(`(Get-Item chrome.exe).VersionInfo.ProductVersion`); while the terminal has focus NVDA reads it aloud (noise in
the transcript between steps — mark steps); Firefox may announce an empty required field as "invalid entry"
(browser behaviour, not a site defect); a disabled focused button is announced as "unavailable".

NVDA tabs from its browse-mode caret, so "where does the next Tab go" is not answered by an NVDA run alone —
repeat it keyboard-only (headless Playwright) before writing about focus order. `control+home` puts the caret on the
first element: when that is the skip link, the next `tab` goes past it to the second stop (an audited site R1, 21. 10. 2026,
transcript lines 82–85 — the planned expectation „first Tab stop = skip link“ could not be met that way).

## Speech Logger (alternative without keystrokes)

The *Speech Logger* add-on (Luke Davis) writes only what NVDA speaks — no keys, no timestamps per line. It is
safer for typing but loses which key caused what. On NVDA 2026.x it is marked incompatible (last tested 2025.1):
install it through the Add-on Store with *Include incompatible add-ons* and confirm the warning. Version 25.1.0
logged correctly on NVDA 2026.2 (3. 10. 2026). Its log folder is **empty by default, so it logs nothing** until
set. Settings → Speech Logger (or `[speechLogger]` in `nvda.ini`: `folder`, `local`, `separator`, `logAtStartup`):
folder `%TEMP%` (outside a cloud-synced folder), local file `NVDA-speech.log`, separator *tab*, timestamps at start and end on.
Toggle logging with NVDA+Alt+L. Then:

```
python nvda_log.py start --file "%TEMP%\NVDA-speech.log"    # expand %TEMP% yourself in Git Bash
python nvda_log.py show --step --sep '\t'
```

NVDA's own log at Input/output remains the default source: it keeps keys, times and NVDA+F1 developer info.

## Screenshots of speech

NVDA menu → Tools → Speech Viewer shows the spoken text in a window — use it only when an image of the speech
helps a reader (e.g. a public issue); the transcript is the primary evidence and is searchable.

## Keeping the docs current

After an NVDA update: `python <skill>/scripts/nvda_docs.py` (needs pandoc and beautifulsoup4; `--langs en sk cs`
for more languages). It reports unresolved links, whether the translation still matches the English structure,
and any audit command that disappeared from the quick reference.
