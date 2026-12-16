# -*- coding: utf-8 -*-
"""The brief in its present form (audit.yaml + instructions.md) and in the older one (AUDIT.md), read by every skill.

    python tests/test_brief.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HUB = os.path.join(HERE, '..', '..')
CONFIG = os.path.join(HERE, '..', 'scripts', 'audit_config.py')
for skill in ('a11y-review', 'a11y-android-app', 'a11y-audit'):
    sys.path.insert(0, os.path.join(HUB, skill, 'scripts'))

YAML = """id: test   # a comment stays
title: Prístupnosť – skúška
object: mobile
language: en
input: {url: https://example.org}
github: {repo: owner/name}
mobile:
  app: org.example
  devices: [{name: Phone, form: phone}]
nvda: {enabled: true, wait_for_go: false}
"""
PROSE = '# Instructions for this audit\n\nSkip the archive.\n\n---\n\nČítač obrazovky.'
failed = []


def ok(cond, name):
    print('PASS' if cond else 'FAIL', name)
    if not cond:
        failed.append(name)


def cli(*a):
    return subprocess.run([sys.executable, CONFIG, *a], capture_output=True, text=True, encoding='utf-8',
                          env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})


def write(folder, **files):
    for name, text in files.items():
        with open(os.path.join(folder, name.replace('__', '.')), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def readers(folder, label):
    """What each skill reads from the folder."""
    from audit_config import load
    import android_drive
    import audit_common
    cfg = load(folder)
    cfg.pop('_folder')
    ok(cfg['title'] == 'Prístupnosť – skúška' and cfg['_instructions'] == PROSE, f'{label}: settings and instructions')
    ok((android_drive.brief(folder).get('mobile') or {}).get('app') == 'org.example', f'{label}: a11y-android-app')
    here = os.getcwd()
    os.chdir(folder)
    try:
        ok(audit_common.load_config()['github']['repo'] == 'owner/name', f'{label}: a11y-review')
        want = '`AUDIT.md`' if label == 'AUDIT.md' else '`audit.yaml` and `instructions.md`'
        ok(audit_common.brief_name() == want, f'{label}: the reviewer is sent to the right file')
    finally:
        os.chdir(here)
    if sys.platform == 'win32':
        sys.path.insert(0, os.path.join(HUB, 'a11y-nvda', 'scripts'))
        import nvda_drive
        os.environ['A11Y_CWD'] = folder
        ok(nvda_drive.brief_go() is True, f'{label}: a11y-nvda')
        del os.environ['A11Y_CWD']
    return cfg


with tempfile.TemporaryDirectory() as root:
    new, old, report, empty, bad = (os.path.join(root, n) for n in ('new', 'old', 'report', 'empty', 'bad'))
    for d in (new, old, report, empty, bad):
        os.mkdir(d)
    write(new, audit__yaml=YAML, instructions__md=PROSE + '\n')
    write(old, AUDIT__md=f'---\n{YAML}---\n\n{PROSE}\n')
    a, b = readers(new, 'audit.yaml'), readers(old, 'AUDIT.md')
    ok(json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True), 'both forms give the same settings')

    ok(cli('migrate', old).returncode == 0, 'migrate an AUDIT.md')
    ok(sorted(os.listdir(old)) == ['AUDIT.md.old', 'audit.yaml', 'instructions.md'], 'migrate keeps the original as .old')
    ok(open(os.path.join(old, 'audit.yaml'), encoding='utf-8').read() == YAML, 'migrate keeps the YAML word for word')
    ok(json.dumps(readers(old, 'after migrate'), sort_keys=True) == json.dumps(a, sort_keys=True), 'migrate changes no setting')
    ok(cli('migrate', old).returncode != 0, 'a second migrate changes nothing')

    write(report, AUDIT__md='# Audit of a website\n\nA report, not a brief.\n')
    ok('not found' in cli('check', report).stdout, 'a Markdown report called AUDIT.md is not a brief')
    ok(cli('init', empty).returncode == 0 and sorted(os.listdir(empty)) == ['audit.yaml', 'instructions.md'], 'init')
    ok(cli('init', empty).returncode == 1, 'init never overwrites')
    write(bad, audit__yaml='id: x\ntitle: a: b\n')
    r = cli('check', bad)
    ok(r.returncode != 0 and 'line 2' in r.stderr and 'Traceback' not in r.stderr, 'a YAML mistake is reported with its line')

print('ALL PASSED' if not failed else f'{len(failed)} FAILED')
sys.exit(bool(failed))
