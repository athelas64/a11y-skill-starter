"""Run html-validate (recommended + a11y presets) and the Nu Html Checker over every rendered DOM the harness
captured (reports/*/dom.html), save the raw JSON to reports/_validators/ and print findings grouped by rule with
the pages they occur on. Run in the audit folder:   python validate.py [--reports reports]

Read the output with judgement: most Nu errors on modern apps are framework noise (Alpine/Vue attributes, control
characters in bundled JS); what matters for accessibility is invalid nesting (li outside ul, dt/dd outside dl,
interactive inside interactive), duplicate ids referenced by labels/ARIA, missing lang, heading skips, buttons
without text.
"""
import json, os, re, subprocess, sys, collections, glob

sys.stdout.reconfigure(encoding='utf-8')
TOOLS = os.environ.get('A11Y_TOOLS') or os.path.join(os.path.expanduser('~'), '.cache', 'a11y-audit', 'tools')
argv = sys.argv[1:]
R = argv[argv.index('--reports') + 1] if '--reports' in argv else 'reports'
files = sorted(os.path.abspath(f) for f in glob.glob(os.path.join(R, '*', 'dom.html')))
if not files:
    raise SystemExit('no reports/*/dom.html — run the harness first')
out = os.path.join(R, '_validators'); os.makedirs(out, exist_ok=True)
# --config: html-validate otherwise searches for a config next to each validated file, not in the tools dir
hv_cmd = [os.path.join(TOOLS, 'node_modules', '.bin', 'html-validate.cmd' if os.name == 'nt' else 'html-validate'),
          '--config', os.path.join(TOOLS, '.htmlvalidate.json'), '--formatter', 'json', *files]
hv = subprocess.run(hv_cmd, cwd=TOOLS, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode('utf-8', 'replace')
open(os.path.join(out, 'html-validate.json'), 'w', encoding='utf-8').write(hv)
jar = os.path.join(TOOLS, 'node_modules', 'vnu-jar', 'build', 'dist', 'vnu.jar')
nu = subprocess.run(['java', '-jar', jar, '--format', 'json', '--exit-zero-always', *files], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE).stderr.decode('utf-8', 'replace')
open(os.path.join(out, 'vnu.json'), 'w', encoding='utf-8').write(nu)


def lab(p):
    parts = re.split(r'[\\/]+', p)
    return parts[-2] if len(parts) > 1 else p


agg = collections.defaultdict(lambda: {'files': set(), 'ex': []})
for f in json.loads(hv or '[]'):
    for m in f['messages']:
        a = agg[m['ruleId']]; a['files'].add(lab(f['filePath']))
        if len(a['ex']) < 3 and m['message'] not in [e[0] for e in a['ex']]:
            a['ex'].append((m['message'][:180], (m.get('selector') or '')[:110]))
print('######## html-validate')
for r, a in sorted(agg.items(), key=lambda x: -len(x[1]['files'])):
    print(f"\n## {r}  ({len(a['files'])} pages: {', '.join(sorted(a['files']))[:150]})")
    for e in a['ex']:
        print('   -', e[0], '|', e[1])
agg = collections.defaultdict(lambda: {'files': set(), 'ex': ''})
for m in json.loads(nu or '{}').get('messages', []):
    if m.get('type') != 'error':
        continue
    key = re.sub(r'“[^”]*”', '“…”', m.get('message', ''))[:150]
    a = agg[key]; a['files'].add(lab(m.get('url', '')))
    a['ex'] = a['ex'] or ((m.get('extract') or '').replace('\n', ' ')[:150] + '  ← ' + m.get('message', '')[:180])
print('\n######## Nu Html Checker (errors)')
for k, a in sorted(agg.items(), key=lambda x: -len(x[1]['files'])):
    print(f"\n## {k}  ({len(a['files'])} pages)\n   {a['ex']}")
