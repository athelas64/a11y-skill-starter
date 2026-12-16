# -*- coding: utf-8 -*-
"""The brief of one accessibility audit: audit.yaml (the settings) and instructions.md (the user's own words).

    python audit_config.py init [folder]      copy the two templates into a folder without a brief, then stop
    python audit_config.py check [folder]     validate; lists what is missing (exit 2) or prints a summary (exit 0)
    python audit_config.py show [folder]      the resolved brief (defaults filled in) as JSON
    python audit_config.py get KEY [folder]   one value, dotted path (e.g. agents.nvda_driver)
    python audit_config.py migrate [folder]   bring an older brief into this form: splits AUDIT.md (renamed to AUDIT.md.old)
                                              or converts audit.json (kept)

Until December 2026 the brief was one file, AUDIT.md: YAML between two "---" lines, then Markdown. Such folders still work.

Other scripts: `from audit_config import load` → dict with defaults applied (`_instructions` = instructions.md,
`_folder` = the audit folder); `brief_path(folder)` → the file with the settings, or None. All skills read the brief
through this module.
"""
import copy
import json
import os
import re
import shutil
import sys

try:
    import yaml
except ImportError:
    sys.exit(f'PyYAML is not installed in this Python ({sys.executable}, {sys.version.split()[0]}). Use a Python that has it '
             '(on Windows `py -0` lists the installed ones, then e.g. `py -3.14 …`) or install it: python -m pip install pyyaml')

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, '..', 'assets', 'audit.template.yaml')
PROSE_TEMPLATE = os.path.join(HERE, '..', 'assets', 'instructions.template.md')
NAME = 'audit.yaml'                # the settings
PROSE = 'instructions.md'          # the user's own words
OLD = 'AUDIT.md'                   # both in one file, until December 2026

OBJECTS = {'web': 'ready', 'documents': 'ready', 'email': 'ready', 'mobile': 'ready', 'software': 'planned'}
PLATFORMS = {'android': 'ready', 'ios': 'planned'}                 # object: mobile — a11y-android-app; iOS needs a Mac
FORMS = ('phone', 'tablet')
ORIENTATIONS = ('portrait', 'landscape')
MOBILE_STATES = ['font-scale-1.3', 'font-scale-2.0', 'bold-text', 'high-contrast-text', 'dark', 'inversion',
                 'orientation', 'animations-off']                 # device settings tested in Phase A (android_drive.py set)
OUTPUTS = {'basecamp', 'github', 'markdown', 'docx'}          # plus template:<path>
CLASSES = ['failure', 'best-practice', 'functional', 'other-legal']
LANGS = {'sk': 'ready', 'cs': 'planned', 'en': 'ready', 'de': 'planned'}   # finding-structure.md (sk), finding-structure-en.md (en)
AAA_DEFAULT = ['2.4.9', '2.4.10', '2.4.13', '3.3.6', '2.2.6', '2.3.3']
AGENT_ROLES = ['nvda_planner', 'nvda_driver', 'nvda_retest', 'talkback_planner', 'talkback_driver', 'talkback_retest',
               'explorer', 'tools', 'writer', 'final_review']
MODELS = {'haiku', 'sonnet', 'opus', 'fable'}
# extras.broken_links: true/false, a tier number, or a mapping — always a mapping after load() (tier 0 = off)
BROKEN_LINKS_DEFAULT = {'tier': 2, 'same_tld': False, 'own_domains': [], 'max_pages': 150, 'max_minutes': 30, 'variants': 5}
BROKEN_LINKS_KEYS = set(BROKEN_LINKS_DEFAULT)
ID_REGISTRY = os.path.join(os.environ.get('A11Y_AUDITS') or os.path.abspath('audits'), '_projects', 'projects.yaml')   # finding IDs (a11y-review finding-id.md)

DEFAULTS = {
    'object': 'web',
    'input': {'environment': 'dev'},
    'legal': ['WAD'],
    'standard': {'wcag': '2.2', 'level': 'AA', 'aaa_best_practice': 'default', 'en301549': '3.2.1'},
    'statement': {'check': True, 'regime': 'auto'},
    'language': 'sk',
    'output': ['markdown'],
    'publish_classes': {'basecamp': ['failure', 'best-practice', 'functional'],
                        'github': ['failure', 'best-practice', 'functional'],
                        'report': list(CLASSES)},
    'basecamp': {'list_name': 'Úvodný audit', 'groups': []},
    'github': {'label': 'accessibility', 'title_prefix': '(Claude) '},
    'finding_ids': {'cycle': 'R0', 'embed': 'none'},
    'nvda': {'enabled': False, 'mode': 'unattended', 'wait_for_go': True, 'browsers': ['firefox', 'chrome'],
             'engine': 'espeak', 'rate': 60, 'scenario': 'nvda/scenario.yaml'},
    'mobile': {'platform': 'android', 'devices': [], 'states': ['font-scale-2.0', 'dark', 'orientation', 'high-contrast-text'],
               'talkback': {'enabled': True, 'wait_for_go': True, 'speech_rate': 300, 'scenario': 'talkback/scenario.yaml'}},
    'agents': {'nvda_planner': 'fable', 'nvda_driver': 'sonnet', 'nvda_retest': 'opus', 'talkback_planner': 'fable',
               'talkback_driver': 'sonnet', 'talkback_retest': 'opus', 'explorer': 'haiku', 'tools': 'haiku',
               'writer': 'opus', 'final_review': 'fable'},
    'login': {'method': 'none', 'secrets': {}},
    'mail': {'provider': 'none'},
    'scenarios': 'scenarios/',
    'extras': {'spelling': False, 'ia_gaps': True, 'broken_links': dict(BROKEN_LINKS_DEFAULT), 'search_sitemap': True,
               'overlays': True, 'skills': []},
}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        elif v is not None and v != '':
            out[k] = v
    return out


def broken_links_settings(v):
    """true → tier 2 with the defaults (what `links.py --external` did), false → tier 0 (off), 1–3 → that tier,
    a mapping → merged over the defaults. Unknown keys and wrong types are left for problems() to report."""
    out = copy.deepcopy(BROKEN_LINKS_DEFAULT)
    if isinstance(v, bool):
        out['tier'] = 2 if v else 0
    elif isinstance(v, int):
        out['tier'] = v
    elif isinstance(v, dict):
        out.update({k: x for k, x in v.items() if x is not None and x != ''})
    elif v not in (None, ''):
        out['tier'] = v
    return out


def brief_path(folder='.'):
    """The file that holds the settings: audit.yaml, else an older AUDIT.md with a YAML block, else None."""
    path = os.path.join(folder, NAME)
    if os.path.exists(path):
        return path
    path = os.path.join(folder, OLD)
    # a Markdown report that happens to be called AUDIT.md is not a brief
    return path if os.path.exists(path) and open(path, encoding='utf-8-sig').read(4).startswith('---') else None


def parse(text, name, first_line=1):
    try:
        data = yaml.safe_load(text) or {}
    except yaml.YAMLError as e:
        mark = getattr(e, 'problem_mark', None)
        raise SystemExit(f'{name}: not valid YAML' + (f', line {mark.line + first_line}' if mark else '')
                         + f': {getattr(e, "problem", None) or e}. Check the indentation (spaces, no tabs) and the colons.')
    if not isinstance(data, dict):
        raise SystemExit(f'{name}: expected settings in the form "key: value"')
    return data


def split(text):
    """An old AUDIT.md → (YAML text, Markdown text)."""
    m = re.match(r'^\ufeff?---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)(.*)$', text, re.S)
    if not m:
        raise SystemExit(f'{OLD}: the YAML block between the first two "---" lines is missing')
    return m.group(1), m.group(2).strip()


def raw(folder='.'):
    path = brief_path(folder)
    if path is None:
        return None, None
    text = open(path, encoding='utf-8-sig').read()
    if os.path.basename(path) == OLD:
        block, prose = split(text)
        return parse(block, OLD, 2), prose
    prose = os.path.join(folder, PROSE)
    return parse(text, NAME), (open(prose, encoding='utf-8-sig').read().strip() if os.path.exists(prose) else '')


def load(folder='.'):
    data, prose = raw(folder)
    if data is None:
        raise SystemExit(f'{NAME} not found in {os.path.abspath(folder)} — run: python {__file__} init')
    cfg = _merge(DEFAULTS, data)
    for k in ('project', 'todoset'):     # Basecamp ids may be pasted as URLs (…/projects/12345678, …/todosets/103…)
        v = cfg['basecamp'].get(k)
        if isinstance(v, str):
            m = re.search(r'/(?:projects|buckets|todosets)/(\d+)/?$', v.strip()) or re.match(r'^\s*(\d+)\s*$', v)
            if m:
                cfg['basecamp'][k] = int(m.group(1))
    for ch, cl in list((cfg.get('publish_classes') or {}).items()):
        if cl in (['none'], 'none', None):                     # "[none]" written for an unused channel
            cfg['publish_classes'][ch] = []
    if cfg['input'].get('read_only') in (None, ''):
        cfg['input']['read_only'] = cfg['input'].get('environment') == 'production'
    if cfg['statement'].get('regime') in (None, '', 'auto'):
        cfg['statement']['regime'] = 'EAA' if 'EAA' in cfg['legal'] else 'WAD'
    aaa = cfg['standard'].get('aaa_best_practice')
    cfg['standard']['aaa_list'] = AAA_DEFAULT if aaa == 'default' else ([] if aaa in ('none', None) else list(aaa))
    if not cfg.get('redact') and cfg['login'].get('account'):
        cfg['redact'] = re.escape(cfg['login']['account'])
    cfg['extras']['broken_links'] = broken_links_settings((data.get('extras') or {}).get('broken_links', True))
    cfg['_instructions'] = prose
    cfg['_folder'] = os.path.abspath(folder)
    return cfg


def problems(cfg):
    """(missing, invalid, notes): missing = must be filled before the audit starts."""
    missing, invalid, notes = [], [], []
    for key in ('id', 'title'):
        if not cfg.get(key):
            missing.append(key)
    obj = cfg.get('object')
    if obj not in OBJECTS:
        invalid.append(f'object: {obj!r} (one of {", ".join(OBJECTS)})')
    elif OBJECTS[obj] == 'planned':
        notes.append(f'object {obj}: the tool profile is planned, not built yet')
    inp = cfg.get('input', {})
    if obj in ('web', 'email') and not inp.get('url'):
        missing.append('input.url')
    if obj == 'documents' and not (inp.get('local_path') or inp.get('url')):
        missing.append('input.local_path or input.url')
    if obj == 'mobile':
        mobile_problems(cfg.get('mobile') or {}, missing, invalid, notes)
    if inp.get('environment') not in ('dev', 'staging', 'production'):
        invalid.append(f'input.environment: {inp.get("environment")!r}')
    if cfg['standard'].get('level') not in ('A', 'AA', 'AAA'):
        invalid.append(f'standard.level: {cfg["standard"].get("level")!r}')
    if cfg['statement'].get('regime') not in ('WAD', 'EAA'):
        invalid.append(f'statement.regime: {cfg["statement"].get("regime")!r}')
    lang = cfg.get('language')
    if lang not in LANGS:
        invalid.append(f'language: {lang!r}')
    elif LANGS[lang] == 'planned':
        notes.append(f'language {lang}: the finding structure exists in Slovak only so far')
    outs = cfg.get('output') or []
    for o in outs:
        if o not in OUTPUTS and not str(o).startswith('template:'):
            invalid.append(f'output: {o!r}')
        if str(o).startswith('template:') and not os.path.exists(os.path.join(cfg['_folder'], str(o)[9:])):
            invalid.append(f'output {o}: template file not found')
    if 'basecamp' in outs:
        for k in ('project', 'todoset'):
            if not cfg['basecamp'].get(k):
                missing.append(f'basecamp.{k}')
        if not cfg['basecamp'].get('metadata'):
            notes.append('basecamp.metadata is empty — the list description needs it before create_todos.py setup')
    rows, fill = cfg['basecamp'].get('metadata') or [], cfg['basecamp'].get('fill') or {}
    if not isinstance(rows, list) or any(not isinstance(r, list) or len(r) != 2 for r in rows):
        invalid.append('basecamp.metadata: every row must be a [header, value] pair')
    elif not isinstance(fill, dict):
        invalid.append('basecamp.fill: must be a mapping, e.g. {LEGAL: "…", END: "…"}')
    else:
        left = sorted({p for _, v in rows for p in re.findall(r'\{\{([A-Z_]+)\}\}', str(v))} - set(fill))
        if left:
            notes.append(f'basecamp.fill has no value for {", ".join(left)} yet — create_todos.py setup stops on it')
    if 'github' in outs and not cfg['github'].get('repo'):
        missing.append('github.repo')
    for ch, cl in (cfg.get('publish_classes') or {}).items():
        bad = [c for c in cl if c not in CLASSES]
        if bad and any(re.search(r'spell|pravopis', str(c), re.I) for c in bad):
            notes.append(f'publish_classes.{ch}: spelling findings are class functional — {bad} is not a class')
        if bad:
            invalid.append(f'publish_classes.{ch}: {bad}')
    for role in AGENT_ROLES:
        m = cfg['agents'].get(role)
        if not m:
            missing.append(f'agents.{role}')
        elif m not in MODELS:
            invalid.append(f'agents.{role}: {m!r} (one of {", ".join(sorted(MODELS))})')
    lg = cfg.get('login', {})
    if lg.get('method') not in ('none', 'magic-link', 'password', 'manual'):
        invalid.append(f'login.method: {lg.get("method")!r}')
    if lg.get('method') in ('magic-link', 'password', 'manual') and not lg.get('account'):
        missing.append('login.account')
    if lg.get('method') == 'password' and 'password' not in (lg.get('secrets') or {}):
        missing.append('login.secrets.password (keyring:… or env:…)')
    for name, ref in (lg.get('secrets') or {}).items():
        if not re.match(r'^(keyring:[^/]+/.+|env:[A-Za-z_][A-Za-z0-9_]*)$', str(ref)):
            invalid.append(f'login.secrets.{name}: {ref!r} (keyring:<service>/<name> or env:<VAR>)')
    if lg.get('method') == 'magic-link' and cfg['mail'].get('provider') == 'none':
        missing.append('mail.provider (a magic link must be read from a mailbox)')
    if cfg['nvda'].get('enabled') and cfg['nvda'].get('mode') not in ('paired', 'unattended'):
        invalid.append(f'nvda.mode: {cfg["nvda"].get("mode")!r}')
    if not isinstance(cfg['nvda'].get('wait_for_go'), bool):
        invalid.append(f'nvda.wait_for_go: {cfg["nvda"].get("wait_for_go")!r} (true or false)')
    elif cfg['nvda'].get('enabled') and not cfg['nvda']['wait_for_go']:
        notes.append('nvda.wait_for_go: false — unattended NVDA runs (incl. the one re-test) start without asking; '
                     'keep the desktop unlocked and free of anything that takes the focus')
    bl = cfg['extras'].get('broken_links') or {}
    if set(bl) - BROKEN_LINKS_KEYS:
        invalid.append(f'extras.broken_links: unknown key(s) {", ".join(sorted(set(bl) - BROKEN_LINKS_KEYS))} '
                       f'(tier, same_tld, own_domains, max_pages, max_minutes, variants)')
    od = bl.get('own_domains')
    if not isinstance(od, list) or any(not isinstance(d, str) or not re.match(r'^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$', d.strip()) for d in od):
        invalid.append(f'extras.broken_links.own_domains: {od!r} (a list of domains or hosts, e.g. [example.sk])')
    if bl.get('tier') not in (0, 1, 2, 3) or isinstance(bl.get('tier'), bool):
        invalid.append(f'extras.broken_links.tier: {bl.get("tier")!r} (1, 2 or 3; false = off)')
    if not isinstance(bl.get('same_tld'), bool):
        invalid.append(f'extras.broken_links.same_tld: {bl.get("same_tld")!r} (true or false)')
    for k in ('max_pages', 'variants'):
        if not isinstance(bl.get(k), int) or isinstance(bl.get(k), bool) or bl.get(k) < 1:
            invalid.append(f'extras.broken_links.{k}: {bl.get(k)!r} (a whole number, 1 or more)')
    if not isinstance(bl.get('max_minutes'), (int, float)) or isinstance(bl.get('max_minutes'), bool) or bl.get('max_minutes') <= 0:
        invalid.append(f'extras.broken_links.max_minutes: {bl.get("max_minutes")!r} (minutes, more than 0)')
    elif inp.get('environment') == 'production' and bl.get('tier') and bl['max_minutes'] > 60:
        notes.append(f'extras.broken_links.max_minutes: {bl["max_minutes"]} on production — the link check loads the '
                     f'live server for that long')
    if inp.get('environment') == 'production' and not inp.get('read_only'):
        notes.append('production with read_only: false — the audit may create data or send mail on a live site')
    fi = cfg.get('finding_ids') or {}
    if fi.get('embed') not in ('none', 'description', 'comment'):
        invalid.append(f'finding_ids.embed: {fi.get("embed")!r} (none, description or comment)')
    if fi.get('embed') not in ('none', None) and not (fi.get('project') and fi.get('target')):
        missing.append('finding_ids.project and finding_ids.target (embed is not none)')
    if fi.get('project'):
        try:
            reg = (yaml.safe_load(open(ID_REGISTRY, encoding='utf-8')) or {}).get('projects', {})
        except OSError:
            reg = None
        p = (reg or {}).get(fi['project'])
        if reg is None:
            invalid.append(f'finding_ids: registry {ID_REGISTRY} not found')
        elif not p:
            invalid.append(f'finding_ids.project: {fi["project"]!r} is not in {ID_REGISTRY}')
        else:
            if fi.get('target') not in (p.get('targets') or {}):
                invalid.append(f'finding_ids.target: {fi.get("target")!r} is not a target of {fi["project"]}')
            if fi.get('cycle', 'R0') not in (p.get('cycles') or {}):
                invalid.append(f'finding_ids.cycle: {fi.get("cycle")!r} is not a cycle of {fi["project"]}')
    return missing, invalid, notes


def mobile_problems(m, missing, invalid, notes):
    """object: mobile. A brief without mobile.app and mobile.devices declares no testing of our own: it turns someone
    else's report into findings (an Android and an iOS app) and needs nothing more."""
    if not m.get('app') and not m.get('devices'):
        notes.append('object mobile without mobile.app or mobile.devices: no testing of our own (intake of a report)')
        return
    plat = m.get('platform')
    if plat not in PLATFORMS:
        invalid.append(f'mobile.platform: {plat!r} (android or ios)')
    elif PLATFORMS[plat] == 'planned':
        notes.append(f'mobile.platform {plat}: planned — VoiceOver testing needs a Mac (another computer); '
                     f'results come back through the shared drive or Basecamp')
    if not m.get('app'):
        missing.append('mobile.app (package name, e.g. com.example.app)')
    devs = m.get('devices') or []
    if not devs:
        missing.append('mobile.devices (the running AVDs: name, form)')
    elif not isinstance(devs, list):
        invalid.append('mobile.devices: a list of {name, form, orientation, language}')
    else:
        names = []
        for i, d in enumerate(devs):
            if not isinstance(d, dict) or not (d.get('name') or d.get('serial')):
                invalid.append(f'mobile.devices[{i}]: needs name (AVD name) or serial')
                continue
            names.append(d.get('name') or d.get('serial'))
            if d.get('form') not in FORMS:
                invalid.append(f'mobile.devices[{i}].form: {d.get("form")!r} (phone or tablet)')
            o = d.get('orientation', 'portrait')
            if any(x not in ORIENTATIONS for x in (o if isinstance(o, list) else [o])):
                invalid.append(f'mobile.devices[{i}].orientation: {o!r} (portrait, landscape or a list of both)')
        if len(set(names)) != len(names):
            invalid.append('mobile.devices: a device is listed twice')
        forms = [d.get('form') for d in devs if isinstance(d, dict)]
        for f in FORMS:
            if forms.count(f) > 1:
                notes.append(f'mobile.devices: more than one {f} — address them by AVD name, not by "{f}"')
    bad = [x for x in (m.get('states') or []) if x not in MOBILE_STATES]
    if bad:
        invalid.append(f'mobile.states: {bad} (any of {", ".join(MOBILE_STATES)})')
    tb = m.get('talkback') or {}
    for k in ('enabled', 'wait_for_go'):
        if not isinstance(tb.get(k), bool):
            invalid.append(f'mobile.talkback.{k}: {tb.get(k)!r} (true or false)')
    r = tb.get('speech_rate')
    if not isinstance(r, int) or isinstance(r, bool) or not 50 <= r <= 600:
        invalid.append(f'mobile.talkback.speech_rate: {r!r} (100 = normal, 50 to 600)')
    if tb.get('enabled') and tb.get('wait_for_go') is False:
        notes.append('mobile.talkback.wait_for_go: false — TalkBack runs start without asking; they drive the emulators '
                     'only, but a touch in an emulator window during a run spoils it')


def init(folder):
    path, prose = os.path.join(folder, NAME), os.path.join(folder, PROSE)
    if brief_path(folder):
        print(f'{brief_path(folder)} already exists — run: check')
        return 1
    os.makedirs(folder, exist_ok=True)
    shutil.copyfile(TEMPLATE, path)
    if not os.path.exists(prose):
        shutil.copyfile(PROSE_TEMPLATE, prose)
    hint = ' (an audit.json exists here — `migrate` fills the template from it instead)' \
        if os.path.exists(os.path.join(folder, 'audit.json')) else ''
    print(f'Copied the templates to {os.path.abspath(folder)}{hint}:\n'
          f'  {NAME}  the settings — fill these in\n  {PROSE}  anything you want to say in your own words (optional)\n'
          f'Then call the skill again — it reads both before anything else.')
    return 0


def migrate(folder):
    src = os.path.join(folder, 'audit.json')
    path, prose_path, old_md = (os.path.join(folder, n) for n in (NAME, PROSE, OLD))
    for p in (path, prose_path):
        if os.path.exists(p):
            raise SystemExit(f'{os.path.basename(p)} already exists — nothing changed')
    if brief_path(folder):                        # AUDIT.md: both parts are kept word for word, comments included
        block, prose = split(open(old_md, encoding='utf-8-sig').read())
        parse(block, OLD, 2)
        open(path, 'w', encoding='utf-8', newline='\n').write(block + '\n')
        open(prose_path, 'w', encoding='utf-8', newline='\n').write(prose + '\n')
        os.replace(old_md, old_md + '.old')
        print(f'{OLD} split into {NAME} and {PROSE}; the original is kept as {OLD}.old')
        return
    if not os.path.exists(src):
        raise SystemExit('nothing to migrate: no AUDIT.md with a YAML block and no audit.json')
    old = json.load(open(src, encoding='utf-8'))
    data = {'id': os.path.basename(os.path.abspath(folder)).lower(), 'title': old.get('title')}
    data['basecamp'] = {k: old[k] for k in ('groups', 'metadata', 'fill', 'list_notes') if k in old}
    data['basecamp'].update(old.get('basecamp', {}))
    if 'github' in old:
        data['github'] = old['github']
    outs = ['basecamp'] + (['github'] if 'github' in old else [])
    data['output'] = outs
    url = next((v for k, v in old.get('metadata', []) if k == 'URL'), '')
    m = re.search(r'\((https?://[^)]+)\)', url) or re.search(r'https?://\S+', url)
    data['input'] = {'url': m.group(1) if m and m.groups() else (m.group(0) if m else None)}
    if old.get('github', {}).get('repo'):
        data['input']['repo'] = old['github']['repo']
    legal_text = (old.get('fill') or {}).get('LEGAL', '')
    legal = [x for x, pat in (('WAD', r'\bWAD\b'), ('EAA', r'\bEAA\b'), ('SK-95/2019', r'95/2019'),
                              ('SK-78/2020', r'78/2020')) if re.search(pat, legal_text)]
    if legal:
        data['legal'] = legal
    body = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=110)
    note = ('# Migrated from audit.json — fill in the remaining fields (object, legal, standard, language, nvda,\n'
            '# agents, login, mail, extras) or leave them to the defaults; check with audit_config.py check.\n')
    open(path, 'w', encoding='utf-8', newline='\n').write(note + body)
    shutil.copyfile(PROSE_TEMPLATE, prose_path)
    print(f'wrote {path} and {PROSE} from audit.json (audit.json kept)')


def mobile_summary(m):
    if not m.get('app') and not m.get('devices'):
        return '  mobile: no testing of our own (intake brief)'
    devs = []
    for d in m.get('devices') or []:
        if isinstance(d, dict):
            o = d.get('orientation', 'portrait')
            devs.append(f"{d.get('name') or d.get('serial')} ({d.get('form')}, {'+'.join(o) if isinstance(o, list) else o})")
    tb = m.get('talkback') or {}
    talk = (f"on, {'waits for go' if tb.get('wait_for_go', True) else 'go given in the brief'}, rate {tb.get('speech_rate')}"
            if tb.get('enabled') else 'off')
    return (f"  mobile {m.get('platform')} {m.get('app')} on {', '.join(devs) or '—'}; "
            f"states {', '.join(m.get('states') or []) or 'none'}; TalkBack {talk}")


def summary(cfg):
    a = cfg['agents']
    return '\n'.join([
        f"{cfg.get('title')} ({cfg.get('id')}) — object {cfg['object']}, {cfg['input'].get('url') or cfg['input'].get('local_path') or (cfg['mobile'].get('app') if cfg['object'] == 'mobile' else None) or '—'}",
        f"  environment {cfg['input']['environment']}, read-only {cfg['input']['read_only']}; repo {cfg['input'].get('repo') or '—'}",
        f"  legal {', '.join(cfg['legal'])}; WCAG {cfg['standard']['wcag']} {cfg['standard']['level']} + best practice "
        f"{', '.join(cfg['standard']['aaa_list']) or 'none'}; EN 301 549 v{cfg['standard']['en301549']}",
        f"  statement check {cfg['statement']['check']} ({cfg['statement']['regime']}); language {cfg['language']}; "
        f"output {', '.join(map(str, cfg['output']))}",
        f"  NVDA {'on, ' + cfg['nvda']['mode'] + ', ' + '+'.join(cfg['nvda']['browsers']) + (', go given in the brief' if not cfg['nvda'].get('wait_for_go', True) else ', waits for go') if cfg['nvda']['enabled'] else 'off'}; "
        f"login {cfg['login']['method']}; mail {cfg['mail']['provider']}",
        *([mobile_summary(cfg['mobile'])] if cfg['object'] == 'mobile' else []),
        '  agents ' + ', '.join(f'{r}={a.get(r)}' for r in AGENT_ROLES),
        '  finding IDs ' + (lambda f: f"{f['project']}-{f.get('target') or '?'} cycle {f.get('cycle', 'R0')}, embed "
                            f"{f.get('embed', 'none')}" if f.get('project') else 'off')(cfg.get('finding_ids') or {}),
        '  extras ' + ', '.join(k for k, v in cfg['extras'].items() if v is True)
        + (f"; skills {', '.join(cfg['extras']['skills'])}" if cfg['extras'].get('skills') else ''),
        '  broken links ' + (lambda b: 'off' if not b['tier'] else
                             f"tier {b['tier']} ({['', 'own site and domain, displayed media from anywhere', '+ every clickable link', '+ URLs in text'][b['tier']] if b['tier'] in (1, 2, 3) else '?'})"
                             f"{', same TLD only' if b['same_tld'] else ''}"
                             f"{', own: ' + ', '.join(map(str, b['own_domains'])) if b.get('own_domains') else ''}; budget {b['max_pages']} pages, {b['max_minutes']} min, "
                             f"{b['variants']} variants per path")(cfg['extras']['broken_links']),
    ])


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    cmd = args[0]
    if cmd == 'init':
        sys.exit(init(args[1] if len(args) > 1 else '.'))
    if cmd == 'migrate':
        return migrate(args[1] if len(args) > 1 else '.')
    if cmd == 'get':
        cfg = load(args[2] if len(args) > 2 else '.')
        v = cfg
        for part in args[1].split('.'):
            v = v.get(part) if isinstance(v, dict) else None
        print(json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else ('' if v is None else v))
        return
    folder = args[1] if len(args) > 1 else '.'
    if cmd == 'show':
        print(json.dumps(load(folder), ensure_ascii=False, indent=1))
        return
    if cmd == 'check':
        if raw(folder)[0] is None:
            print(f'{NAME} not found — run: python {__file__} init {folder}')
            sys.exit(2)
        cfg = load(folder)
        missing, invalid, notes = problems(cfg)
        here = os.path.basename(brief_path(folder))
        if here == OLD:
            notes.append(f'the brief is an older {OLD}; it works. `migrate` splits it into {NAME} and {PROSE}')
        elif os.path.exists(os.path.join(folder, OLD)):
            notes.append(f'{NAME} is used; the {OLD} in this folder is ignored')
        for n in notes:
            print('note:', n)
        if invalid:
            print('INVALID:\n  ' + '\n  '.join(invalid))
        if missing:
            print('MISSING (ask the user for these, nothing else):\n  ' + '\n  '.join(missing))
        if invalid or missing:
            sys.exit(2)
        print(summary(cfg))
        return
    raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
