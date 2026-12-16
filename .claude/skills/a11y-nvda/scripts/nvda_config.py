# -*- coding: utf-8 -*-
"""NVDA settings for audits: check them, or apply them with a backup.

    python nvda_config.py check            print the settings that matter for an audit and what differs
    python nvda_config.py apply [--rate 100] [--no-boost]
                                           back up nvda.ini (nvda.ini.bak-<date>-<synth>) and set the audit values
    python nvda_config.py restore FILE     put a backup back

Audit values (user decision 2026-10-06): synth eSpeak NG (bundled; sk, en, cs, uk, de, hu … voices, very high rates),
default voice sk, rate 100 with rate boost (the maximum; raised from 60 by the user on 2026-10-21); automatic language and dialect switching on; „Report language changes
while reading“ on (every switch away from the default language is spoken, so inappropriate switches — Slovak text
marked lang="en" — appear in the transcript as speech and as ‹xx›); „Report when switching to language is not
supported“ = speech (invalid codes such as `ua` stay audible); logging level Input/output (the transcript source).
NVDA rewrites nvda.ini on exit, so the file is only changed while NVDA is not running.
"""
import argparse, datetime, os, re, shutil, subprocess, sys

sys.stdout.reconfigure(encoding='utf-8')
INI = os.path.join(os.environ.get('APPDATA', ''), 'nvda', 'nvda.ini')
SPEECH = {'synth': 'espeak', 'autoLanguageSwitching': 'True', 'autoDialectSwitching': 'True',
          'reportLanguage': 'True', 'reportNotSupportedLanguage': 'speech'}


def running():
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq nvda.exe'], capture_output=True, text=True)
    return 'nvda.exe' in r.stdout.lower()


def section(text, name):
    m = re.search(r'(?m)^\[' + re.escape(name) + r'\]\s*$', text)
    if not m:
        return None, None
    n = re.search(r'(?m)^\[[^\[\]]+\]\s*$', text[m.end():])
    return m.end(), (m.end() + n.start() if n else len(text))


def get(text, sec, key, sub=None):
    a, b = section(text, sec)
    if a is None:
        return None
    body = text[a:b]
    if sub:
        m = re.search(r'(?m)^\t\[\[' + re.escape(sub) + r'\]\]\s*$', body)
        if not m:
            return None
        n = re.search(r'(?m)^\t\[\[', body[m.end():])
        body = body[m.end(): m.end() + n.start() if n else len(body)]
        m = re.search(r'(?m)^\t\t' + re.escape(key) + r' = (.*)$', body)
    else:
        m = re.search(r'(?m)^\t' + re.escape(key) + r' = (.*)$', body)
    return m.group(1).strip() if m else None


def check():
    t = open(INI, encoding='utf-8').read()
    want = dict(SPEECH)
    rows = [(k, get(t, 'speech', k), v) for k, v in want.items()]
    rows += [('espeak voice', get(t, 'speech', 'voice', 'espeak'), 'sk'),
             ('espeak rate', get(t, 'speech', 'rate', 'espeak'), '100'),
             ('espeak rateBoost', get(t, 'speech', 'rateBoost', 'espeak'), 'True'),
             ('loggingLevel', get(t, 'general', 'loggingLevel'), 'IO'),
             ('showWelcomeDialogAtStartup', get(t, 'general', 'showWelcomeDialogAtStartup'), 'False for unattended runs')]
    bad = 0
    for k, have, w in rows:
        ok = (have or '') == w or w.startswith('False for') and have == 'False'
        bad += 0 if ok or k == 'showWelcomeDialogAtStartup' else 1
        print(f"{'ok ' if ok else '-- '} {k:28} {have!s:12} (audit: {w})")
    print(f"{INI}: {'audit configuration' if not bad else f'{bad} setting(s) differ — nvda_config.py apply'}; NVDA {'running' if running() else 'not running'}")


def set_key(text, sec, key, val, sub=None):
    a, b = section(text, sec)
    if a is None:
        return text + f'\n[{sec}]\n\t{key} = {val}\n'
    body = text[a:b]
    if sub:
        m = re.search(r'(?m)^\t\[\[' + re.escape(sub) + r'\]\]\s*$', body)
        if not m:
            body = body.rstrip('\n') + f'\n\t[[{sub}]]\n\t\t{key} = {val}\n'
        else:
            n = re.search(r'(?m)^\t\[\[', body[m.end():])
            end = m.end() + n.start() if n else len(body)
            blk = body[m.end():end]
            if re.search(r'(?m)^\t\t' + re.escape(key) + r' = ', blk):
                blk = re.sub(r'(?m)^(\t\t' + re.escape(key) + r' = ).*$', lambda x: x.group(1) + val, blk)
            else:
                blk = f'\n\t\t{key} = {val}' + blk if not blk.startswith('\n') else f'\n\t\t{key} = {val}' + blk
            body = body[:m.end()] + blk + body[end:]
    else:
        if re.search(r'(?m)^\t' + re.escape(key) + r' = ', body):
            body = re.sub(r'(?m)^(\t' + re.escape(key) + r' = ).*$', lambda x: x.group(1) + val, body)
        else:
            body = f'\n\t{key} = {val}' + body if body.startswith('\n') else f'\n\t{key} = {val}\n' + body
    return text[:a] + body + text[b:]


def apply(rate, boost):
    if running():
        sys.exit('refused: NVDA is running and would overwrite nvda.ini on exit — quit NVDA first (nvda_drive.py nvda-quit)')
    t = open(INI, encoding='utf-8').read()
    synth = (get(t, 'speech', 'synth') or 'unknown').replace(' ', '')
    bak = f"{INI}.bak-{datetime.date.today():%Y%m%d}-{synth}"
    if not os.path.exists(bak):
        shutil.copy2(INI, bak)
    for k, v in SPEECH.items():
        t = set_key(t, 'speech', k, v)
    t = set_key(t, 'speech', 'voice', 'sk', 'espeak')
    t = set_key(t, 'speech', 'rate', str(rate), 'espeak')
    t = set_key(t, 'speech', 'rateBoost', 'True' if boost else 'False', 'espeak')
    t = set_key(t, 'general', 'loggingLevel', 'IO')
    open(INI, 'w', encoding='utf-8', newline='').write(t)
    print(f'backup: {bak}')
    check()


def restore(path):
    if running():
        sys.exit('refused: quit NVDA first')
    shutil.copy2(path, INI)
    print(f'restored {path} → {INI}')
    check()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('check')
    p = sub.add_parser('apply')
    p.add_argument('--rate', type=int, default=100)
    p.add_argument('--no-boost', action='store_true')
    p = sub.add_parser('restore')
    p.add_argument('file')
    a = ap.parse_args()
    if a.cmd == 'check':
        check()
    elif a.cmd == 'apply':
        apply(a.rate, not a.no_boost)
    else:
        restore(a.file)


if __name__ == '__main__':
    main()
