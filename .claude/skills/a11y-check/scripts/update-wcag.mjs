// Downloads WCAG 2.2 from W3C and keeps what the report needs: the A and AA criteria and their common failures.
//   npm run update-wcag
import fs from 'node:fs';

const SOURCE = 'https://www.w3.org/WAI/WCAG22/wcag.json';
const response = await fetch(SOURCE);
if (!response.ok) throw new Error(`${SOURCE} answered ${response.status}`);
const data = await response.json();

const criteria = {};
const failures = {};
for (const sc of data.principles.flatMap((p) => p.guidelines).flatMap((g) => g.successcriteria)) {
  if (!sc.versions.includes('2.2') || !['A', 'AA'].includes(sc.level)) continue;
  const ids = [];
  const collect = (item) => {
    if (/^F\d+$/.test(item.id ?? '')) { ids.push(item.id); failures[item.id] = item.title.replace(/<[^>]+>/g, ''); }
    [...(item.techniques ?? []), ...(item.groups ?? [])].forEach(collect);
  };
  (sc.techniques?.failure ?? []).forEach(collect);
  criteria[sc.num] = { name: sc.handle, level: sc.level, understanding: `https://www.w3.org/WAI/WCAG22/Understanding/${sc.id}.html`, failures: [...new Set(ids)] };
}

const year = new Date().getFullYear();
const result = {
  notice: `The names of the criteria and failures are copied from Web Content Accessibility Guidelines (WCAG) 2.2 and Techniques for WCAG 2.2, ${SOURCE}. Copyright © ${year} World Wide Web Consortium. https://www.w3.org/copyright/software-license-2023/`,
  downloaded: new Date().toISOString().slice(0, 10),
  failureUrl: 'https://www.w3.org/WAI/WCAG22/Techniques/failures/',
  criteria,
  failures,
};
fs.writeFileSync(new URL('../references/wcag.json', import.meta.url), JSON.stringify(result, null, 1) + '\n');
console.log(`${Object.keys(criteria).length} criteria, ${Object.keys(failures).length} failures saved.`);
