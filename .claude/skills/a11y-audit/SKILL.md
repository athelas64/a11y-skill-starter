---
name: a11y-audit
description: >-
  Run a deep web-accessibility audit (WCAG 2.2 AA, EN 301 549) of a live site or web app and collect verified,
  evidenced findings: a Playwright harness (axe-core, HTML_CodeSniffer, IBM, validators) on every page state,
  plus checks engines miss — keyboard walk, obscured focus, target size, reflow, text spacing, hover contrast,
  field borders (1.4.11), state indicators lost in contrast themes (EN 11.7) — interaction tests (focus after AJAX
  steps, live regions, errors),
  embedded widgets, HTML e-mails, generated PDFs, CSP-blocked resources, screen-reader runs through the a11y-nvda
  skill, and evidence screenshots with redaction. Use whenever the user asks to
  audit, test or check accessibility (prístupnosť) of a site, page, portal or app, run "a full set of
  accessibility audits", test with NVDA or a screen reader (čítač obrazovky), find WCAG violations, or prepare
  findings for Basecamp/GitHub — even if they only give a URL. Android apps (object: mobile — phone and tablet
  emulators, TalkBack) are tested through the a11y-android-app skill from the same brief. Every audit runs from a
  brief, audit.yaml, in its own folder (an empty folder gets the template copied in first). Writing up and publishing
  is the a11y-review skill.
---

# a11y-audit — test a site and collect evidenced findings

> **For any agent (Claude Code, Antigravity CLI and others).** Paths start at the project folder; `S` and `<skill>` stand
> for this skill's folder in `.claude/skills/`. Where a step names a sub-agent or a model (Opus, Sonnet, Fable) and your
> tool has none, do the step yourself, in the same order. "Ask the user" and "wait for the go" always mean: stop and wait
> for an answer.

The output of this skill is a set of **verified** findings with evidence (engine reports, measurements, test logs,
screenshots) in the audit folder. Writing them up in the house structure and publishing them to Basecamp or GitHub
is the job of the **a11y-review** skill, which reads what this skill produces.

## 0. The brief — `audit.yaml` and `instructions.md` in the audit folder, read before anything else

Every audit runs in its own folder, and that folder carries the brief in two files: **`audit.yaml`** — the settings (object of
testing, input, legal frame, standard and level, statement check, output channels, output language, NVDA, models
for sub-agents, login, mail, extras) — and **`instructions.md`** — the user's own words. `S = <skill>/scripts`:

1. `python S/audit_config.py check` — validates the brief and prints a summary, or lists what is missing.
2. **No `audit.yaml`** (a new, empty folder): `python S/audit_config.py init` copies the two templates
   (`assets/audit.template.yaml`, `assets/instructions.template.md`) into the folder. **Stop there** and ask the user to fill it in; continue when they
   say it is ready. Until December 2026 both parts were one file, `AUDIT.md`; such
   folders work as they are. `audit_config.py migrate` splits an `AUDIT.md` (or converts an even older `audit.json`) — only
   when the user asks for it.
3. **Honour what the brief says without asking again; ask only for the fields `check` lists as MISSING**, in one
   round. Read `instructions.md` too — it can narrow or widen the scope.
4. Things the brief cannot know are still agreed with the user: states that need them (qualified signing with an
   eID card), test data you are about to create on the target (keep a list, offer cleanup), and what already
   exists in the output channels (other auditors' issues) — re-checked right before publishing (a11y-review
   rule 3).

Rules that follow from the brief:

- **Read-only targets:** `input.read_only` (default on production) — never submit anything that creates data or
  sends mail out; fill forms with fictitious data and stop before the final submit.
- **Secrets never live in the folder** (it syncs to a cloud-synced folder). `login.secrets` holds only references —
  `keyring:a11y/<id>/<name>` (Windows Credential Manager) or `env:<VAR>`. The user stores a secret once with
  `! python S/audit_secrets.py set <id> <name>` (hidden prompt); scripts receive it as `A11Y_SECRET_<NAME>` through
  `audit_secrets.py run -- <command>`, never printed or logged. Session files stay in `~/.cache/…`, read-only in tests.
- **Login:** magic-link flows read the mailbox named in `mail.provider` (HEY: the `hey` skill/CLI); `manual` = the
  user signs in once in a window you open.
- **Sub-agent models:** `agents` names a model per role (`nvda_planner`, `nvda_driver`, `nvda_retest`, `explorer`,
  `tools`, `writer`, `final_review`). Use the declared model **without asking** — the brief is the user's answer; ask only when a role
  you need is missing. Every report of a sub-agent's work names the model that did it (the NVDA report always).
- **Screen reader (NVDA) is opt-in:** `nvda.enabled` in the brief is the user's choice for this audit (paired or
  unattended, browsers). Even when enabled, an unattended run pauses before launching and waits for the user's
  explicit go in the session (step 4) — unless the brief says `nvda.wait_for_go: false`, which is that go given in
  advance (for unattended overnight audits).
- **Apps (`object: mobile`):** the `mobile:` block names the platform, the app's package and the running devices
  (AVDs the user created and started — phone, tablet). The testing is the **a11y-android-app** skill: setup check
  of every device, Phase A with TalkBack off (accessibility tree, keyboard, device-setting states), Phase B with
  TalkBack (planner → driver → verifier, one re-test; `agents.talkback_*`, `mobile.talkback.wait_for_go`). Sections
  2–4 below are web-only; sections 5–6 (verify, hand over) apply unchanged, with `where:` instead of `url:` in the
  drafts. A mobile brief without `mobile.app` and `mobile.devices` is an intake of someone else's report: no testing.
- **Statement:** with `statement.check`, the accessibility statement is checked by the **a11y-statement** skill —
  presence, template and date at the start, claims vs reality after the findings are verified. Always call it;
  never skip it silently.
- **Output language** (`language`) and **publish classes** (`publish_classes`: failure, best-practice, functional,
  other-legal per channel) are read by the a11y-review skill. Record every candidate with its class; functional
  bugs and other-legal notes are kept, not dropped.

## 1. Tools (once per machine)

`bash <skill>/scripts/setup_tools.sh` installs everything into `~/.cache/a11y-audit/tools` (outside a cloud-synced folder —
node_modules there would sync and lock) and writes the wrapper `~/.cache/a11y-audit/tools/a11y`. Every `.cjs`
script runs through it: `a11y <script.cjs> [args]` (relative paths resolve against your current folder). A script
that exists in your current folder (or an absolute path) runs as is — that is how per-audit specs (screenshots,
states, probes) run; any other name is looked up in the skill's `scripts/`. Needs Node, system Chrome, Java (Nu
validator), Python with pikepdf/PyMuPDF/Pillow for PDF work, PyYAML (the brief) and `keyring` (secrets).

Portable tools live in the skill folder itself (synced, kept out of git): `bash <skill>/scripts/setup_verapdf.sh`
→ `tools/verapdf`, `bash <skill>/scripts/setup_browsers.sh` → `tools/browsers/chrome` (Chrome for Testing, stable) and
`tools/browsers/firefox` (Firefox release unpacked with `/ExtractDir` — nothing installed or registered). The harness
and the probes take `--browser cft` for the portable Chrome, `--headed` for a real, visible window and `--ua
normal|headless|<string>` for the identity (default `normal`: never `HeadlessChrome`); the same as `A11Y_BROWSER`,
`A11Y_HEADED=1`, `A11Y_UA` for every script at once (`lib/browsers.cjs`; `summary.browser` records what ran). When
the brief or the user asks for real browsers, run everything headed — the machine is the agent's while it runs, and
the user is told beforehand not to touch, hover over or type into the test windows. The portable Firefox is driven
through Puppeteer (WebDriver BiDi) for cross-checks — Playwright cannot drive it; a11y-nvda's `nvda_drive.py launch
firefox-portable|chrome-portable` for screen-reader runs. A fixed browser version per audit makes results reproducible and independent of the
user's own (beta) browsers. Browser profiles are always temporary and filled only from `assets/persona.json`
(fictitious person, public test card number) — never the user's real profile or data.

## 2. Map the site and define states

Read the code if it is available (routes, templates, front-end controllers) — it tells you which states exist and
often shows defects directly (no keyboard handlers, `alert()` messages, missing `lang`). Explore with
`a11y explore.cjs <url> [steps…]` (prints the ARIA tree — what a screen reader gets). Ad-hoc probe scripts run
through the wrapper from the tools folder: write files with paths built from `process.env.A11Y_CWD` (the audit
folder), not relative paths, or they land in `~/.cache/a11y-audit/tools`. The harness and `explore.cjs` mask the
values of password fields and of `A11Y_SECRET_*` in what they write and print; a probe that captures the DOM or an
accessibility tree itself must do the same. Then write states files in the
audit folder — `states-public.cjs`, `states-auth.cjs` — exporting `{ base, states: [{label, url, setup?, auth?,
viewport?, wait?}] }`. One state = one page in one condition (menu open, file selected, error shown, step 2 of a
wizard). Turbo/AJAX partial URLs are not pages; drive them through the UI in `setup`.

States can also be written as data: `scenarios/*.json` in the audit folder (url, role, steps: click, fill, select,
check, upload, press, waitFor), run with `a11y audit.cjs <skill>/scripts/scenarios_states.cjs` — the format is in the
script's header. **Coverage:** with the repo at hand, after the first harness run, `python <skill>/scripts/coverage.py
--repo <repo checked out at the tested commit> --reports reports` lists the templates no state rendered and the
role-dependent templates seen in one role only (signed-in vs anonymous) — add states for them or note why they are
out of scope. It shows the pages a first pass usually misses

## 3. Run the harness

```
a11y audit.cjs states-public.cjs
a11y audit.cjs states-auth.cjs --auth C:/Users/<me>/.cache/a11y-audit/auth/state.json
python <skill>/scripts/aggregate.py axe|htmlcs|ibm|borders|forcedstates|hover|focus|target|reflow|spacing|struct
python <skill>/scripts/aggregate.py patterns|interact|nav
python <skill>/scripts/validate.py
```

~30–60 s per state with all checks (the `interact` check clicks up to `--interact-max` buttons, each from a fresh
load, with every non-GET request blocked); `--skip` to drop checks, `--only` for some states, `--no-frames` when an
iframe crashes axe, `--timeout` per state. Besides the engines the harness runs the **pattern heuristics**
(`patterns`: list markup, numbered steps, link/button purpose, roleless tab stops, links acting as buttons,
`aria-current`, colour-only state, asterisk, passwords, autocomplete, overlays, English text, skip-link target,
search/sitemap, navigation inventory) and **scripted interactions** (`interact`: disclosures and `aria-expanded`,
Escape and focus return, modal dialogs, skip link incl. repeated use and back-navigation, cookie banner, key
listeners). What each check means, its known false positives and how to judge
borderline output: `references/checks.md` — read it before turning any engine hit into a finding.

**Overlays:** the harness blocks known overlay scripts on every state, so the audit grades the site itself. Add one
state (normally the home page) with `overlay: true` to document what the overlay changes and whether its own toolbar
is accessible; report the overlay as bad practice (`overlay` pattern). **Site-wide extras** from the brief: `python
S/sitemap.py <url> --reports reports` (search and sitemap), `python S/links.py --reports reports` (broken links — tier,
same-TLD scope and budget come from `extras.broken_links`; a stopped run keeps tier 1 in `reports/_links.json`; run it
in the background), `aggregate.py media` (media inventory → `--conditions video=…`), `python S/spelling.py <repo>` and then
`spelling_review.py review` (texts; the user decides, only accepted fixes become a PR; public repos may go to the
public LanguageTool, private ones need `--server`), `python S/clauses.py report --object web --conditions …`
(EN 301 549 clause table for the report), and the **a11y-statement** skill when `statement.check` is on.

## 4. Test what engines cannot

Engines find a third of the problems; the `patterns` and `interact` checks cover part of the rest. Script the
remaining interactions (patterns in `references/manual-tests.md`):
focus after every step/dialog/AJAX update, disclosure and menu states, Escape and focus return, live-region
announcements of status messages, error identification and association, drag-only interactions (look for
pointer-only handlers in the code), auto-dismissing notifications, contrast themes, language of parts, PDFs and
e-mails the product generates (`pdfcheck.py`, `tagged_pdf.cjs` as a tagged input), embedded widgets on a host page.
A screen-reader pass (NVDA) is not replaced by the accessibility tree — plan it and say whether it was done. It is
the **a11y-nvda** skill (also usable on its own): after the harness and the verification of the candidates, the
planner (`agents.nvda_planner`, Fable) writes `nvda/scenario.yaml` from this audit's evidence — the mandatory
components (page language incl. inappropriate switches, skip link forward and reverse, landmarks and headings,
informative eyebrows, menus incl. menu in menu in desktop and responsive mode, collapsible content, dialogs, iframes
in and out, autocomplete and autofill, live regions, tables, media, documents) plus every candidate whose verdict
depends on speech; Sonnet drives (`agents.nvda_driver`) and returns a line-numbered checklist; the planner verifies,
may send **one** narrow re-test to `nvda-retest-driver` (Opus, `agents.nvda_retest`) and writes REPORT.md. Only then
do speech-dependent findings move to the write-up. Every unattended run waits for the user's explicit go in the
session, or takes it from the brief (`nvda.wait_for_go: false`). Call the skill (as with a11y-statement); its steps are not repeated here.

**Things the harness cannot see by itself**: consent banners that hide from automated
browsers (vanilla-cookieconsent `hideFromBots`) — `summary.botHiddenBanner` warns, a state with `{banner: true}`
shows the banner, the cookie interaction unmasks it automatically; resources the site's own Content-Security-Policy
blocks — every other check bypasses CSP, so read `csp.json` / `summary.cspViolations` (a blocked video, script or
font is real for every user). Sites that refuse headless browsers (an audited app, 2026-10-07: 403 from the sign-in
server for `HeadlessChrome`, the app showed only "Spojenie so serverom zlyhalo") — the default identity `--ua normal`
avoids it, `--headed` is the real browser; a state whose ARIA snapshot is just an error alert was not tested.
States that toggle something must be idempotent: the harness reloads a state several
times in the same context, and components such as the GOV.UK accordion remember their state in sessionStorage.

## 5. Verify, then collect evidence

Every candidate is verified before it becomes a finding: reproduce it, measure it (`contrast` via the a11y-review
skill's `contrast.py`), quote real markup and real interface text, look at it in a screenshot. Record what you could
not reproduce. Evidence screenshots: write a small spec with `shots_lib.cjs` (two-colour white + black ring at
capture time, visible on any background; one folder per finding key) and check every image in a contact sheet
(`a11y sheet.cjs out.png 640 img…`) — framing, ring on the right element, the page actually rendered (canvases need time), the right session (logged in or
not). For public outputs capture again with `A11Y_PUBLIC=1` (not `PUBLIC`, which Windows always defines) and `A11Y_REDACT='<regex of personal data>'` (blur at
render time into `shots-public/`; non-DOM images with PIL). Details: `references/evidence.md`.

## 6. Hand over to a11y-review

The audit ends with a11y-review's **final review** (`final_review.py`, sub-agent on `agents.final_review`, default
fable) over everything published — findings, report, statement results. An audit is not finished before it.

Findings → drafts `drafts/NN-key.md` in the house structure (a11y-review `references/finding-structure.md`), evidence
in `shots/<key>/`, harness output in `reports/` (a11y-review's `check_quotes.py` reads it). Every draft carries its
class in the front matter (`class: failure | best-practice | functional | other-legal`). Functional bugs found on
the way (broken links, translations, server errors) get drafts of their own with `class: functional` — they are not
left in a list description, where they never reach GitHub. Best-practice recommendations (the brief's AAA set and
house rules) get `class: best-practice`.

After publishing, a11y-review runs the **final review** of everything published (its own step, on the brief's
`agents.final_review` model).

## Environment notes (Windows, Git Bash, a cloud-synced folder)

- Git Bash rewrites arguments that look like paths (`/dashboard`, `/buckets/1/…`) into `C:/Program Files/Git/…` —
  the wrapper sets `MSYS_NO_PATHCONV=1`; do the same for `basecamp api …` calls typed in Git Bash.
- Git Bash here-documents collapse `\\` — write Python/JS with backslashes or `\n` through files/the editor.
- Node on Windows does not understand `/c/…` paths in `NODE_PATH`; use `C:/…` (the wrapper does).
- Keep caches, node_modules, browser profiles and session files under `~/.cache/…`, never in a synced folder.

## Scripts

| Script | Purpose |
|---|---|
| `audit_config.py` | the brief: `init` (copy the template), `check`, `show`, `get <key>`, `migrate` (from `audit.json`); `load()` for other scripts |
| `audit_secrets.py` | secrets in Windows Credential Manager: `set` / `check` / `delete <id> <name>`, `run [folder] -- <command>` |
| `setup_tools.sh` | install the toolchain outside a cloud-synced folder, write configs and the `a11y` wrapper |
| `audit.cjs` (+ `lib/inpage.js`) | the harness — all automated checks per state |
| `lib/patterns.js`, `lib/interact.cjs` | pattern heuristics and scripted interactions run by the harness (`patterns`, `interact`) |
| `tests/run_tests.cjs` | fixture suite: `a11y tests/run_tests.cjs` from the skill folder — the real harness on `tests/fixtures/`, compared with `tests/expected.json`; run it after every change to the checks |
| `aggregate.py` | group harness results across states by rule/check |
| `scenarios_states.cjs` | states from `scenarios/*.json` (steps as data) — pass it to `audit.cjs` as the states file |
| `coverage.py` | templates no tested state rendered; role-dependent templates seen in one role only (Rails) |
| `codecheck.py` | static source checks — candidates with file:line |
| `sitemap.py` | search and sitemap: XML sitemap(s), lastmod, spot check, navigation vs sitemap, site size, GET search test (2.4.5 + house rules) |
| `spelling.py` (also `--reports reports` for live sites: page texts plus aria-label/alt/title/placeholder; `data/terminology.sk.json`) | spelling, grammar and terminology variants of the app's texts (locale files, code literals) via LanguageTool; hard-coded English text |
| `spelling_review.py` | review loop: `review` → grouped Markdown with a decision line per problem (accept / fix: … / reject / blank); `apply` → branch with the accepted fixes only, diff first, PR with `--pr`; rejects go to an ignore file |
| `media_check.py` | duration, audio stream and loudness of every `<video>`/`<audio>` source (ffprobe/ffmpeg): a silent track = video-only → 1.2.1, not 1.2.2 |
| `links.py` | broken links and missing media in tiers from the brief — 1 own site and domain + `#anchor` targets (2.4.1 for skip links) + everything the page displays wherever it is hosted (images incl. lazy `data-src` and inline backgrounds, video, audio, caption tracks → 1.2.2, iframes — a frame's content, e.g. a social feed, is never followed; YouTube through oEmbed), 2 every clickable link, 3 URLs in text; missing media and documents are severity high; S3/CloudFront 403 for a missing key, unfollowable redirects, unresolvable hosts and error pages served as media count as missing; `--same-tld` (links only); bounded crawl of the start host (GET/HEAD only, robots.txt, variant cap per path, time/request budget, JSON written as it goes); signed-in area via `--auth` |
| `clauses.py` | EN 301 549 v3.2.1 catalogue (`build` from the PDF) and per-clause report from the drafts (`report --object web --conditions …`) |
| `lib/overlays.cjs` | overlay script patterns; the harness blocks them unless a state says `overlay: true` (`--keep-overlays` keeps all) |
| `validate.py` | html-validate (a11y preset) + Nu validator over the captured DOMs |
| `explore.cjs` | open a page (optionally logged in), run steps, print the ARIA tree; never writes the session unless `A11Y_SAVE_AUTH=1` |
| `shots_lib.cjs` | `mark`, `shotAround`, `tabTo`, `runSpecs` for evidence screenshots; `lib/redact.js` for public copies |
| `crop.cjs`, `sheet.cjs` | crop/downscale a screenshot; vertical contact sheet for reviewing many images |
| `pdfcheck.py`, `tagged_pdf.cjs` | PDF accessibility facts (tags, /Lang, title, untagged content, field /TU); a tagged test input |
| `verapdf.py`, `setup_verapdf.sh` | PDF/UA-1 machine checks with the portable veraPDF in `tools/verapdf` (Matterhorn failure conditions → EN 301 549 10.x); compare the product's output with its tagged input |
| `setup_browsers.sh`, `lib/browsers.cjs` | portable Chrome for Testing and Firefox in `tools/browsers`; `--browser chrome|cft` for the harness and probes |
| `autofill.cjs` | 1.3.5 probe: Chrome's own autofill fills every form with the persona; per field Chrome's type and whether it used the `autocomplete` token or guessed (`inferred`, `off`, `ignored`, `unfilled` candidates); needs http(s), cards only on https; `--serve <dir>` for local pages; test: `tests/test_autofill.cjs` |
| `nvda_drive.py`, `nvda_log.py` | forwarding stubs — the NVDA tools moved to the **a11y-nvda** skill (2026-10-06) |
| `legal_update.py` | legislation as Markdown in `references/legal/`: the wording in force from Slov-Lex (78/2020, 95/2019, 351/2022) and EUR-Lex (WAD, EAA, 2018/1523); rerun before an audit when the README date is old |

## Reference files

| File | When to read |
|---|---|
| `assets/audit.template.yaml` | the settings of the brief — every field with its default and allowed values |
| `assets/instructions.template.md` | the free-text part of the brief |
| `references/checks.md` | before judging harness output — coverage, criteria, false positives, decision rules |
| `references/manual-tests.md` | when scripting interaction tests, e-mail, PDF and embedded-widget checks |
| `references/evidence.md` | before capturing screenshots, redacting, or handing over to a11y-review |
| `references/legal/` | the legal frame of the brief (`legal:`) as Markdown — read the act before citing it; README lists sources and wording dates |
| a11y-nvda skill | screen-reader runs: protocol, component catalogue, NVDA guide (moved from `references/nvda*` on 2026-10-06) |
| a11y-android-app skill | `object: mobile` on Android: device setup, Phase A (TalkBack off), Phase B (TalkBack runs), driving the emulators |

