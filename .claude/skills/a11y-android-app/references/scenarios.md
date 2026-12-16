# Scenario catalogue — what a TalkBack run covers in an app

The planner (`agents.talkback_planner`) builds `talkback/scenario.yaml` from this catalogue, from Phase A's
evidence (screen inventory, `android_check.py` candidates, keyboard and state screenshots) and from findings that
already exist for the app (an intake list, another auditor's report — test those areas anyway). Every mandatory
component appears in the scenario, on the phone and on the tablet, unless the brief or the user narrows it; say
in REPORT.md what was not covered and why.

Actions available (driving.md): `next`, `prev`, `activate`, `touch X Y`, `back`/`home` (as `key BACK` / `key HOME`),
`launch`, `restart`, `wait S`. Coordinates for `touch` come from Phase A's trees (the centre of `bounds`) — on the
tablet in its own orientation. A scenario never pays, never sends a message to a real person, never registers an
account unless the brief says so, and signs in only with the test account.

| # | Component | Steps | Record | Criteria (WCAG numbering as in web audits; EN 301 549 clause 11 via WCAG2ICT) |
|---|---|---|---|---|
| 1 | App start and language | `restart`; `next` × the first screen | the window announcement; every fragment's `locale`; the language switcher's name and state | 2.4.2 (screen titled), 3.1.1 / 11.3.1.1, 3.1.2 |
| 2 | Swipe order of each main screen | `next` repeated to the end of the screen (stops after two silent steps) | every item in order, with its role and state; items you can see but never reach; items reached but invisible | 1.3.2, 2.4.3, 1.3.1 |
| 3 | Names, roles, states | as 2, plus `activate` on toggles, tabs, checkboxes | "Button", "Switch, On", "Selected", "Tab 2 of 4", "Expanded" … — or their absence | 4.1.2, 1.1.1 (images), 2.4.6 |
| 4 | Headings and screen structure | as 2 | which items say "Heading"; a screen with no heading | 1.3.1, 2.4.6 |
| 5 | Focus after an action | `activate` a control that opens a screen, a step, a list | where focus lands and what is announced: the new screen's start, or the old control, or the tab bar | 2.4.3, 3.2.1, 3.2.2 |
| 6 | Dialogs, bottom sheets, pickers | open one; `next` to its end and beyond; close it | focus moves into it; background unreachable while open; the close control's name; where focus returns | 2.4.3, 4.1.2, 2.1.2 |
| 7 | Forms | `touch` each field, `next` through the form; submit empty (where read-only allows) | label (once, not doubled), hint, required, password state and the show-password control, error messages announced and tied to the field | 1.3.1, 3.3.1, 3.3.2, 4.1.2, 3.3.3 |
| 8 | Typing with TalkBack | `touch` a field, `activate`, then `touch` keys of the on-screen keyboard (TalkBack's default "lift to type" should type on lift — **not verified yet**; try one key first) | what TalkBack echoes per character and per word | 4.1.2; functional |
| 9 | Tabs and bottom navigation | `touch` the tab bar, `next` along it, `activate` another tab | "Tab, 2 of 4, selected"; focus after switching | 4.1.2, 1.3.1, 2.4.3 |
| 10 | Live announcements | trigger what the app reports by itself: loading, success, toast, snackbar; **offline**: `do: offline` on a screen that loads data, then `next`/`activate` something that needs the server, then `do: online` | the speech between steps ("late" lines) and whether it was spoken at all; for offline also: is there a message at all (none = a functional bug, house rule 2026-10-10), its close control, whether it disappears before it can be read, whether reconnecting is announced | 4.1.3, 2.2.1; functional |
| 11 | Long lists and scrolling | `next` past the visible area | does the list scroll with the focus; repeated or skipped items | 1.3.2, 2.4.3 |
| 12 | Content in a WebView (terms, payment pages, help) | open it, `next` through the first part | readable, headings, language, a way back | 1.3.1, 3.1.1, 2.4.3 |
| 13 | Sign-in hand-off | the sign-in route the brief allows (the test account on the device) | the account chooser announced; focus back in the app; the signed-in screen's start | 2.4.3, 3.2.2, 4.1.2 |
| 14 | Orientation and size with TalkBack | the tablet in both orientations (when the app allows); font scale 2.0 on one main screen | items still reachable in order; truncated texts announced in full | 1.3.4, 1.4.4, 1.3.2 |
| 15 | Time limits | any countdown (ticket validity, a reservation, a session) | warning announced; a way to extend | 2.2.1 |

## Re-test (`round: retest`)

Only the items a verifier marked *wrong step* or *missing information* and that matter for a finding: each with
`reason` (the first run's transcript file and line), exact steps from a known start (`start: restart`), the expected
evidence and a stop condition. One re-test per audit; the lock is `talkback/state.json`.
