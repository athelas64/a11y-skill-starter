# Driving the emulators — what works, what does not

Every line says whether it was **verified** or is **not verified yet**. Do not build a test on an unverified mechanism without trying
it first; record the result here.

## adb and devices

- adb lives in `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe` and is not on PATH. The scripts find it
  (`ANDROID_ADB`, `ANDROID_HOME`, `ANDROID_SDK_ROOT`, then the default path). **verified**
- Several emulators run at once (`emulator-5554`, `emulator-5556` …). Phone and tablet images report the **same**
  product and model strings: identify a device by its AVD name, `adb -s <serial> emu avd name`. `android_drive.py
  devices` lists serial, AVD name and the form from the brief; every command takes an AVD name, a serial, or
  `phone` / `tablet` (resolved through `audit.yaml mobile.devices`). **verified**
- Play images are `user` builds: no root, `adb root` refuses, `sendevent` to `/dev/input` is denied by SELinux.
  **verified**
- Git Bash rewrites arguments such as `/sdcard/…` into Windows paths. The scripts call adb from Python; for a typed
  `adb shell` command set `MSYS_NO_PATHCONV=1`. **verified**

## Input that TalkBack sees — the emulator console

- `adb shell input tap|swipe|keyevent|keycombination` is injected **past** the accessibility input filter: TalkBack
  never sees it (no touch exploration, no gestures, no shortcuts), and with TalkBack on a plain `input tap` clicks
  straight through. The driver refuses `tap` and `text` while TalkBack is on. **verified**
- The emulator console drives the virtual touchscreen, the path a real finger takes: `event mouse X Y 0 1` presses,
  `event mouse X Y 0 0` releases (device 0 = touchscreen, screen pixels in the current rotation, 1:1 in landscape).
  One persistent socket to `127.0.0.1:<port>` (port = the serial's number) with `auth <~/.emulator_console_auth_token>`;
  separate `adb emu` calls are too slow for a swipe. **verified**
- What the driver sends, and what TalkBack does with it — all **verified** on phone and tablet:

  | Command | Gesture | TalkBack |
  |---|---|---|
  | `next` / `prev` | 150 ms swipe right / left through the middle, a third of the width, 8 moves | next / previous item |
  | `activate` | double tap in the middle (80 ms apart) | activates the focused item, wherever the tap lands |
  | `touch X Y` | single tap | explore by touch: focuses the item under the finger |
  | `swipe up|down` | vertical swipe | TalkBack's reading-control gestures — what they do depends on TalkBack's settings; **not verified** |
  | `angle down left` | two-part gesture | TalkBack's Back by default — **not verified** |

- System navigation without TalkBack gestures: `key BACK`, `key HOME` (adb) work whether TalkBack is on or not —
  they are system keys, not a test of TalkBack. **verified for HOME with TalkBack on** (TalkBack announced the home
  screen, „Domov“); BACK takes the same path, not tried with TalkBack on. `launch` / `restart` (monkey, force-stop)
  work with TalkBack on. **verified**
- **Not possible:** multi-finger gestures (two-finger scroll, three-finger swipes, the four-finger triple tap that
  prints the node tree) — the console has one pointer. TalkBack keyboard shortcuts through console `event send
  EV_KEY:…` did not work; a uhid keyboard (`/system/bin/hid`) is untried. Scrolling: moving focus with `next` past the
  visible area scrolls the list.

## Speech as text — TalkBack's verbose log

- TalkBack settings → Advanced settings → Developer settings → *Log output level* = VERBOSE (`device-setup.md`).
  logcat then carries one line per spoken fragment:
  `SpeechControllerImpl: Speaking fragment text="…", utteranceId=…, TtsSpan=…, locale=…, event=type:… subtype:…`.
  The tag is `talkback: <Class>`, so `logcat -s talkback` matches nothing — the driver reads the whole log and filters.
  **verified**
- `locale=null` means TalkBack speaks the fragment with the system voice. A Slovak app on an English device is then
  read by the English voice unless the app marks its language. **verified (log);
  how it sounds: confirm by ear**
- Each gesture command waits until TalkBack has been quiet for 0.9 s (at most 6 s), prints the fragments with
  their event subtype (`TYPE_VIEW_ACCESSIBILITY_FOCUSED`, `TYPE_WINDOW_STATE_CHANGED` …) and clears the log. Speech
  that arrives between two steps is printed as "(late, before this step)" at the next step, so a late toast or
  live-region announcement is not lost. Times in speech lines are the device clock. **verified**
- A new gesture cuts off what TalkBack has not said yet: hints ("Double-tap to activate") are often never logged.
  The audit setup runs TalkBack at 3× (`tts_default_rate 300`), which keeps more of it. **verified (rate set; read
  back)**
- *Display speech output* (TalkBack settings → Visual) shows the speech on screen, in a panel at the bottom centre
  that **swallows touches** there and covers the bottom of every screenshot. Off for runs. **verified**

## The accessibility tree

- `uiautomator dump` **unbinds TalkBack**; it restarts by itself, input during the restart is lost, and the restart can
  raise a notification-permission prompt (TalkBack's own, if not granted). `tree` and `tapt` refuse while TalkBack
  is on, so the tree comes from Phase A. **verified**
- The dump has `text`, `content-desc`, `hint`, `password`, `checkable/checked`, `clickable`, `focusable`,
  `focused`, `scrollable`, `selected`, `bounds`, `resource-id`, `class`, `package` — not `importantForAccessibility`,
  not `labelFor`, not roles beyond the class. React Native texts end with a hair space (U+200A). **verified**
- TalkBack's node tree debugging (enabled in setup) would give the tree as TalkBack sees it, but it is triggered by a
  four-finger triple tap the console cannot send. **not usable yet**

## Keyboard (TalkBack off)

- `key TAB`, `key DPAD_DOWN`, `key ENTER` reach the app as a hardware keyboard would, with TalkBack off: the audited app's
  input focus moved on TAB (the logo became focused, with a faint highlight). Screenshot after each key to judge
  2.4.7 / 2.4.3 / 2.1.2. **verified**

## Device settings (`android_drive.py set …`, `reset`)

| State | How | Status |
|---|---|---|
| `font-scale 1.3 / 2.0` | `settings put system font_scale` | **verified** — the audited app applies it only after the app restarts: restart after every state change |
| `orientation portrait / landscape / auto` | `accelerometer_rotation` 0 + `user_rotation` relative to the natural orientation | **verified** — the phone stayed portrait with the audited app in front (fixed orientation); the tablet letterboxes it |
| `dark on / off` | `cmd uimode night yes / no` | **verified** |
| `density DPI / reset` | `wm density` | not verified |
| `high-contrast-text on / off` | `settings put secure high_text_contrast_enabled` | **verified** — after the app restarts, the audited app's texts get the dark outline |
| `bold-text`, `inversion`, `animations` | `settings put secure … / global …` | not verified |
| `airplane on / off`; scenario actions `offline` / `online` | `cmd connectivity airplane-mode enable / disable` | **verified** — the status bar shows the plane; TalkBack says nothing about it; `run` turns the network back on at the end of a scenario that went offline |

The first `set` saves the device's values in `android/baseline-<serial>.json`; `reset` restores them and renames the
file. **verified**

## System prompts met on these devices

- TalkBack's notification permission ("Allow Android Accessibility Suite to send you notifications?") after TalkBack
  restarts, when it was not granted — `android_setup.py apply` grants it. **verified**
- A fresh tablet: the taskbar education (swipe to "Done"), the letterbox tip "See and do more" (not in TalkBack's
  swipe order: `touch` "Got it", then `activate`), the app's own notification permission. **verified (fork session)**
- Network: the audited app showed its alert „Ste v režime offline“ (offline mode) on both devices at times, although both
  had network. Check the network before a run; a slow host network
  or VPN may be the cause. **seen on 2026-10-10; cause not determined**
