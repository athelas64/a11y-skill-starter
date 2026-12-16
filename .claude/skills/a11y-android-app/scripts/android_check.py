# -*- coding: utf-8 -*-
"""Phase A candidates from accessibility trees (uiautomator XML, taken with TalkBack off) — a11y-android-app.

    python android_check.py TREE.xml [TREE.xml ...] --density DPI [--json OUT.json]
    python android_check.py TREE.xml ... --device DEV [--json OUT.json]       density read from the running device

Candidates, never findings — each one is verified on the screen (screenshot, TalkBack run) before a draft:

  unlabelled      clickable node with no text, content-desc or hint on itself or any descendant
                  -> 4.1.2 (and 1.1.1 when it is an image)
  field-label     editable field whose only label is its hint, or with no label at all -> 3.3.2 / 1.3.1 / 4.1.2
                  (a hint is a placeholder: check whether it stays visible while typing)
  same-name       two or more clickable nodes with the same name on one screen -> 2.4.6 / 2.4.4 (check context)
  target-24       clickable target smaller than 24 x 24 dp whose 24 dp circle meets another target -> 2.5.8
  target-48       clickable target smaller than 48 x 48 dp (Android guideline) -> best practice only
  focusable-image focusable, not clickable image with a name -> check it is not a stray keyboard stop (2.4.3)

Not checked here (planned): contrast measured on the screenshot (use a11y-review contrast.py on the pixels),
text clipped at font scale 2.0 (compare screenshots), focus order (TalkBack transcript).
"""
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

CLICK = ('clickable', 'long-clickable')
IMAGE = ('ImageView', 'ImageButton')


def bounds(n):
    x0, y0, x1, y1 = map(int, re.findall(r'-?\d+', n.get('bounds') or '[0,0][0,0]'))
    return x0, y0, x1, y1


def own_name(n):
    """content-desc wins over text, as in TalkBack"""
    v = (n.get('content-desc') or '').strip() or (n.get('text') or '').strip()
    return v.replace(chr(0x200a), '').strip()       # React Native texts end with a hair space


def name(n):
    """what TalkBack would read: own text/desc, else the descendants' text (as for a RN/Compose clickable group)"""
    own = own_name(n)
    if own:
        return own
    return ' '.join(x for x in (own_name(c) for c in n.iter('node') if c is not n) if x).strip()


def is_click(n):
    return any(n.get(k) == 'true' for k in CLICK) and n.get('enabled', 'true') == 'true'


def dist_rect(px, py, r):
    x0, y0, x1, y1 = r
    dx = max(x0 - px, 0, px - x1)
    dy = max(y0 - py, 0, py - y1)
    return math.hypot(dx, dy)


def check(path, density):
    root = ET.parse(path).getroot()
    nodes = list(root.iter('node'))
    dp = density / 160.0
    out = []
    W = max((bounds(n)[2] for n in nodes), default=0)
    H = max((bounds(n)[3] for n in nodes), default=0)

    def add(kind, n, crit, note):
        x0, y0, x1, y1 = bounds(n)
        out.append({'file': os.path.basename(path), 'check': kind, 'criteria': crit, 'bounds': n.get('bounds'),
                    'class': (n.get('class') or '').split('.')[-1], 'name': name(n),
                    'id': (n.get('resource-id') or '').split('/')[-1], 'size_dp': f'{(x1 - x0) / dp:.0f} x {(y1 - y0) / dp:.0f}',
                    'note': note})

    def visible(n):
        x0, y0, x1, y1 = bounds(n)
        return x1 > x0 and y1 > y0 and x1 > 0 and y1 > 0 and x0 < W and y0 < H

    clicks = [n for n in nodes if is_click(n) and visible(n) and n.get('package') != 'com.android.systemui']
    for n in clicks:
        if n.get('class', '').endswith('EditText'):
            continue
        if not name(n) and not n.get('hint'):
            img = (n.get('class') or '').split('.')[-1] in IMAGE
            add('unlabelled', n, '4.1.2' + ('; 1.1.1' if img else ''), 'no text or content-desc on the control or inside it')
    for n in nodes:
        if (n.get('class') or '').endswith('EditText') and visible(n):
            label, hint = own_name(n), (n.get('hint') or '').strip()
            if n.get('password') == 'true':
                label = n.get('content-desc') or ''
            if not label and not hint:
                add('field-label', n, '1.3.1; 3.3.2; 4.1.2', 'editable field with no name and no hint')
            elif not (n.get('content-desc') or '').strip() and hint and (not n.get('text') or n.get('text') == hint):
                add('field-label', n, '3.3.2', f'only a hint ({hint!r}) labels the field — check it stays visible while typing')
    seen = {}
    for n in clicks:
        k = name(n).lower()
        if k:
            seen.setdefault(k, []).append(n)
    for k, ns in seen.items():
        ns = [n for n in ns if not any(m is not n and n in list(m.iter('node')) for m in ns)]   # outermost only
        if len(ns) > 1:
            for n in ns:
                add('same-name', n, '2.4.6; 2.4.4', f'{len(ns)} controls on this screen are named {k!r} — check context')
    rects = [bounds(n) for n in clicks]
    for i, n in enumerate(clicks):
        x0, y0, x1, y1 = rects[i]
        w, h = (x1 - x0) / dp, (y1 - y0) / dp
        if w >= 48 and h >= 48:
            continue
        if w < 24 or h < 24:
            cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, 12 * dp
            hit = []
            for j, m in enumerate(clicks):
                if j == i or m in list(n.iter('node')) or n in list(m.iter('node')):
                    continue
                o = rects[j]
                ow, oh = (o[2] - o[0]) / dp, (o[3] - o[1]) / dp
                if dist_rect(cx, cy, o) < r:
                    hit.append(name(m) or o)
                elif (ow < 24 or oh < 24) and math.hypot(cx - (o[0] + o[2]) / 2, cy - (o[1] + o[3]) / 2) < 2 * r:
                    hit.append(name(m) or o)
            if hit:
                add('target-24', n, '2.5.8', f'smaller than 24 dp and its 24 dp circle meets {hit[:3]}')
            else:
                add('target-48', n, 'best practice', 'smaller than 24 dp, spacing exception met; below the 48 dp guideline')
        else:
            add('target-48', n, 'best practice', 'below the Android 48 dp guideline (meets 2.5.8)')
    for n in nodes:
        if ((n.get('class') or '').split('.')[-1] in IMAGE and n.get('focusable') == 'true' and not is_click(n)
                and own_name(n) and visible(n)):
            add('focusable-image', n, '2.4.3', 'focusable image that does nothing — a keyboard stop without a function?')
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import android_drive as A
    out_json = A.flag(a, '--json', True)
    density = A.flag(a, '--density', True)
    dev = A.flag(a, '--device', True)
    if dev:
        density = A.Dev(A.resolve(dev)).density()
    if not density:
        sys.exit('pass --density DPI (wm density) or --device DEV')
    allc = []
    for p in a:
        c = check(p, int(density))
        allc += c
        print(f'## {p} — {len(c)} candidate(s) at {density} dpi')
        for x in c:
            print(f"- {x['check']:<15} {x['criteria']:<18} {x['class']:<14} {x['size_dp']:>9} dp  {x['name'][:50]!r}"
                  f"{' #' + x['id'] if x['id'] else ''}  — {x['note']}")
    if out_json:
        os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
        json.dump(allc, open(out_json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print(f'saved: {out_json}')


if __name__ == '__main__':
    main()
