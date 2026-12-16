# -*- coding: utf-8 -*-
"""WCAG contrast ratio between a text/graphic colour and its background, in the report notation.

    python contrast.py '#AA272F' '#212529'
    python contrast.py 'oklch(0.446 0.03 256.802)' 'oklab(0.278 -0.0075 -0.0321 / 0.5)' 'oklch(0.21 0.034 264.665)'
    python contrast.py 'rgba(55, 65, 81, 0.7)' white

Colours: #rgb, #rrggbb, rgb()/rgba(), oklch(), oklab() (as browsers report them — Tailwind 4 uses oklch), and the
names white/black/transparent. Several backgrounds = a stack from the inner (nearest the text) to the outer layer;
semi-transparent layers are composited down to the first opaque one (white below everything). A semi-transparent
foreground — or text with CSS `opacity` (pass it as --opacity 0.7) — is composited over the result.

Prints the composited hex colours, the ratio (decimal comma, spaced colon) and pass/fail against the WCAG 2.x
thresholds. Use this for every contrast claim — never eyeball or trust the intake note's number.
"""
import math
import re
import sys


def _oklab_to_rgb(L, a, b):
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    lin = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)

    def enc(x):
        x = max(0.0, min(1.0, x))
        return 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    return [round(enc(v) * 255) for v in lin]


def _num(s, pct_scale=1.0):
    s = s.strip()
    return float(s[:-1]) / 100 * pct_scale if s.endswith('%') else float(s)


def parse(c):
    """CSS colour → ([r, g, b], alpha)."""
    c = c.strip().lower()
    names = {'white': ([255, 255, 255], 1.0), 'black': ([0, 0, 0], 1.0), 'transparent': ([0, 0, 0], 0.0)}
    if c in names:
        return names[c]
    m = re.fullmatch(r'#?([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})', c)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = ''.join(x * 2 for x in h)
        rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
        return rgb, (int(h[6:8], 16) / 255 if len(h) == 8 else 1.0)
    m = re.fullmatch(r'(rgba?|oklch|oklab)\((.*)\)', c)
    if not m:
        raise SystemExit(f'cannot parse colour {c!r}')
    fn, args = m.group(1), m.group(2)
    alpha = 1.0
    if '/' in args:
        args, a = args.split('/', 1)
        alpha = _num(a)
    parts = [p for p in re.split(r'[\s,]+', args.strip()) if p]
    if fn in ('rgb', 'rgba'):
        if len(parts) == 4:
            alpha = _num(parts.pop())
        return [round(_num(p, 255)) for p in parts[:3]], alpha
    if fn == 'oklch':
        L, C, H = _num(parts[0]), _num(parts[1], 0.4), float(parts[2].replace('deg', '') or 0)
        return _oklab_to_rgb(L, C * math.cos(math.radians(H)), C * math.sin(math.radians(H))), alpha
    L, a, b = _num(parts[0]), _num(parts[1], 0.4), _num(parts[2], 0.4)
    return _oklab_to_rgb(L, a, b), alpha


def over(top, alpha, below):
    return [round(alpha * t + (1 - alpha) * b) for t, b in zip(top, below)]


def flatten(layers):
    """Background stack inner → outer, composited down to the first opaque layer (white underneath)."""
    base = [255, 255, 255]
    parsed = [parse(x) for x in layers]
    stop = next((i for i, (_, a) in enumerate(parsed) if a >= 1), len(parsed))
    for rgb, a in reversed(parsed[:stop + 1]):
        base = over(rgb, a, base)
    return base


def lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def hexs(rgb):
    return '#%02X%02X%02X' % tuple(rgb)


def ratio(fg, bgs, opacity=1.0):
    bg = flatten(bgs)
    rgb, a = parse(fg)
    f = over(rgb, a * opacity, bg)
    l1, l2 = sorted((lum(f), lum(bg)), reverse=True)
    return hexs(f), hexs(bg), (l1 + 0.05) / (l2 + 0.05)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    opacity = 1.0
    if '--opacity' in a:
        i = a.index('--opacity')
        opacity = float(a[i + 1])
        del a[i:i + 2]
    if len(a) < 2:
        raise SystemExit(__doc__)
    f, b, r = ratio(a[0], a[1:], opacity)
    note = '' if (f.lower(), b.lower()) == (a[0].lower(), a[1].lower()) else f'   ({f} na {b})'
    print('%s : 1%s' % (('%.2f' % r).replace('.', ','), note))
    for name, need in (('1.4.3 bežný text (4,5 : 1)', 4.5),
                       ('1.4.3 zväčšený text / 1.4.11 netextové prvky (3 : 1)', 3.0),
                       ('1.4.6 zvýšený kontrast AAA (7 : 1)', 7.0)):
        print('  %-52s %s' % (name, 'PASS' if r >= need else 'FAIL'))


if __name__ == '__main__':
    main()
