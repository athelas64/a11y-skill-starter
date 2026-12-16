# a11y-skill-starter

Accessibility skills for AI agents, made for students. Run them, read them, then change them into your own. They work in
[Antigravity CLI](https://antigravity.google/docs/cli) and [Claude Code](https://code.claude.com/docs/en/overview).

**Before the class: [BEFORE-CLASS.md](BEFORE-CLASS.md)**, what to install on a Mac or a PC.

**In the class: [GUIDE.md](GUIDE.md)**, step by step.

**All the skills and public documents: [SKILLS.md](SKILLS.md)**.

In short, with [Node.js](https://nodejs.org/) 22 or newer:

```
npm install
npm run demo
```

This checks a practice page that has barriers on purpose and writes a report. The checks work without an agent. An
agent also judges the results, looks for what the checks missed and writes the findings.

## What is inside

| Path | What it is |
|---|---|
| `BEFORE-CLASS.md` | what to install first |
| `GUIDE.md` | the step-by-step guide |
| `SKILLS.md` | all the skills, what they need, and the public documents |
| `AGENTS.md` | notes for AI agents |
| `demo/` | the broken page, the repaired page, the answers and a sample NVDA test |
| `.claude/skills/a11y-check/SKILL.md` | the instructions the agent follows |
| `.claude/skills/a11y-check/checks/` | one file for each check; add yours here |
| `.claude/skills/a11y-check/scripts/check.mjs` | opens the page, runs the checks, writes the report |
| `.claude/skills/a11y-check/references/` | how to write a finding; WCAG names and failures from W3C |
| `.claude/skills/a11y-*/` | the professional skills |
| `.agents/skills.json` | tells Antigravity CLI where the skills are |
| `test/test.mjs` | checks that the checks still work |

An automatic check finds only some barriers. A report without findings does not prove that a page is accessible.

## Licence

© 2026 Milan Regec.
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): use it, change it and share it, name the author, and do not
use it commercially. Full text in [LICENSE](LICENSE).

Documents by W3C, the EU, MIRRI, ETSI, NV Access and others keep their own licences, see [NOTICE.md](NOTICE.md).
