# Before the class: what to install

Please do this at home. The downloads are too big for everyone to start them at once on the classroom Wi-Fi.

## 1. Check your computer

| | You need | Where to look |
|---|---|---|
| **Mac** | macOS 14 (Sonoma) or newer | Apple menu → About This Mac |
| **PC** | Windows 11 | Settings → System → About |

You also need to be allowed to install programs. If your computer is older, or belongs to a school or company, tell your
teacher before the class. You can work in a pair.

## 2. Install these (everyone, free)

1. **Google Chrome**: <https://www.google.com/chrome/>. On a PC, Microsoft Edge is enough. Safari and Firefox are not.
2. **Node.js**, the version marked **LTS**: <https://nodejs.org/>. Keep the suggested settings. On a PC, leave the box
   about "tools for native modules" empty.
3. **Visual Studio Code**, a text editor: <https://code.visualstudio.com/>.
4. **GitHub Desktop**: <https://desktop.github.com/>. You also need a free account: <https://github.com/signup>. Sign in to
   GitHub Desktop with it.

## 3. Install Claude Code (only with a paid Claude plan)

Claude Code is not part of the free Claude plan. **You do not have to buy a plan for this class.** Without it, you do one
step in another way.

**Mac:** open Terminal and paste this line:

```
curl -fsSL https://claude.ai/install.sh | bash
```

**PC:** open PowerShell and paste this line:

```
irm https://claude.ai/install.ps1 | iex
```

Then type `claude` and sign in once.

## 4. Check that it works

Close the terminal and open a new one: **Terminal** on a Mac, **PowerShell** on a PC. Type the lines one by one.

**Mac:**

```
node --version
npm --version
```

**PC** (with `.cmd`, because Windows blocks the short form):

```
node --version
npm.cmd --version
```

With Claude Code, on both:

```
claude --version
```

You are ready when each line answers with a number, and the number for `node` starts with **v22 or higher**.

## 5. If it does not work

- **"not found" or "not recognized":** close the terminal and open a new one. If that does not help, restart the computer.
- **`node` shows a number below 22:** install the LTS version from <https://nodejs.org/> again.
- **Something else:** copy the whole message and send it to your teacher before the class.
