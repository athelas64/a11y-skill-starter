# -*- coding: utf-8 -*-
"""Tests of the plan logic in nvda_drive.py: the browser policy (primary runs all, a further browser only the
scenarios marked second_browser.run; a parts list per browser decides instead; files without second_browser keep the
old all-in-all rule), the key count of the plan, the ETA, the `until` precondition of `run` and the zoom key. No NVDA,
no browser, no key is sent.

    python -X utf8 test_nvda_drive_plan.py
"""
import importlib.util
import sys
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location('nvda_drive', Path(__file__).with_name('nvda_drive.py'))
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f'\n      got  {got!r}\n      want {want!r}'))


def scn(sid, keys=2, page=True, second=None):
    d = {'id': sid, 'steps': [{'keys': ['tab'] * keys}]}
    if page:
        d['page'] = '/x'
    if second is not None:
        d['second_browser'] = second
    return d


ids = lambda xs: [x['id'] for x in xs]

# 1 selective policy: Chrome primary runs all, Firefox only the marked ones
sc = {'browsers': ['chrome-portable', 'firefox-portable'],
      'scenarios': [scn('A', second={'run': False, 'benefit': ''}), scn('B', second={'run': True, 'benefit': 'tables'}),
                    scn('C'), scn('D', second=True)]}
check('primary runs everything', ids(D.scenarios_for(sc, 'chrome-portable')), ['A', 'B', 'C', 'D'])
check('second browser runs only marked', ids(D.scenarios_for(sc, 'firefox-portable')), ['B', 'D'])
check('unknown browser = not primary → marked only', ids(D.scenarios_for(sc, 'chrome')), ['B', 'D'])

# 2 legacy file (no second_browser anywhere): all scenarios in all browsers
legacy = {'browsers': ['firefox-portable', 'chrome-portable'], 'scenarios': [scn('A'), scn('B')]}
check('legacy: second browser runs all', ids(D.scenarios_for(legacy, 'chrome-portable')), ['A', 'B'])

# 3 parts per browser decide instead of second_browser
parted = dict(sc, parts={'chrome-portable': [{'part': 'A', 'only': 'A,B'}, {'part': 'B', 'only': 'C'}],
                         'firefox-portable': [{'part': 'A', 'only': 'C'}]})
check('parts: primary order from parts', ids(D.scenarios_for(parted, 'chrome-portable')), ['A', 'B', 'C'])
check('parts: second browser from its parts', ids(D.scenarios_for(parted, 'firefox-portable')), ['C'])
check('part_of', D.part_of(parted, 'chrome-portable', 'C'), ('B', 2, 2))
check('part_of unknown', D.part_of(parted, 'chrome-portable', 'Z'), (None, None, None))

# 4 key count: goto counts GOTO_KEYS, repeat multiplies
s1 = {'id': 'K', 'page': '/p', 'steps': [{'keys': ['h'], 'repeat': 5}, {'keys': ['tab', 'tab']}]}
check('scenario_keys', D.scenario_keys(s1), D.GOTO_KEYS + 5 + 2)
browsers, plan = D.build_plan(sc)
check('plan keys', [p['keys'] for p in plan], [4 * (D.GOTO_KEYS + 2), 2 * (D.GOTO_KEYS + 2)])

# 5 ETA: before 15 keys the fixed rate, afterwards the measured one
now = time.time()
st = {'keys_done': 10, 'keys_total': 110, 'started': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now - 1000))}
check('eta fixed rate', D._eta(st), time.strftime('%H:%M', time.localtime(now + 100 * D.SEC_PER_KEY)))
st = {'keys_done': 50, 'keys_total': 100, 'started': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now - 100))}
check('eta measured rate (2 s/key)', D._eta(st), time.strftime('%H:%M', time.localtime(now + 50 * 2.0)))
check('eta without plan', D._eta({'keys_total': 0}), None)

# 6 a step with `until` is a precondition (19. 11. 2026: a blind Enter after a missed `until` hit a forbidden button)
check('until heard → go on', D.until_missed({'until': 'X'}, 'until'), False)
check('until not heard → stop', D.until_missed({'until': 'X'}, 'done'), True)
check('until, stop-on matched first → stop', D.until_missed({'until': 'X'}, 'stop-on'), True)
check('until_optional → go on', D.until_missed({'until': 'X', 'until_optional': True}, 'done'), False)
check('no until → go on', D.until_missed({'keys': ['tab']}, 'done'), False)

# 7 zoom keys: `plus` and numpad + are VK_ADD (the + key on every layout)
check('plus = numpad +', D._vk('plus')[0], 0x6B)
check('numpadplus', D._vk('numpadplus')[0], 0x6B)

# 8 pages: a path on the site, a full address, a local file, a host without a scheme; JSON scenarios
import json, os, tempfile  # noqa: E402
check('page: path', D.page_url('https://example.org', '/a'), 'https://example.org/a')
check('page: full address', D.page_url('https://example.org', 'http://other.org/b'), 'http://other.org/b')
check('page: host without a scheme stays', D.page_url('', 'example.org/b'), 'example.org/b')
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, 'page.html')
    open(f, 'w').close()
    check('page: local file', D.page_url('', f).startswith('file:///') and D.page_url('', f).endswith('page.html'), True)
    js = os.path.join(d, 's.json')
    with open(js, 'w', encoding='utf-8') as h:
        json.dump({'title': 'čítač'}, h, ensure_ascii=False)
    check('JSON scenario', D.load_yaml(js), {'title': 'čítač'})
    try:
        D.page_url('', os.path.join(d, 'missing.html'))
        check('page: missing file refused', False, True)
    except SystemExit:
        check('page: missing file refused', True, True)

print(f'\n{"all passed" if not fails else f"{fails} FAILED"}')
sys.exit(1 if fails else 0)
