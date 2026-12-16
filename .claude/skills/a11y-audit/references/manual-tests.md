# Interaction, e-mail, PDF and embed tests — patterns that found real defects

Script these with Playwright (launch with `--enable-blink-features=ComputedAccessibilityInfo` so
`element.computedName` / `computedRole` are available — the names a screen reader gets). The project's
`interact.cjs` from an earlier audit
is a complete worked example.

## Focus and state

- **Focus after partial updates** (Turbo frames, AJAX wizards, dialogs): Tab to the control, press Enter, wait,
  read `document.activeElement`. `BODY` after a step = focus lost (2.4.3); also check that the new content is
  announced and that `document.title` changes per step (2.4.2).
- **Disclosures and menus:** `aria-expanded` present and toggling; does the accessible name change instead
  ("Zobraziť"/"Skryť") — house interpretation pending; does Escape close it and return focus; does it stay open
  when focus leaves.
- **Buttons that disable themselves** (copy-to-clipboard, submit-once): a disabled focused button drops focus to
  `BODY`; the feedback text inside it is not announced (4.1.3, 2.4.3).
- **Radio groups / card choices:** `closest('fieldset,[role=radiogroup]')` with a legend/name; `label for=` that
  points to an existing id; duplicate ids on grouped checkboxes.
- **Drag-only interactions:** grep the front-end code for `pointerdown|mousedown|dragstart` without `keydown`
  handlers on the same component (2.1.1, 2.5.7). Prove it in the browser: the element is focusable but keys do
  nothing. Note whether a default path exists (severity).

## Errors, notifications, timing

- Submit invalid data; for **server-side** errors bypass native validation (e.g. set `type="text"` on an email
  input) and check: message text in the page language, association (`aria-describedby`, `aria-invalid`), focus
  moved to the field or a summary (3.3.1, 3.3.3, 4.1.2). Hard-coded English prefixes ("Failed to submit:") and
  untranslated model attribute names are common in Rails apps.
- Toasts: role/aria-live, and how long they stay — wait for detachment and time it (2.2.1); pause on hover/focus
  does not help screen-reader or magnifier users.
- Browser-native validation bubbles are in the browser's UI language — not a site defect.

## Language

- `<html lang>` per locale; parts in another language (`English` in a language switcher needs `lang="en"`);
  missing-translation markers leaking into `alt`/names (Rails `translation_missing` spans); English month names in
  dates.

## HTML e-mails

Get the real mail (HEY CLI: `hey search`, `hey thread read <topic> --html`; HEY wraps the original body
HTML-escaped twice inside a `data-trix-attachment` JSON attribute — decode with `html.unescape` + `json.loads`
then unescape again, not with sed). The client strips `<head>`, so judge `lang`, `<title>` and styles from the
mailer templates in the repo; render body + the layout's CSS locally for screenshots and contrast. Typical issues:
no `lang`/`title`, light grey labels (`#9CA3AF`), white text on mid-green status circles. Classify under EN 301 549
chapter 10 (non-web documents): title form `10.x.x.x (English clause name - STN EN 301 549) …`.

## Published PDFs — tags first

Before anything else: `python <a11y-nvda>/scripts/pdf_gate.py <file.pdf> …` (or `pdfcheck.py`). An untagged PDF (no
`/StructTreeRoot`, `/MarkInfo /Marked` not true, no marked content) is an automatic failure — 1.3.1 plus what the
document check finds (1.3.2, 3.1.1 …), severity high — and is never handed to the NVDA scenario (house rule
2026-10-06). Acrobat's „Prepare document for screen reader“ repair does not count in the vendor's favour. Tagged PDFs
continue with veraPDF, `pdfcheck.py` and, if the brief enables NVDA, a screen-reader pass (a11y-nvda).

## PDFs the product generates

Run `python <skill>/scripts/verapdf.py <input.pdf> <output.pdf>` first: veraPDF reports the PDF/UA-1 failure conditions a
machine can decide (untagged content 7.1-3, fonts 7.21, form widgets outside a Form tag 7.18.4, missing /TU 7.18.1 …).
A rule that fails on the output but not on the tagged input is caused by the product. Meaning — reading order, alt
text quality — still needs a human (PAC 2024's screen-reader preview, NVDA); PAC has no command line.

Never test with an untagged input. Make a tagged one (`a11y tagged_pdf.cjs in.pdf`), push it through the product
(stamp, merge, add signature fields, convert), download the output and compare with `python pdfcheck.py in.pdf
out.pdf`: StructTreeRoot and /Lang kept? New content tagged or marked `/Artifact` (content streams with `BT … Tj`
outside `BDC/EMC`)? Form fields with `/TU` and a `/StructParent`? Watch for page-size-dependent server bugs
(Chrome A4 = 595.92 pt) — normalise the MediaBox with pikepdf when needed.

## Embedded widgets / SDKs

Build a minimal host page (local HTTP server) that loads the SDK the way integrators do; test both inline and popup
modes: `iframe` title; popup is a real modal (`role=dialog`/`<dialog>`, name, focus moved in, trapped, returned on
close); Escape works while focus is **inside** the iframe (key events do not bubble out of frames); the close
button has a real name (not "×"); the page inside the frame has `lang` and an `<h1>`.

## Contrast themes

Forced-colours emulation (`page.emulateMedia({ forcedColors: 'active', colorScheme: 'dark' })`) renders with a
system palette in Chromium. The harness compares state indicators automatically; also look at the full-page
screenshot for icons, focus rings and boundaries that vanish.
