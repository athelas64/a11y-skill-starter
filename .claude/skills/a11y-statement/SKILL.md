---
name: a11y-statement
description: >-
  Check a website's or app's accessibility statement (vyhlásenie o prístupnosti) under the WAD or the EAA: is it
  linked from every page, does it follow the prescribed model (Commission Implementing Decision (EU) 2018/1523, the
  MIRRI template for Slovakia), was it reviewed within the last 12 months, are the feedback mechanism and the
  enforcement procedure there — and, after an audit, do its claims (compliance status, listed non-accessible
  content) match the verified findings; also draft a statement in the template's form from the verified findings.
  Use whenever the user asks about an accessibility statement, prístupnosť
  vyhlásenie, conformance statement, EAA accessibility information, or when the a11y-audit skill's brief has
  statement.check on (a11y-audit always calls this skill then).
---

# a11y-statement — check an accessibility statement

> **For any agent (Claude Code, Antigravity CLI and others).** Paths start at the project folder; `S` and `<skill>` stand
> for this skill's folder in `.claude/skills/`. Where a step names a sub-agent or a model (Opus, Sonnet, Fable) and your
> tool has none, do the step yourself, in the same order. "Ask the user" and "wait for the go" always mean: stop and wait
> for an answer.

Templates (Markdown, with source and download date) are in `references/templates/`: the EU model 2018/1523 in
sk/cs/en/de, the MIRRI WAD template (sk) and the Nordic EAA template (en, guidance only — under the EAA the form is
not prescribed). Read the template of the regime before judging a statement. The Slovak EAA enforcement body is
Slovenská obchodná inšpekcia; the WAD enforcement contact in the MIRRI template is the ministry.

**On claude.ai** the skill folder is copied into the code-execution sandbox: `<skill>` is that folder and
`python3` runs the script (standard library only). `check` fetches the site, so it needs network access from
the sandbox; when the site cannot be reached, ask the user for the statement's URL to read with web fetch, or
for the saved HTML, and judge the parts against the template by hand. `claims` needs an audit's drafts, which
exist only where a11y-audit ran.

## 1. At the start of an audit

```
python <skill>/scripts/statement.py check <site URL> [--statement URL|FILE] [--regime WAD|EAA] [--pages 8] --json statement.json
```

- **Presence** — a link on the home page and on sampled internal pages (2018/1523 recital 4 asks for every page).
  Static HTML only: when a site renders its footer with JavaScript, find the statement in the browser and pass
  `--statement`. A saved copy (HTML or Markdown) works as `--statement` too, with `-` as the site when only the
  statement is to be read (the operator's statements saved on 21. 10. 2026 and the draft of 23. 10. 2026 were
  stripped of tags by hand before this existed).
- **Parts** — WAD: title, scope, compliance status, legal reference, non-accessible content (unless fully
  compliant), preparation date and method, last review, feedback and contact, enforcement procedure. EAA: the
  Annex V information — how the service meets the requirements, known limitations, contact, the market
  surveillance authority, a date.
- **Date** — the last review (or the newest date) must be within 12 months (2018/1523 recital 3: "at least once a
  year").
- Also: the statement page itself is a page of the site — include it in the harness states.

Classes: under the WAD missing parts and an outdated statement are `failure`; under the EAA (no prescribed form) they
are `best-practice`; a statement that cannot be found is `failure` (WAD) / `other-legal` (EAA). Sites outside both
directives (volunteer audits) report everything as `best-practice`.

## 2. After the findings are verified

```
python <skill>/scripts/statement.py claims statement.json --drafts drafts --md notes/statement-claims.md
```

Compares the claimed status and the criteria named under „Neprístupný obsah“ with the verified failures: full
compliance claimed despite failures, failures the statement does not list, listed items the audit did not find
(verify whether they were fixed). Before write-up `--reports reports` uses the engines' failures instead — then only
"not listed" is meaningful. Write the result as findings (statement lacks …, claims full compliance while …) and,
if asked, draft a corrected „Neprístupný obsah“ section — or a whole statement (the 23. 10. 2026 note below) — in the
template's wording, saved as `out/statement-<date>.md` in the audit folder: that is the file the final review reads.

## 3. Final review

Statement results are part of the audit's output: a11y-review's `final_review.py prepare` picks up
`notes/statement-claims.md`, `statement.json` and drafted `out/statement-*.md`, and the final reviewer (brief
`agents.final_review`, default fable) checks them with the findings. A standalone statement check ends the same way —
run `final_review.py prepare --channels statement` in its folder. A drafted statement goes through this review
**before** it is published (on 23. 10. 2026 it ran after publishing and found an overclaim).

## Check by hand

- Do the listed items exist at all, and do the claimed exemptions apply? (An exemption for files „published before
  23. 9. 2018“ does not cover a file from this year.)
- When one statement covers several objects (a website and its apps), give each its own status line.
- Mobile apps need a version and a release date; leave a placeholder when you do not know them.
- Slovak statements number the criteria as WCAG 2.1, because zákon 95/2019 Z. z. points to EN 301 549 V3.2.1. Say so
  in one line before the list, and describe each item in plain words.
- The enforcement e-mail is standard@mirri.gov.sk; the 2019 template still shows the old domain.
- Every sentence of a draft traces to a verified finding. Examples taken from an older statement are marked
  unverified.
