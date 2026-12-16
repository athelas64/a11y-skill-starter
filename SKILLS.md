# All the skills in this project

Start with **a11y-check**. The others are the tools of a professional accessibility audit. They are longer, need more
programs, and were written for one auditor's work, so expect to adapt them.

| Skill | What it does | Mac | PC |
|---|---|---|---|
| **a11y-check** | Checks one page and writes findings. Made for learning | tested | tested |
| **a11y-audit** | Audits a whole website: axe-core, HTML_CodeSniffer, IBM and HTML validators, keyboard, focus, zoom, contrast, broken links, PDFs, screenshots | not tested | tested |
| **a11y-nvda** | Tests a page with the NVDA screen reader: presses the keys, records what NVDA says | no: NVDA is for Windows only | this version not tested yet |
| **a11y-statement** | Checks an accessibility statement against the EU and Slovak model, or drafts one | not tested | tested |
| **a11y-review** | **Basecamp reporting**: turns verified findings into clear to-dos with screenshots and publishes them to Basecamp, to GitHub or into a report | not tested | tested |
| **a11y-android-app** | Tests Android apps in an emulator, with and without TalkBack | not tested | tested |

"Tested" means that the author uses the skill on that system, not that it works on every computer.

## What each one needs

| Skill | Install first |
|---|---|
| a11y-check | Node.js, then `npm install` |
| a11y-audit | Node.js, Google Chrome, Java, Python with `pip install -r requirements.txt`, then `bash .claude/skills/a11y-audit/scripts/setup_tools.sh` (on a PC in Git Bash) |
| a11y-nvda | Windows, [NVDA](https://www.nvaccess.org/download/), [Python](https://www.python.org/downloads/) |
| a11y-statement | Python with `pip install -r requirements.txt` |
| a11y-review | the same. For Basecamp also its command-line tool: `.claude/skills/a11y-review/references/basecamp.md` |
| a11y-android-app | [Android Studio](https://developer.android.com/studio) with an emulator, Python with `pip install -r requirements.txt` |

## How to start one

Open the project folder in your agent and say what you want:

> Use the a11y-audit skill to audit https://example.org. Start with the brief.

The brief is two files in the folder of the audit. `audit.yaml` holds the settings, for example the address, the standard and
the language. `instructions.md` is for anything you want to say in your own words.

> Use the a11y-statement skill to check the accessibility statement of https://example.org.

> Use the a11y-nvda skill to run demo/nvda-scenario.json. Tell me what will happen before you start.

> Use the a11y-review skill to put the findings from reports/broken/findings.md into my Basecamp test project. Show me every
> text before you publish it.

## Public documents you can use

| Document | Where |
|---|---|
| WCAG 2.2: criteria and common failures (W3C) | `.claude/skills/a11y-check/references/wcag.json` |
| EU directives on web accessibility (WAD) and on products and services (EAA), in Slovak | `.claude/skills/a11y-audit/references/legal/` |
| Slovak acts 95/2019, 78/2020 and 351/2022 | the same folder |
| EU model accessibility statement in English, German, Czech and Slovak; the Slovak ministry's model; a Nordic template for the EAA | `.claude/skills/a11y-statement/references/templates/` |
| EN 301 549: list of clauses | `.claude/skills/a11y-audit/references/en301549-v3.2.1.json`; [the standard itself at ETSI](https://www.etsi.org/deliver/etsi_en/301500_301599/301549/03.02.01_60/en_301549v030201p.pdf) |
| Slovak translation of WCAG 2.1 (candidate) | [on the web](https://s3.eu-central-1.amazonaws.com/w3c-wcag-2.1-sk/index.html) |
| NVDA User Guide and key commands, in English and Slovak | `.claude/skills/a11y-nvda/references/nvda/` |

Who owns them and on what terms: [NOTICE.md](NOTICE.md).

## Related project

[easy-to-read](https://github.com/athelas64/easy-to-read): a skill that writes and checks easy-to-read texts.

## Rules for all of them

- Audit only websites and apps that are yours, or that you may test.
- Use a test account, never your own data. Do not write passwords into files.
- NVDA tests press real keys on your computer. Read what will happen before you say yes.
- Check every finding yourself before you send it to anyone.
- Basecamp and GitHub notify real people. Practise in a test project, and read every text before you say yes.
