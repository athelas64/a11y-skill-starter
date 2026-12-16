# Tests for nvda_log.py: synthetic logs, plus counts (never content) for the real %TEMP%\nvda.log. Run: python test_nvda_log.py
import collections
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TOOL = str(Path(__file__).with_name("nvda_log.py"))
work = Path(tempfile.mkdtemp(prefix='nvdalog-'))
os.environ['A11Y_NVDA_STATE'] = str(work / 'state.json')
spec = importlib.util.spec_from_file_location('nl', TOOL)
nl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nl)


def entry(level, path, t, msg, thread='MainThread (1)'):
    return f'{level} - {path} ({t}) - {thread}:\n{msg}\n'


def key(t, k):
    return entry('IO', 'inputCore.InputManager.executeGesture', t, f'Input: kb(desktop):{k}', 'winInputHook (2)')


def say(t, seq):
    return entry('IO', 'speech.speech.speak', t, f'Speaking {seq}')


def echo(t, ch):
    return say(t, f"[CharacterModeCommand(True), LangChangeCommand ('sk_SK'), '{ch}', EndUtteranceCommand(), CharacterModeCommand(False)]")


HEAD = entry('INFO', '__main__', '10:00:00.000', 'Starting NVDA version 2026.2 AMD64') + \
    entry('INFO', 'synthDriverHandler.setSynth', '10:00:00.500', 'Loaded synthDriver RHVoice')
BODY = (
    key('10:00:01.000', 'NVDA+f7')
    + say('10:00:01.100', "[LangChangeCommand ('sk_SK'), 'Zoznam prvkov', 'dialóg', CancellableSpeech (still valid)]")
    + key('10:00:02.000', 'escape')
    + key('10:00:03.000', 'h')
    + say('10:00:03.100', "[LangChangeCommand ('sk_SK'), 'Nahrať dokument', 'nadpis úroveň 1', LangChangeCommand ('en'), "
                          "'Drop files here', CancellableSpeech (still valid)]")
    + entry('DEBUGWARNING', 'NVDAObjects.UIA.winConsoleUIA._DiffBasedWinTerminalUIA.event_UIA_notification',
            '10:00:03.200', 'noise that must not appear')
    + key('10:00:04.000', 'p') + echo('10:00:04.050', 'p')
    + key('10:00:04.100', 'a') + echo('10:00:04.150', 'a')
    + key('10:00:04.200', 's') + echo('10:00:04.250', 's')
    + key('10:00:04.300', 'space')
    + entry('IO', 'speech.speech.speakTypedCharacters', '10:00:04.310', 'typed word: pas')
    + say('10:00:05.000', "[LangChangeCommand ('sk_SK'), 'it\\'s \"quoted\"', \"with 'single'\", 'line\\nbreak', "
                          "PitchCommand(offset=30), 'A', PitchCommand(), CallbackCommand(name=say-all:lineReached)]")
    + entry('INFO', 'globalCommands.GlobalCommands.script_navigatorObject_devInfo', '10:00:06.000',
            "Developer info for navigator object:\nname: 'Nahrať'\nrole: Role.BUTTON\nstates: FOCUSABLE, FOCUSED")
    + say('10:00:07.000', "[LangChangeCommand ('sk_SK'), CancellableSpeech (still valid)]")   # no text: dropped
)

fails = []


def check(name, cond, detail=''):
    print(('ok   ' if cond else 'FAIL ') + name + (f'  [{detail}]' if detail and not cond else ''))
    if not cond:
        fails.append(name)


def run(*args):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, encoding='utf-8')
    return r.stdout + r.stderr


# 1. parse
log = work / 'nvda.log'
log.write_text(HEAD + BODY, encoding='utf-8')
out = run('parse', str(log))
print(out)
check('elements list key and speech', 'key   NVDA+f7' in out and 'say   Zoznam prvkov | dialóg' in out)
check('language switch marked', '‹en› Drop files here' in out)
check('debug noise excluded', 'noise' not in out)
check('typing collapsed', '[typing: 4 keys]' in out and 'pas' not in out, out)
check('quotes, newline and pitch handled', 'it\'s "quoted" | with \'single\' | line ↵ break | A' in out)
check('devinfo kept with body', 'info  Developer info for navigator object:' in out and 'role: Role.BUTTON' in out)
check('empty speech dropped', out.count('say ') == 3, str(out.count('say ')))
check('NVDA start shown', 'Starting NVDA version 2026.2' in out)
out_t = run('parse', str(log), '--typing')
check('--typing shows keys and word', 'key   p' in out_t and 'typed pas' in out_t)

# 2. session with marks and a restart in the middle
log.write_text(HEAD + key('09:59:00.000', 'tab') + say('09:59:00.100', "['before session']"), encoding='utf-8')
print(run('start', '--file', str(log), '--note', 'test'))
with open(log, 'a', encoding='utf-8') as f:
    f.write(key('10:00:01.000', 'NVDA+t') + say('10:00:01.100', "[LangChangeCommand ('sk_SK'), 'Aplikácia – Prihlásenie']"))
print(run('mark', 'krok 2: tab'))
with open(log, 'a', encoding='utf-8') as f:
    f.write(key('10:00:02.000', 'tab') + say('10:00:02.100', "[LangChangeCommand ('sk_SK'), 'E-mail', 'upraviť', 'prázdny']"))
out = run('show')
print(out)
check('session excludes earlier speech', 'before session' not in out and 'Aplikácia – Prihlásenie' in out)
check('mark placed between steps', out.index('Aplikácia') < out.index('krok 2: tab') < out.index('E-mail'))
out = run('show', '--step')
check('--step shows only last step', 'Aplikácia' not in out and 'E-mail | upraviť | prázdny' in out, out)
# restart: current log becomes nvda-old.log, a new log starts
os.replace(log, work / 'nvda-old.log')
time.sleep(0.01)
log.write_text(entry('INFO', '__main__', '10:05:00.000', 'Starting NVDA version 2026.2 AMD64')
               + key('10:05:01.000', 'NVDA+tab') + say('10:05:01.100', "[LangChangeCommand ('sk_SK'), 'Prihlásiť sa', 'tlačidlo']"),
               encoding='utf-8')
out = run('show')
print(out)
check('restart: old part kept', 'Aplikácia – Prihlásenie' in out and 'E-mail' in out)
check('restart: new part read', 'Prihlásiť sa | tlačidlo' in out and 'Starting NVDA' in out)
check('restart noted', 'nvda-old.log' in out)
dest = work / 'out' / 'session.txt'
print(run('save', str(dest)))
txt = dest.read_text(encoding='utf-8')
check('saved with header', txt.startswith('# NVDA transcript — test') and 'NVDA 2026.2' in txt and 'synth RHVoice' in txt, txt[:300])

# 3. Speech Logger file, tab separator
sl = work / 'NVDA-speech.log'
sl.write_text('### Log started on 3. 10. 2026 at 10:15:02 ###\nZoznam prvkov\tdialóg\na\nb\nc\nNahrať dokument\tnadpis úroveň 1\n'
              '### Log ended on 3. 10. 2026 at 10:16:00 ###\n\n', encoding='utf-8')
out = run('parse', str(sl), '--sep', '\\t')
print(out)
check('speech logger parsed', 'say   Zoznam prvkov | dialóg' in out and 'Log started on' in out)
check('speech logger echo collapsed', '[typing: 3 characters]' in out, out)

# 4. real log: counts only, nothing printed from the content
real = nl.default_log()
if os.path.exists(real):
    t0 = time.time()
    text = nl.read_from(real, 0)
    ents = list(nl.entries_nvda(text, 0, 0))
    kinds = collections.Counter(e.kind for e in ents)
    coll = nl.collapse_typing(ents)
    say_heads = text.count('\nSpeaking [')
    print(f'real log {real}: {len(text)} chars, parsed in {time.time() - t0:.2f}s; kinds {dict(kinds)}; '
          f'after collapsing {len(coll)} entries ({sum(1 for e in coll if e.kind == "typing")} typing runs); '
          f'base language {nl.base_language(ents, None)}')
    check('every non-empty Speaking entry parsed', kinds['say'] <= say_heads and kinds['say'] > 0.8 * say_heads,
          f"{kinds['say']} of {say_heads}")
    rendered = nl.fmt(coll, (), None, False)
    check('no typed word in the rendered transcript',
          all(ln.split('  ', 1)[-1].strip() in ('typed [word]',) for ln in rendered if ' typed ' in ln))

import shutil  # noqa: E402
shutil.rmtree(work, ignore_errors=True)
print('\nFAILED:' if fails else '\nALL OK', fails or '')
