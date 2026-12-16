---
# AUDIT.md — the brief for one accessibility audit. The a11y-audit skill reads this block before it does anything;
# fields left empty are asked for once, the rest is honoured without asking. Check it with:
#   python .claude/skills/a11y-audit/scripts/audit_config.py check
# Never put passwords here: secrets live in the password store of your system (keyring), see login.

id:                      # short slug, e.g. my-audit (names the secrets and caches of this audit)
title:                   # human name, e.g. My audit

object: web              # web | documents | email | mobile (apps: the mobile block below)   (planned: software)
                         # — selects the tool profile

input:
  url:                   # start URL of the site / app
  repo:                  # optional: owner/name on GitHub or a local path — enables the coverage map and code checks
  local_path:            # optional: folder with documents to test (object: documents)
  environment: dev       # dev | staging | production
  read_only:             # true = never submit anything that creates data or sends mail (default: true on production)

mobile:                  # object: mobile — an app on Android emulators, tested by the a11y-android-app skill.
                         # Leave app and devices empty for an intake brief (someone else's report, no testing of ours)
  platform: android      # android | ios (planned: VoiceOver needs a Mac — another computer, results shared via
                         # the shared drive or Basecamp)
  app:                   # package name, e.g. com.example.app — you install it from Play on every device
  store_url:             # optional: the Play Store page
  devices: []            # the devices YOU create and start before the audit (the skill never creates or starts one):
                         #   - {name: Medium_Phone, form: phone, orientation: portrait, language: sk}
                         #   - {name: Medium_Tablet, form: tablet, orientation: [landscape, portrait], language: en}
                         # name = AVD name (adb emu avd name) or `serial:` of a physical device; form = phone | tablet;
                         # scripts accept `phone` / `tablet` for the device of that form
  states: [font-scale-2.0, dark, orientation, high-contrast-text]   # device settings tested in Phase A (TalkBack off):
                         # font-scale-1.3, font-scale-2.0, bold-text, high-contrast-text, dark, inversion, orientation,
                         # animations-off — the app is restarted after each change, the baseline restored at the end
  talkback:              # Phase B: TalkBack runs (planner → driver → verifier, one re-test); Phase A always runs
    enabled: true
    wait_for_go: true    # false = this brief is your go in advance; runs drive the emulators only, not your desktop —
                         # but do not touch an emulator window while a run is on
    speech_rate: 300     # TalkBack speech rate set by the setup (100 = normal); faster runs, less speech cut off
    scenario: talkback/scenario.yaml   # written by the planner (a11y-android-app assets/scenario.template.yaml)

legal: [WAD]             # WAD | EAA, plus national acts, e.g. [WAD, SK-95/2019, SK-78/2020] or [EAA, SK-EAA];
                         # [none] = voluntary audit outside both directives (statement issues → best-practice)
standard:
  wcag: "2.2"
  level: AA              # A | AA | AAA
  aaa_best_practice: default   # default = 2.4.9, 2.4.10, 2.4.13, 3.3.6, 2.2.6, 2.3.3 reported as best-practice
                               # recommendations; none; or an explicit list
  en301549: "3.2.1"      # all clauses that apply to the object and the legal regime (catalogue in the skill)

statement:
  check: true            # accessibility statement: presence, template, date, and (after the audit) claims vs reality
  regime: auto           # auto (from legal) | WAD | EAA
  url:                   # optional: where the statement is, if not linked from every page

language: sk             # language of the findings and reports: sk | cs | en | de

output: [markdown]       # any of: basecamp, github, markdown, docx, template:<path to your template>
publish_classes:         # which finding classes each channel gets: failure, best-practice, functional, other-legal
                         # (spelling findings are `functional`; [] = the channel is not used)
  basecamp: [failure, best-practice, functional]
  github: [failure, best-practice, functional]
  report: [failure, best-practice, functional, other-legal]

basecamp:                # when output includes basecamp
  project:               # Basecamp project id or URL (…/projects/<id>)
  todoset:               # to-do set id or URL (…/todosets/<id>)
  list_name: Úvodný audit
  groups: []             # e.g. [Celé sídlo, Prihlásenie a registrácia, …]
  list_notes:            # optional: Markdown file in this folder shown under the metadata table (default list-notes.md)
  metadata:              # rows of the list description table as [header, value] pairs; {{KEY}} is taken from fill.
                         # Needed before create_todos.py setup. Rows used so far: Webové sídlo, URL, Typ, Druh auditu,
                         # Spôsob testovania, Operačný systém, Prehliadač, Asistenčné technológie, Aplikovaný štandard,
                         # Legislatívny rámec, Stav, Dátum začiatku, Predpokladaný dátum ukončenia — write only what
                         # was really done; dates as 2.10.2026. e.g.  - [URL, "[https://…](https://…)"]
  fill: {}               # values for {{PLACEHOLDERS}} in metadata and list_notes, e.g. LEGAL, BROWSERS, AT, END
github:                  # when output includes github
  repo:                  # owner/name
  parent:                # optional parent issue number (findings become its sub-issues)
  label: accessibility
  title_prefix: "(Claude) "
  strip_prefix:          # optional: old title prefix removed from existing issues, e.g. "Accessibility: "
  footer:                # optional: small print under every issue body
  profile:               # optional: browser profile for image uploads (default ~/.cache/a11y-audit/gh-profile)

finding_ids:             # finding IDs, the fixed severity codes and the footer (a11y-review references/finding-id.md)
  project:               # project code in audits/_projects/projects.yaml, e.g. SHP; empty = no IDs
  target:                # this audit's target code in that project, e.g. WAP (web app) — registered there first
  cycle: R0              # R0 = initial audit; a retest names its own (R1, R2 …), registered in projects.yaml first
  embed: none            # how the IDs reach the client — agree it with them first:
                         #   none        = kept in the drafts and the audit folder's ledger only
                         #   description = footer at the end of each finding (an edit; no notification)
                         #   comment     = one comment per finding (Basecamp notifies every subscriber)
                         # GitHub issues get the footer in the body whenever embed is not none

nvda:                    # screen-reader runs are the a11y-nvda skill (planner → driver → verifier, one re-test)
  enabled: false         # opt-in; unattended runs still wait for an explicit go in the session
  mode: unattended       # paired | unattended
  wait_for_go: true      # false = this brief is your go in advance: unattended runs (and the one re-test) start
                         # without asking — for audits that run while you are away; keep the desktop unlocked
  browsers: [chrome, firefox]   # first = primary, runs every scenario; the second only where the planner states a
                               # benefit (a11y-nvda scenarios.md → Second browser) — house rule 12. 11. 2026
  engine: espeak         # NVDA synth for audits (eSpeak NG: language switching, high rate); a11y-nvda nvda_config.py check
  rate: 60
  scenario: nvda/scenario.yaml   # written by the planner after the harness (a11y-nvda assets/scenario.template.yaml)

agents:                  # models for sub-agents — used without asking; the skill asks only for a missing role
  nvda_planner: fable    # plans the NVDA scenario from the audit's evidence and verifies the transcripts
  nvda_driver: sonnet    # drives NVDA and returns a line-numbered checklist (the NVDA report names the model used)
  nvda_retest: opus      # the single re-test (escalation): agent nvda-retest-driver, Opus at medium effort
  talkback_planner: fable  # object mobile: plans the TalkBack scenario from Phase A and verifies the transcripts
  talkback_driver: sonnet  # runs the scenario on the emulators, returns a line-numbered checklist
  talkback_retest: opus    # the single TalkBack re-test (escalation)
  explorer: haiku        # broad read-only searches (repo, templates)
  tools: haiku           # scripted tool runs (link checker, crawls)
  writer: opus           # finding texts and reports
  final_review: fable    # final review of the published findings (last step of every audit)

login:
  method: none           # none | magic-link | password | manual (you sign in once in a window the skill opens)
  account:               # e-mail / user name of the test account (not secret)
  secrets: {}            # name: keyring:<service>/<name> or env:<VARIABLE>, e.g. password: keyring:a11y/my-audit/password
mail:
  provider: none         # hey | imap | none — how the skill reads e-mails the product sends (magic links, notifications)
  address:

scenarios: scenarios/    # optional folder of scenario files (*.json / *.md): states, flows, test data
redact:                  # optional regex of personal data to blur in public screenshots (default: the login account)

extras:
  spelling: false        # spelling, grammar, style and terminology consistency (not WCAG; reported as functional)
  ia_gaps: true          # information architecture: navigation that differs between sections, missing items
  broken_links:          # links.py; false = off, true = tier 2 with the defaults below
    tier: 2              # each tier includes the ones below it:
                         #   1 = links to the audited site and its domain, in-page anchors (most important), and
                         #       everything the page displays wherever it is hosted (S3, CloudFront, YouTube …):
                         #       images, video, audio, caption tracks, iframes — a frame's content (a social feed) is
                         #       never followed
                         #   2 = + every link a user can click, external ones too
                         #   3 = + URLs written out in the text
                         # missing media and broken documents (PDF, DOC/DOCX, RTF, ODT, XLS/XLSX, PPT/PPTX …) are
                         # severity high
    same_tld: false      # true = check only links under the site's top-level domain (e.g. .sk); others are counted;
                         # media are checked wherever they come from
    own_domains: []      # what tier 1 counts as the own site; empty = the domain of input.url (novy.example.sk →
                         # example.sk; each ministry under gov.sk is its own site). Narrow: [obec.priklad-obce.sk]; widen:
                         # [example.sk, example-cdn.sk]
    max_pages: 150       # budget — the crawl stays on the site's host and honours robots.txt
    max_minutes: 30      # the check stops here and keeps what it has (tier 1 first)
    variants: 5          # at most this many URLs per path pattern: filter variants (/list?…) and ids (/item/123)
  search_sitemap: true   # functional search on large sites (50+ pages), sitemap present and current (2.4.5 + house rule)
  overlays: true         # detect accessibility overlays; report as bad practice and test with the overlay blocked
  skills: []             # further skills to call during the audit, e.g. [easy-to-read]
---

# Instructions for this audit

Write here, in your own words, what the brief above cannot say: priorities, areas to skip, flows that need care,
people to notify, deadlines, what the client already knows. The skill reads this text as part of the brief.
