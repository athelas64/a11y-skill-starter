# -*- coding: utf-8 -*-
"""Check that interface texts quoted in findings really occur in the captured site.

Every quotation inside the problem-description section of drafts/<NN-key>.md is looked up in a corpus of captured
text: „…“ in `## Popis problému` (Slovak drafts), “…” and „…“ in `## Problem description` (English drafts quote
English text in “…” and Slovak interface text either way). The remedy section is skipped on purpose: it quotes labels
we *propose*.

The corpus (default globs below) is what the a11y-audit harness and the PDF checks leave in the audit folder:
- reports/*/aria.yml, reports/*/dom.html — page text, PLUS the attribute texts users hear but do not see (aria-label,
  alt, title, placeholder, value, aria-description, content) and inline-script strings with their JS escapes decoded;
- reports/*.html — raw server responses, if saved; reports/_emails/*.html — e-mails; reports/*/csp.json — the CSP
  violations and console messages of the harness's `csp` check;
- reports/nvda/*.txt — NVDA transcripts from nvda_log.py, where the utterances of one speech sequence count as joined
  with ", ", the way findings quote them: NVDA oznámi „Nahrať dokument, button“;
- reports/pdf/*.txt — pdfcheck / tag-text dumps; *.pdf, documents/*.pdf — page text, document metadata (Info and XMP)
  and the structure tree's /Alt, /ActualText, /T and /E strings (PyMuPDF and pikepdf, when installed).
Matching ignores whitespace differences and HTML tags; it is case-sensitive, because a wrong case in a quoted label
is a wrong quote. A shortened quote („Všetko, čo potrebujete vedieť …“) matches when every part around „…“ occurs.
A quote right after "correctly", "should read", "the established term is", „správne“, „má byť“ … is the proposed
form, not a captured one, and is skipped (counted as a proposal).
Prints the quotes not found; exit code 1 if any.

Typical catches: a shortened label („Formát“ instead of „Formát podpisu“), a paraphrase presented as a quote, several
labels joined into one quote, or a text that changed on the site since the capture (re-capture, then re-check).
an audited site 2026-10-05: the English drafts were not checked at all (0 quotations) until both styles were supported.

Usage: python check_quotes.py [--corpus GLOB ...] [--drafts drafts] [--min 3]
"""
import argparse, glob, html, os, re, sys

sys.stdout.reconfigure(encoding='utf-8')
SECTIONS = ('## Popis problému', '## Problem description')
ATTRS = re.compile(r'\s(?:aria-label|aria-description|alt|title|placeholder|value|content)\s*=\s*"([^"]*)"', re.I)
SCRIPT = re.compile(r'(?is)<script\b[^>]*>(.*?)</script>')
PROPOSAL = re.compile(r'(?i)(?:correctly|should (?:read|be)|(?:established|correct|proper)(?: \w+)? term is|správne|správny tvar'
                      r'|má byť|malo by byť|ustálený (?:termín|názov) je)[\s:,—–-]*$')
DEFAULT_CORPUS = ['reports/*/aria.yml', 'reports/*/dom.html', 'reports/*.html', 'reports/_emails/*.html',
                  'reports/*/csp.json', 'reports/nvda/*.txt', 'reports/pdf/*.txt', '*.pdf', 'documents/*.pdf']


def norm(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', s)).split())


def js_unescape(s):
    s = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), s)
    s = re.sub(r'\n\s*(?://|\*)\s*', ' ', s)     # a comment quoted across its // or * continuation lines
    return s.replace('\\"', '"').replace("\\'", "'").replace('\\/', '/').replace('\\n', ' ')


def load_pdf(path):
    parts = []
    try:
        from pdfminer.high_level import extract_text
        parts.append(extract_text(path))
    except Exception as e:  # noqa: BLE001 — not installed or unreadable: say so, keep going
        print(f'  (no page text from {path}: {e.__class__.__name__})')
    try:
        import pikepdf
        with pikepdf.open(path) as pdf:
            parts += [str(v) for v in pdf.docinfo.values()]
            root = pdf.Root.get('/StructTreeRoot')
            stack, seen = ([root] if root is not None else []), set()
            while stack:
                node = stack.pop()
                if isinstance(node, pikepdf.Array):
                    stack.extend(node)
                    continue
                if not isinstance(node, pikepdf.Dictionary):
                    continue
                if node.is_indirect:
                    if node.objgen in seen:
                        continue
                    seen.add(node.objgen)
                for k in ('/Alt', '/ActualText', '/T', '/E'):
                    if k in node:
                        parts.append(str(node[k]))
                if '/K' in node:
                    stack.append(node['/K'])
    except Exception as e:  # noqa: BLE001
        print(f'  (no tag text from {path}: {e.__class__.__name__})')
    return norm(' \n'.join(parts))


def load(path):
    if path.lower().endswith('.pdf'):
        return load_pdf(path)
    text = open(path, encoding='utf-8', errors='replace').read()
    if path.endswith('.txt') and os.path.basename(os.path.dirname(path)) == 'nvda':
        # NVDA transcript: speech lines only, utterances joined with ", " — and as logged, because a spoken page title
        # may itself contain " | " („Aplikácia | the audited app, document“); plain text (norm() would eat '<' in speech)
        say = re.compile(r'^\S+\s+say\s+(.*)$')
        lines = [m.group(1) for m in map(say.match, text.splitlines()) if m]
        joined = [x.replace(' | ', ', ') for x in lines]
        # the audit configuration reports language changes: ‹en› marks a voice switch and ↵ a line break inside one
        # utterance — findings quote the speech without the marks and with the line breaks as ", " (an earlier audit, 12. 11. 2026)
        plain = [re.sub(r'‹[\w-]+›\s*', '', x).replace(' ↵ ', ', ') for x in joined]
        return '\n'.join(lines + joined + plain)
    if path.endswith('.txt'):
        return ' '.join(text.split())
    if path.endswith('.html'):
        extra = [html.unescape(v) for v in ATTRS.findall(text)] + [js_unescape(s) for s in SCRIPT.findall(text)]
        return norm(text) + '\n' + '\n'.join(' '.join(x.split()) for x in extra)
    return norm(text)


def quotes(section, n):
    """[(quote, is_proposal)]: „…“ always; “…” as well, after the Slovak quotes are blanked out (a Slovak closing “ is
    the English opening one)."""
    sk = re.compile(r'„([^“]{%d,})“' % n)
    en = re.compile(r'“([^”“]{%d,})”' % n)
    before = lambda text, m: bool(PROPOSAL.search(text[max(0, m.start() - 40):m.start()]))
    blank = sk.sub(lambda m: ' ' * len(m.group(0)), section)       # same length, so positions stay valid
    return [(m.group(1), before(section, m)) for m in sk.finditer(section)] + \
           [(m.group(1), before(blank, m)) for m in en.finditer(blank)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--corpus', nargs='*', default=DEFAULT_CORPUS)
    ap.add_argument('--drafts', default='drafts')
    ap.add_argument('--min', type=int, default=3, help='ignore quotes shorter than this')
    a = ap.parse_args()
    files = sorted({f for g in a.corpus for f in glob.glob(g)})
    if not files:
        raise SystemExit('no corpus files — run the a11y-audit harness first or pass --corpus')
    corpus = '\n'.join(load(f) for f in files)
    missing, checked, proposals = [], 0, 0
    for path in sorted(glob.glob(os.path.join(a.drafts, '[0-9]*.md'))):
        text = open(path, encoding='utf-8').read()
        for head in SECTIONS:
            m = re.search(re.escape(head) + r'\n(.*?)(?=\n## |\Z)', text, re.S)
            if not m:
                continue
            for q, proposal in quotes(m.group(1), a.min):
                if proposal:
                    proposals += 1
                    continue
                checked += 1
                parts = [norm(p) for p in q.split('…') if norm(p)]
                # " | " in a quote may be a page title's own bar or NVDA's utterance separator: try both readings
                if not parts or not all(p in corpus or p.replace(' | ', ', ') in corpus for p in parts):
                    missing.append((os.path.basename(path), q))
    print(f'{checked} quotations checked against {len(files)} captured files ({proposals} proposed forms skipped)')
    for f, q in missing:
        print(f'  NOT FOUND  {f}: „{q}“')
    print('all quotations found' if not missing else f'{len(missing)} quotation(s) to verify by hand '
          '(on the live site, or in e-mails / documents not in the corpus)')
    sys.exit(1 if missing else 0)


if __name__ == '__main__':
    main()
