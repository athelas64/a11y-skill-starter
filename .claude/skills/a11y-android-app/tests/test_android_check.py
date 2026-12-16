# -*- coding: utf-8 -*-
"""python tests/test_android_check.py — the Phase A checker against tests/fixtures/tree-sample.xml (160 dpi)."""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
import android_check  # noqa: E402

c = android_check.check(os.path.join(HERE, 'fixtures', 'tree-sample.xml'), 160)
by = collections.defaultdict(list)
for x in c:
    by[x['check']].append(x)

assert [x['id'] for x in by['unlabelled']] == ['menu'], by['unlabelled']
assert by['unlabelled'][0]['criteria'] == '4.1.2; 1.1.1'
assert sorted(x['name'] for x in by['same-name']) == ['More', 'More'], by['same-name']
assert sorted(x['id'] for x in by['field-label']) == ['email', 'phone'], by['field-label']
assert sorted(x['name'] for x in by['target-24']) == ['Heart', 'Star'], by['target-24']
assert sorted(x['name'] for x in by['target-48']) == ['Info', 'Save'], by['target-48']
assert [x['name'] for x in by['focusable-image']] == ['Example logo'], by['focusable-image']
assert not any(x['id'] == 'card' for x in c if x['check'] == 'unlabelled'), 'a group labelled by its text child'
print(f'ok — {len(c)} candidates as expected')
