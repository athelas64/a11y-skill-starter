# -*- coding: utf-8 -*-
"""Drive Android emulators (AVDs) for accessibility tests, with and without TalkBack (a11y-android-app).

    python android_drive.py devices                     running devices: serial, AVD name, form in the brief
    python android_drive.py DEV info [--json]           device, Android, TalkBack, app, settings (transcript header)
    python android_drive.py DEV shot FILE               screenshot (PNG), FILE relative to the current folder
    python android_drive.py DEV tree FILE [--all]       accessibility tree (uiautomator) to FILE.xml; prints labelled
                                                        nodes. Refused while TalkBack is on: the dump unbinds it
    python android_drive.py DEV talkback on|off|status  changes only TalkBack's entry in enabled_accessibility_services
    python android_drive.py DEV launch|stop|restart [PKG]   the app (default: mobile.app of the brief)

  TalkBack gestures go through the emulator console, i.e. the virtual touchscreen, so TalkBack sees them. Each one
  prints what TalkBack said afterwards (verbose logcat):
    next [N] | prev [N]              swipe right / left = next / previous item
    activate                         double tap = activate the focused item
    touch X Y                        single tap = explore by touch: focus the item under the finger
    swipe right|left|up|down [MS]    one-finger swipe through the middle of the screen
    angle D1 D2                      two-part gesture, e.g. `angle down left` (TalkBack: Back) — not verified yet
    offline | online                 airplane mode on / off (a scenario that goes offline ends online again)
    said [WAIT]                      what TalkBack spoke since the last call, then clear the log
    step [--log FILE] [--shot FILE] [--label TEXT] ACTION [ARGS]   one action with its speech, appended to FILE

  Plain input through adb: TalkBack never sees it. tap, tapt and text refuse while TalkBack is on (--bypass to force
  tap/text; tapt needs the tree, so TalkBack must be off):
    tap X Y | tapt TEXT | text STRING (ASCII only) | key KEY... (BACK, HOME, TAB, DPAD_DOWN, ENTER ...) | sh ARGS...

  Device settings as test states. The first change saves a baseline (android/baseline-<serial>.json in the current
  folder); reset restores it:
    set font-scale 1.0|1.3|2.0      set density DPI|reset      set dark on|off      set orientation portrait|landscape|auto
    set high-contrast-text on|off   set bold-text on|off       set animations on|off    set inversion on|off
    set airplane on|off             (no network: the app's offline handling)
    reset

    python android_drive.py [DEV] run SCENARIO.yaml [--only ID,...] [--continue] [--state talkback/state.json]

DEV = AVD name (Medium_Phone), serial (emulator-5556), or phone|tablet: the device of that form in the brief
(audit.yaml mobile.devices) when run from an audit folder. Verified on API 37 emulators, 2026-10-10:
references/driving.md says what works and what does not.
"""
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

TB_SERVICE = 'com.google.android.marvin.talkback/com.google.android.marvin.talkback.TalkBackService'
TB_PACKAGE = 'com.google.android.marvin.talkback'
SPEECH = re.compile(r'Speaking fragment text="(.*)", utteranceId=\S+ TtsSpan=\S+ locale=(\S+), '
                    r'event=type:(\S+) subtype:(\S+)')


def find_adb():
    if os.environ.get('ANDROID_ADB'):
        return os.environ['ANDROID_ADB']
    exe = 'adb.exe' if os.name == 'nt' else 'adb'
    for env in ('ANDROID_HOME', 'ANDROID_SDK_ROOT'):
        p = os.path.join(os.environ.get(env) or '', 'platform-tools', exe)
        if os.environ.get(env) and os.path.exists(p):
            return p
    p = os.path.expandvars(os.path.join('%LOCALAPPDATA%', 'Android', 'Sdk', 'platform-tools', exe))
    if os.path.exists(p):
        return p
    return shutil.which('adb') or sys.exit('adb not found: install the Android SDK platform-tools or set ANDROID_ADB')


ADB = find_adb()


def adb(*args, binary=False, check=False):
    r = subprocess.run([ADB, *args], capture_output=True)
    if check and r.returncode:
        sys.exit(f"adb {' '.join(args)} failed: {r.stderr.decode('utf-8', errors='replace').strip()}")
    return r.stdout if binary else r.stdout.decode('utf-8', errors='replace')


def brief(folder='.'):
    """The settings in audit.yaml of the current folder, or in the YAML block of an older AUDIT.md ({} when there is none)."""
    p = os.path.join(folder, 'audit.yaml')
    if os.path.exists(p):
        import yaml
        return yaml.safe_load(open(p, encoding='utf-8-sig')) or {}
    p = os.path.join(folder, 'AUDIT.md')
    if not os.path.exists(p):
        return {}
    m = re.match(r'^---\s*\n(.*?)\n---', open(p, encoding='utf-8').read(), re.S)
    if not m:
        return {}
    import yaml
    return yaml.safe_load(m.group(1)) or {}


def brief_devices():
    return ((brief().get('mobile') or {}).get('devices') or [])


def running():
    """{serial: AVD name (emulators) or model (physical devices)}"""
    out = {}
    for line in adb('devices').splitlines()[1:]:
        parts = line.split()
        if len(parts) == 2 and parts[1] == 'device':
            s = parts[0]
            if s.startswith('emulator-'):
                name = (adb('-s', s, 'emu', 'avd', 'name').splitlines() or [''])[0].strip()
            else:
                name = adb('-s', s, 'shell', 'getprop', 'ro.product.model').strip()
            out[s] = name
    return out


def resolve(name):
    devs = running()
    if name in ('phone', 'tablet'):
        hits = [d for d in brief_devices() if d.get('form') == name]
        if len(hits) != 1:
            sys.exit(f'{name}: the brief (mobile.devices) must name exactly one {name}; found {len(hits)}')
        name = hits[0].get('serial') or hits[0].get('name')
    if name in devs:
        return name
    hits = [s for s, a in devs.items() if a == name]
    if len(hits) != 1:
        sys.exit(f'device {name!r} is not running exactly once; running: {devs or "none"}')
    return hits[0]


class Dev:
    def __init__(self, serial):
        self.s = serial
        self.emulator = serial.startswith('emulator-')

    # --- adb ---------------------------------------------------------------------------------------------------
    def adb(self, *a, binary=False, check=False):
        return adb('-s', self.s, *a, binary=binary, check=check)

    def sh(self, *a):
        return self.adb('shell', *a).strip()

    def setting(self, ns, key):
        return self.sh('settings', 'get', ns, key)

    def put(self, ns, key, value):
        if value in (None, 'null'):
            self.sh('settings', 'delete', ns, key)
        else:
            self.sh('settings', 'put', ns, key, str(value))

    def name(self):
        return running().get(self.s, '')

    def size(self):
        """current display size in pixels, in the current rotation"""
        m = re.search(r'cur=(\d+)x(\d+)', self.sh('dumpsys', 'window', 'displays'))
        if m:
            return int(m.group(1)), int(m.group(2))
        m = re.findall(r'(\d+)x(\d+)', self.sh('wm', 'size'))
        return int(m[-1][0]), int(m[-1][1])

    def natural(self):
        m = re.search(r'Physical size: (\d+)x(\d+)', self.sh('wm', 'size'))
        return 'landscape' if m and int(m.group(1)) > int(m.group(2)) else 'portrait'

    def density(self):
        m = re.findall(r'density: (\d+)', self.sh('wm', 'density'))
        return int(m[-1]) if m else 160

    def version(self, pkg):
        m = re.search(r'versionName=(\S+)', self.sh('dumpsys', 'package', pkg))
        return m.group(1) if m else None

    # --- TalkBack ----------------------------------------------------------------------------------------------
    def services(self):
        v = self.setting('secure', 'enabled_accessibility_services')
        return [x for x in v.split(':') if x and x != 'null']

    def tb_enabled(self):
        return TB_SERVICE in self.services()

    def tb_bound(self):
        return bool(re.search(r'Bound services:\{[^\n]*label=TalkBack', self.sh('dumpsys', 'accessibility')))

    def talkback(self, on):
        sv = [x for x in self.services() if x != TB_SERVICE]
        if on:
            sv.append(TB_SERVICE)
        self.adb('logcat', '-c')
        self.put('secure', 'enabled_accessibility_services', ':'.join(sv) if sv else None)
        self.put('secure', 'accessibility_enabled', 1 if sv else 0)
        for _ in range(40):
            if self.tb_bound() == on:
                break
            time.sleep(0.25)
        else:
            sys.exit(f'TalkBack did not {"bind" if on else "unbind"} within 10 s')
        if not on:
            return []
        for _ in range(24):                        # "TalkBack on" comes a second or two after the binding
            if self.speech():
                break
            time.sleep(0.25)
        return self.collect(first=0.3)

    # --- speech ------------------------------------------------------------------------------------------------
    def speech(self):
        out = []
        for line in self.adb('logcat', '-d', '-v', 'time').splitlines():
            m = SPEECH.search(line)
            if m:
                out.append({'time': line[6:18], 'text': m.group(1), 'locale': m.group(2), 'type': m.group(3),
                            'subtype': m.group(4)})
        return out

    def collect(self, first=0.6, quiet=0.9, limit=6.0):
        """wait until TalkBack has been quiet for `quiet` seconds (at most `limit`), return the speech, clear the log"""
        time.sleep(first)
        t0 = stable = time.time()
        seen = -1
        while True:
            u = self.speech()
            if len(u) != seen:
                seen, stable = len(u), time.time()
            # nothing heard yet: wait up to `limit` for the first speech (a slow emulator speaks seconds after the
            # action); once speech has started, `quiet` seconds of silence end the step
            elif (seen > 0 and time.time() - stable >= quiet) or time.time() - t0 >= limit:
                break
            time.sleep(0.25)
        self.adb('logcat', '-c')
        return u

    def pending(self):
        """speech that arrived after the last collection (late announcements), cleared"""
        u = self.speech()
        if u:
            self.adb('logcat', '-c')
        return u

    # --- console (the virtual touchscreen) ---------------------------------------------------------------------
    def console(self, steps):
        if not self.emulator:
            sys.exit('TalkBack gestures need the emulator console; this is a physical device')
        port = int(self.s.rsplit('-', 1)[1])
        token = open(os.path.expanduser('~/.emulator_console_auth_token')).read().strip()
        with socket.create_connection(('127.0.0.1', port), timeout=5) as sock:
            f = sock.makefile('rwb', buffering=0)
            while b'OK' not in f.readline():          # the banner ends with OK
                pass
            for st in ['auth ' + token] + steps:
                if isinstance(st, float):
                    time.sleep(st)
                    continue
                f.write((st + '\n').encode())
                while True:
                    r = f.readline().decode(errors='replace').strip()
                    if r == 'OK':
                        break
                    if r.startswith('KO'):
                        sys.exit(f'console {self.s}: {st} -> {r}')

    @staticmethod
    def _tap(x, y):
        return [f'event mouse {x} {y} 0 1', 0.04, f'event mouse {x} {y} 0 0']

    @staticmethod
    def _path(points, ms):
        st, n = [f'event mouse {points[0][0]} {points[0][1]} 0 1'], len(points) - 1
        for x, y in points[1:]:
            st += [ms / n / 1000, f'event mouse {x} {y} 0 1']
        return st + [f'event mouse {points[-1][0]} {points[-1][1]} 0 0']

    def _leg(self, x, y, d, w, h, n=8):
        dx = {'right': 1, 'left': -1}.get(d, 0) * w // 3
        dy = {'down': 1, 'up': -1}.get(d, 0) * h // 4
        return [(x + dx * i // n, y + dy * i // n) for i in range(1, n + 1)]

    def touch(self, x, y):
        self.console(self._tap(x, y))

    def double(self, x=None, y=None):
        if x is None:
            w, h = self.size()
            x, y = w // 2, h // 2
        self.console(self._tap(x, y) + [0.08] + self._tap(x, y))

    def swipe(self, d, ms=150):
        if d not in ('right', 'left', 'up', 'down'):
            sys.exit(f'swipe direction {d!r}: right, left, up or down')
        w, h = self.size()
        cx, cy = w // 2, h // 2
        start = (cx - {'right': 1, 'left': -1}.get(d, 0) * w // 6, cy - {'down': 1, 'up': -1}.get(d, 0) * h // 8)
        self.console(self._path([start] + self._leg(*start, d, w, h), ms))

    def angle(self, d1, d2, ms=300):
        w, h = self.size()
        p = [(w // 2, h // 2)]
        p += self._leg(*p[-1], d1, w // 2, h // 2)
        p += self._leg(*p[-1], d2, w // 2, h // 2)
        self.console(self._path(p, ms))

    # --- screen, tree ------------------------------------------------------------------------------------------
    def shot(self, path):
        path = path if path.lower().endswith('.png') else path + '.png'
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(self.adb('exec-out', 'screencap', '-p', binary=True))
        return path

    def tree(self, force=False):
        if self.tb_enabled() and not force:
            sys.exit('refused: TalkBack is on, and uiautomator dump unbinds it (input during its restart is lost). '
                     'Turn TalkBack off first (talkback off), or pass --force')
        out = self.sh('uiautomator', 'dump', '/sdcard/a11y-ui.xml')
        if 'dumped' not in out:
            sys.exit(f'uiautomator dump failed: {out}')
        return self.adb('exec-out', 'cat', '/sdcard/a11y-ui.xml', binary=True)

    def launch(self, pkg):
        self.sh('monkey', '-p', pkg, '-c', 'android.intent.category.LAUNCHER', '1')

    def stop(self, pkg):
        self.sh('am', 'force-stop', pkg)

    # --- info --------------------------------------------------------------------------------------------------
    def info(self, app=None):
        w, h = self.size()
        loc = self.sh('getprop', 'persist.sys.locale') or self.sh('getprop', 'ro.product.locale')
        d = {'serial': self.s, 'name': self.name(), 'android': self.sh('getprop', 'ro.build.version.release'),
             'api': self.sh('getprop', 'ro.build.version.sdk'), 'build': self.sh('getprop', 'ro.build.type'),
             'model': self.sh('getprop', 'ro.product.model'), 'locale': loc, 'screen': f'{w}x{h}',
             'density': self.density(), 'natural': self.natural(),
             'talkback': self.version(TB_PACKAGE), 'talkback_on': self.tb_enabled(), 'talkback_bound': self.tb_bound(),
             'other_services': [x for x in self.services() if x != TB_SERVICE],
             'font_scale': self.setting('system', 'font_scale'),
             'dark': 'yes' in self.sh('cmd', 'uimode', 'night').lower(),
             'auto_rotate': self.setting('system', 'accelerometer_rotation'),
             'user_rotation': self.setting('system', 'user_rotation'),
             'animations': self.setting('global', 'window_animation_scale'),
             'developer_options': self.setting('global', 'development_settings_enabled'),
             'stay_awake': self.setting('global', 'stay_on_while_plugged_in')}
        if app:
            d['app'], d['app_version'] = app, self.version(app)
        return d


# --- device settings as states -----------------------------------------------------------------------------------
SETTINGS = {
    'font-scale': [('system', 'font_scale')],
    'high-contrast-text': [('secure', 'high_text_contrast_enabled')],
    'bold-text': [('secure', 'font_weight_adjustment')],
    'inversion': [('secure', 'accessibility_display_inversion_enabled')],
    'animations': [('global', 'window_animation_scale'), ('global', 'transition_animation_scale'),
                   ('global', 'animator_duration_scale')],
    'orientation': [('system', 'accelerometer_rotation'), ('system', 'user_rotation')],
}


def baseline_path(dev):
    return os.path.join('android', f'baseline-{dev.s}.json')


def baseline(dev):
    p = baseline_path(dev)
    if os.path.exists(p):
        return json.load(open(p, encoding='utf-8'))
    b = {'taken': time.strftime('%Y-%m-%d %H:%M:%S'), 'device': dev.name(), 'settings': {}}
    for pairs in SETTINGS.values():
        for ns, key in pairs:
            b['settings'][f'{ns}/{key}'] = dev.setting(ns, key)
    m = re.search(r'Override density: (\d+)', dev.sh('wm', 'density'))
    b['density_override'] = int(m.group(1)) if m else None
    b['dark'] = 'yes' in dev.sh('cmd', 'uimode', 'night').lower()
    b['airplane'] = dev.sh('cmd', 'connectivity', 'airplane-mode').strip() == 'enabled'
    os.makedirs('android', exist_ok=True)
    json.dump(b, open(p, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'baseline saved: {p}')
    return b


def set_state(dev, what, value):
    baseline(dev)
    onoff = {'on': True, 'off': False}
    if what == 'font-scale':
        dev.put('system', 'font_scale', float(value))
    elif what == 'density':
        dev.sh('wm', 'density', 'reset' if value == 'reset' else str(int(value)))
    elif what == 'dark':
        dev.sh('cmd', 'uimode', 'night', 'yes' if onoff[value] else 'no')
    elif what == 'orientation':
        if value == 'auto':
            dev.put('system', 'accelerometer_rotation', 1)
        elif value in ('portrait', 'landscape'):
            dev.put('system', 'accelerometer_rotation', 0)
            dev.put('system', 'user_rotation', 0 if value == dev.natural() else 1)
        else:
            sys.exit('orientation: portrait, landscape or auto')
    elif what == 'high-contrast-text':
        dev.put('secure', 'high_text_contrast_enabled', int(onoff[value]))
    elif what == 'bold-text':
        dev.put('secure', 'font_weight_adjustment', 300 if onoff[value] else 0)
    elif what == 'inversion':
        dev.put('secure', 'accessibility_display_inversion_enabled', int(onoff[value]))
    elif what == 'animations':
        for ns, key in SETTINGS['animations']:
            dev.put(ns, key, 1.0 if onoff[value] else 0)
    elif what == 'airplane':
        dev.sh('cmd', 'connectivity', 'airplane-mode', 'enable' if onoff[value] else 'disable')
    else:
        sys.exit(f'unknown state {what!r}: font-scale, density, dark, orientation, high-contrast-text, bold-text, '
                 f'inversion, animations, airplane')


def reset_states(dev):
    p = baseline_path(dev)
    if not os.path.exists(p):
        print('no baseline: nothing was changed through set')
        return
    b = json.load(open(p, encoding='utf-8'))
    for k, v in b['settings'].items():
        ns, key = k.split('/', 1)
        dev.put(ns, key, v)
    dev.sh('wm', 'density', str(b['density_override']) if b.get('density_override') else 'reset')
    dev.sh('cmd', 'uimode', 'night', 'yes' if b.get('dark') else 'no')
    if 'airplane' in b:
        dev.sh('cmd', 'connectivity', 'airplane-mode', 'enable' if b['airplane'] else 'disable')
    os.replace(p, p.replace('.json', f'-restored-{time.strftime("%Y%m%d-%H%M%S")}.json'))
    print(f'restored the baseline of {b["taken"]}')


# --- output ------------------------------------------------------------------------------------------------------
def fmt(u):
    loc = '' if u['locale'] == 'null' else ' ' + u['locale']
    return f"{u['time']}  [{u['subtype']}{loc}]  {u['text']}"


class Transcript:
    def __init__(self, path=None):
        self.path = path
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    def write(self, line):
        print(line)
        if self.path:
            with open(self.path, 'a', encoding='utf-8') as f:
                f.write(line + '\n')


def print_tree(xml, every=False):
    root = ET.fromstring(xml)
    for n in root.iter('node'):
        txt, cd, hint = n.get('text'), n.get('content-desc'), n.get('hint')
        if every or txt or cd or hint:
            flags = ''.join(c for c, k in (('C', 'clickable'), ('F', 'focusable'), ('S', 'scrollable'),
                                            ('*', 'focused'), ('x', 'checked'), ('P', 'password'))
                            if n.get(k) == 'true')
            rid = (n.get('resource-id') or '').split('/')[-1]
            print(f"{n.get('bounds'):<26} {(n.get('class') or '').split('.')[-1]:<20} {flags:<5} text={txt!r} "
                  f"desc={cd!r}" + (f' hint={hint!r}' if hint else '') + (f' id={rid}' if rid else ''))


def tapt(dev, text, force=False):
    root = ET.fromstring(dev.tree(force))
    nodes = list(root.iter('node'))
    hits = [n for n in nodes if text in (n.get('text'), n.get('content-desc'))]
    if not hits:
        hits = [n for n in nodes if text.lower() in ((n.get('text') or '') + ' ' + (n.get('content-desc') or '')).lower()]
    if len(hits) != 1:
        sys.exit(f'{len(hits)} nodes match {text!r} — use tap X Y')
    x0, y0, x1, y1 = map(int, re.findall(r'\d+', hits[0].get('bounds')))
    dev.adb('shell', 'input', 'tap', str((x0 + x1) // 2), str((y0 + y1) // 2))
    return (x0 + x1) // 2, (y0 + y1) // 2


def app_of(args):
    return args[0] if args else ((brief().get('mobile') or {}).get('app') or sys.exit('no package: pass PKG or set mobile.app in the brief'))


def act(dev, cmd, a, bypass=False):
    """one action; returns a short label for the transcript"""
    tb = cmd in ('tap', 'text') and not bypass and dev.tb_enabled()
    if tb:
        sys.exit(f'refused: {cmd} goes through adb, which TalkBack never sees (a tap clicks straight through). '
                 f'Use touch/activate, or pass --bypass')
    if cmd in ('next', 'prev'):
        dev.swipe('right' if cmd == 'next' else 'left')
    elif cmd == 'activate':
        dev.double(*(int(v) for v in a[:2])) if a else dev.double()
    elif cmd == 'touch':
        dev.touch(int(a[0]), int(a[1]))
    elif cmd == 'swipe':
        dev.swipe(a[0], int(a[1]) if len(a) > 1 else 150)
    elif cmd == 'angle':
        dev.angle(a[0], a[1])
    elif cmd == 'tap':
        dev.adb('shell', 'input', 'tap', a[0], a[1])
    elif cmd == 'tapt':
        return f"tapt {' '.join(a)} at {tapt(dev, ' '.join(a))}"
    elif cmd == 'text':
        s = ' '.join(a)
        if any(ord(c) > 127 for c in s):
            sys.exit('input text takes ASCII only — type diacritics through the on-screen keyboard (touch)')
        dev.adb('shell', 'input', 'text', "'" + s.replace("'", "'\\''").replace(' ', '%s') + "'")
    elif cmd == 'key':
        for k in a:
            dev.adb('shell', 'input', 'keyevent', k if k.isdigit() or k.startswith('KEYCODE_') else 'KEYCODE_' + k)
            time.sleep(0.3)
    elif cmd in ('launch', 'stop', 'restart'):
        pkg = app_of(a)
        if cmd != 'launch':
            dev.stop(pkg)
        if cmd != 'stop':
            dev.launch(pkg)
    elif cmd == 'wait':
        time.sleep(float(a[0]) if a else 1.0)
    elif cmd in ('offline', 'online'):                 # airplane mode: the app's offline handling and its messages
        dev.sh('cmd', 'connectivity', 'airplane-mode', 'enable' if cmd == 'offline' else 'disable')
    else:
        sys.exit(f'unknown action {cmd!r}')
    return ' '.join([cmd, *a])


def step(dev, cmd, a, log=None, label='', shot=None, bypass=False, quiet=0.9):
    t = Transcript(log)
    late = dev.pending()
    for u in late:
        t.write('   (late, before this step) ' + fmt(u))
    done = act(dev, cmd, a, bypass)
    u = dev.collect(first=1.0 if cmd in ('launch', 'restart', 'activate') else 0.6, quiet=quiet)
    t.write(f"{time.strftime('%H:%M:%S')}  {('[' + label + '] ') if label else ''}> {done}")
    for x in u:
        t.write('   ' + fmt(x))
    if not u:
        t.write('   (no speech)')
    if shot:
        t.write(f'   shot: {dev.shot(shot)}')
    return u


# --- scenarios ---------------------------------------------------------------------------------------------------
def retest_lock(path, state_file, only, cont):
    ss = json.load(open(state_file, encoding='utf-8')) if os.path.exists(state_file) else {}
    here, digest = os.path.abspath(path), hashlib.sha256(open(path, 'rb').read()).hexdigest()
    part = {'only': only or 'all', 'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    if ss.get('retest') == 'used':
        if not (cont and ss.get('retest_file') == here and ss.get('retest_sha256') == digest):
            sys.exit(f'refused: the single re-test of this audit has already been used ({state_file}). '
                     + ('--continue only continues the same, unchanged re-test file. ' if cont else '')
                     + 'Report the rest as not confirmed with TalkBack, or offer a paired session.')
        ss.setdefault('retest_parts', []).append(part)
    else:
        ss.update({'retest': 'used', 'retest_file': here, 'retest_sha256': digest, 'retest_started': part['at'],
                   'retest_parts': [part]})
        print(f're-test round: {state_file} set to "used" (no second re-test will run; parts of this one: --continue)')
    os.makedirs(os.path.dirname(os.path.abspath(state_file)), exist_ok=True)
    json.dump(ss, open(state_file, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


def run(path, device=None, only=None, cont=False, state_file='talkback/state.json'):
    import yaml
    sc = yaml.safe_load(open(path, encoding='utf-8')) or {}
    if sc.get('round') == 'retest':
        retest_lock(path, state_file, only, cont)
    pick = set(x for x in (only or '').split(',') if x)
    app = sc.get('app') or (brief().get('mobile') or {}).get('app')
    if not app:
        sys.exit('no app: set `app:` in the scenario or mobile.app in the brief')
    out_dir = sc.get('transcripts') or os.path.join('reports', 'talkback')
    for scn in sc.get('scenarios') or []:
        if pick and scn.get('id') not in pick:
            continue
        targets = [device] if device else (scn.get('devices') or sc.get('devices') or ['phone'])
        for target in targets:
            dev = Dev(resolve(target))
            if not dev.tb_bound():
                sys.exit(f'{target}: TalkBack is not on — `talkback on` first (scenarios are TalkBack runs)')
            log = os.path.join(out_dir, f"{scn['id']}-{target}.txt")
            t = Transcript(log)
            i = dev.info(app)
            t.write(f"# {scn['id']} on {target} ({i['name']}, {i['serial']}) — {time.strftime('%Y-%m-%d %H:%M')}")
            t.write(f"# Android {i['android']} (API {i['api']}), {i['locale']}, {i['screen']} @ {i['density']} dpi; "
                    f"TalkBack {i['talkback']}; {app} {i.get('app_version')}; font scale {i['font_scale']}; "
                    f"round {sc.get('round', 'first')}; why: {scn.get('why', '')}")
            start = scn.get('start', 'none')
            if start in ('launch', 'restart'):
                step(dev, start, [app], log, f"{scn['id']}.0")
            for n, st in enumerate(scn.get('steps') or [], 1):
                do = str(st.get('do', '')).split()
                if not do:
                    continue
                lbl = f"{scn['id']}.{n}"
                t.write(f"--- {lbl}  record: {st.get('record', '')}  |  expect: {st.get('expect', '')}")
                rep = max(int(st.get('repeat', 1)), 1)
                silent = 0
                heard = []
                for k in range(rep):
                    u = step(dev, do[0], do[1:], log, lbl + (f'#{k + 1}' if rep > 1 else ''),
                             quiet=float(st.get('quiet', 0.9)))
                    said = ' '.join(x['text'] for x in u)
                    heard.append(said)
                    if st.get('stop_on') and re.search(st['stop_on'], said):
                        t.write(f'   (stop_on matched: {st["stop_on"]})')
                        break
                    silent = silent + 1 if not u else 0
                    # a step that looks for a target (stop_on) keeps going to its repeat limit: on a slow emulator the
                    # speech often comes after the quiet window, and two "silent" moves are not the end of the list
                    if rep > 1 and silent >= 2 and not st.get('stop_on'):
                        t.write('   (two steps without speech: end of the list, stopped)')
                        break
                if st.get('shot'):
                    t.write(f"   shot: {dev.shot(os.path.join('shots', 'talkback', scn['id'] + '-' + target + '-' + st['shot']))}")
                # guard: the speech of the last move must show the screen is the expected one, or the block stops here,
                # before a later activate lands on whatever happens to be focused (a drifted run sent a chat message)
                if st.get('require') and not re.search(st['require'], heard[-1] if heard else ''):
                    t.write(f'   (require not met: {st["require"]} — block aborted, the remaining steps were not run)')
                    print(f'{scn["id"]} on {target}: require not met at {lbl} — block aborted')
                    break
            if any(str(st.get('do', '')).startswith('offline') for st in scn.get('steps') or []):
                act(dev, 'online', [])
                t.write('   (network restored: airplane mode off)')
            if scn.get('follow_up'):
                t.write(f"FOLLOW-UP (decide from the speech above): {scn['follow_up']}")
    print('\nscenario finished — write the checklist from the saved transcripts (line numbers: grep -n)')


# --- command line ------------------------------------------------------------------------------------------------
def flag(a, name, value=False):
    if name not in a:
        return None if value else False
    i = a.index(name)
    if value:
        v = a[i + 1]
        del a[i:i + 2]
        return v
    del a[i]
    return True


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'):
        sys.exit(__doc__)
    if a[0] == 'devices':
        form = {}
        for d in brief_devices():
            form[d.get('serial') or d.get('name')] = d.get('form')
        for s, n in running().items():
            print(f"{s:<16} {n:<20} {form.get(s) or form.get(n) or ''}")
        return
    if a[0] == 'run':
        a = a[1:]
        only, cont = flag(a, '--only', True), flag(a, '--continue')
        state = flag(a, '--state', True) or os.path.join('talkback', 'state.json')
        return run(a[0], None, only, cont, state)
    target, cmd, rest = a[0], (a[1] if len(a) > 1 else 'info'), a[2:]
    if cmd == 'run':
        only, cont = flag(rest, '--only', True), flag(rest, '--continue')
        state = flag(rest, '--state', True) or os.path.join('talkback', 'state.json')
        return run(rest[0], target, only, cont, state)
    dev = Dev(resolve(target))
    if cmd == 'info':
        d = dev.info((brief().get('mobile') or {}).get('app'))
        print(json.dumps(d, ensure_ascii=False, indent=1) if flag(rest, '--json') else
              '\n'.join(f'{k:<18} {v}' for k, v in d.items()))
    elif cmd == 'shot':
        print(dev.shot(rest[0]))
    elif cmd == 'tree':
        every, force = flag(rest, '--all'), flag(rest, '--force')
        xml = dev.tree(force)
        p = rest[0] if rest[0].lower().endswith('.xml') else rest[0] + '.xml'
        os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
        open(p, 'wb').write(xml)
        print_tree(xml, every)
        print(f'saved: {p}')
    elif cmd == 'talkback':
        what = rest[0] if rest else 'status'
        if what == 'status':
            print(f"TalkBack enabled: {dev.tb_enabled()}, bound: {dev.tb_bound()}; other services: "
                  f"{[x for x in dev.services() if x != TB_SERVICE] or 'none'}")
        else:
            for u in dev.talkback(what == 'on'):
                print('   ' + fmt(u))
            print(f'TalkBack {what}')
    elif cmd == 'said':
        u = dev.collect(first=float(rest[0]) if rest else 0.3)
        print('\n'.join(fmt(x) for x in u) or '(no speech)')
    elif cmd == 'step':
        log, shot, label = flag(rest, '--log', True), flag(rest, '--shot', True), flag(rest, '--label', True) or ''
        bypass = flag(rest, '--bypass')
        step(dev, rest[0], rest[1:], log, label, shot, bypass)
    elif cmd == 'set':
        set_state(dev, rest[0], rest[1] if len(rest) > 1 else '')
        print(f'{rest[0]} = {rest[1] if len(rest) > 1 else ""}')
    elif cmd == 'reset':
        reset_states(dev)
    elif cmd == 'sh':
        print(dev.adb('shell', *rest))
    elif cmd in ('next', 'prev') and rest and rest[0].isdigit():
        for k in range(int(rest[0])):
            step(dev, cmd, [], label=f'{cmd} {k + 1}')
    else:
        bypass = flag(rest, '--bypass')
        if cmd in ('next', 'prev', 'activate', 'touch', 'swipe', 'angle', 'launch', 'restart', 'offline', 'online'):
            step(dev, cmd, rest, bypass=bypass)
        else:
            print(act(dev, cmd, rest, bypass))


if __name__ == '__main__':
    main()
