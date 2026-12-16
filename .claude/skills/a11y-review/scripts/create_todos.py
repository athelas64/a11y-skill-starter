# -*- coding: utf-8 -*-
"""New audit -> Basecamp: create the to-do list, its description, groups and one to-do per finding.

Run in the audit folder after build_new.py (needs the brief — audit.yaml, or audit.json in older folders — out/ and
list-notes.md). Progress is saved after
every write in bc-state.json, so any phase can be re-run safely.

  setup     create the list in the to-do set from the brief, write its description, create the groups in order
  listdesc  snapshot the list (snapshots/list-<time>.json), then rewrite its description
  todos     for each key in out/_order.json: upload screenshots (`basecamp attach`), create the to-do in its group
            via raw `api post` (no Markdown conversion), verify (bcverify.same_content + title + attachment count).
            A to-do that was created but not verified is re-fetched and re-verified — never posted twice.
            Stops at the first failure.
  update KEY …  rewrite published to-dos from out/ (title + description) after a correction: snapshot each first
            (snapshots/todo-<key>-<time>.json), keep the stored <bc-attachment> screenshots, PUT through the raw API,
            verify text, title, attachment count and cross-reference links; unchanged to-dos are not sent; to-dos with
            comments are skipped (post a comment instead) unless --with-comments says the rewrite was agreed — then
            post a comment saying what changed. Stops at the first failure. --dry-run only says which would change.
  links     `update` for every published finding whose draft cross-references another one — run build_new.py again
            after `todos` first, so [[key|label]] renders as a link to the target to-do.
  restore SNAPSHOT.json   put a to-do back as snapshotted by `update` (title + description)
  status    print bc-state.json

The description is: a Lexxy table with a header column built from the brief's basecamp.metadata (value cells accept the
inline markup of drafts: `code`, **bold**, [text](url)), followed by list-notes.md rendered like a finding body
(## Label, paragraphs, "- " bullets, links). Placeholders {{NAME}} in either are filled from basecamp.fill.

Usage: python create_todos.py setup|listdesc|todos|status
       python create_todos.py update KEY … [--dry-run] | links [--dry-run] | restore SNAPSHOT.json
"""
import json, os, re, sys, time
from html import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_common import bn, bc, bc_api, load_config, publishable, REF  # noqa: E402
from bcverify import same_content, explain, footer_of  # noqa: E402
from finding_ids import footer_html, stored_footer, SPACER as ID_SPACER  # noqa: E402  (references/finding-id.md)


def id_footer(meta):
    """The footer HTML to end the description with (brief: finding_ids.embed description), else ''."""
    return footer_html(meta['footer']) if meta.get('embed') == 'description' and meta.get('footer') else ''


def id_comment(project, todo_id, meta):
    """finding_ids.embed comment: the footer as one comment on the new to-do (Basecamp notifies its subscribers).
    Returns (ok, comment id); (True, None) when the brief does not ask for it."""
    if meta.get('embed') != 'comment' or not meta.get('footer'):
        return True, None
    para = footer_html(meta['footer'])[len(ID_SPACER):]
    r = bc_api('post', '/buckets/%d/recordings/%d/comments.json' % (project, todo_id), {'content': para})
    c = r.get('data') or {}
    return bool(r.get('ok')) and stored_footer(c.get('content')) == stored_footer(para), c.get('id')

sys.stdout.reconfigure(encoding='utf-8')
STATE = 'bc-state.json'
LOG = open('bc-apply.log', 'a', encoding='utf-8')


def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True)
    LOG.write(time.strftime('%Y-%m-%d %H:%M:%S ') + s + '\n'); LOG.flush()


def load():
    return json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {}


def save(st):
    json.dump(st, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def fill(text, cfg):
    for k, v in (cfg.get('fill') or {}).items():
        text = text.replace('{{%s}}' % k, v)
    left = re.findall(r'\{\{[A-Z_]+\}\}', text)
    if left:
        raise SystemExit('unfilled placeholders %s — add them to basecamp.fill in the brief (audit.json: "fill")'
                         % sorted(set(left)))
    return text


def list_description(cfg):
    if not cfg.get('metadata'):
        raise SystemExit('no basecamp.metadata in the brief (audit.json: "metadata") — the list description is built from it')
    rows = '\n'.join('<tr>\n<th class="lexxy-content__table-cell--header"><p>%s</p></th>\n<td><p>%s</p></td>\n</tr>'
                     % (escape(k), bn.render_inline(fill(v, cfg))) for k, v in cfg['metadata'])
    html = '<figure class="lexxy-content__table-wrapper" dir="auto"><table><tbody>\n%s\n</tbody></table></figure>' % rows
    notes = cfg.get('list_notes', 'list-notes.md')
    if os.path.exists(notes):
        html += bn.SPACER + bn.render_body(fill(open(notes, encoding='utf-8').read(), cfg))
    return html


def put_description(cfg, list_id):
    html = list_description(cfg)
    r = bc_api('put', '/buckets/%d/todolists/%d.json' % (cfg['basecamp']['project'], list_id),
               {'name': cfg['basecamp']['list_name'], 'description': html})
    stored = (r.get('data') or {}).get('description', '')
    ok = r.get('ok') and same_content(html, stored)
    log('list description:', 'OK' if ok else 'FAIL ' + (explain(html, stored) if r.get('ok') else str(r.get('error'))),
        '| length', len(stored))
    return ok


def setup(cfg, st):
    b = cfg['basecamp']
    if 'list' not in st:
        list_description(cfg)      # stops on missing metadata or placeholders before anything is created
        r = bc('todolists', 'create', b['list_name'], '--in', str(b['project']), '--todoset', str(b['todoset']))
        log('create list:', r.get('ok'), r.get('error', ''), r.get('raw', ''))
        if not r.get('ok'):
            return False
        st['list'] = r['data']['id']; save(st)
    if not st.get('list_desc'):
        if not put_description(cfg, st['list']):
            return False
        st['list_desc'] = True; save(st)
    groups = st.setdefault('groups', {})
    for name in cfg['groups']:
        if name in groups:
            continue
        r = bc_api('post', '/buckets/%d/todolists/%d/groups.json' % (b['project'], st['list']), {'name': name})
        log('group', name, ':', r.get('ok'), r.get('error', ''))
        if not r.get('ok'):
            return False
        groups[name] = r['data']['id']; save(st)
    return True


def listdesc(cfg, st):
    os.makedirs('snapshots', exist_ok=True)
    snap = bc_api('get', '/buckets/%d/todolists/%d.json' % (cfg['basecamp']['project'], st['list']))
    path = os.path.join('snapshots', 'list-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
    json.dump(snap, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('list snapshot:', path)
    return put_description(cfg, st['list'])


def attach(files):
    if not files:
        return []
    r = bc('attach', *files)
    if not r.get('ok'):
        raise RuntimeError('attach failed: %s' % (r.get('error') or r.get('raw')))
    data = r['data'] if isinstance(r['data'], list) else r['data'].get('attachments', [r['data']])
    tags = []
    for d in data:
        tag = d.get('html') or d.get('tag') or d.get('bc_attachment')
        if not tag and d.get('attachable_sgid'):
            tag = '<bc-attachment sgid="%s"></bc-attachment>' % d['attachable_sgid']
        if not tag:
            raise RuntimeError('no attachment tag in %s' % json.dumps(d)[:300])
        tags.append(tag)
    if len(tags) != len(files):
        raise RuntimeError('expected %d attachments, got %d' % (len(files), len(tags)))
    return tags


def todos(cfg, st):
    project = cfg['basecamp']['project']
    done = st.setdefault('todos', {})
    for key in [k for k in json.load(open(os.path.join('out', '_order.json'), encoding='utf-8')) if publishable(k, 'basecamp')]:
        rec = done.get(key, {})
        if rec.get('verified'):
            continue
        meta = json.load(open(os.path.join('out', key + '.meta.json'), encoding='utf-8'))
        title = open(os.path.join('out', key + '.title'), encoding='utf-8').read().strip()
        html = open(os.path.join('out', key + '.html'), encoding='utf-8').read()
        if rec.get('id'):   # created earlier but not verified: re-verify, never post a duplicate
            r = bc_api('get', '/buckets/%d/todos/%d.json' % (project, rec['id']))
            d = r.get('data') or {}
            stored = d.get('description', '')
            good = (r.get('ok') and d.get('content') == title
                    and len(d.get('description_attachments') or []) == len(meta['shots'])
                    and same_content(html + id_footer(meta), bn.ATTACH.sub('', stored)))
            log('%s %-22s re-verify %s' % ('OK  ' if good else 'FAIL', key, rec['id']))
            if not good:
                log('STOP: stored to-do differs — inspect it manually:', key); return False
            rec.update({'verified': True, 'url': d.get('app_url')}); save(st)
            continue
        tags = attach(meta['shots'])
        desc = html + (bn.SPACER + bn.SPACER.join(tags) if tags else '') + id_footer(meta)   # ID footer last
        r = bc_api('post', '/buckets/%d/todolists/%d/todos.json' % (project, st['groups'][meta['group']]),
                   {'content': title, 'description': desc})
        d = r.get('data') or {}
        got = len(d.get('description_attachments') or [])
        good = r.get('ok') and d.get('content') == title and same_content(desc, d.get('description', ''), got)
        log('%s %-22s -> %s shots %d/%d %s' % ('OK  ' if good else 'FAIL', key, d.get('id'), got, len(tags),
                                               '' if good else explain(desc, d.get('description', ''))))
        done[key] = {'id': d.get('id'), 'verified': bool(good), 'group': meta['group'], 'url': d.get('app_url')}
        save(st)
        if not good:
            log('STOP: verification failed on', key); return False
        ok_c, cid = id_comment(project, d['id'], meta)
        if cid:
            done[key]['fid_comment'] = cid; save(st)
        if not ok_c:
            log('STOP: the finding-ID comment on', key, 'failed — the to-do itself is fine; post the footer by hand '
                'or run finding_ids.py apply --via comment'); return False
    log('todos complete:', sum(1 for v in done.values() if v.get('verified')), 'verified')
    return True


def draft_links(key, urls):
    """URLs of the to-dos the draft cross-references (only targets that exist in Basecamp)."""
    p = os.path.join('drafts', key + '.md')
    md = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
    return [urls[t] for t, _ in REF.findall(md) if t in urls], [t for t, _ in REF.findall(md) if t not in urls]


def update(cfg, st, keys, dry=False, with_comments=False):
    project = cfg['basecamp']['project']
    done = st.get('todos', {})
    urls = {k: v['url'] for k, v in done.items() if v.get('url')}
    os.makedirs('snapshots', exist_ok=True)
    ok = True
    for key in keys:
        rec = done.get(key) or {}
        if not rec.get('id'):
            log('SKIP %-22s not in Basecamp yet — use `todos`' % key); ok = False; continue
        title = open(os.path.join('out', key + '.title'), encoding='utf-8').read().strip()
        html = open(os.path.join('out', key + '.html'), encoding='utf-8').read()
        want, unknown = draft_links(key, urls)
        if unknown:
            log('FAIL %-22s cross-reference to a finding not in Basecamp: %s' % (key, unknown)); return False
        if any(u not in html for u in want):
            log('FAIL %-22s out/%s.html lacks the to-do links — run build_new.py again' % (key, key)); return False
        r = bc_api('get', '/buckets/%d/todos/%d.json' % (project, rec['id']))
        d = r.get('data') or {}
        if not d:
            log('FAIL %-22s could not fetch the to-do: %s' % (key, r.get('error') or r.get('raw'))); return False
        atts = bn.ATTACH.findall(d.get('description') or '')
        mfile = os.path.join('out', key + '.meta.json')
        meta = json.load(open(mfile, encoding='utf-8')) if os.path.exists(mfile) else {}
        # the ID footer: fresh from the draft when the brief embeds it in the description, else the stored one kept
        desc = html + (bn.SPACER + bn.SPACER.join(atts) if atts else '') + (id_footer(meta) or footer_of(d.get('description')))
        same = d.get('content') == title and same_content(desc, d.get('description') or '', len(atts))
        note = ('' if not d.get('comments_count') else
                ' — has comments, rewritten (--with-comments)' if with_comments else ' — has comments, would be skipped')
        if dry:
            log('DRY  %-22s %s%s' % (key, 'unchanged' if same else 'would change', note if not same else ''))
            continue
        if same:   # nothing to send — a PUT would only add a version (an earlier audit, 12. 11. 2026: five unchanged re-sent)
            log('SAME %-22s unchanged, not sent' % key); continue
        if d.get('comments_count') and not with_comments:
            log('SKIP %-22s has %d comment(s) — post a comment instead' % (key, d['comments_count'])); ok = False; continue
        snap = os.path.join('snapshots', 'todo-%s-%s.json' % (key, time.strftime('%Y%m%d-%H%M%S')))
        json.dump(d, open(snap, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        r = bc_api('put', '/buckets/%d/todos/%d.json' % (project, rec['id']), {'content': title, 'description': desc})
        s = r.get('data') or {}
        stored = s.get('description') or ''
        got = len(s.get('description_attachments') or [])
        links_ok = all(u in stored for u in want)
        good = r.get('ok') and s.get('content') == title and got == len(atts) and links_ok and same_content(desc, stored, got)
        log('%s %-22s %s attachments %d/%d links %s %s' % ('OK  ' if good else 'FAIL', key, rec['id'], got, len(atts),
                                                        'ok' if links_ok else 'MISSING', '' if good else explain(desc, stored)))
        if not good:
            log('STOP — restore with: create_todos.py restore', snap); return False
    return ok


def restore(cfg, snap):
    d = json.load(open(snap, encoding='utf-8'))
    project = cfg['basecamp']['project']
    r = bc_api('put', '/buckets/%d/todos/%d.json' % (project, d['id']),
               {'content': d['content'], 'description': d.get('description') or ''})
    s = r.get('data') or {}
    good = r.get('ok') and s.get('content') == d['content'] and same_content(d.get('description') or '', s.get('description') or '',
                                                                            len(s.get('description_attachments') or []))
    log('%s restore %s from %s' % ('OK  ' if good else 'FAIL', d['id'], snap))
    return good


if __name__ == '__main__':
    cfg, st = load_config(), load()
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if cmd == 'setup':
        sys.exit(0 if setup(cfg, st) else 1)
    dry = '--dry-run' in sys.argv
    with_comments = '--with-comments' in sys.argv
    args = [x for x in sys.argv[2:] if not x.startswith('--')]
    if cmd == 'update':
        if not args:
            raise SystemExit('update KEY … — the keys of the findings to rewrite')
        sys.exit(0 if update(cfg, st, args, dry, with_comments) else 1)
    if cmd == 'links':
        urls = {k: v['url'] for k, v in (st.get('todos') or {}).items() if v.get('url')}
        keys = [k for k in sorted(urls) if os.path.exists(os.path.join('drafts', k + '.md'))
                and REF.search(open(os.path.join('drafts', k + '.md'), encoding='utf-8').read())]
        log('links: %d published finding(s) with cross-references' % len(keys))
        sys.exit(0 if update(cfg, st, keys, dry, with_comments) else 1)
    if cmd == 'restore':
        sys.exit(0 if args and restore(cfg, args[0]) else 1)
    if cmd in ('listdesc', 'todos') and not st.get('list'):
        log('run setup first'); sys.exit(1)
    if cmd == 'listdesc':
        sys.exit(0 if listdesc(cfg, st) else 1)
    if cmd == 'todos':
        if len(st.get('groups', {})) != len(cfg['groups']):
            log('groups incomplete — run setup'); sys.exit(1)
        sys.exit(0 if todos(cfg, st) else 1)
    print(json.dumps(st, ensure_ascii=False, indent=1))
