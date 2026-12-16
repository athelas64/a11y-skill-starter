# Make your own accessibility skill

You will run a small skill that checks web pages, see how it works, and turn it into your own version.

A **skill** is a folder with instructions for an AI assistant. This one also has a small program that opens a page in a
browser and tests it. The program finds what a computer can find. Claude judges the results and looks for the rest. You
decide whether Claude is right.

**No paid Claude plan?** Claude Code is not part of the free plan. You can do steps 1, 2, 3, 5, 6B and 7 without it, and
step 4 tells you what to do instead.

## 1. Install the tools

Do everything in [BEFORE-CLASS.md](BEFORE-CLASS.md). It has the steps for Mac and PC, and a check at the end.

## 2. Make your own copy

1. On the project's GitHub page, choose **Use this template → Create a new repository**. Now you have your own copy, and
   you can change anything in it.
2. On the page of **your** copy, choose **Code → Open with GitHub Desktop**. As the place, choose a folder in your home
   folder. Avoid folders that sync to iCloud or OneDrive, such as Desktop and Documents on many computers: the sync gets in
   the way of the installation.

   Without a GitHub account: choose **Code → Download ZIP** on the project's page and unpack it.
3. Open a terminal **in the folder**. In GitHub Desktop, use the **Repository** menu: **Open in Terminal** on a Mac,
   **Open in PowerShell** or **Open in Command Prompt** on a PC.

   With the ZIP: on a Mac, right-click the folder in Finder → **New Terminal at Folder** (it may be under **Services**). On a
   PC, right-click the folder → **Open in Terminal**.
4. Install the two packages the program needs:

   ```
   npm install
   ```

   **Windows:** if you see "running scripts is disabled on this system", type `npm.cmd` instead of `npm`, here and in
   every later command: `npm.cmd install`, `npm.cmd run demo`. Nothing is wrong with your computer; this is its
   normal setting.

**Or let your agent do it.** Start Claude Code (or another coding agent) in the folder and write:

> Read GUIDE.md and do step 2, number 4, for me. Then run the demo. Tell me what each command does before you run it.

## 3. Run the checks

```
npm run demo
```

You should see this:

```
Checked: Campus Bikes

  violation  1.4.3           Elements must meet minimum color contrast ratio thresholds (1×)
  violation  3.1.1           <html> element must have a lang attribute (1×)
  violation  1.1.1           Images must have alternative text (1×)
  violation  4.1.2           Form elements must have labels (1×)
  violation  2.1.1, 4.1.2    The element reacts to a click but cannot be reached with the keyboard (1×)
  review     2.4.7           The element looks the same with and without keyboard focus (3×)
  review     2.4.4           The link text does not say where the link leads (1×)
```

Now look closer:

1. Open `demo/broken.html` in your browser. Put the mouse away and try to book a bike with Tab and Enter only.
2. Open `reports/broken/report.md` in a text editor and read it.
3. Find **one barrier that the report does not mention**. There are five.
4. Check the repaired page: `npm run check demo/fixed.html`. Compare the code of the two pages.

The answers are in `demo/ANSWERS.md`.

## 4. Let Claude use the skill

In the same folder, start Claude Code:

```
claude
```

The first time, it asks you to sign in and whether you trust the folder. Then type:

```
/a11y-check demo/broken.html
```

Claude asks before it runs the program. Read what it wants to run, then allow it. At the end, open
`reports/broken/findings.md` and be strict:

- Did Claude find the five barriers that the program missed?
- Did it report something that is not true? Check the quoted code.
- Could a web author repair the page from this text alone?

**Without Claude Code:** open any AI chat and attach `SKILL.md`, `finding.md` (both are in `.claude/skills/a11y-check`),
`report.md`, `page.html` and `page.png` (from `reports/broken`). Ask: "Follow SKILL.md from step 2 and write the findings
here."

## 5. See how it works

Open the folder in a text editor such as VS Code. The skill is in `.claude/skills/a11y-check`. macOS hides folders that
start with a dot: press **Cmd + Shift + .** in Finder to show them.

This is what happens when you type `/a11y-check`:

1. `SKILL.md` tells Claude what to do, step by step.
2. `scripts/check.mjs` opens the page and runs every file in `checks/`.
3. The program writes `report.md`: what it found.
4. `references/finding.md` tells Claude how to write it up.
5. Claude writes `findings.md`. You check it and hand it over.

Read `SKILL.md` first. It is plain English, not code.

## 6. Make it yours

Do A, B and C in this order. Each one changes one file.

### A. Give it your name

In `SKILL.md`, change the two lines at the top:

- `name:` is the command. With `name: anna-check` you type `/anna-check`. Use small letters and hyphens.
- `description:` tells Claude **when** to use the skill. Write the words people would really say.

Leave the folder name as it is. Start `claude` again and try your command.

### B. Add a check

The map on the practice page has the alternative text `IMG_2041.jpg`. That is a file name, not a description, and no
check notices it. W3C calls this failure [F30](https://www.w3.org/WAI/WCAG22/Techniques/failures/F30).

1. Copy `checks/_template.mjs` and name the copy `alt-filename.mjs`.
2. Change it to this:

   ```js
   export const name = 'alt text';

   export async function run(page) {
     const where = await page.evaluate(() => [...document.querySelectorAll('img[alt]')]
       .filter((img) => /\.(jpe?g|png|gif|svg|webp|avif)$/i.test(img.alt.trim()))
       .map((img) => ({ html: img.outerHTML })));

     if (!where.length) return [];
     return [{ id: 'alt-filename', type: 'violation', wcag: ['1.1.1'], title: 'The alternative text is a file name', where }];
   }
   ```

3. Run `npm run demo`. The list now has one more line.
4. Run `npm run check demo/fixed.html`. It must still find nothing. **A check that reports a good page is worse than no
   check.**

You can also ask Claude to write a check. Tell it how you will test it:

> Add a check to the a11y-check skill that finds images whose alternative text is a file name. Start from
> checks/_template.mjs. It must report demo/broken.html and must not report demo/fixed.html. Run both and show me the
> output.

### C. Change the findings

Edit `references/finding.md`. This file decides what you get. Ideas: findings in your own language, a short version for a
manager, a table, a different scale of severity. Run the skill again and compare.

### Ideas for your next check

| Barrier | WCAG | W3C failure | How hard |
|---|---|---|---|
| The page title is empty of meaning ("Untitled", "Home", "Document") | 2.4.2 | F25 | easy |
| The page reloads by itself (`<meta http-equiv="refresh">`) | 2.2.1 | F41 | easy |
| `tabindex` above 0 changes the order of the Tab key | 2.4.3 | F44 | easy |
| A short bold paragraph looks like a heading | 1.3.1 | F2 | hard: use `review`, not `violation` |

For each one, first add the barrier to a copy of `broken.html`. Otherwise you cannot know that your check works.

## 7. Test it and share it

1. Open `test/test.mjs` and add the id of your check (`'alt-filename'`) to the list `EXPECTED`.
2. Run `npm test`. It says that the broken page gives exactly the findings you expect, and the fixed page gives none.
3. Commit your changes in GitHub Desktop and push them. `node_modules` and `reports` stay out by themselves.
4. In your README, say what you changed and which barriers your version cannot find.

Keep `LICENSE` and `NOTICE.md` in your version and write what you changed. You may share your version, but not sell it or use
it for paid work: the licence is CC BY-NC 4.0.

## Before you check a real website

- Check public pages only. Do not sign in, and do not use the skill to send forms.
- Check a few pages, not a whole site in a loop.
- With Claude, the content of the page goes to Anthropic. Do not check pages with personal data.
- Show the owner the findings before you publish them.
- Never write "this page is accessible". Say what you checked and what you did not.

## When something goes wrong

| You see | Do this |
|---|---|
| `node` or `claude` is not found | Close the terminal, open a new one. If it does not help, install it again. |
| Windows: "running scripts is disabled on this system" | Type `npm.cmd` instead of `npm`, for example `npm.cmd run demo`. |
| `Cannot find package 'playwright'` | You skipped `npm install`, or the terminal is in another folder. |
| `No browser found` | Install Chrome, or run `npx playwright install --only-shell chromium` (Windows, if scripts are disabled: `npx.cmd`). |
| `/a11y-check` is not in the list | You started `claude` in another folder. Close it, open the terminal in the project folder, start again. |
| `ERROR  alt-filename.mjs: …` | Your check has a mistake. The message says what is wrong and in which line. The other checks still work. |
| A live page gives an error or an empty report | Some websites block automatic browsers. Choose another page. |
