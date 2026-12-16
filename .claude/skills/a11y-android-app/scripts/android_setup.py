# -*- coding: utf-8 -*-
"""Prepare an Android emulator (AVD) for accessibility tests with TalkBack (a11y-android-app, setup mode).

    python android_setup.py check DEV [--app PKG] [--probe]    what is ready and what is missing; exit 2 when something
                                                               required is missing. --probe sends one TalkBack swipe to
                                                               prove that speech reaches the log (moves the focus)
    python android_setup.py apply DEV [--app PKG] [--talkback on|off] [--rate N]
                                                               what adb can set: developer options, stay awake,
                                                               notification permissions (TalkBack, the app), speech
                                                               rate (default 300 = 3x), TalkBack on/off if asked
    python android_setup.py talkback-settings DEV              opens TalkBack's settings for the steps adb cannot do

DEV as in android_drive.py (AVD name, serial, or phone|tablet from the brief). The user creates the AVD (a Google Play
image) and signs in to Play; installing the app from Play is a UI step too. The UI-only steps — TalkBack's log level
VERBOSE, node tree debugging, Display speech output off — are in references/device-setup.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import android_drive as A  # noqa: E402

NOTIFY = 'android.permission.POST_NOTIFICATIONS'
RATE = 300


def granted(dev, pkg, perm=NOTIFY):
    out = dev.sh('dumpsys', 'package', pkg)
    return f'{perm}: granted=true' in out


def console_ok(dev):
    if not dev.emulator:
        return False
    try:
        dev.console([])
        return True
    except (OSError, SystemExit):
        return False


def check(dev, app, probe=False):
    rows = []                                   # (status, item, value, required)

    def row(ok, item, value='', required=True):
        rows.append(('OK' if ok else ('MISSING' if required else 'note'), item, value))

    i = dev.info(app)
    rows.append(('info', 'device', f"{i['name']} ({dev.s}), Android {i['android']} API {i['api']}, {i['build']} build, "
                                   f"{i['screen']} @ {i['density']} dpi, {i['locale']}"))
    row(dev.version('com.android.vending') is not None, 'Google Play image', dev.version('com.android.vending') or 'no Play Store')
    row(console_ok(dev), 'emulator console (TalkBack gestures)', '~/.emulator_console_auth_token, port ' + dev.s.rsplit('-', 1)[-1])
    row(i['talkback'] is not None, 'TalkBack installed', i['talkback'] or '')
    row(i['developer_options'] == '1', 'developer options', i['developer_options'])
    row(i['stay_awake'] == '7', 'stay awake while charging (7 = AC, USB, wireless)', i['stay_awake'], required=False)
    row(granted(dev, A.TB_PACKAGE), 'TalkBack may post notifications (else it asks on every restart)',
        'granted' if granted(dev, A.TB_PACKAGE) else 'not granted')
    rate = dev.setting('secure', 'tts_default_rate')
    row(rate not in ('null', '', '100'), 'speech rate (tts_default_rate)', 'default (100)' if rate in ('null', '') else rate,
        required=False)
    row(i['talkback_on'] and i['talkback_bound'], 'TalkBack on and bound', f"on {i['talkback_on']}, bound {i['talkback_bound']}",
        required=False)
    if app:
        row(i.get('app_version') is not None, f'app {app} installed', i.get('app_version') or 'not installed — install from Play')
        if i.get('app_version'):
            row(granted(dev, app), f'{app} may post notifications', 'granted' if granted(dev, app) else 'not granted',
                required=False)
    if i['other_services']:
        rows.append(('note', 'other accessibility services', ', '.join(i['other_services'])))
    if probe and i['talkback_bound']:
        dev.pending()
        dev.swipe('right')
        u = dev.collect()
        row(bool(u), 'speech log (TalkBack log level VERBOSE)', A.fmt(u[0]) if u else
            'no "Speaking fragment" lines — set the log level (references/device-setup.md)')
    else:
        rows.append(('?', 'speech log (TalkBack log level VERBOSE)', 'run with --probe while TalkBack is on'))
    rows.append(('?', 'Display speech output (TalkBack settings)', 'off for runs: it covers the bottom of the screen in '
                                                                  'screenshots and swallows touches there — check by eye'))
    for st, item, val in rows:
        print(f'{st:<8} {item:<62} {val}')
    return 2 if any(r[0] == 'MISSING' for r in rows) else 0


def apply(dev, app, talkback=None, rate=RATE):
    dev.put('global', 'development_settings_enabled', 1)
    dev.put('global', 'stay_on_while_plugged_in', 7)
    print('developer options on; stay awake 7')
    for pkg in [A.TB_PACKAGE] + ([app] if app and dev.version(app) else []):
        dev.sh('pm', 'grant', pkg, NOTIFY)
        print(f'{pkg}: notifications {"granted" if granted(dev, pkg) else "NOT granted"}')
    dev.put('secure', 'tts_default_rate', rate)
    print(f'speech rate {rate} ({rate / 100:g}x)')
    if talkback in ('on', 'off'):
        for u in dev.talkback(talkback == 'on'):
            print('   ' + A.fmt(u))
        print(f'TalkBack {talkback}')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    cmd, target, rest = a[0], a[1], a[2:]
    app = A.flag(rest, '--app', True) or (A.brief().get('mobile') or {}).get('app')
    dev = A.Dev(A.resolve(target))
    if cmd == 'check':
        sys.exit(check(dev, app, A.flag(rest, '--probe')))
    if cmd == 'apply':
        tb = A.flag(rest, '--talkback', True)
        rate = A.flag(rest, '--rate', True) or (((A.brief().get('mobile') or {}).get('talkback') or {}).get('speech_rate')) or RATE
        return apply(dev, app, tb, int(rate))
    if cmd == 'talkback-settings':
        dev.sh('am', 'start', '-n', 'com.google.android.marvin.talkback/com.android.talkback.TalkBackPreferencesActivity')
        print('TalkBack settings opened (Advanced settings > Developer settings: Log output level, node tree debugging)')
        return
    sys.exit(__doc__)


if __name__ == '__main__':
    main()
