# Reporting to Basecamp: setup and safe writing

Basecamp sends notifications to real people, and it does not keep what you overwrite. Read this page before the first
write of a session.

## Setup

You need a Basecamp account and a project where you may write. **Practise in a test project of your own first.**

1. Install the Basecamp command-line tool (<https://github.com/basecamp/basecamp-cli>, MIT licence).

   Mac, in Terminal:

   ```
   curl -fsSL https://basecamp.com/install-cli | bash
   ```

   PC, in PowerShell:

   ```
   irm https://raw.githubusercontent.com/basecamp/basecamp-cli/main/scripts/install.ps1 | iex
   ```

2. Sign in: `basecamp auth login`. Check it: `basecamp projects list`.
3. In the audit's `audit.yaml`, add `basecamp` to `output:` and fill in the `basecamp:` block (project and list).

Without Basecamp, leave `output: [markdown]`. The skill then writes the same findings into a report.

## Rules

Seen with version 0.9.1 of the tool. Newer versions may behave differently, so check on a test to-do.

1. **Show the text, then wait.** Nothing is published before the user has seen it and said yes.
2. **Make a copy before you change a description.**
   `basecamp todos list --list <list> --in <project> --json > backup.json`
3. **`--description` replaces the whole text, with the screenshots in it.** The answer is still `ok: true`. Screenshots are
   `<bc-attachment>` blocks inside the description. If there are any, use the scripts of this skill: they keep them.
4. **Write Markdown with `--description`, never HTML.** It turns Markdown into HTML and damages HTML. Only
   `basecamp api put` stores HTML as it is; then send the title (`content`) and the `description` together.
5. **A new paragraph needs an empty line.** A single line break becomes a space.
6. **After an error, look before you send again.** The to-do may exist already, and a second call makes a duplicate.
7. **Compare the text, links and number of images, not the exact code.** Basecamp changes links and spaces by itself
   (`scripts/bcverify.py` does this comparison).
8. **If a to-do has comments, add a comment** instead of changing the description.
9. **Read the list again just before you write.** Somebody else may have changed it.
10. **Do not use `-` for "read from standard input"** in `api put` and `files update`. It can overwrite the text with nothing.
    Pass the text as an argument.

On a PC, Git Bash changes addresses that start with `/`. Put `MSYS_NO_PATHCONV=1` before `basecamp api ...`, or use PowerShell.
PowerShell and Git Bash can also damage letters such as č or ž in long texts; the Python scripts of this skill do not.

Tables: Markdown makes only a header row, never a header column. A cell that starts with a number and a full stop
(`20. 8. 2026`) can turn into a numbered list, so look at the result.
