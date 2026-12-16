# -*- coding: utf-8 -*-
"""Gate before any NVDA test of a PDF: only tagged PDFs are tested with a screen reader.

    python pdf_gate.py FILE.pdf [FILE.pdf …] [--json out.json]

House rule (user, 2026-10-06): an untagged PDF is never subjected to an NVDA test. It is an automatic reject — a
failure of 1.3.1 (plus whatever else the document check finds: 1.3.2 reading order, 3.1.1 language …), severity
high — reported from the document's own properties. Acrobat's "Prepare document for screen reader" (inferred or AI
tagging) is not reliable and not repeatable, so testing what it produces would say nothing about the vendor's
document.

A PDF counts as tagged only when all three hold:
  - the catalogue has a /StructTreeRoot,
  - /MarkInfo /Marked is true (what Acrobat reports as "Tagged PDF: Yes"),
  - at least one page carries marked content (MCIDs) — an empty structure tree tags nothing.
Partly tagged documents pass the gate; their untagged content is a matter for veraPDF (a11y-audit `verapdf.py`,
PDF/UA 7.1-3) and the findings, and the NVDA test shows what is left.

Prints one line per file, TAGGED or UNTAGGED with the reasons; exit code 1 when any file is untagged (or unreadable),
so a scenario or the future `nvda_drive.py launch acrobat` can refuse it.
"""
import json, re, sys

import pikepdf

sys.stdout.reconfigure(encoding='utf-8')
MCID = re.compile(rb'/MCID\s+\d+')


def content_bytes(page):
    """The page's content stream(s), concatenated (a page may have one stream or an array of them)."""
    c = page.obj.get('/Contents')
    if c is None:
        return b''
    if isinstance(c, pikepdf.Array):
        return b''.join(s.read_bytes() for s in c)
    return c.read_bytes()


def gate(path):
    res = {'file': path, 'tagged': False, 'reasons': []}
    try:
        with pikepdf.open(path) as pdf:
            root = pdf.Root
            has_tree = '/StructTreeRoot' in root
            marked = bool('/MarkInfo' in root and root.MarkInfo.get('/Marked', False))
            pages_with_mcid = 0
            for page in pdf.pages:
                try:
                    if MCID.search(content_bytes(page)):
                        pages_with_mcid += 1
                except Exception:  # noqa: BLE001 — unreadable stream: count as untagged content
                    pass
            res.update({'pages': len(pdf.pages), 'struct_tree_root': has_tree, 'marked': marked, 'pages_with_mcid': pages_with_mcid,
                        'lang': str(root.get('/Lang')) if root.get('/Lang') is not None else None})
    except Exception as e:  # noqa: BLE001
        res['reasons'].append(f'cannot open: {e.__class__.__name__}: {e}')
        return res
    if not res['struct_tree_root']:
        res['reasons'].append('no /StructTreeRoot')
    if not res['marked']:
        res['reasons'].append('/MarkInfo /Marked is not true')
    if not res['pages_with_mcid']:
        res['reasons'].append('no marked content (MCID) on any page')
    res['tagged'] = not res['reasons']
    return res


def main():
    a = sys.argv[1:]
    files = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] != '--json')]
    if not files:
        raise SystemExit(__doc__)
    results = [gate(f) for f in files]
    for r in results:
        if r['tagged']:
            print(f"TAGGED    {r['file']}  ({r['pages_with_mcid']}/{r['pages']} pages with marked content, /Lang {r['lang']}) — NVDA test allowed")
        else:
            print(f"UNTAGGED  {r['file']}  ({'; '.join(r['reasons'])}) — no NVDA test: report as failure 1.3.1, severity high")
    if '--json' in a:
        json.dump(results, open(a[a.index('--json') + 1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sys.exit(0 if all(r['tagged'] for r in results) else 1)


if __name__ == '__main__':
    main()
