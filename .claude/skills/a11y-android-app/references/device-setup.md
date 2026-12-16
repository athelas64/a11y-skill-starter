# Setting up a device for an audit (setup mode)

Needed rarely: once per new AVD, and after an emulator wipe. The device stays in **English** while it is set up
(the labels below are TalkBack 17.0's English ones, read from the tablet's screens on 2026-10-10); the audit may
then run it in the language the brief names (`mobile.devices[].language`).

## What the user does (the skill never creates, starts or wipes an AVD)

1. Android Studio → Device Manager → create the AVD from a **Google Play** system image (TalkBack and the app come
   from Play), the same API level as the audit's other devices. Phone: *Medium Phone*; tablet: *Medium Tablet* (or
   the form factor the client names). Start it.
2. Sign in to Google Play with the audit's **test account** (never a personal one), install the app from Play, open
   it once.
3. Name the AVD in the brief: `mobile.devices: - {name: <AVD name>, form: phone|tablet, …}`.

## What the skill does

```
python S/android_setup.py check <AVD> --app <package>            # the checklist; exit 2 when something required is missing
python S/android_setup.py apply <AVD> --app <package>            # developer options, stay awake, notification
                                                                 # permissions (TalkBack, the app), speech rate 3x
python S/android_drive.py <AVD> talkback on                      # TalkBack on; prints "TalkBack on" when it binds
python S/android_setup.py check <AVD> --app <package> --probe    # one swipe: proves the speech reaches the log
```

`S` = this skill's `scripts`. `apply` changes the device's settings — on the audit's own emulators that is the point,
but say what it sets before running it. It leaves other accessibility services alone.

## The steps adb cannot do (TalkBack's own settings)

Do them **with TalkBack off** (`android_drive.py <AVD> talkback off`), so `tapt` can find the labels in the tree;
turn TalkBack on again at the end. `android_setup.py talkback-settings <AVD>` opens TalkBack's settings.

| Setting | Path (English UI, TalkBack 17.0) | Why |
|---|---|---|
| Log output level = **VERBOSE** | TalkBack settings → Advanced settings → Developer settings → *Log output level* → VERBOSE; confirm "Enable verbose logging?" with **Yes, enable verbose logging** | the speech as text — required |
| Node tree debugging | same screen → *Enable node tree debugging* → "Enable Node Tree Debugging?" **OK**; it offers to reassign the four-finger triple tap → **OK** | the tree as TalkBack sees it — optional (the console cannot send the gesture yet) |
| Display speech output = **off** for runs | TalkBack settings → Visual → *Display speech output* (also under Developer settings) | the panel covers the bottom of screenshots and swallows touches there. The user may want it on while watching — agree first |

The entry "Advanced settings" was read in Slovak („Rozšírené nastavenia“) on the phone; the other labels are the
English ones from the tablet. Scroll the main settings list (`swipe up` with TalkBack off = `sh input swipe …`) to
reach it.

## Prompts that get in the way on a fresh device

- TalkBack's notification permission — `apply` grants it; otherwise it asks after every TalkBack restart.
- The tablet's taskbar education (swipe it away, or "Done"), the letterbox tip "See and do more" ("Got it" — not in
  TalkBack's swipe order; `touch` it, then `activate`).
- The app's own notification permission — `apply` grants it once the app is installed.
- The TalkBack tutorial, if it opens the first time TalkBack starts: leave it with `key BACK`.

## Done when

`check --probe` prints no MISSING, the speech-log row is OK, and `android_drive.py <AVD> info` shows the expected
app version. Record `info --json` in the audit folder (`android/device-<form>.json`) — it is the header of every
transcript and of the report.
