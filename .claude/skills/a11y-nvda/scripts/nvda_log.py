#!/usr/bin/env python3
"""Transcript of keys and speech from NVDA, for screen-reader evidence in an audit.

Source: NVDA's own log at logging level "Input/output" (%TEMP%\\nvda.log; keys, speech, developer
info from NVDA+F1, timestamps) or a Speech Logger add-on file (speech only, no keys, no times).

    python nvda_log.py status                  log file, logging level, current session
    python nvda_log.py start [--note TEXT] [--file PATH]
                                               a session starts at the current end of the log
    python nvda_log.py mark [LABEL]            a new step starts here
    python nvda_log.py show [--step] [--since HH:MM:SS] [--until HH:MM:SS] [--typing] [--lang sk]
                                               transcript of the session (--step: since the last mark)
    python nvda_log.py save FILE [--note TEXT] the session's transcript to FILE (UTF-8)
    python nvda_log.py parse FILE [--typing]   transcript of any nvda.log / nvda-old.log / Speech Logger file
    python nvda_log.py follow [--typing]       print entries as they arrive (Ctrl+C ends)

Privacy: at Input/output NVDA logs every key and every typed word, in every application. Runs of
typing are collapsed to "[typing: N keys]" unless --typing is given, and only the transcript (not
the raw log) belongs in the audit folder. Session state: ~/.cache/a11y-nvda/nvda-session.json.

    python nvda_log.py grep FILE [REGEX]    numbered lines of a SAVED transcript; without REGEX the verifier's
                                            first pass (not supported, unavailable, no next, errors, language marks)
"""
import argparse
import ast
import collections
import configparser
import datetime
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

HDR = re.compile(r'^(IO|INFO|DEBUG|DEBUGWARNING|WARNING|ERROR|CRITICAL) - (\S+) '
                 r'\((\d\d:\d\d:\d\d\.\d{3})\) - (.+?) \((\d+)\):\r?$', re.M)
SL_EDGE = re.compile(r'^###\s.*###\s*$')                 # Speech Logger "### Log started on … ###"
STATE = Path(os.environ.get('A11Y_NVDA_STATE') or Path.home() / '.cache' / 'a11y-nvda' / 'nvda-session.json')
TYPING_KEY = re.compile(r'^(?:kb\([^)]*\):)?(?:shift\+)?(?:\S|space|backspace|period|comma|minus|'
                        r'slash|semicolon|apostrophe|equals|plus|numpad\d)$')
SEP = ' | '


def default_log():
    cands = [os.environ.get('NVDA_LOG')]
    if os.environ.get('LOCALAPPDATA'):
        cands.append(os.path.join(os.environ['LOCALAPPDATA'], 'Temp', 'nvda.log'))
    cands.append(os.path.join(tempfile.gettempdir(), 'nvda.log'))
    for c in cands:
        if c and os.path.exists(c):
            return c
    return next(c for c in cands if c)


def logging_level():
    if (Path.home() / '.cache' / 'a11y-nvda' / 'run' / 'nvda-config' / 'nvda.ini').exists():
        return 'IO (set by nvda-start)', '(temporary settings)'
    ini = Path(os.environ.get('APPDATA', ''), 'nvda', 'nvda.ini')
    if not ini.exists():
        return None, ini
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cp.read_string('[top]\n' + ini.read_text(encoding='utf-8', errors='replace'))
    except configparser.Error:
        return '?', ini
    return cp.get('general', 'loggingLevel', fallback='INFO (default)'), ini


def first_line(path):
    try:
        with open(path, 'rb') as f:
            return f.readline().decode('utf-8', 'replace').rstrip('\r\n')
    except OSError:
        return None


def read_from(path, offset):
    with open(path, 'rb') as f:
        f.seek(offset)
        return f.read().decode('utf-8', 'replace')


def is_speechlogger(text):
    """An NVDA log always has entry headers; a Speech Logger file never has (and may still be empty)."""
    return HDR.search(text[:200000]) is None


# ---------------------------------------------------------------- speech sequences

def parse_seq(s):
    """Items of a logged speech sequence: ('text', str) or ('cmd', name, args)."""
    items, i, n = [], s.find('[') + 1, len(s)
    while 0 < i < n:
        c = s[i]
        if c in ' ,':
            i += 1
            continue
        if c == ']':
            break
        if c in '\'"':
            j = i + 1
            while j < n and s[j] != c:
                j += 2 if s[j] == '\\' else 1
            try:
                items.append(('text', ast.literal_eval(s[i:j + 1])))
            except (ValueError, SyntaxError):
                items.append(('text', s[i + 1:j]))
            i = j + 1
            continue
        m = re.match(r'[A-Za-z_][\w.]*', s[i:])
        if not m:
            i += 1
            continue
        name, j = m.group(0), i + len(m.group(0))
        k = j
        while k < n and s[k] == ' ':
            k += 1
        args = ''
        if k < n and s[k] == '(':
            depth, quote, e = 0, None, k
            while e < n:
                ch = s[e]
                if quote:
                    if ch == '\\':
                        e += 2
                        continue
                    if ch == quote:
                        quote = None
                elif ch in '\'"':
                    quote = ch
                elif ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                    if depth == 0:
                        break
                e += 1
            args, j = s[k + 1:e], e + 1
        items.append(('cmd', name, args))
        i = j
    return items


def lang_of(args):
    a = args.strip().strip('\'"')
    return a.replace('-', '_').split('_')[0].lower() if a and a != 'None' else None


def texts(items):
    return [it[1] for it in items if it[0] == 'text' and it[1].strip()]


def is_echo(items):
    """Typed-character echo: one text item spoken in character mode."""
    t = texts(items)
    return len(t) == 1 and (any(it[0] == 'cmd' and it[1] == 'CharacterModeCommand' and it[2].strip() == 'True'
                                for it in items) or len(t[0]) == 1)


def render(items, base):
    out, lang = [], None
    for it in items:
        if it[0] == 'cmd':
            if it[1] == 'LangChangeCommand':
                lang = lang_of(it[2])
            continue
        if not it[1].strip():
            continue
        tag = f'‹{lang}› ' if base and lang and lang != base else ''
        out.append(tag + re.sub(r'\s*\n\s*', ' ↵ ', it[1].strip()))   # one transcript line per entry
    return SEP.join(out)


# ---------------------------------------------------------------- entries

class E:
    __slots__ = ('t', 'kind', 'data', 'pos')

    def __init__(self, t, kind, data, pos):
        self.t, self.kind, self.data, self.pos = t, kind, data, pos


def entries_nvda(text, seg, base_off):
    hs = list(HDR.finditer(text))
    char_at, byte_at = 0, base_off                     # byte offsets, counted incrementally
    for i, m in enumerate(hs):
        end = hs[i + 1].start() if i + 1 < len(hs) else len(text)
        body = text[m.end():end].strip('\r\n')
        level, path, t = m.group(1), m.group(2), m.group(3)
        byte_at += len(text[char_at:m.start()].encode('utf-8'))
        char_at = m.start()
        pos = (seg, byte_at)
        if level == 'IO':
            if body.startswith('Input: '):
                yield E(t, 'key', body[7:].strip(), pos)
            elif body.startswith('Speaking '):
                items = parse_seq(body[9:])
                if texts(items):
                    yield E(t, 'say', items, pos)
            elif body.startswith('typed word: '):
                yield E(t, 'typed', body[12:], pos)
            elif body.startswith('Braille'):
                yield E(t, 'brl', body, pos)
            else:
                yield E(t, 'io', body, pos)
        elif level == 'INFO' and ('devinfo' in path.lower() or body.startswith('Developer info for navigator object')):
            yield E(t, 'info', body, pos)
        elif level == 'INFO' and body.startswith('Starting NVDA version'):
            yield E(t, 'start', body, pos)
        elif level == 'INFO' and path == 'core.main' and body.strip() == 'Exiting':
            yield E(t, 'exit', body, pos)


def entries_sl(text, seg, base_off, sep):
    off = base_off
    for line in text.splitlines(keepends=True):
        s = line.rstrip('\r\n')
        pos = (seg, off)
        off += len(line.encode('utf-8'))
        if not s.strip():
            continue
        if SL_EDGE.match(s):
            yield E('', 'start', s.strip('# ').strip(), pos)
            continue
        parts = [p for p in (s.split(sep) if sep else [s]) if p.strip()]
        yield E('', 'say', [('text', p) for p in parts], pos)


def typing_like(e):
    return ((e.kind == 'key' and TYPING_KEY.match(e.data)) or e.kind == 'typed'
            or (e.kind == 'say' and is_echo(e.data)))


def collapse_typing(ents):
    out, buf = [], []

    def flush():
        keys = [e for e in buf if e.kind == 'key']
        if len(keys) >= 2:
            out.append(E(buf[0].t, 'typing', f'[typing: {len(keys)} keys]', buf[0].pos))
        elif buf and not keys and len(buf) >= 2:          # Speech Logger: echo lines only
            out.append(E(buf[0].t, 'typing', f'[typing: {len(buf)} characters]', buf[0].pos))
        else:
            out.extend(buf)
        buf.clear()

    for e in ents:
        typing_key = e.kind == 'key' and TYPING_KEY.match(e.data)
        echo = e.kind == 'typed' or (e.kind == 'say' and is_echo(e.data))
        if typing_key or (echo and (buf or e.t == '')):
            buf.append(e)
        else:
            flush()
            out.append(e)
    flush()
    return out


def base_language(ents, forced):
    if forced:
        return forced.lower()
    c = collections.Counter(lang_of(it[2]) for e in ents if e.kind == 'say'
                            for it in e.data if it[0] == 'cmd' and it[1] == 'LangChangeCommand')
    c.pop(None, None)
    return c.most_common(1)[0][0] if c else None


def fmt(ents, marks=(), base=None, keep_typing=False):
    lines, mi = [], 0
    marks = sorted(marks, key=lambda m: m['pos'])
    for e in ents:
        while mi < len(marks) and tuple(marks[mi]['pos']) <= e.pos:
            lines.append(f"—— {marks[mi]['label']} (marked {marks[mi]['time']}) ——")
            mi += 1
        t = (e.t + '  ') if e.t else ''
        if e.kind == 'key':
            k = re.sub(r'^kb\((?:desktop|laptop)\):', '', e.data)
            lines.append(f'{t}key   {k}')
        elif e.kind == 'say':
            lines.append(f'{t}say   {render(e.data, base)}')
        elif e.kind == 'typed':
            lines.append(f'{t}typed {e.data}' if keep_typing else f'{t}typed [word]')
        elif e.kind == 'typing':
            lines.append(f'{t}      {e.data}')
        elif e.kind == 'info':
            body = e.data.splitlines()
            lines.append(f'{t}info  {body[0]}')
            pad = ' ' * (len(t) + 6)
            lines.extend(pad + b for b in body[1:])
        elif e.kind == 'brl':
            lines.append(f'{t}brl   {e.data}')
        elif e.kind == 'start':
            lines.append(f'{t}===== {e.data} =====')
        elif e.kind == 'exit':
            lines.append(f'{t}===== NVDA exiting =====')
    for m in marks[mi:]:
        lines.append(f"—— {m['label']} (marked {m['time']}) ——")
    return lines


# ---------------------------------------------------------------- session

def load_state():
    try:
        return json.loads(STATE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def save_state(st):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding='utf-8')


def segments(st):
    """Text of the session, as [(ident, text, base_offset)], following a restart of NVDA."""
    path = st['path']
    ident = first_line(path)
    if ident == st['ident'] and os.path.getsize(path) >= st['offset']:
        return [(ident, read_from(path, st['offset']), st['offset'])], []
    warn, segs = [], []
    old = re.sub(r'nvda\.log$', 'nvda-old.log', path)
    if old != path and first_line(old) == st['ident']:
        segs.append((st['ident'], read_from(old, st['offset']), st['offset']))
        warn.append('NVDA restarted during the session; the first part is read from nvda-old.log')
    else:
        warn.append('the log was replaced (NVDA restarted more than once?); the session start is lost, '
                    'reading the current log from its beginning')
    segs.append((ident, read_from(path, 0), 0))
    return segs, warn


def session_entries(st, sep):
    segs, warn = segments(st)
    ents = []
    for i, (ident, text, base) in enumerate(segs):
        if st.get('kind') == 'speechlogger':
            ents.extend(entries_sl(text, i, base, sep))
        else:
            if base and not text.startswith(tuple(f'{lv} - ' for lv in
                                                  ('IO', 'INFO', 'DEBUG', 'DEBUGWARNING', 'WARNING', 'ERROR'))):
                m = HDR.search(text)               # start offset fell inside an entry: skip to the next one
                base += len(text[:m.start()].encode('utf-8')) if m else len(text.encode('utf-8'))
                text = text[m.start():] if m else ''
            ents.extend(entries_nvda(text, i, base))
    idents = [s[0] for s in segs]
    marks = []
    for m in st.get('marks', []):
        seg = idents.index(m['ident']) if m['ident'] in idents else 0
        marks.append({**m, 'pos': (seg, m['offset'])})
    return ents, marks, warn


def header_info(path):
    """NVDA version and synthesizer from the start of the log."""
    info = {}
    try:
        with open(path, 'rb') as f:
            head = f.read(200000).decode('utf-8', 'replace')
    except OSError:
        return info
    m = re.search(r'Starting NVDA version (\S+)', head)
    if m:
        info['nvda'] = m.group(1)
    m = re.search(r'Loaded synthDriver (\S+)', head)
    if m:
        info['synth'] = m.group(1)
    m = re.search(r'Using RHVoice version (\S+)', head)
    if m:
        info['synth'] += f' {m.group(1)}' if 'synth' in info else ''
    return info


def cmd_status(a):
    path = a.file or default_log()
    lvl, ini = logging_level()
    print(f'log: {path} ({os.path.getsize(path) if os.path.exists(path) else "missing"} bytes)')
    print(f'logging level in {ini}: {lvl}')
    if lvl and not str(lvl).upper().startswith(('IO', 'DEBUG')):
        print('  -> keys and speech are not logged; set NVDA settings > General > Logging level: Input/output')
    for k, v in header_info(path).items():
        print(f'{k}: {v}')
    st = load_state()
    print('session:', 'none' if not st else
          f"started {st['started']} ({st.get('note') or 'no note'}), {len(st.get('marks', []))} marks, file {st['path']}")


def cmd_start(a):
    path = a.file or default_log()
    if not os.path.exists(path):
        sys.exit(f'{path} does not exist')
    kind = 'speechlogger' if is_speechlogger(read_from(path, 0)[:20000]) else 'nvda'
    st = {'path': path, 'kind': kind, 'ident': first_line(path), 'offset': os.path.getsize(path),
          'started': datetime.datetime.now().isoformat(timespec='seconds'), 'note': a.note, 'marks': []}
    save_state(st)
    print(f"session started at {st['started']} ({kind} file {path}, offset {st['offset']})")
    if kind == 'nvda':
        lvl, _ = logging_level()
        if lvl and not str(lvl).upper().startswith(('IO', 'DEBUG')):
            print(f'WARNING: logging level is {lvl}; speech and keys will not be in the log')


def cmd_mark(a):
    st = load_state() or sys.exit('no session; run start first')
    st['marks'].append({'label': a.label or f"step {len(st['marks']) + 1}",
                        'time': datetime.datetime.now().strftime('%H:%M:%S'),
                        'ident': first_line(st['path']), 'offset': os.path.getsize(st['path'])})
    save_state(st)
    print(f"mark '{st['marks'][-1]['label']}' at {st['marks'][-1]['time']}")


def transcript(st, a, step=False):
    ents, marks, warn = session_entries(st, a.sep)
    if step and marks:
        last = max(marks, key=lambda m: m['pos'])
        ents = [e for e in ents if e.pos >= tuple(last['pos'])]
        marks = [last]
    if a.since:
        ents = [e for e in ents if not e.t or e.t >= a.since]
    if a.until:
        ents = [e for e in ents if not e.t or e.t <= a.until]
    base = base_language(ents, a.lang)
    if not a.typing:
        ents = collapse_typing(ents)
    return fmt(ents, marks, base, a.typing), warn, base


def cmd_show(a):
    st = load_state() or sys.exit('no session; run start first')
    lines, warn, _ = transcript(st, a, step=a.step)
    for w in warn:
        print('NOTE:', w, file=sys.stderr)
    print('\n'.join(lines) if lines else '(nothing logged yet)')


def cmd_save(a):
    st = load_state() or sys.exit('no session; run start first')
    lines, warn, base = transcript(st, a)
    info = header_info(re.sub(r'nvda\.log$', 'nvda-old.log', st['path'])) if warn else {}
    info.update(header_info(st['path']))           # current log wins; old one fills gaps after a restart
    head = [f"# NVDA transcript — {a.note or st.get('note') or 'session'}",
            f"# session started {st['started']}, saved {datetime.datetime.now().isoformat(timespec='seconds')}",
            f"# source: {'Speech Logger file' if st.get('kind') == 'speechlogger' else 'NVDA log (Input/output)'}"
            + (f", NVDA {info['nvda']}" if 'nvda' in info else '') + (f", synth {info['synth']}" if 'synth' in info else ''),
            f"# speech items separated by '{SEP.strip()}'; ‹xx› = language switch away from {base or 'the default'}; "
            + ('typing shown' if a.typing else 'typing collapsed'),
            *[f'# note: {w}' for w in warn], '']
    out = Path(a.file_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(head + lines) + '\n', encoding='utf-8', newline='\n')
    print(f'{len(lines)} lines -> {out}')


def cmd_parse(a):
    text = read_from(a.file_in, 0)
    if is_speechlogger(text):
        ents = list(entries_sl(text, 0, 0, a.sep))
    else:
        ents = list(entries_nvda(text, 0, 0))
    if a.since:
        ents = [e for e in ents if not e.t or e.t >= a.since]
    if a.until:
        ents = [e for e in ents if not e.t or e.t <= a.until]
    base = base_language(ents, a.lang)
    if not a.typing:
        ents = collapse_typing(ents)
    print('\n'.join(fmt(ents, (), base, a.typing)))


# The verifier's first move after a run (a11y-nvda references/protocol.md, Verification): every hit must be accounted
# for in the checklist. Line numbers are those of the saved file, so checklist quotes can cite them.
VERIFY_PATTERN = r'not supported|unavailable|nedostupn|no next|no previous|nie je ďalš|window|busy|error|chyba|invalid|neplatn|‹[a-z-]+›'


def cmd_grep(a):
    rx = re.compile(a.pattern or VERIFY_PATTERN, re.I)
    n = 0
    for i, line in enumerate(Path(a.file_in).read_text(encoding='utf-8').splitlines(), 1):
        if rx.search(line):
            n += 1
            print(f'{i:5}: {line}')
    print(f'-- {n} matching line(s) in {a.file_in}', file=sys.stderr)


def cmd_follow(a):
    path = a.file or default_log()
    ident, off = first_line(path), os.path.getsize(path)
    print(f'following {path} (Ctrl+C ends)', file=sys.stderr)
    try:
        while True:
            time.sleep(0.5)
            if first_line(path) != ident:
                ident, off = first_line(path), 0
                print('===== log replaced (NVDA restarted) =====')
            size = os.path.getsize(path)
            if size <= off:
                continue
            text = read_from(path, off)
            cut = text.rfind('\n') + 1                     # only complete lines
            if not cut:
                continue
            text = text[:cut]
            off += len(text.encode('utf-8'))
            ents = list(entries_nvda(text, 0, 0))
            if not a.typing:                               # no look-ahead here: mask each typing entry
                ents = [E(e.t, 'typing', '•', e.pos) if typing_like(e) else e for e in ents]
            for line in fmt(ents, (), a.lang, a.typing):
                print(line, flush=True)
    except KeyboardInterrupt:
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def common(p):
        p.add_argument('--typing', action='store_true', help='show typed keys and words instead of collapsing them')
        p.add_argument('--lang', help='base language (default: the most frequent one)')
        p.add_argument('--since', help='HH:MM:SS')
        p.add_argument('--until', help='HH:MM:SS')
        p.add_argument('--sep', default='  ', help="Speech Logger utterance separator (default two spaces; '\\t' for tab)")
        return p
    p = sub.add_parser('status')
    p.add_argument('--file')
    p = sub.add_parser('start')
    p.add_argument('--note')
    p.add_argument('--file', help='log to follow (default: %%TEMP%%\\nvda.log); a Speech Logger file is detected')
    p = sub.add_parser('mark')
    p.add_argument('label', nargs='?')
    common(sub.add_parser('show')).add_argument('--step', action='store_true', help='only since the last mark')
    p = common(sub.add_parser('save'))
    p.add_argument('file_out')
    p.add_argument('--note')
    common(sub.add_parser('parse')).add_argument('file_in')
    p = common(sub.add_parser('follow'))
    p.add_argument('--file')
    p = sub.add_parser('grep')
    p.add_argument('file_in')
    p.add_argument('pattern', nargs='?')
    a = ap.parse_args()
    if getattr(a, 'sep', None):
        a.sep = a.sep.encode().decode('unicode_escape')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    {'status': cmd_status, 'start': cmd_start, 'mark': cmd_mark, 'show': cmd_show, 'save': cmd_save,
     'parse': cmd_parse, 'follow': cmd_follow, 'grep': cmd_grep}[a.cmd](a)


if __name__ == '__main__':
    main()
