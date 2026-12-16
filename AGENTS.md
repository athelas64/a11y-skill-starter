# For AI assistants

This is a teaching project: accessibility skills that students run, read and change. The skills are in `.claude/skills/`.
Claude Code finds them there; Antigravity CLI finds them through `.agents/skills.json`. `SKILLS.md` lists them all.

- To check one page, follow `.claude/skills/a11y-check/SKILL.md`. Use the other skills only when the student asks for a
  full audit, a statement check, a screen-reader test or an app test.
- NVDA tests press real keys on the student's computer. Say what will happen and how long it takes, then wait for a clear
  yes. Never start NVDA on your own.
- To set the project up, follow step 2 of `GUIDE.md`. Say what each command does before you run it.
- The student is here to learn. Help with the exercises in step 6 of `GUIDE.md`, but let the student choose what to build,
  and explain every file you change.
- After you change a check, run `npm test`.
- Do not open `demo/ANSWERS.md` unless the student asks for the answers.
