# -*- coding: utf-8 -*-
"""Shared verification of what Basecamp stored versus what was sent.

Basecamp stores rich text from `api put/post` faithfully, but it normalises a few things on the way in:
  * links get target="_blank" rel="noreferrer" (bare URLs and e-mail addresses also get class="autolinked"
    and are turned into <a href="mailto:…">),
  * whitespace inside list items is reflowed,
  * freshly attached <bc-attachment> elements are rewritten (sgid kept, attributes added).
A byte comparison therefore raises false alarms (seen 2026-10-03 on an earlier audit), while the
content is intact. `same_content` compares what a reader gets: the visible text, every link target that was
sent, and the number of attachments.
"""
import html as _html
import re

ATT = re.compile(r'<bc-attachment\b.*?</bc-attachment>', re.S)
INLINE = re.compile(r'</?(?:a|em|strong|code|span|b|i|u)\b[^>]*>')
TAG = re.compile(r'<[^>]+>')
HREF = re.compile(r'href="([^"]+)"')


FOOTER = re.compile(r'(?:<p dir="auto"><br></p>\s*)?<p dir="auto">Finding-ID: (?:(?!</p>).)*</p>', re.S)


def footer_of(desc):
    """The finding-ID footer of a stored description (references/finding-id.md § 6) as spacer + paragraph, or ''.
    Every rewrite of a published finding carries it over, as it carries over the screenshots."""
    m = FOOTER.search(desc or '')
    if not m:
        return ''
    p = m.group(0)
    return '<p dir="auto"><br></p>' + p[p.index('<p dir="auto">Finding-ID:'):]


def without_footer(desc):
    """The description without its finding-ID footer — what a parser of the finding's own text should read."""
    return FOOTER.sub('', desc or '').rstrip()


def text_of(html):
    """Visible text: attachments reduced to a marker, inline tags removed without spacing (autolinking adds
    <a> around words), block tags turned into spaces, entities decoded, whitespace collapsed."""
    t = ATT.sub(' [ATT] ', html or '')
    t = INLINE.sub('', t)
    t = TAG.sub(' ', t)
    return ' '.join(_html.unescape(t).split())


def links_kept(sent, stored):
    want = set(HREF.findall(ATT.sub('', sent or '')))
    have = set(HREF.findall(ATT.sub('', stored or '')))
    return want <= have


def same_content(sent, stored, attachments_stored=None):
    """True when the stored rich text carries the same visible text, all sent links and (if given) the same
    number of attachments as the sent HTML."""
    ok = text_of(sent) == text_of(stored) and links_kept(sent, stored)
    if attachments_stored is not None:
        ok = ok and attachments_stored == (sent or '').count('<bc-attachment')
    return ok


def explain(sent, stored):
    """Short human-readable reason why same_content failed (first differing position of the visible text)."""
    a, b = text_of(sent), text_of(stored)
    if a != b:
        i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
        return f'text differs at {i}: sent …{a[max(0, i - 40):i + 60]}… stored …{b[max(0, i - 40):i + 60]}…'
    missing = set(HREF.findall(ATT.sub('', sent))) - set(HREF.findall(ATT.sub('', stored)))
    return f'links missing: {sorted(missing)[:5]}' if missing else 'attachment count differs'


if __name__ == '__main__':  # self-test with the normalisations observed on 2026-10-02/03
    sent = ('<p dir="auto">Účet jan@example.com a <a href="https://x.sk/">odkaz</a> „adresat@example.com“</p>'
            '<ul dir="auto"><li value="1"><a href="https://g.com/1">#1</a> text — <em>platí</em></li></ul>'
            '<bc-attachment sgid="abc"></bc-attachment>')
    stored = ('<p dir="auto">Účet <a target="_blank" rel="noreferrer" class="autolinked" data-behavior="truncate" '
              'href="mailto:jan@example.com">jan@example.com</a> a <a href="https://x.sk/" target="_blank" '
              'rel="noreferrer">odkaz</a> „<a href="mailto:adresat@example.com">adresat@example.com</a>“</p>'
              '<ul dir="auto"><li value="1">\n<a href="https://g.com/1" target="_blank" rel="noreferrer">#1</a> text — \n'
              '<em>platí</em>\n</li></ul><bc-attachment sgid="abc" dir="auto" content-type="image/png"></bc-attachment>')
    assert same_content(sent, stored, 1), explain(sent, stored)
    assert not same_content(sent, stored.replace('platí', 'neplatí'), 1)
    assert not same_content(sent, stored, 2)
    foot = '<p dir="auto">Finding-ID: SHP-WEB-261005-X01<br>Search: SEV2 CLF WEB R0 OGX</p>'
    assert footer_of(sent + '<p dir="auto"><br></p>' + foot) == '<p dir="auto"><br></p>' + foot
    assert footer_of(sent + foot) == '<p dir="auto"><br></p>' + foot and footer_of(sent) == ''
    assert without_footer(sent + '<p dir="auto"><br></p>' + foot) == sent
    print('bcverify self-test OK')
