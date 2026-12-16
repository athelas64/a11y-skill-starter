# a11y-skill-starter

A small accessibility-checking skill for [Claude Code](https://code.claude.com/docs/en/overview), made for students. Run
it, read it, then change it into your own.

**Before the class: [BEFORE-CLASS.md](BEFORE-CLASS.md)**, what to install on a Mac or a PC.

**In the class: [GUIDE.md](GUIDE.md)**, step by step.

In short, with [Node.js](https://nodejs.org/) 22 or newer:

```
npm install
npm run demo
```

This checks a practice page that has barriers on purpose and writes a report. The checks work without Claude. With
Claude Code, `/a11y-check demo/broken.html` also judges the results, looks for what the checks missed and writes the
findings.

## What is inside

| Path | What it is |
|---|---|
| `BEFORE-CLASS.md` | what to install first |
| `GUIDE.md` | the step-by-step guide |
| `AGENTS.md` | notes for AI assistants other than Claude Code |
| `demo/` | the broken page, the repaired page and the answers |
| `.claude/skills/a11y-check/SKILL.md` | the instructions Claude follows |
| `.claude/skills/a11y-check/checks/` | one file for each check; add yours here |
| `.claude/skills/a11y-check/scripts/check.mjs` | opens the page, runs the checks, writes the report |
| `.claude/skills/a11y-check/references/` | how to write a finding; WCAG names and failures from W3C |
| `test/test.mjs` | checks that the checks still work |

An automatic check finds only some barriers. A report without findings does not prove that a page is accessible.

## Licence

© 2026 Milan Regec, Faculty of Arts, Comenius University Bratislava.
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): use it, change it and share it, name the author, and do not
use it commercially. Full text in [LICENSE](LICENSE).

The WCAG names and failures come from W3C and keep W3C's licence, see [NOTICE.md](NOTICE.md).
