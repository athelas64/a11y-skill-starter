// Scenario files → harness states. A scenario is one state reached by steps, written as data instead of code:
//   scenarios/<name>.json  {"base": "https://…", "states": [ {
//       "label": "contract-anon-actions", "url": "/contracts/new", "auth": false, "viewport": {"width": 390, "height": 844},
//       "wait": 800, "steps": [
//         {"upload": "input[type=file]", "file": "zmluva-test.pdf"},          // relative to fixtures/
//         {"check": {"label": "Súhlasím s"}},  {"click": {"role": "button", "name": "Nahrať a pokračovať"}},
//         {"waitFor": "url", "pattern": "/contracts/"},  {"fill": "#recipient_email", "value": "a@example.com"},
//         {"select": {"label": "Stav"}, "value": "Podpísané"},  {"press": "Escape"},  {"wait": 500}
//       ] } ] }
// Targets: a CSS selector string, or {"role", "name"} / {"label"} / {"text"} (Playwright locators; name/text match
// as substrings). Usage — the harness takes this module as its states file:
//   a11y audit.cjs <skill>/scripts/scenarios_states.cjs [--auth …]      (reads ./scenarios/*.json, or A11Y_SCENARIOS)
// Applications with their own test data (e.g. one audited app's __tests__/testCases/*Input.ts) need an adapter
// that writes these JSON files — planned per project.
'use strict';
const fs = require('fs');
const path = require('path');

const CWD = process.env.A11Y_CWD || process.cwd();
const DIR = path.resolve(CWD, process.env.A11Y_SCENARIOS || 'scenarios');

function locate(page, t) {
  if (typeof t === 'string') return page.locator(t).first();
  if (t.role) return page.getByRole(t.role, t.name ? { name: t.name, exact: !!t.exact } : {}).first();
  if (t.label) return page.getByLabel(t.label, { exact: !!t.exact }).first();
  if (t.text) return page.getByText(t.text, { exact: !!t.exact }).first();
  throw new Error('unknown target ' + JSON.stringify(t));
}

async function run(page, steps, ctx) {
  for (const s of steps || []) {
    if (s.goto) await page.goto(s.goto.startsWith('http') ? s.goto : ctx.BASE + s.goto, { waitUntil: 'load' });
    else if (s.click) await locate(page, s.click).click();
    else if (s.fill) await locate(page, s.fill).fill(String(s.value ?? ''));
    else if (s.select) await locate(page, s.select).selectOption({ label: String(s.value) }).catch(() => locate(page, s.select).selectOption(String(s.value)));
    else if (s.check) await locate(page, s.check).check({ force: true });
    else if (s.uncheck) await locate(page, s.uncheck).uncheck({ force: true });
    else if (s.upload) await locate(page, s.upload).setInputFiles(path.resolve(ctx.fixtures, s.file));
    else if (s.press) await page.keyboard.press(s.press);
    else if (s.focus) await locate(page, s.focus).focus();
    else if (s.waitFor === 'url') await page.waitForURL(new RegExp(s.pattern), { timeout: s.timeout || 30000 });
    else if (s.waitFor) await locate(page, s.waitFor).waitFor({ timeout: s.timeout || 30000 });
    else if (s.wait) await page.waitForTimeout(s.wait);
    else throw new Error('unknown step ' + JSON.stringify(s));
    await page.waitForTimeout(s.after || 250);
  }
}

const files = fs.existsSync(DIR) ? fs.readdirSync(DIR).filter(f => f.endsWith('.json')).sort() : [];
if (!files.length) throw new Error(`no scenario files in ${DIR}`);
let base = null;
const states = [];
for (const f of files) {
  const doc = JSON.parse(fs.readFileSync(path.join(DIR, f), 'utf8'));
  base = base || doc.base;
  for (const st of doc.states || []) {
    const { steps, ...rest } = st;
    states.push({ ...rest, label: st.label || `${path.basename(f, '.json')}-${states.length + 1}`, url: st.url || '/', scenario: f,
      setup: steps && steps.length ? (page, ctx) => run(page, steps, ctx) : undefined });
  }
}
module.exports = { base, states };
