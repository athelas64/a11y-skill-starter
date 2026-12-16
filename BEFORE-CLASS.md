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
3. **Visual Studio Code**, an editor for code: <https://code.visualstudio.com/>.
4. **GitHub Desktop**: <https://desktop.github.com/>. You also need a free account: <https://github.com/signup>. Sign in to
   GitHub Desktop with it.
5. **Zettlr**, the recommended editor for Markdown (`.md`) files: <https://www.zettlr.com/download>. It is free and open
   source. On a Mac with an M chip, choose **ARM64**. If you use a screen reader, stay with Visual Studio Code: there is an
   [open report](https://github.com/Zettlr/Zettlr/issues/5411) that the file list of Zettlr is silent.

## 3. Install an AI agent (one of these)

| Agent | Account | Cost |
|---|---|---|
| **Antigravity CLI** (`agy`) | Google account | there is a free plan with a weekly limit |
| **Claude Code** (`claude`) | Claude account | needs a paid plan |

**You do not have to buy anything for this class.** Try your personal Google account: a school account may not work.

### Antigravity CLI

**Mac:** open Terminal and paste this line:

```
curl -fsSL https://antigravity.google/cli/install.sh | bash
```

**PC:** open PowerShell and paste this line:

```
irm https://antigravity.google/cli/install.ps1 | iex
```

Then type `agy` and sign in once.

### Claude Code

**Mac:**

```
curl -fsSL https://claude.ai/install.sh | bash
```

**PC:**

```
irm https://claude.ai/install.ps1 | iex
```

Then type `claude` and sign in once.

## 4. For the screen reader test (PC only)

1. **NVDA**, a free screen reader: <https://www.nvaccess.org/download/>. Choose "Install NVDA on this computer". It starts to
   speak at once. To stop it, press **Insert + Q**, then **Enter**.
2. **Python**: <https://www.python.org/downloads/>. Tick **Add python.exe to PATH** in the first window.

If you already use NVDA every day, tell your teacher: the test needs NVDA to itself for a minute or two.

**Mac:** NVDA does not run on a Mac. You will work with a classmate who has a PC, or use VoiceOver, which is already there.

## 5. Check that it works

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

The agent you installed, on both:

```
agy --version
claude --version
```

For the screen reader test, on a PC:

```
python --version
```

You are ready when each line for a program you installed answers with a number, and the number for `node` starts with **v22 or higher**.

## 6. If it does not work

- **"not found" or "not recognized":** close the terminal and open a new one. If that does not help, restart the computer.
- **`node` shows a number below 22:** install the LTS version from <https://nodejs.org/> again.
- **Something else:** copy the whole message and send it to your teacher before the class.
