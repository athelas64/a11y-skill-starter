# For AI assistants

This is a teaching project: a small accessibility-checking skill that students run, read and change.

- To check a page, follow `.claude/skills/a11y-check/SKILL.md`. If your tool does not fill in the variables in that file,
  `${CLAUDE_SKILL_DIR}` is `.claude/skills/a11y-check` and `$ARGUMENTS` is the page the student named.
- To set the project up, follow step 2 of `GUIDE.md`. Say what each command does before you run it.
- The student is here to learn. Help with the exercises in step 6 of `GUIDE.md`, but let the student choose what to build,
  and explain every file you change.
- After you change a check, run `npm test`.
- Do not open `demo/ANSWERS.md` unless the student asks for the answers.
