// Autofill probe (WCAG 1.3.5 Identify Input Purpose, EN 9.1.3.5): fills every form of a state with
// the fictitious persona (assets/persona.json) through Chrome's own autofill (DevTools Autofill domain) and records,
// per field, what Chrome took it for and HOW: `autocompleteAttribute` (the page declared the purpose) or
// `autofillInferred` (Chrome guessed from name/label — the purpose is not programmatically determined).
//   a11y autofill.cjs <states.cjs> [--base URL] [--auth state.json] [--only a,b] [--browser chrome|cft] [--headed] [--ua …] [--out reports]
//                     [--serve <dir>]   (serves a local folder as https://fixtures.test/ — for tests and saved pages)
// Same states files as audit.cjs. Needs http(s) — Chrome does not autofill file:// pages, and card fields only on https
// once it recognises the form as a card form (a Slovak „Číslo karty“ without cc-number was not recognised). Nothing is submitted: every
// non-GET request is aborted, and values stay in the page. Results: <out>/_autofill.json and a table on stdout.
// Candidates (judge each — 1.3.5 applies only to fields that collect information ABOUT THE USER, with a purpose from
// WCAG section 7; a recipient's e-mail or a search box is not one):
//   inferred  Chrome recognised personal data but the field has no purpose token
//   off       autocomplete="off" on a field Chrome recognised as personal data (Chrome fills it anyway; other agents
//             and assistive technology get no purpose)
//   ignored   the field has a purpose token, yet Chrome guessed (on plain http Chrome disables card autofill and
//             takes cc-name for a name — re-run on https before reporting)
//   unfilled  a field with a purpose token that Chrome did not fill (no persona value for it, card field on http,
//             or a broken form structure)
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
const { browserArgs, launch } = require('./lib/browsers.cjs');
let IDENTITY = {};                         // context options from lib/browsers.cjs (the user agent of a normal window)
const P = require('../assets/persona.json');

const CWD = process.env.A11Y_CWD || process.cwd();
const R = (p) => (p ? path.resolve(CWD, p) : p);
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const mod = require(R(args[0]));
const STATES = Array.isArray(mod) ? mod : mod.states;
const SERVE = R(opt('--serve', null));
const BASE = opt('--base', (!Array.isArray(mod) && mod.base) || process.env.A11Y_BASE || (SERVE && 'https://fixtures.test/'));
const OUT = R(opt('--out', 'reports'));
const AUTH = R(opt('--auth', null));
const only = (opt('--only', '') || '').split(',').filter(Boolean);
const FIXTURES = R((!Array.isArray(mod) && mod.fixtures) || 'fixtures');

const ADDRESS = [['NAME_FULL', P.name], ['NAME_FIRST', P['given-name']], ['NAME_LAST', P['family-name']], ['EMAIL_ADDRESS', P.email],
  ['PHONE_HOME_WHOLE_NUMBER', P.tel], ['COMPANY_NAME', P.organization], ['ADDRESS_HOME_STREET_ADDRESS', P['street-address']],
  ['ADDRESS_HOME_LINE1', P['street-address']], ['ADDRESS_HOME_CITY', P['address-level2']], ['ADDRESS_HOME_ZIP', P['postal-code']],
  ['ADDRESS_HOME_COUNTRY', P.country]].map(([name, value]) => ({ name, value }));
const CARD = { number: P['cc-number'], name: P['cc-name'], expiryMonth: P['cc-exp-month'], expiryYear: P['cc-exp-year'], cvc: P['cc-csc'] };
// card fills fire no event; they are recognised by the values (exp may be written 12/2030, 12/30, 12 or 2030)
const CARD_VALUES = new Set([P['cc-number'], P['cc-name'], P['cc-csc'], P['cc-exp-month'], P['cc-exp-year'],
  `${P['cc-exp-month']}/${P['cc-exp-year']}`, `${P['cc-exp-month']}/${P['cc-exp-year'].slice(2)}`, `${P['cc-exp-month']} / ${P['cc-exp-year'].slice(2)}`]);
// purpose tokens of WCAG 2.2 section 7 (Input Purposes for User Interface Components)
const TOKENS = new Set(('name honorific-prefix given-name additional-name family-name honorific-suffix nickname username new-password '
  + 'current-password organization-title organization street-address address-line1 address-line2 address-line3 address-level4 '
  + 'address-level3 address-level2 address-level1 country country-name postal-code cc-name cc-given-name cc-additional-name '
  + 'cc-family-name cc-number cc-exp cc-exp-month cc-exp-year cc-csc cc-type transaction-currency transaction-amount language bday '
  + 'bday-day bday-month bday-year sex url photo tel tel-country-code tel-national tel-area-code tel-local tel-local-prefix '
  + 'tel-local-suffix tel-extension email impp one-time-code').split(' '));

// fields Chrome can fill: visible, editable, not buttons/checkboxes/files
const FIELDS = `[...document.querySelectorAll('input, select, textarea')].filter(e => {
  const t = (e.type || '').toLowerCase();
  if (['hidden','submit','button','reset','image','checkbox','radio','file','range','color'].includes(t) || e.disabled || e.readOnly) return false;
  const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
})`;

async function runState(browser, st) {
  const ctxOpts = { ...IDENTITY, viewport: st.viewport || { width: 1280, height: 900 }, locale: st.locale || 'sk-SK' };
  if (AUTH && st.auth !== false) ctxOpts.storageState = AUTH;      // read-only
  const ctx = await browser.newContext(ctxOpts);
  await ctx.route('**/*', r => (r.request().method() === 'GET' ? r.fallback() : r.abort()));
  if (SERVE) await ctx.route('https://fixtures.test/**', r => {
    const f = path.join(SERVE, decodeURIComponent(new URL(r.request().url()).pathname));
    return f.startsWith(SERVE) && fs.existsSync(f) ? r.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: fs.readFileSync(f) }) : r.fulfill({ status: 404, body: '' });
  });
  const page = await ctx.newPage();
  page.on('dialog', d => d.dismiss().catch(() => {}));
  const res = { label: st.label, url: st.url, fields: [], errors: [] };
  try {
    await page.goto(st.url.startsWith('http') ? st.url : BASE + st.url, { waitUntil: 'load', timeout: 60000 });
    await page.waitForTimeout(st.wait || 800);
    if (st.setup) await st.setup(page, { BASE, fixtures: FIXTURES });
    await page.waitForTimeout(1200);                                   // Chrome parses forms asynchronously after load
    const cdp = await ctx.newCDPSession(page);
    const filled = new Map();
    // the event lists every field of the filled form; only those with a value were filled
    cdp.on('Autofill.addressFormFilled', e => e.filledFields.filter(f => f.value !== '' && f.autofillType).forEach(f => filled.set(f.fieldId, f)));
    await cdp.send('Autofill.enable').catch(() => {});
    await cdp.send('DOM.getDocument', { depth: 0 });
    const list = await page.evaluateHandle(`${FIELDS}`);
    const n = await list.evaluate(a => a.length);
    for (let i = 0; i < n; i++) {
      const el = await list.evaluateHandle((a, i) => a[i], i);
      if (await el.evaluate(e => e.value !== '' && e.tagName !== 'SELECT')) continue;     // already filled by an earlier trigger
      const { result } = await cdp.send('Runtime.evaluate', { expression: `(${FIELDS})[${i}]` });   // CDP needs its own handle
      const { node } = await cdp.send('DOM.describeNode', { objectId: result.objectId });
      await el.evaluate(e => e.focus()).catch(() => {});
      const cardish = await el.evaluate(e => /^cc-/.test((e.getAttribute('autocomplete') || '').trim()) || /card|kart|cvc|cvv/i.test(e.name + ' ' + e.id));
      for (const params of cardish ? [{ card: CARD }, { address: { fields: ADDRESS } }] : [{ address: { fields: ADDRESS } }, { card: CARD }]) {
        try { await cdp.send('Autofill.trigger', { fieldId: node.backendNodeId, ...params }); break; } catch (e) { if (!/not found/i.test(e.message)) res.errors.push(e.message.slice(0, 120)); }
      }
      await page.waitForTimeout(300);
    }
    await page.waitForTimeout(500);
    const byId = [...filled.values()];
    res.fields = await list.evaluate((a) => a.map((e, i) => {
      const lab = (e.labels && e.labels[0] ? e.labels[0].innerText : '') || e.getAttribute('aria-label') || e.placeholder || '';
      return { i, tag: e.tagName.toLowerCase(), type: e.type || '', id: e.id, name: e.name, label: lab.replace(/\s+/g, ' ').trim().slice(0, 60),
        autocomplete: e.getAttribute('autocomplete'), value: e.tagName === 'SELECT' ? '' : e.value, form: e.form ? (e.form.id || e.form.getAttribute('action') || 'form') : null };
    }));
    for (const f of res.fields) {
      const c = byId.find(x => (x.id && x.id === f.id) || (!x.id && x.name && x.name === f.name));
      f.chrome = c ? c.autofillType : null; f.strategy = c ? c.fillingStrategy : null;
      const ac = (f.autocomplete || '').trim().toLowerCase();
      const token = ac.split(/\s+/).find(t => TOKENS.has(t));
      if (!c && CARD_VALUES.has(f.value)) { f.chrome = 'Credit card'; f.strategy = 'card (Chrome reports no strategy for cards)'; }
      f.candidate = c && c.fillingStrategy === 'autofillInferred' ? (ac === 'off' ? 'off' : token ? 'ignored' : 'inferred')
        : f.chrome === 'Credit card' ? (token ? null : 'inferred')
        : (!c && token && f.value === '' ? 'unfilled' : null);
      delete f.value;
    }
  } catch (e) { res.errors.push(e.message.slice(0, 200)); }
  await ctx.close();
  return res;
}

(async () => {
  if (!BASE && STATES.some(s => !/^https?:/.test(s.url))) throw new Error('relative state URLs need --base, A11Y_BASE or {base}');
  const { browser, contextOptions } = await launch(chromium, browserArgs(args));
  IDENTITY = contextOptions;
  const all = [];
  for (const st of STATES.filter(s => !only.length || only.includes(s.label))) {
    const r = await runState(browser, st); all.push(r);
    console.log(`\n== ${r.label}  ${r.url}${r.errors.length ? '  ERR ' + r.errors.join('; ') : ''}`);
    for (const f of r.fields) {
      console.log(`  ${f.candidate ? '!' + f.candidate.padEnd(8) : ' '.repeat(9)} ${(f.label || f.name || f.id || f.tag).padEnd(30)} autocomplete=${f.autocomplete ?? '—'}  chrome=${f.chrome || '—'} (${f.strategy || 'not filled'})`);
    }
  }
  await browser.close();
  fs.mkdirSync(OUT, { recursive: true });
  fs.writeFileSync(path.join(OUT, '_autofill.json'), JSON.stringify(all, null, 1));
  const cand = all.flatMap(r => r.fields.filter(f => f.candidate).map(f => `${r.label}: ${f.label || f.name} (${f.candidate}, ${f.chrome || f.autocomplete})`));
  console.log(`\n${cand.length} candidate(s) for 1.3.5 → ${path.join(OUT, '_autofill.json')}`);
})();
