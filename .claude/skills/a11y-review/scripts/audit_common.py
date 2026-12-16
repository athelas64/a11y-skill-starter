# -*- coding: utf-8 -*-
"""Helpers shared by the new-audit scripts (build_new, create_todos, gh_bodies, gh_apply, check_quotes).

All of them run with the audit folder as the working directory and read its brief, audit.yaml (older folders:
audit.json; schema and example: references/new-audit.md, assets/audit.example.json).
"""
import glob, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_notes as bn  # noqa: E402  (the house renderer: render_body, render_inline, lead_para, parse_draft)

SEVERITIES = ['kritická', 'vysoká', 'stredná', 'nízka']
SEVERITIES_EN = ['critical', 'high', 'medium', 'low']   # brief `language: en` (finding-structure-en.md)
REF = re.compile(r'\[\[([0-9]+-[a-z0-9-]+)\|([^\]]+)\]\]')   # [[07-titles|zistenie k názvom stránok]]


def sev_index(sev):
    """Position on the house scale for a Slovak or an English severity word; 9 = unknown."""
    for scale in (SEVERITIES, SEVERITIES_EN):
        if sev in scale:
            return scale.index(sev)
    return 9


def language(cfg):
    """The brief's output language (sk | en); folders without audit.yaml are Slovak."""
    return (cfg.get('brief') or {}).get('language') or 'sk'


AUDIT_SCRIPTS = os.path.join(HERE, '..', '..', 'a11y-audit', 'scripts')   # both skills live side by side in the hub


def load_config(path='audit.json'):
    """The audit brief in the shape these scripts use (title, basecamp, groups, metadata, fill, list_notes, github).
    Prefers audit.yaml or the older AUDIT.md (read through a11y-audit's audit_config, defaults applied); the oldest
    folders keep audit.json."""
    if os.path.exists('audit.yaml') or os.path.exists('AUDIT.md'):
        sys.path.insert(0, os.path.abspath(AUDIT_SCRIPTS))
        from audit_config import load
        cfg = load('.')
        bc_cfg = dict(cfg.get('basecamp') or {})
        out = {'title': cfg.get('title'), 'github': cfg.get('github') or {}, 'brief': cfg}
        for k in ('groups', 'metadata', 'fill', 'list_notes'):
            if k in bc_cfg:
                out[k] = bc_cfg.pop(k)
        out['basecamp'] = bc_cfg
        return out
    if not os.path.exists(path):
        raise SystemExit('No brief (audit.yaml) in %s — run a11y-audit/scripts/audit_config.py init'
                         % os.getcwd())
    return json.load(open(path, encoding='utf-8'))


def brief_name(folder='.'):
    """The file(s) of the brief in this folder, as Markdown code, for texts that send somebody to read it."""
    sys.path.insert(0, os.path.abspath(AUDIT_SCRIPTS))
    from audit_config import PROSE, brief_path
    path = brief_path(folder)
    names = [os.path.basename(path)] if path else ['audit.json']
    if names[0] == 'audit.yaml' and os.path.exists(os.path.join(folder, PROSE)):
        names.append(PROSE)
    return ' and '.join(f'`{n}`' for n in names)


def publishable(key, channel, cfg=None):
    """Does the brief's publish_classes let this finding (out/<key>.meta.json 'class', default failure) into the channel
    (basecamp | github | report)? Folders without audit.yaml (audit.json) publish everything, as before."""
    cfg = cfg or load_config()
    brief = cfg.get('brief')
    if not brief:
        return True
    try:
        cls = json.load(open(os.path.join('out', key + '.meta.json'), encoding='utf-8')).get('class') or 'failure'
    except OSError:
        cls = 'failure'
    return cls in (brief.get('publish_classes') or {}).get(channel, ['failure', 'best-practice', 'functional'])


def drafts(folder='drafts'):
    """Finding drafts are drafts/<NN-key>.md (two-digit number + kebab-case key); _batch*.md files are split
    into them first (several findings per file, separated by '=== FILE: <name> ===' lines)."""
    for batch in sorted(glob.glob(os.path.join(folder, '_batch*.md'))):
        text = open(batch, encoding='utf-8').read()
        for name, body in re.findall(r'=== FILE: (\S+) ===\n(.*?)(?=\n=== FILE: |\Z)', text, re.S):
            open(os.path.join(folder, name), 'w', encoding='utf-8').write(body.strip() + '\n')
    return sorted(glob.glob(os.path.join(folder, '[0-9]*.md')))


def resolve_refs(md, link_for=None):
    """Cross-references between findings. link_for(key) -> markdown link or None.
    Basecamp build: link_for=None -> the label text only. GitHub: label + ' ([#N](url))' once N is known."""
    unresolved = []

    def sub(m):
        key, label = m.group(1), m.group(2)
        link = link_for(key) if link_for else None
        if link_for and not link:
            unresolved.append(key)
        return f'{label} ({link})' if link else label
    return REF.sub(sub, md), unresolved


def bc(*args, retries=3):
    """basecamp CLI with --json; argv list, no shell (diacritics and quotes survive; no Git Bash path mangling)."""
    j = {}
    for i in range(retries):
        p = subprocess.run(['basecamp', *args, '--json'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode('utf-8', 'replace')
        try:
            j = json.loads(out)
        except Exception:
            j = {'ok': False, 'raw': out[:500]}
        if j.get('ok') or i == retries - 1 or j.get('code') not in ('rate_limit', 'network', 'api_error', None):
            return j
        import time; time.sleep(5 * (i + 1))
    return j


def bc_api(method, path, data=None):
    args = ['api', method, path]
    if data is not None:
        args += ['--data', json.dumps(data, ensure_ascii=False)]   # `--data -` does not read stdin
    return bc(*args)
