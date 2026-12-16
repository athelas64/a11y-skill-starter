#!/usr/bin/env python3
"""Drive a browser with real keystrokes while NVDA runs, and read back what NVDA said.

For unattended screen-reader tests on Windows: keys go in through SendInput, so NVDA's keyboard hook
sees them as it sees a user's (NVDA processes injected keys while "Handle keys from other applications"
is on, the default). Before every key the foreground window is checked: keys are only sent when it
belongs to the browser this script launched (or is a dialog owned by one of its windows, such as the
file chooser); otherwise the script tries to bring the browser back and stops if it cannot. After the
keys it waits until NVDA's log is quiet and prints the new keys and speech (via nvda_log.py).

Limits found in the first run (3. 10. 2026): injected input never reaches NVDA's own windows (uiAccess,
UIPI) — so the welcome dialog must be off before an unattended start, and NVDA+F1 / NVDA+F7 open windows
that only quitting NVDA closes; the Windows session must stay connected (over RDP: window not minimised).

    python nvda_drive.py nvda-start --confirmed  start NVDA, wait until it is initialised
    python nvda_drive.py nvda-quit               quit the running NVDA (nvda -q, via ShellExecute)
    python nvda_drive.py launch firefox|chrome|firefox-portable|chrome-portable URL --confirmed [--window-size W,H]
                                                 fresh temporary profile, separate instance; Chrome gets
                                                 --force-renderer-accessibility (the first page is not blank),
                                                 Firefox has URL-bar autofill and suggestions off

--confirmed = the user has said go in this conversation, after being told that keyboard and mouse must stay
untouched and that nothing else may take the focus (update dialogs, notifications, other agents, scheduled jobs).
Without it, nvda-start and launch refuse — an unattended run must never start on an assumption. The one exception
is a go given in advance: run from an audit folder whose audit.yaml has nvda.enabled and nvda.wait_for_go: false.
    python nvda_drive.py key KEY [KEY …] [--expect browser|any] [--wait S] [--quiet S] [--each]
                         [--repeat N] [--stop-on REGEX] [--until REGEX]
                         keys in NVDA's notation: tab, shift+tab, NVDA+tab, control+l, enter, h, downArrow.
                         Waits: 0.4 s + 0.5 s of log silence per key (NVDA answers in milliseconds); enter, space,
                         f5, alt+arrows and control+l wait at least 2 s. --repeat repeats the key list (implies
                         --each); a batch stops at the first speech matching --stop-on (default for repeats:
                         „no next / no previous“ in English and Slovak) or --until (stop when the target is heard).
    python nvda_drive.py goto URL [--title TEXT] address bar, type, enter, wait; then NVDA+t — prints the title and
                                                 warns when --title does not occur in it; stops when the browser asks
                                                 whether to leave a page with typed data (answer it on purpose)
    python nvda_drive.py zoom N [--wait S]       control+0, then N × control+plus (numpad +; negative: numpad −), one
                                                 key at a time, --wait S between them (default 1.0 – Firefox drops
                                                 faster presses) — the narrow layout for responsive tests. Chrome:
                                                 5 steps = 200 %, 8 = 400 % (it says „Lupa: N %“); Firefox (10 % steps
                                                 to 200 %, then 20 %; checked 19. 11. 2026): 10 = 200 %, 15 = 300 % – it
                                                 announces nothing, check with a screenshot. --window-size is more precise
    python nvda_drive.py plan SCENARIO.yaml      the plan without sending a key: per browser the scenarios that run there,
                                                 their keys and an estimated duration; feeds the status window
    python nvda_drive.py run SCENARIO.yaml [--only ID,…] [--state nvda/state.json]
                                                 run a planned scenario (a11y-nvda assets/scenario.template.yaml):
                                                 marks, goto, keys with stop conditions, shots; prints each step's
                                                 speech next to what it should record. A step with `until` is a
                                                 precondition: when its target is not heard, the scenario stops there
                                                 (no further key, so no Enter lands on the wrong control – a blind
                                                 Enter once activated a forbidden button, 19. 11. 2026), and the
                                                 continuation scenarios after it (no `page:`) are skipped;
                                                 `until_optional: true` on the step lets it go on. A file with `round: retest`
                                                 runs only once per audit: the state file is set to "retest used"
                                                 before the first key, and a second retest file is refused. Later
                                                 parts of the same re-test (another browser, after a gate) pass
                                                 --continue; the file must be the same and unchanged (sha256).
    python nvda_drive.py type TEXT [--expect …]  type text (Unicode), for address bar and file dialogs
    python nvda_drive.py read [--wait S]         print what NVDA said since the last command
    python nvda_drive.py fg                      describe the foreground window
    python nvda_drive.py focus                   bring the launched browser to the front
    python nvda_drive.py shot FILE.png           screenshot of the foreground window
    python nvda_drive.py close                   close the launched browser and remove its profile
    python nvda_drive.py status-window start|stop   the status window (normally started by nvda-start)
    python nvda_drive.py status-note TEXT        a free line in the status window (e.g. „gate checked“)

Browser policy (scenario `browsers:`, house rule 12. 11. 2026): the FIRST browser is primary and runs every
scenario; a further browser runs only the scenarios whose `second_browser: {run: true, benefit: …}` the planner set
(a `parts:` list per browser, when present, decides instead). A file without any `second_browser` key keeps the old
rule: every scenario in every browser.

Status window (house rule 12. 11. 2026): nvda-start opens a compact window that never takes the focus
(status_window.ps1 — second screen top-right, else bottom-right of the primary; `shot` hides it while capturing);
launch, run, close and nvda-quit keep ~/.cache/a11y-nvda/run/status.json up to date: browser n/m, part, scenario n/m,
step, keys done / planned, estimated end. --no-status-window on nvda-start switches it off.

State (browser processes, log cursor, last screenshot): ~/.cache/a11y-nvda/run/drive.json; profiles live there.
The portable browsers come from the a11y-audit skill (tools/browsers, setup_browsers.sh) — A11Y_AUDIT_SKILL
overrides where that skill is.
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import importlib.util
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

RUN = Path.home() / '.cache' / 'a11y-nvda' / 'run'
_AUDIT = Path(os.environ.get('A11Y_AUDIT_SKILL') or Path(__file__).resolve().parents[2] / 'a11y-audit')
PORTABLE = _AUDIT / 'tools' / 'browsers'
STATE = RUN / 'drive.json'
STATUS = RUN / 'status.json'                     # read by status_window.ps1
STATUS_STOP = RUN / 'status.stop'
STATUS_PS = Path(__file__).with_name('status_window.ps1')
STATUS_TITLE = 'NVDA test – status'
SEC_PER_KEY = 1.8                                # first estimate (an earlier audit run 12. 11. 2026: ~1.8 s per planned key)
GOTO_KEYS = 4                                    # a goto counts as this many keys in the plan
NVDA_EXE = r'C:\Program Files\NVDA\nvda.exe'
BROWSERS = {
    'firefox': (r'C:\Program Files\Mozilla Firefox\firefox.exe', 'firefox.exe'),
    'chrome': (r'C:\Program Files\Google\Chrome\Application\chrome.exe', 'chrome.exe'),
    # the portable copies in <skill>/tools/browsers (setup_browsers.sh): a fixed version per audit, independent of updates
    'firefox-portable': (str(PORTABLE / 'firefox' / 'core' / 'firefox.exe'), 'firefox.exe'),
    'chrome-portable': (str(PORTABLE / 'chrome' / 'chrome-win64' / 'chrome.exe'), 'chrome.exe'),
}
BROWSERS['edge'] = (r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', 'msedge.exe')
_user_chrome = Path(os.environ.get('LOCALAPPDATA', '')) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe'
if not Path(BROWSERS['chrome'][0]).exists() and _user_chrome.exists():      # Chrome installed for one user only
    BROWSERS['chrome'] = (str(_user_chrome), 'chrome.exe')
FIREFOX_PREFS = {
    'browser.aboutwelcome.enabled': False, 'trailhead.firstrun.didSeeAboutWelcome': True,
    'browser.shell.checkDefaultBrowser': False, 'browser.startup.homepage_override.mstone': 'ignore',
    'startup.homepage_welcome_url': '', 'startup.homepage_welcome_url.additional': '',
    'browser.startup.firstrunSkipsHomepage': True, 'datareporting.policy.dataSubmissionPolicyBypassNotification': True,
    'datareporting.healthreport.uploadEnabled': False, 'toolkit.telemetry.reportingpolicy.firstRun': False,
    'browser.messaging-system.whatsNewPanel.enabled': False, 'browser.uitour.enabled': False,
    'browser.newtabpage.activity-stream.asrouter.userprefs.cfr.addons': False,
    'browser.newtabpage.activity-stream.asrouter.userprefs.cfr.features': False,
    'identity.fxaccounts.enabled': False, 'browser.translations.automaticallyPopup': False,
    'signon.rememberSignons': False, 'browser.tabs.warnOnClose': False, 'browser.warnOnQuit': False,
    'browser.sessionstore.resume_from_crash': False, 'intl.accept_languages': 'sk, cs, en',
    'browser.vpn_promo.enabled': False, 'browser.preferences.moreFromMozilla': False,
    'browser.ml.chat.enabled': False, 'extensions.pocket.enabled': False,
    # typing a URL must not be completed into another page (an audited site run: autofill selected completions while typing)
    'browser.urlbar.autoFill': False, 'browser.urlbar.suggest.history': False, 'browser.urlbar.suggest.bookmark': False,
    'browser.urlbar.suggest.openpage': False, 'browser.urlbar.suggest.topsites': False,
    'browser.urlbar.suggest.searches': False, 'browser.search.suggest.enabled': False,
}
SLOW_KEYS = {'enter', 'space', 'f5', 'alt+leftarrow', 'alt+rightarrow', 'control+l', 'control+enter'}
STOP_DEFAULT = r'no next|no previous|nie je ďalš|nie je predchádzaj|žiadn[yý] ďalš|žiadn[yý] predchádzaj'


user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except (AttributeError, OSError):
    pass

# ---------------------------------------------------------------- SendInput

ULONG_PTR = ctypes.c_size_t
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x1, 0x2, 0x4


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wt.WORD), ('wScan', wt.WORD), ('dwFlags', wt.DWORD), ('time', wt.DWORD),
                ('dwExtraInfo', ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [('dx', wt.LONG), ('dy', wt.LONG), ('mouseData', wt.DWORD), ('dwFlags', wt.DWORD),
                ('time', wt.DWORD), ('dwExtraInfo', ULONG_PTR)]


class _U(ctypes.Union):
    _fields_ = [('ki', KEYBDINPUT), ('mi', MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ('u',)
    _fields_ = [('type', wt.DWORD), ('u', _U)]


EXT = {'insert', 'delete', 'home', 'end', 'pageup', 'pagedown', 'leftarrow', 'rightarrow', 'uparrow',
       'downarrow', 'windows', 'applications', 'nvda', 'numpadenter', 'divide'}
VK = {'tab': 0x09, 'enter': 0x0D, 'return': 0x0D, 'escape': 0x1B, 'space': 0x20, 'backspace': 0x08,
      'delete': 0x2E, 'insert': 0x2D, 'nvda': 0x2D, 'home': 0x24, 'end': 0x23, 'pageup': 0x21, 'pagedown': 0x22,
      'leftarrow': 0x25, 'uparrow': 0x26, 'rightarrow': 0x27, 'downarrow': 0x28, 'shift': 0xA0,
      'control': 0xA2, 'ctrl': 0xA2, 'alt': 0xA4, 'windows': 0x5B, 'applications': 0x5D,
      'comma': 0xBC, 'period': 0xBE, 'minus': 0xBD, 'slash': 0xBF, 'semicolon': 0xBA, 'numpadenter': 0x0D,
      'numpadplus': 0x6B, 'numpadminus': 0x6D, 'numpadmultiply': 0x6A, 'capslock': 0x14,
      # `plus` = numpad + (VK_ADD): the key that is + on every layout; control+plus zooms in Chrome and Firefox
      'plus': 0x6B}
VK.update({f'f{i}': 0x6F + i for i in range(1, 25)})
VK.update({f'numpad{i}': 0x60 + i for i in range(10)})
ALIASES = {'left': 'leftarrow', 'right': 'rightarrow', 'up': 'uparrow', 'down': 'downarrow', 'esc': 'escape',
           'pgup': 'pageup', 'pgdn': 'pagedown', 'del': 'delete', 'ins': 'insert'}


def _vk(name):
    n = name.lower()
    n = ALIASES.get(n, n)
    if n in VK:
        return VK[n], n in EXT
    if len(n) == 1 and (n.isalnum()):
        return ord(n.upper()), False
    raise SystemExit(f'unknown key name: {name}')


def _key_input(vk, ext, up):
    scan = user32.MapVirtualKeyW(vk, 0)
    flags = (KEYEVENTF_EXTENDEDKEY if ext else 0) | (KEYEVENTF_KEYUP if up else 0)
    return INPUT(type=1, ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0))


def _send(inputs):
    arr = (INPUT * len(inputs))(*inputs)
    if user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)) != len(inputs):
        raise SystemExit(f'SendInput failed: {ctypes.get_last_error()}')


def press(combo):
    """'NVDA+shift+f7' → modifiers down in order, key down/up, modifiers up in reverse."""
    parts = [_vk(p) for p in str(combo).split('+')]   # str(): a bare YAML key such as 3 arrives as int
    for vk, ext in parts:
        _send([_key_input(vk, ext, False)])
        time.sleep(0.03)
    for vk, ext in reversed(parts):
        _send([_key_input(vk, ext, True)])
        time.sleep(0.03)


def type_text(text):
    for ch in text:
        code = ord(ch)
        _send([INPUT(type=1, ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=0)),
               INPUT(type=1, ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP,
                                           time=0, dwExtraInfo=0))])
        time.sleep(0.02)

# ---------------------------------------------------------------- windows


def _pid(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _exe(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ''
    buf, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
    ok = kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
    kernel32.CloseHandle(h)
    return os.path.basename(buf.value).lower() if ok else ''


def _title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _class(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def fg_info():
    h = user32.GetForegroundWindow()
    pid = _pid(h)
    return {'hwnd': h, 'pid': pid, 'exe': _exe(pid), 'title': _title(h), 'class': _class(h)}


def _all_pids():
    arr, needed = (wt.DWORD * 4096)(), wt.DWORD()
    ctypes.windll.psapi.EnumProcesses(arr, ctypes.sizeof(arr), ctypes.byref(needed))
    return [arr[i] for i in range(needed.value // ctypes.sizeof(wt.DWORD))]


def top_windows(pids):
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        if user32.IsWindowVisible(h) and _pid(h) in pids and _title(h):
            out.append(h)
        return True
    user32.EnumWindows(cb, 0)
    return out


def activate(hwnd):
    if user32.GetForegroundWindow() == hwnd:
        return True
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.2)
    if user32.GetForegroundWindow() == hwnd:
        return True
    fg = user32.GetForegroundWindow()
    ft = user32.GetWindowThreadProcessId(fg, None)
    ct = kernel32.GetCurrentThreadId()
    user32.AttachThreadInput(ct, ft, True)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    user32.AttachThreadInput(ct, ft, False)
    time.sleep(0.2)
    if user32.GetForegroundWindow() == hwnd:
        return True
    user32.SwitchToThisWindow(hwnd, True)
    time.sleep(0.3)
    return user32.GetForegroundWindow() == hwnd


def browser_pids(st):
    """PIDs of processes whose command line contains our profile directory (Firefox relaunches itself)."""
    b = st.get('browser')
    if not b:
        return set()
    ps = ('Get-CimInstance Win32_Process -Filter "Name=\'%s\'" | Where-Object { $_.CommandLine -like \'*%s*\' } '
          '| ForEach-Object { $_.ProcessId }' % (b['exe'], b['profile'].replace("'", "''")))
    r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True)
    return {int(x) for x in r.stdout.split() if x.strip().isdigit()}


def owned_by(f, st, pids):
    """A dialog (file chooser) that a helper process of our browser opened for one of our windows:
    same executable, and its owner window belongs to our browser."""
    if f['exe'] != st['browser']['exe']:
        return False
    owner = user32.GetWindow(f['hwnd'], 4)                               # GW_OWNER
    return bool(owner) and _pid(owner) in pids


def ensure(expect, st, title=None):
    """Return True when the foreground window is a legitimate key target."""
    f = fg_info()
    if expect == 'any':
        return True
    if expect == 'nvda':                           # NVDA's own dialogs (welcome, elements list, log viewer)
        if f['exe'].startswith('nvda') and (not title or title in f['title']):
            return True
        pids = {p for p in _all_pids() if _exe(p).startswith('nvda')}
        wins = [w for w in top_windows(pids) if not title or title in _title(w)]
        return bool(wins) and activate(wins[0]) and fg_info()['exe'].startswith('nvda')
    if not st.get('browser'):
        return False
    pids = set(st['browser'].get('pids', []))
    if f['pid'] in pids or owned_by(f, st, pids):
        return True
    pids = browser_pids(st)                      # refresh (new processes, relaunch)
    st['browser']['pids'] = sorted(pids)
    save(st)
    if f['pid'] in pids or owned_by(f, st, pids):
        return True
    wins = top_windows(pids)
    if wins and activate(wins[0]):
        time.sleep(0.3)
        return fg_info()['pid'] in pids
    return False

# ---------------------------------------------------------------- NVDA log


def nvda_log_module():
    spec = importlib.util.spec_from_file_location('nvda_log', Path(__file__).with_name('nvda_log.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


NL = nvda_log_module()


def load():
    try:
        return json.loads(STATE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save(st):
    RUN.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, indent=1), encoding='utf-8')


def status_read():
    try:
        return json.loads(STATUS.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def status_update(**kw):
    """Merge fields into the status file (atomic replace: the window may read it at any moment)."""
    s = status_read()
    s.update(kw)
    s['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    RUN.mkdir(parents=True, exist_ok=True)
    tmp = STATUS.with_suffix('.tmp')
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, STATUS)
    return s


def find_status_window():
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        if _title(h) == STATUS_TITLE:
            found.append(h)
        return True
    user32.EnumWindows(cb, 0)
    return found[0] if found else None


def status_window_start():
    """Open the status window unless it is already open. It never activates, so it cannot take keys."""
    if find_status_window():
        return 'already open'
    if not STATUS_PS.exists():
        return f'missing {STATUS_PS}'
    STATUS_STOP.unlink(missing_ok=True)
    subprocess.Popen(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File',
                      str(STATUS_PS), '-StatusFile', str(STATUS), '-StopFile', str(STATUS_STOP)],
                     close_fds=True, creationflags=0x08000000)                 # CREATE_NO_WINDOW
    for _ in range(30):
        time.sleep(0.3)
        if find_status_window():
            return 'opened'
    return 'started (window not seen yet)'


def status_window_stop():
    RUN.mkdir(parents=True, exist_ok=True)
    STATUS_STOP.write_text('stop', encoding='utf-8')


def log_size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def read_new(st, wait=0.4, quiet=0.5, cap=10.0, echo=True):
    """Wait for the log to settle, then print (and return) what was added since the cursor."""
    path = NL.default_log()
    time.sleep(wait)
    last, still, t0 = log_size(path), 0.0, time.time()
    while still < quiet and time.time() - t0 < cap:
        time.sleep(0.15)
        s = log_size(path)
        still = still + 0.15 if s == last else 0.0
        last = s
    cur = st.get('cursor') or {}
    ident = NL.first_line(path)
    off = cur.get('offset', 0) if cur.get('ident') == ident else 0
    text = NL.read_from(path, off)
    m = NL.HDR.search(text)
    text = text[m.start():] if m else ''
    ents = NL.collapse_typing(list(NL.entries_nvda(text, 0, 0)))
    lines = NL.fmt(ents, (), 'sk', False)
    st['cursor'] = {'ident': ident, 'offset': log_size(path)}
    save(st)
    if echo:
        print('\n'.join(lines) if lines else '(NVDA said nothing)')
    return lines

# ---------------------------------------------------------------- commands


GO_NOTE = ('refused: an unattended run needs the user\'s explicit go. Tell them what will happen and for how long, '
           'ask them to keep keyboard and mouse untouched, close or pause anything that could take the focus '
           '(update or installer dialogs, notifications, other agents or sessions, scheduled jobs) and keep the '
           'Remote Desktop window open — then wait for their answer and pass --confirmed. (An audit brief with '
           'nvda.wait_for_go: false gives that go in advance — run from the audit folder.)')


def brief_go():
    """The go given in advance: audit.yaml (or an older AUDIT.md) in the audit folder (A11Y_CWD or the current folder) with NVDA enabled and
    nvda.wait_for_go: false. Read through a11y-audit's audit_config (sibling skill folder)."""
    folder = os.environ.get('A11Y_CWD') or os.getcwd()
    if not any(Path(folder, n).exists() for n in ('audit.yaml', 'AUDIT.md')):
        return False
    skills = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, os.path.join(skills, 'a11y-audit', 'scripts'))
    try:
        from audit_config import load
        n = load(folder).get('nvda') or {}
    except Exception as e:                       # a broken brief never counts as a go
        print(f'note: could not read the brief in {folder} ({e}) — pass --confirmed after the go of the user', file=sys.stderr)
        return False
    if n.get('enabled') and n.get('wait_for_go') is False:
        print(f'go: given in advance by the brief in {folder} (nvda.wait_for_go: false)')
        return True
    return False


OWN_INI = '''[general]
	language = en
	showWelcomeDialogAtStartup = False
	saveConfigurationOnExit = False
[update]
	autoCheck = False
	startupNotification = False
	askedAllowUsageStats = True
	allowUsageStats = False
[speech]
	synth = espeak
	autoLanguageSwitching = True
	reportLanguage = True
	[[espeak]]
		voice = en
		rate = 60
'''


def test_settings():
    """NVDA's options for a run with its own temporary settings: the person's own NVDA stays as it is."""
    cfg = RUN / 'nvda-config'
    shutil.rmtree(cfg, ignore_errors=True)
    cfg.mkdir(parents=True)
    (cfg / 'nvda.ini').write_text(OWN_INI, encoding='utf-8')
    return f'--config-path="{cfg}" --lang=en --log-level=12 --disable-addons'


def cmd_nvda_start(a, st):
    if not (a.confirmed or brief_go()):
        sys.exit(GO_NOTE)
    if not Path(NVDA_EXE).exists():
        sys.exit(f'NVDA is not installed ({NVDA_EXE}): https://www.nvaccess.org/download/')
    if nvda_running():
        sys.exit('refused: NVDA is already running. Somebody may need it, so this script does not replace it. '
                 'Quit it yourself first (NVDA+Q).')
    if not a.no_status_window:
        status_update(state='starting', note='NVDA is starting', step=None)
        print('status window:', status_window_start())
    path = NL.default_log()
    before = NL.first_line(path)
    # ShellExecute: needed for NVDA's uiAccess launcher
    ctypes.windll.shell32.ShellExecuteW(None, 'open', NVDA_EXE, None if a.own_settings else test_settings(), None, 1)
    st['nvda_started'] = True
    save(st)
    t0 = time.time()
    while time.time() - t0 < 40:
        time.sleep(0.5)
        if NL.first_line(path) != before and 'NVDA initialized' in NL.read_from(path, 0):
            break
    else:
        sys.exit('NVDA did not report "NVDA initialized" within 40 s')
    st['cursor'] = {'ident': NL.first_line(path), 'offset': 0}
    save(st)
    status_update(state='running', note='NVDA is running')
    print(f'NVDA running ({time.time() - t0:.1f} s); foreground: {fg_info()}')
    read_new(st, wait=1.0)


def nvda_running():
    r = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace')
    return any(line.lower().startswith('"nvda') and 'nvda_slave' not in line.lower() for line in r.stdout.splitlines())


def cmd_nvda_quit(a, st):
    if not st.get('nvda_started'):
        sys.exit('refused: this script did not start the NVDA that is running')
    # nvda.exe carries uiAccess: CreateProcess is refused, ShellExecute works
    ctypes.windll.shell32.ShellExecuteW(None, 'open', NVDA_EXE, '-q', None, 0)
    t0 = time.time()
    while time.time() - t0 < 20 and nvda_running():
        time.sleep(0.5)
    running = nvda_running()
    print('NVDA still running' if running else 'NVDA quit')
    if not running:
        st.pop('nvda_started', None)
        save(st)
        shutil.rmtree(RUN / 'nvda-config', ignore_errors=True)
        status_update(state='done', note='the NVDA test is finished', step=None, eta=None)


def cmd_launch(a, st):
    if not (a.confirmed or brief_go()):
        sys.exit(GO_NOTE)
    exe_path, exe = BROWSERS[a.browser]
    a.url = page_url('', a.url)
    if not Path(exe_path).exists():
        sys.exit(f'{exe_path} not found — for the portable browsers run: bash <skill>/scripts/setup_browsers.sh')
    prof = RUN / f'{a.browser}-profile'
    shutil.rmtree(prof, ignore_errors=True)
    prof.mkdir(parents=True)
    if a.browser.startswith('firefox'):
        def js(v):
            return 'true' if v is True else 'false' if v is False else json.dumps(v)
        (prof / 'user.js').write_text(''.join(f'user_pref("{k}", {js(v)});\n' for k, v in FIREFOX_PREFS.items()),
                                      encoding='utf-8')
        args = [exe_path, '-no-remote', '-new-instance', '-profile', str(prof)]
        if a.window_size:
            w, h = a.window_size.split(',')
            args += ['-width', w, '-height', h]
        args.append(a.url)
    else:
        size = [f'--window-size={a.window_size}'] if a.window_size else ['--start-maximized']
        args = [exe_path, f'--user-data-dir={prof}', '--no-first-run', '--no-default-browser-check',
                '--disable-search-engine-choice-screen', '--lang=' + os.environ.get('A11Y_UI_LANG', 'en'), '--force-renderer-accessibility',
                *size, '--new-window', a.url]
    subprocess.Popen(args, close_fds=True, creationflags=0x00000008)      # DETACHED_PROCESS
    st['browser'] = {'name': a.browser, 'exe': exe, 'profile': str(prof), 'pids': []}
    save(st)
    s = status_read()
    order = s.get('browsers') or []
    status_update(browser=a.browser, browser_index=(order.index(a.browser) + 1) if a.browser in order else None,
                  browser_count=len(order) or None, scenario=None, scenario_title='', step=None,
                  note=f'{a.browser} is starting')
    t0 = time.time()
    while time.time() - t0 < 30:
        time.sleep(1)
        pids = browser_pids(st)
        wins = top_windows(pids)
        if wins:
            st['browser']['pids'] = sorted(pids)
            save(st)
            ok = activate(wins[0])
            if a.browser.startswith('firefox') and not a.window_size:
                user32.ShowWindow(wins[0], 3)                                # SW_MAXIMIZE
            print(f'{a.browser} window "{_title(wins[0])}" (pids {sorted(pids)}), foreground: {ok}')
            read_new(st, wait=a.wait)
            return
    sys.exit('browser window did not appear')


UIPI_NOTE = ("NVDA's windows (welcome dialog, log viewer, elements list) belong to a uiAccess process: Windows "
             "drops injected keys and window messages sent to them (UIPI) and refuses to move focus away from "
             "them. Close them by quitting NVDA (nvda-quit) and starting it again.")


def key_wait(k, wait, quiet):
    """Navigation keys are answered in milliseconds; keys that load pages or open dialogs need longer."""
    return (max(wait, 2.0), max(quiet, 0.9)) if k.lower() in SLOW_KEYS else (wait, quiet)


def send_keys(st, keys, expect='browser', title=None, each=False, wait=0.4, quiet=0.5, stop_on=None, until=None):
    """Press keys; with each=True read NVDA after every key and stop at stop_on / until. Returns (spoken, reason)."""
    stop_rx = re.compile(stop_on, re.I) if stop_on else None
    until_rx = re.compile(until, re.I) if until else None
    spoken = []
    for k in keys:
        if not ensure(expect, st, title):
            sys.exit(f'STOP: foreground is not the expected target ({expect}): {fg_info()} — no key sent')
        press(k)
        if each:
            print(f'>> {k}')
            w, q = key_wait(k, wait, quiet)
            lines = read_new(st, wait=w, quiet=q)
            spoken += lines
            said = '\n'.join(lines)
            if until_rx and until_rx.search(said):
                print(f'-- stopped: --until matched after {k}')
                return spoken, 'until'
            if stop_rx and stop_rx.search(said):
                print(f'-- stopped: --stop-on matched after {k}')
                return spoken, 'stop-on'
        else:
            time.sleep(0.15)
    if not each:
        w, q = key_wait(keys[-1] if keys else '', wait, quiet)
        spoken = read_new(st, wait=w, quiet=q)
    if fg_info()['exe'].startswith('nvda'):
        print('WARNING: an NVDA window now has the focus. ' + UIPI_NOTE)
    return spoken, 'done'


def cmd_key(a, st):
    if a.expect == 'nvda':
        sys.exit('refused: ' + UIPI_NOTE)
    keys = list(a.keys) * max(a.repeat, 1)
    each = a.each or a.repeat > 1 or bool(a.until) or bool(a.stop_on)
    stop_on = a.stop_on if a.stop_on is not None else (STOP_DEFAULT if a.repeat > 1 else None)
    send_keys(st, keys, a.expect, a.title, each, a.wait, a.quiet, stop_on, a.until)


# The browser's own "leave this page?" dialog (beforeunload): Chrome's is a window of the browser, so the per-key
# check accepts it and later keys go into it – an Enter meant for the page answers „Odísť“
LEAVE_DIALOG = re.compile(r'odísť z tohto webu|opustiť (túto )?stránku|leave (this )?(site|page)|seite verlassen', re.I)


def goto(st, url, title=None):
    send_keys(st, ['control+l'], wait=0.5, quiet=0.3)
    if not ensure('browser', st):
        sys.exit(f'STOP: foreground is not the browser: {fg_info()}')
    type_text(url)
    time.sleep(0.2)
    enter_lines, _ = send_keys(st, ['enter'], wait=3.0, quiet=1.0)
    if LEAVE_DIALOG.search(fg_info()['title']) or LEAVE_DIALOG.search(' '.join(enter_lines)):
        sys.exit('STOP: the browser asks whether to leave the page (data typed on it). Answer on purpose – '
                 '`key enter` leaves, `key escape` stays – and note it in the report.')
    lines, _ = send_keys(st, ['NVDA+t'], wait=0.5, quiet=0.5)
    said = ' '.join(lines)
    if title and title.lower() not in said.lower():
        print(f'WARNING: the window title does not contain „{title}“ — check that the intended page loaded')
    return said


def cmd_goto(a, st):
    goto(st, a.url, a.title)


def cmd_zoom(a, st):
    # numpad +/− (VK_ADD / VK_SUBTRACT): the same key on every keyboard layout, and both browsers zoom on it with Ctrl
    keys = ['control+0'] + (['control+numpadplus'] * a.steps if a.steps > 0 else ['control+numpadminus'] * (-a.steps))
    send_keys(st, keys, each=True, wait=a.wait, quiet=0.3)


def until_missed(step, reason):
    """True when a step with `until` did not reach its target – the scenario must stop (unless until_optional)."""
    return bool(step.get('until')) and reason != 'until' and not step.get('until_optional')


def load_yaml(path):
    if str(path).lower().endswith('.json'):            # a JSON scenario needs no extra package
        return json.loads(Path(path).read_text(encoding='utf-8'))
    try:
        import yaml
    except ImportError:
        sys.exit(f'PyYAML is not installed in this Python ({sys.executable}, {sys.version.split()[0]}). Run the '
                 'script with a Python that has it or install it: python -m pip install pyyaml')
    return yaml.safe_load(open(path, encoding='utf-8')) or {}


def page_url(base, page):
    """'/path' on the site, a full address, or a local file (relative to the current folder)."""
    if page.startswith('/'):
        return base + page
    if re.match(r'^[a-z][a-z0-9+.-]+:', page, re.I):
        return page
    f = Path(os.path.abspath(page))
    if f.exists():
        return f.as_uri()
    if '.' in page.split('/')[0] and not page.lower().endswith(('.html', '.htm')):      # example.org/page
        return page
    sys.exit(f'{page} is not a file here; write a whole address for a live page')


def scenario_keys(scn):
    n = GOTO_KEYS if scn.get('page') else 0
    for step in scn.get('steps') or []:
        n += len(step.get('keys') or []) * max(int(step.get('repeat', 1)), 1)
    return n


def _parts_for(sc, browser):
    parts = sc.get('parts')
    if isinstance(parts, dict):
        return parts.get(browser)
    return parts if isinstance(parts, list) else None


def scenarios_for(sc, browser):
    """The scenarios one browser runs: its `parts:` list if there is one; else everything for the primary (first)
    browser and the `second_browser.run` ones for the others; a file with no `second_browser` key at all → all."""
    scns = sc.get('scenarios') or []
    parts = _parts_for(sc, browser)
    if parts:
        ids = [i.strip() for p in parts for i in str(p.get('only', '')).split(',') if i.strip()]
        by = {s.get('id'): s for s in scns}
        return [by[i] for i in ids if i in by]
    browsers = sc.get('browsers') or []
    marked = any('second_browser' in s for s in scns)
    if not browsers or browser == browsers[0] or not marked:
        return list(scns)
    out = []
    for s in scns:
        sb = s.get('second_browser')
        if (sb.get('run') if isinstance(sb, dict) else bool(sb)):
            out.append(s)
    return out


def part_of(sc, browser, sid):
    parts = _parts_for(sc, browser) or []
    for i, p in enumerate(parts, 1):
        if sid in [x.strip() for x in str(p.get('only', '')).split(',')]:
            return p.get('part'), i, len(parts)
    return None, None, None


def build_plan(sc):
    browsers = list(sc.get('browsers') or [])
    plan = []
    for b in browsers or ['(browser)']:
        scns = scenarios_for(sc, b)
        plan.append({'browser': b, 'scenarios': [s.get('id') for s in scns],
                     'keys': sum(scenario_keys(s) for s in scns)})
    return browsers, plan


def cmd_plan(a, st):
    sc = load_yaml(a.file)
    browsers, plan = build_plan(sc)
    total = sum(p['keys'] for p in plan)
    by = {s.get('id'): s for s in sc.get('scenarios') or []}
    for p in plan:
        print(f"{p['browser']}: {len(p['scenarios'])} scenarios, {p['keys']} keys, ~{p['keys'] * SEC_PER_KEY / 60:.0f} min")
        if browsers and p['browser'] != browsers[0]:
            for sid in p['scenarios']:
                sb = by.get(sid, {}).get('second_browser')
                if isinstance(sb, dict):
                    print(f"   {sid} — benefit: {sb.get('benefit', '(not stated)')}")
    if len(plan) > 1:
        primary_only = [sid for sid in plan[0]['scenarios'] if all(sid not in p['scenarios'] for p in plan[1:])]
        if primary_only:
            print(f"primary browser only: {', '.join(primary_only)}")
    print(f'total: {total} keys, ~{total * SEC_PER_KEY / 60:.0f} min')
    digest = hashlib.sha256(Path(a.file).read_bytes()).hexdigest()
    status_update(plan_file=os.path.abspath(a.file), plan_sha256=digest, browsers=browsers, plan=plan,
                  keys_total=total, keys_done=0, done=[], started=None, eta=None, state='planned',
                  note='plan ready')


def _eta(s):
    done, total = s.get('keys_done', 0), s.get('keys_total', 0)
    if not total:
        return None
    try:
        t0 = time.mktime(time.strptime(s['started'], '%Y-%m-%d %H:%M:%S'))
    except (KeyError, TypeError, ValueError):
        t0 = None
    rate = (time.time() - t0) / done if (t0 and done >= 15) else SEC_PER_KEY
    return time.strftime('%H:%M', time.localtime(time.time() + max(total - done, 0) * rate))


def cmd_run(a, st):
    sc = load_yaml(a.file)
    digest_all = hashlib.sha256(Path(a.file).read_bytes()).hexdigest()
    browsers, plan = build_plan(sc)
    s = status_read()
    if s.get('plan_sha256') != digest_all:            # a new plan: progress starts again
        s = status_update(plan_file=os.path.abspath(a.file), plan_sha256=digest_all, browsers=browsers, plan=plan,
                          keys_total=sum(p['keys'] for p in plan), keys_done=0, done=[], started=None)
    if not s.get('started'):
        s = status_update(started=time.strftime('%Y-%m-%d %H:%M:%S'), state='running')
    cur = (st.get('browser') or {}).get('name')
    mine = [x.get('id') for x in scenarios_for(sc, cur)] if cur else [x.get('id') for x in sc.get('scenarios') or []]
    if cur and browsers and cur in browsers:
        status_update(browser=cur, browser_index=browsers.index(cur) + 1, browser_count=len(browsers))
    state_file = Path(a.state)
    if sc.get('round') == 'retest':
        ss = json.loads(state_file.read_text(encoding='utf-8')) if state_file.exists() else {}
        # abspath, not resolve(): on a mapped drive resolve() returns another spelling of the same file
        here, digest = os.path.abspath(a.file), hashlib.sha256(Path(a.file).read_bytes()).hexdigest()
        part = {'only': a.only or 'all', 'at': time.strftime('%Y-%m-%d %H:%M:%S')}
        if ss.get('retest') == 'used':
            # the one re-test is run in parts (browsers, gates): later parts need --continue and the same, unchanged file
            if not (a.cont and ss.get('retest_file') == here and ss.get('retest_sha256') == digest):
                sys.exit('refused: the single re-test of this audit has already been used (' + str(state_file) + '). '
                         + ('--continue only continues the same, unchanged re-test file. ' if a.cont else '')
                         + 'Report the remaining items as not confirmed with a screen reader, or offer a paired session.')
            ss.setdefault('retest_parts', []).append(part)
            print(f're-test round continued: part {len(ss["retest_parts"])} ({part["only"]})')
        else:
            ss.update({'retest': 'used', 'retest_file': here, 'retest_sha256': digest,
                       'retest_started': part['at'], 'retest_parts': [part]})
            print(f're-test round: {state_file} set to "used" (no second re-test will run; parts of this one: --continue)')
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(ss, indent=1, ensure_ascii=False), encoding='utf-8')
    base = (sc.get('site') or '').rstrip('/')
    only = set(x for x in (a.only or '').split(',') if x)
    if not only and cur and set(mine) != {x.get('id') for x in sc.get('scenarios') or []}:
        print(f'{cur} is not the primary browser: only the scenarios planned for it run ({", ".join(mine)})')
        only = set(mine)
    log_py = str(Path(__file__).with_name('nvda_log.py'))
    stopped = None                                   # id of a scenario that stopped on a missed `until`
    for scn in sc.get('scenarios') or []:
        if only and scn.get('id') not in only:
            continue
        sid = scn.get('id')
        if stopped and not scn.get('page'):
            print(f'\n=== {sid} — SKIPPED: continues {stopped}, which stopped on a missed `until`')
            continue
        stopped = None
        tag = f'{cur}:{sid}'
        counted = tag in (status_read().get('done') or [])   # a repeated scenario does not move the bar twice
        part, pi, pn = part_of(sc, cur, sid)
        status_update(scenario=sid, scenario_title=str(scn.get('why', ''))[:120],
                      scenario_index=(mine.index(sid) + 1) if sid in mine else None, scenario_count=len(mine) or None,
                      part=part, part_index=pi, part_count=pn, step=None, note='')
        print(f"\n=== {scn.get('id')} — {scn.get('why', '')}")
        subprocess.run([sys.executable, log_py, 'mark', str(scn.get('id'))])
        page = scn.get('page')
        if page:
            status_update(step=f'{sid} – loading the page')
            goto(st, page_url(base, page), scn.get('title'))
            if not counted:
                s = status_read()
                status_update(keys_done=s.get('keys_done', 0) + GOTO_KEYS, eta=_eta(s))
        for i, step in enumerate(scn.get('steps') or [], 1):
            keys = list(step.get('keys') or []) * max(int(step.get('repeat', 1)), 1)
            print(f"--- {scn.get('id')}.{i}  record: {step.get('record', '')}  |  expect: {step.get('expect', '')}")
            status_update(step=f'{sid}.{i}')
            stop_on = step.get('stop_on', STOP_DEFAULT if int(step.get('repeat', 1)) > 1 else None)
            reason = 'done'
            if keys:
                _, reason = send_keys(st, keys, each=True, wait=float(step.get('wait', 0.4)),
                                      quiet=float(step.get('quiet', 0.5)), stop_on=stop_on, until=step.get('until'))
            if step.get('shot'):
                cmd_shot(argparse.Namespace(file=str(Path(a.shots) / f"{scn.get('id')}-{step['shot']}.png")), st)
            if keys and not counted:
                s = status_read()
                s = status_update(keys_done=s.get('keys_done', 0) + len(keys))
                status_update(eta=_eta(s))
            if until_missed(step, reason):
                stopped = sid
                print(f'-- STOPPED {sid}.{i}: `until` „{step.get("until")}“ not heard ({reason}) — no further key in '
                      f'this scenario; continuation scenarios without `page:` are skipped')
                status_update(note=f'{sid}.{i}: target not heard – scenario stopped')
                break
        if not counted:
            s = status_read()
            status_update(done=(s.get('done') or []) + [tag])
        if scn.get('follow_up'):
            print(f"FOLLOW-UP (decide from the speech above): {scn['follow_up']}")
    print('\nscenario finished — save the transcript (nvda_log.py save …) and write the checklist from the saved file')


def cmd_type(a, st):
    if not ensure(a.expect, st):
        sys.exit(f'STOP: foreground is not the expected target ({a.expect}): {fg_info()} — nothing typed')
    type_text(a.text)
    read_new(st, wait=a.wait)


def cmd_read(a, st):
    read_new(st, wait=a.wait)


def cmd_fg(a, st):
    f = fg_info()
    f['ours'] = f['pid'] in set(st.get('browser', {}).get('pids', []))
    print(json.dumps(f, ensure_ascii=False))


def cmd_focus(a, st):
    print('ok' if ensure('browser', st) else f'could not focus the browser; foreground {fg_info()}')


def cmd_shot(a, st):
    from PIL import ImageGrab
    h = user32.GetForegroundWindow()
    r = wt.RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        user32.GetWindowRect(h, ctypes.byref(r))
    sw = find_status_window()                   # never in an evidence screenshot (one-screen setups)
    if sw:
        user32.ShowWindow(sw, 0)                 # SW_HIDE
        time.sleep(0.15)
    try:
        img = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True)
    finally:
        if sw:
            user32.ShowWindow(sw, 4)             # SW_SHOWNOACTIVATE — never takes the focus
    Path(a.file).parent.mkdir(parents=True, exist_ok=True)
    img.save(a.file)
    digest = hashlib.md5(Path(a.file).read_bytes()).hexdigest()
    same = st.get('last_shot', {}).get('md5') == digest
    print(f'{a.file} {img.size} — {_title(h)}' + (f"  WARNING: identical to the previous shot {st['last_shot']['file']} — say so instead of keeping both" if same else ''))
    st['last_shot'] = {'file': a.file, 'md5': digest}
    save(st)


def cmd_close(a, st):
    b = st.get('browser')
    if not b:
        sys.exit('no browser launched')
    pids = browser_pids(st)
    for h in top_windows(pids):
        user32.PostMessageW(h, 0x0010, 0, 0)                             # WM_CLOSE
    t0 = time.time()
    while time.time() - t0 < 15 and browser_pids(st):
        time.sleep(1)
    left = browser_pids(st)
    for p in left:
        subprocess.run(['taskkill', '/PID', str(p), '/T', '/F'], capture_output=True)
    time.sleep(1)
    shutil.rmtree(b['profile'], ignore_errors=True)
    st.pop('browser', None)
    save(st)
    print(f"{b['name']} closed{' (forced: %s)' % sorted(left) if left else ''}; profile removed")
    status_update(note=f"{b['name']} closed", step=None)


def cmd_status_window(a, st):
    if a.action == 'start':
        print('status window:', status_window_start())
    else:
        status_window_stop()
        print('status window: stop requested')


def cmd_status_note(a, st):
    status_update(note=a.text)
    print('note set')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    go = 'the user has explicitly said go for the unattended run in this conversation'
    p = sub.add_parser('nvda-start')
    p.add_argument('--confirmed', action='store_true', help=go)
    p.add_argument('--no-status-window', action='store_true', help='do not open the status window')
    p.add_argument('--own-settings', action='store_true', help="use the person's own NVDA settings instead of temporary ones")
    sub.add_parser('nvda-quit')
    p = sub.add_parser('launch')
    p.add_argument('browser', choices=list(BROWSERS))
    p.add_argument('url')
    p.add_argument('--wait', type=float, default=3.0)
    p.add_argument('--confirmed', action='store_true', help=go)
    p.add_argument('--window-size', help='W,H in pixels, e.g. 400,900 for the narrow layout (default: maximised)')
    p = sub.add_parser('key')
    p.add_argument('keys', nargs='+')
    p.add_argument('--expect', default='browser', choices=['browser', 'nvda', 'any'])
    p.add_argument('--wait', type=float, default=0.4)
    p.add_argument('--quiet', type=float, default=0.5, help='seconds of log silence that end the wait')
    p.add_argument('--each', action='store_true', help='read NVDA after every key')
    p.add_argument('--repeat', type=int, default=1, help='repeat the key list N times (implies --each)')
    p.add_argument('--stop-on', help=f'stop the batch when the speech matches (default with --repeat: {STOP_DEFAULT})')
    p.add_argument('--until', help='stop the batch when the speech matches this (the target was reached)')
    p.add_argument('--title', help='with --expect nvda: the NVDA window whose title contains this')
    p = sub.add_parser('type')
    p.add_argument('text')
    p.add_argument('--expect', default='browser', choices=['browser', 'nvda', 'any'])
    p.add_argument('--wait', type=float, default=0.8)
    p = sub.add_parser('read')
    p.add_argument('--wait', type=float, default=0.5)
    sub.add_parser('fg')
    sub.add_parser('focus')
    p = sub.add_parser('shot')
    p.add_argument('file')
    sub.add_parser('close')
    p = sub.add_parser('goto')
    p.add_argument('url')
    p.add_argument('--title', help='text the window title must contain')
    p = sub.add_parser('zoom')
    p.add_argument('steps', type=int)
    p.add_argument('--wait', type=float, default=1.0, help='seconds between the zoom keys (Firefox drops faster ones)')
    p = sub.add_parser('plan')
    p.add_argument('file')
    p = sub.add_parser('status-window')
    p.add_argument('action', choices=['start', 'stop'])
    p = sub.add_parser('status-note')
    p.add_argument('text')
    p = sub.add_parser('run')
    p.add_argument('file')
    p.add_argument('--only', help='comma-separated scenario ids')
    p.add_argument('--state', default='nvda/state.json', help='audit-folder state file holding the re-test flag')
    p.add_argument('--continue', dest='cont', action='store_true',
                   help='next part of the same re-test (another browser, after a gate); the file must be unchanged')
    p.add_argument('--shots', default='reports/nvda/shots')
    a = ap.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    st = load()
    {'nvda-start': cmd_nvda_start, 'nvda-quit': cmd_nvda_quit, 'launch': cmd_launch, 'key': cmd_key,
     'type': cmd_type, 'read': cmd_read, 'fg': cmd_fg, 'focus': cmd_focus, 'shot': cmd_shot,
     'close': cmd_close, 'goto': cmd_goto, 'zoom': cmd_zoom, 'run': cmd_run, 'plan': cmd_plan,
     'status-window': cmd_status_window, 'status-note': cmd_status_note}[a.cmd](a, st)


if __name__ == '__main__':
    main()
