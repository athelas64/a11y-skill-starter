# -*- coding: utf-8 -*-
"""Static checks of the application's source — they reach states no test visited.

    python codecheck.py <repo> [--json out.json]

Templates (erb, html, haml, slim, jsx, tsx, vue, svelte, php, twig, njk, liquid) and styles (css, scss, sass, less).
Every hit is a candidate with file:line, to be confirmed on the page (references/checks.md, "Code checks").
"""
import json, os, re, sys

sys.stdout.reconfigure(encoding='utf-8')
TPL = ('.erb', '.html', '.htm', '.haml', '.slim', '.jsx', '.tsx', '.vue', '.svelte', '.php', '.twig', '.njk', '.liquid')
CSS = ('.css', '.scss', '.sass', '.less')
JS = ('.js', '.ts', '.mjs')
SKIP = re.compile(r'(node_modules|vendor|\.git|tmp|log|coverage|dist|build|public/assets|test|spec|__tests__)([\\/]|$)')

CLASS_ATTR = re.compile(r'class(?:Name)?\s*[:=]\s*["\']([^"\']*)["\']')
REPLACEMENT = re.compile(r'(focus-visible:(ring|outline|border|shadow|underline|bg)|focus:(ring|outline-\d|outline-solid|border|shadow|underline|bg)|has-\[:focus|group-focus|peer-focus)')
NONINTERACTIVE_CLICK = re.compile(r'<(div|span|li|img|p|td|tr|section|article|svg|i)\b[^>]*?(\sonclick=|@click|x-on:click|v-on:click|ng-click|\(click\)|onClick=\{|data-action="[^"]*click->)', re.I)
CHECKS = [
    ('tabindex-positive', '2.4.3', 'failure', re.compile(r'tabindex\s*[=:]\s*["\']?[1-9]'), 'positive tabindex changes the focus order'),
    ('aria-hidden-focusable', '4.1.2', 'failure', re.compile(r'<(a|button|input|select|textarea)\b[^>]*aria-hidden\s*=\s*["\']?true', re.I), 'aria-hidden on a focusable element'),
    ('img-no-alt', '1.1.1', 'failure', re.compile(r'<img\b(?![^>]*\balt\s*=)[^>]*>', re.I), '<img> without alt'),
    ('viewport-no-zoom', '1.4.4', 'failure', re.compile(r'user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0)?[\s,"\']', re.I), 'viewport blocks zooming'),
    ('link-as-button', '4.1.2', 'failure', re.compile(r'(turbo_method:\s*:(delete|post|patch|put)|data-turbo-method\s*=\s*["\'](delete|post|patch|put)|method:\s*:(delete|post|patch|put)[^\n]*link_to|link_to[^\n]*method:\s*:(delete|post|patch|put)|data-method\s*=\s*["\'](delete|post))'), 'link that performs an action — a button by function'),
    ('href-void', '4.1.2 / functional', 'failure', re.compile(r'href\s*=\s*["\'](#|javascript:[^"\']*)["\']', re.I), 'href="#" or javascript: — a button by function, or a dead link'),
    ('native-alert', '3.3.1 / 4.1.3', 'review', re.compile(r'\b(window\.)?(alert|confirm|prompt)\s*\('), 'native alert/confirm/prompt — check errors and status are also shown in the page'),
    ('html-no-lang', '3.1.1', 'failure', re.compile(r'<html(?![^>]*\blang\s*=)[^>]*>', re.I), '<html> without lang'),
    ('autofocus', '2.4.3 / 3.2.1', 'review', re.compile(r'\bautofocus\b'), 'autofocus — check it does not skip context on page load'),
]


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    repo = sys.argv[1]
    out = []
    for root, dirs, files in os.walk(repo):
        if SKIP.search(os.path.relpath(root, repo).replace('\\', '/') + '/'):
            dirs[:] = []
            continue
        for f in files:
            p = os.path.join(root, f); rel = os.path.relpath(p, repo).replace('\\', '/')
            ext = os.path.splitext(f)[1].lower()
            if ext not in TPL + CSS + JS:
                continue
            try:
                lines = open(p, encoding='utf-8', errors='replace').read().split('\n')
            except OSError:
                continue
            for i, line in enumerate(lines, 1):
                hit = lambda check, crit, cls, detail: out.append({'check': check, 'criterion': crit, 'cls': cls, 'file': rel, 'line': i, 'detail': detail, 'code': line.strip()[:200]})
                if ext in TPL:
                    for m in CLASS_ATTR.finditer(re.sub(r'<%.*?%>|\{\{.*?\}\}|\{%.*?%\}', ' ', line)):   # template tags may hold quotes
                        cl = m.group(1)
                        if re.search(r'(^|\s)focus:outline-none(\s|$)', cl) and re.search(r'focus-visible:outline-\d', cl) and not re.search(r'focus-visible:outline-(solid|dashed|dotted|double)', cl):
                            hit('outline-style-cancelled', '2.4.7', 'review', 'Tailwind 4: focus:outline-none sets --tw-outline-style: none, so focus-visible:outline-N draws nothing')
                        elif re.search(r'(^|\s)(focus:)?outline-none(\s|$)', cl) and not REPLACEMENT.search(cl):
                            hit('outline-removed', '2.4.7', 'review', 'outline-none without a focus-visible replacement in the same class list — check the element (or its wrapper) shows focus')
                    if NONINTERACTIVE_CLICK.search(line) and not re.search(r'\brole\s*=|tabindex', line):
                        hit('click-on-noninteractive', '2.1.1; 4.1.2', 'failure', 'click handler on a non-interactive element without role/tabindex')
                    for check, crit, cls, rx, detail in CHECKS:
                        if check == 'native-alert':
                            continue
                        if rx.search(line):
                            hit(check, crit, cls, detail)
                if ext in JS and CHECKS[6][3].search(line) and not line.strip().startswith(('//', '*')):
                    hit(*CHECKS[6][:3], CHECKS[6][4])
                if ext in CSS and re.search(r'outline\s*:\s*(none|0)\b', line):
                    ctx = '\n'.join(lines[max(0, i - 4):i])
                    if ':focus' in ctx and ':focus-visible' not in ctx:
                        hit('outline-removed-css', '2.4.7', 'review', 'outline removed on :focus without a :focus-visible style nearby')
    by = {}
    for o in out:
        by.setdefault(o['check'], []).append(o)
    for check, items in sorted(by.items(), key=lambda kv: (kv[1][0]['cls'] != 'failure', kv[0])):
        print(f"\n### {check} [{items[0]['cls']}] {items[0]['criterion']} — {len(items)}× — {items[0]['detail']}")
        for o in items[:8]:
            print(f"  {o['file']}:{o['line']}  {o['code'][:140]}")
        if len(items) > 8:
            print(f'  … {len(items) - 8} more')
    if '--json' in sys.argv:
        json.dump(out, open(sys.argv[sys.argv.index('--json') + 1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
