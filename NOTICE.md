# Third-party material

The licence of this project (CC BY-NC 4.0) covers only the author's own work. The material below keeps its own terms. All
paths start at `.claude/skills/`.

| Material | Where | Terms |
|---|---|---|
| NVDA User Guide and Commands Quick Reference, English and Slovak, converted to Markdown, with the key list and index made from them. © NVDA contributors | `a11y-nvda/references/nvda/` | GNU General Public License 2 or later: `a11y-nvda/references/nvda/COPYING.md`. Source: <https://github.com/nvaccess/nvda> |
| EU directives 2016/2102 (WAD) and 2019/882 (EAA), Commission Implementing Decision 2018/1523. © European Union | `a11y-audit/references/legal/eu-*`, `a11y-statement/references/templates/eu-*` | Reuse allowed with the source named (Commission Decision 2011/833/EU). Source: <https://eur-lex.europa.eu/>. Only the Official Journal is authentic |
| Slovak acts 95/2019, 78/2020 and 351/2022 Z. z. | `a11y-audit/references/legal/sk-*` | Legal texts are not protected by copyright (§ 5 of act 185/2015 Z. z.). Source: <https://www.slov-lex.sk/> |
| Model accessibility statement of MIRRI SR | `a11y-statement/references/templates/mirri-*` | Published by the Ministry of Investments, Regional Development and Informatization of the Slovak Republic for public bodies: <https://mirri.gov.sk/> |
| Numbers and titles of the clauses of ETSI EN 301 549 V3.2.1. © ETSI, CEN, CENELEC 2021 | `a11y-audit/references/en301549-v3.2.1.json` | A list for finding your way in the standard. The standard itself is not here: ETSI does not allow copies. [Read it at ETSI](https://www.etsi.org/deliver/etsi_en/301500_301599/301549/03.02.01_60/en_301549v030201p.pdf), free of charge |
| Slovak names of the WCAG criteria, from the [candidate Slovak translation of WCAG 2.1](https://s3.eu-central-1.amazonaws.com/w3c-wcag-2.1-sk/index.html) (MIRRI SR and Comenius University) | `a11y-review/scripts/gh_bodies.py` | W3C Document License. Not an official W3C translation |
| Accessibility statement template of the Nordic Accessibility Community Group | `a11y-statement/references/templates/nordic-eaa-en.md` | MIT: `nordic-eaa-LICENSE.txt` in the same folder |

## W3C

`.claude/skills/a11y-check/references/wcag.json` contains the names of the WCAG 2.2 success criteria and the titles of the
common failures. The program `update-wcag.mjs` selects them from W3C's file; their wording is not changed.

This software or document includes material copied from or derived from Web Content Accessibility Guidelines (WCAG) 2.2
and Techniques for WCAG 2.2, <https://www.w3.org/WAI/WCAG22/wcag.json>. Copyright © 2026 World Wide Web Consortium.
<https://www.w3.org/copyright/software-license-2023/>

W3C states two licences for this material: the WCAG techniques pages link to the Software and Document License (full text
below), and the source repository <https://github.com/w3c/wcag> names the
[Document License](https://www.w3.org/copyright/document-license-2023/). Both allow this use with the notice above.

W3C does not endorse this project. The Software and Document License:

> This work is being provided by the copyright holders under the following license.
>
> **License**
>
> By obtaining and/or copying this work, you (the licensee) agree that you have read, understood, and will comply with the
> following terms and conditions.
>
> Permission to copy, modify, and distribute this work, with or without modification, for any purpose and without fee or
> royalty is hereby granted, provided that you include the following on ALL copies of the work or portions thereof,
> including modifications:
>
> - The full text of this NOTICE in a location viewable to users of the redistributed or derivative work.
> - Any pre-existing intellectual property disclaimers, notices, or terms and conditions. If none exist, the W3C software
>   and document short notice should be included.
> - Notice of any changes or modifications, through a copyright statement on the new code or document such as "This
>   software or document includes material copied from or derived from [title and URI of the W3C document]. Copyright ©
>   [$year-of-document] World Wide Web Consortium. https://www.w3.org/copyright/software-license-2023/"
>
> **Disclaimers**
>
> THIS WORK IS PROVIDED "AS IS," AND COPYRIGHT HOLDERS MAKE NO REPRESENTATIONS OR WARRANTIES, EXPRESS OR IMPLIED,
> INCLUDING BUT NOT LIMITED TO, WARRANTIES OF MERCHANTABILITY OR FITNESS FOR ANY PARTICULAR PURPOSE OR THAT THE USE OF THE
> SOFTWARE OR DOCUMENT WILL NOT INFRINGE ANY THIRD PARTY PATENTS, COPYRIGHTS, TRADEMARKS OR OTHER RIGHTS.
>
> COPYRIGHT HOLDERS WILL NOT BE LIABLE FOR ANY DIRECT, INDIRECT, SPECIAL OR CONSEQUENTIAL DAMAGES ARISING OUT OF ANY USE OF
> THE SOFTWARE OR DOCUMENT.
>
> The name and trademarks of copyright holders may NOT be used in advertising or publicity pertaining to the work without
> specific, written prior permission. Title to copyright in this work will at all times remain with copyright holders.

## Installed by npm, not included here

- [Playwright](https://github.com/microsoft/playwright), Apache License 2.0
- [axe-core](https://github.com/dequelabs/axe-core) and [@axe-core/playwright](https://github.com/dequelabs/axe-core-npm),
  Mozilla Public License 2.0
