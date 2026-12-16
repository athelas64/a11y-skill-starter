// Accessibility audit harness (Playwright + Chrome: the installed one, or the portable one with --browser cft). Per page state it runs:
//   axe      axe-core, WCAG 2.0–2.2 A/AA + best practices
//   htmlcs   HTML_CodeSniffer WCAG2AA (errors)
//   ibm      IBM Equal Access WCAG_2_2 (violations + potential violations), own timeout
//   struct   landmarks, headings, names, fields + labels + autocomplete, lang, live regions, mouse-only handlers
//   dom/aria rendered DOM (for html-validate / Nu validator) and the ARIA snapshot (for quote checks)
//   target   2.5.8 target size per the spec's 24 px circle rule (desktop and 320 px)
//   hover    1.4.3 contrast in forced :hover state of every link/button/label with text
//   kbd      keyboard walk: every tab stop, pixel diff focused vs blurred (2.4.7), obscured share (2.4.11),
//            contrast of the focused state, end of walk (body / cycle / trap suspect)
//   borders  1.4.11 boundaries of text fields, selects, textareas and custom checkbox/radio indicators
//   forcedstates  state indicators (current page, checked, selected) compared in normal vs forced colours
//   spacing  1.4.12 newly clipped text after the text-spacing override
//   textzoom root font-size 200 %: clipping (informative — see references/checks.md on G142)
//   forced   full-page screenshot in forced colours (dark) for visual review
//   reflow   1.4.10 at 320 x 640 CSS px: horizontal scroll and offending elements
//   patterns heuristics engines lack (lib/patterns.js): lists, numbered steps, link/button purpose, roleless tab
//            stops, title-only names, links as buttons, aria-current, colour-only state, asterisk, passwords,
//            autocomplete, overlays, English text, skip-link target, search/sitemap, navigation inventory
//   interact scripted interactions (lib/interact.cjs, non-GET requests blocked): disclosures, Escape and focus
//            return, modal dialogs, skip link (repeated, after back-navigation), cookie banner, key listeners
//   csp      one extra load WITHOUT bypassing the site's Content-Security-Policy (all other checks bypass it):
//            securitypolicyviolation events + console CSP errors — resources the site blocks for real users
// By default navigator.webdriver stays true, so consent banners that hide from automated browsers stay hidden
// (= the page after a cookie choice); a state with {banner: true} unmasks the flag and shows the banner, and the
// cookie interaction always unmasks it. summary.botHiddenBanner names such a library when it is detected.
// Usage (through the `a11y` wrapper, which runs node from the tools dir and passes the caller's folder):
//   a11y audit.cjs <states.cjs> [--base URL] [--out reports] [--auth state.json] [--only a,b]
//        [--skip ibm,kbd,...] [--timeout 300] [--no-frames] [--interact-max 15] [--interact-skip cookie,keys]
//        [--keep-overlays] [--browser chrome|cft] [--headed] [--ua normal|headless|<string>]
//   Overlay scripts (lib/overlays.cjs) are blocked unless a state says {overlay: true}. Browser, real window and identity:
//   lib/browsers.cjs (also A11Y_BROWSER, A11Y_HEADED=1, A11Y_UA); the default identity is the user agent of a normal
//   window, never "HeadlessChrome", and every summary.json records what ran (summary.browser).
// The states module exports an array of {label, url, setup?(page, ctx), auth?:false, viewport?, wait?, banner?} or
// {base, states:[…]}. Results: <out>/<label>/*.json|png|html|yml, <out>/_summary-<states>.json.
'use strict';
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
const { AxeBuilder } = require('@axe-core/playwright');
const { PNG } = require('pngjs');

const CWD = process.env.A11Y_CWD || process.cwd();
const R = (p) => (p ? path.resolve(CWD, p) : p);
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const statesFile = R(args[0]);
const mod = require(statesFile);
const STATES = Array.isArray(mod) ? mod : mod.states;
const BASE = opt('--base', (!Array.isArray(mod) && mod.base) || process.env.A11Y_BASE);
const OUT = R(opt('--out', 'reports'));
const AUTH = R(opt('--auth', null));
const only = (opt('--only', '') || '').split(',').filter(Boolean);
const skip = new Set((opt('--skip', '') || '').split(',').filter(Boolean));
const TIMEOUT = +opt('--timeout', 300) * 1000;
const NO_FRAMES = args.includes('--no-frames');
const FIXTURES = R((!Array.isArray(mod) && mod.fixtures) || 'fixtures');
if (!BASE && STATES.some(s => !/^https?:/.test(s.url))) throw new Error('relative state URLs need --base, A11Y_BASE or {base} in the states module');

const INPAGE = fs.readFileSync(path.join(__dirname, 'lib', 'inpage.js'), 'utf8');
const PATTERNS = fs.readFileSync(path.join(__dirname, 'lib', 'patterns.js'), 'utf8');
const { interactions } = require('./lib/interact.cjs');
const OVERLAYS = require('./lib/overlays.cjs');
const KEEP_OVERLAYS = args.includes('--keep-overlays');
const INTERACT_MAX = +opt('--interact-max', 15);
const INTERACT_SKIP = new Set((opt('--interact-skip', '') || '').split(',').filter(Boolean));
const HTMLCS = require.resolve('@pa11y/html_codesniffer/build/HTMLCS.js', { paths: [path.dirname(require.resolve('pa11y/package.json'))] });
const AXE_SRC = require.resolve('axe-core/axe.min.js');
const NO_MOTION = '*,*::before,*::after{transition:none!important;animation:none!important;scroll-behavior:auto!important}';
const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);
// Secrets never reach reports/ (2026-10-24): the values of password fields (collected after every goto and before the
// DOM capture) and A11Y_SECRET_* values (audit_secrets.py run) become [password] in every text file save() writes —
// raw, JSON-escaped and HTML-escaped. Playwright's aria snapshot prints a password textbox's value in clear, and apps
// that mirror the value into the attribute put it into dom.html and every outerHTML snippet (an audited app retest,
// 22. 10. 2026: three captures held the test account's password and were redacted by hand).
const SECRETS = new Set(Object.entries(process.env).filter(([k, v]) => /^A11Y_SECRET_/.test(k) && v && v.length >= 4).map(([, v]) => v));
const secretForms = (v) => [v, JSON.stringify(v).slice(1, -1), v.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;')];
const redact = (text) => { for (const s of SECRETS) for (const f of secretForms(s)) text = text.split(f).join('[password]'); return text; };
async function collectSecrets(page) {
  for (const f of page.frames()) {
    try { (await f.evaluate(() => [...document.querySelectorAll('input[type=password]')].map(i => i.value).filter(v => v.length >= 4))).forEach(v => SECRETS.add(v)); } catch (e) { }
  }
}
const save = (dir, name, data) => fs.writeFileSync(path.join(dir, name), Buffer.isBuffer(data) ? data : redact(typeof data === 'string' ? data : JSON.stringify(data, null, 1)));
const UNMASK_WEBDRIVER = () => { try { Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false, configurable: true }); } catch (e) { } };
const withTimeout = (p, ms, what) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error(`${what} timed out after ${ms / 1000}s`)), ms))]);
const BROWSER = require('./lib/browsers.cjs');
let IDENTITY = {}, BROWSER_INFO = null;   // set at launch: context options (user agent) and what ran

async function goto(page, st) {
  await page.goto(st.url.startsWith('http') ? st.url : BASE + st.url, { waitUntil: 'load', timeout: 60000 });
  await page.waitForTimeout(st.wait || 800);
  if (st.setup) await st.setup(page, { BASE, fixtures: FIXTURES });
  await page.waitForTimeout(400);
  await collectSecrets(page);
  await page.mouse.move(2, 2);
  await page.addScriptTag({ content: INPAGE });
  await page.addScriptTag({ content: PATTERNS });
}

function pngDiff(a, b) {
  const A = PNG.sync.read(a), B = PNG.sync.read(b);
  if (A.width !== B.width || A.height !== B.height) return { changed: -1 };
  let changed = 0;
  for (let i = 0; i < A.data.length; i += 4) if (Math.abs(A.data[i] - B.data[i]) + Math.abs(A.data[i + 1] - B.data[i + 1]) + Math.abs(A.data[i + 2] - B.data[i + 2]) > 30) changed++;
  return { changed, total: A.width * A.height };
}

async function kbdWalk(page, dir, max = 160) {
  const kdir = path.join(dir, 'kbd'); fs.mkdirSync(kdir, { recursive: true });
  await page.addStyleTag({ content: NO_MOTION });
  await page.evaluate(() => { if (document.activeElement) document.activeElement.blur(); window.scrollTo(0, 0); });
  const stops = []; const seen = new Map(); let first = null;
  for (let i = 0; i < max; i++) {
    await page.keyboard.press('Tab'); await page.waitForTimeout(80);
    const info = await page.evaluate(() => {
      const el = document.activeElement;
      if (!el || el === document.body || el === document.documentElement) return null;
      const A = window.__a11y; const d = A.describe(el);
      d.focusVisible = el.matches(':focus-visible'); d.visible = A.vis(el); d.style = A.focusStyle(el); d.obscured = A.obscured(el);
      el.setAttribute('data-a11y-kbd', '1'); return d;
    });
    if (!info) { stops.push({ i, body: true }); if (stops.filter(s => s.body).length > 1 || i > 2) break; continue; }
    if (first && info.sel === first) { stops.push({ i, cycledTo: info.sel }); break; }
    if (!first) first = info.sel;
    const cnt = (seen.get(info.sel) || 0) + 1; seen.set(info.sel, cnt);
    if (cnt > 3) { stops.push({ i, trapSuspect: info.sel }); break; }
    const vp = page.viewportSize(); const pad = 12; const r = info.rect;
    const clip = { x: Math.max(0, r.x - pad), y: Math.max(0, r.y - pad) };
    clip.width = Math.max(4, Math.min(vp.width - clip.x, r.w + 2 * pad)); clip.height = Math.max(4, Math.min(vp.height - clip.y, r.h + 2 * pad));
    if (info.visible && r.w > 0 && clip.x < vp.width && clip.y < vp.height && clip.width > 4 && clip.height > 4) {
      try {
        const f = await page.screenshot({ clip });
        info.styleBlurred = await page.evaluate(() => { const el = document.querySelector('[data-a11y-kbd]'); el.blur(); return window.__a11y.focusStyle(el); });
        const u = await page.screenshot({ clip });
        await page.evaluate(() => document.querySelector('[data-a11y-kbd]').focus({ focusVisible: true, preventScroll: true }));
        await page.waitForTimeout(30);
        info.diff = pngDiff(f, u); info.shot = String(stops.length).padStart(3, '0') + '.png'; save(kdir, info.shot, f);
        if (info.diff.changed === 0) info.wrapper = await wrapperDiff(page, kdir, String(stops.length).padStart(3, '0'));
      } catch (e) { info.diff = { error: String(e).slice(0, 200) }; }
    }
    await page.evaluate(() => { const el = document.querySelector('[data-a11y-kbd]'); if (el) el.removeAttribute('data-a11y-kbd'); });
    try {
      info.focusContrast = await page.evaluate(async () => {
        const el = document.activeElement; if (!el || !window.axe) return null;
        const r = await window.axe.run(el, { runOnly: { type: 'rule', values: ['color-contrast'] }, resultTypes: ['violations'] });
        return r.violations.flatMap(v => v.nodes.map(n => n.any.map(a => a.message).join(' ')));
      });
    } catch (e) { info.focusContrast = String(e).slice(0, 120); }
    info.i = i; stops.push(info);
  }
  return stops;
}

// No change on the element itself: visually hidden inputs (sr-only radios, checkboxes, file inputs) draw their focus
// indicator on a wrapper (label, card) — or nowhere. Diff up to three visible wrappers before reporting.
async function wrapperDiff(page, kdir, base) {
  const wraps = await page.evaluate(() => {
    const el = document.querySelector('[data-a11y-kbd]'); const A = window.__a11y; const seen = new Set(); const out = [];
    const cands = [...(el.labels || []), el.closest('label')]; let p = el.parentElement;
    for (let i = 0; i < 4 && p && p !== document.body; i++) { cands.push(p); p = p.parentElement; }
    cands.filter(Boolean).forEach(w => { const r = w.getBoundingClientRect(); if (seen.has(w) || !A.vis(w) || r.width < 8 || r.height < 8 || r.width * r.height > innerWidth * innerHeight * 0.5) return;
      seen.add(w); out.push({ sel: A.sel(w), rect: { x: r.x, y: r.y, w: r.width, h: r.height } }); });
    return out.slice(0, 3);
  });
  const vp = page.viewportSize(); const res = [];
  for (const [k, w] of wraps.entries()) {
    const pad = 8; const clip = { x: Math.max(0, w.rect.x - pad), y: Math.max(0, w.rect.y - pad) };
    clip.width = Math.min(vp.width - clip.x, w.rect.w + 2 * pad); clip.height = Math.min(vp.height - clip.y, w.rect.h + 2 * pad);
    if (clip.width < 4 || clip.height < 4 || clip.x >= vp.width || clip.y >= vp.height) continue;
    try {
      const f = await page.screenshot({ clip });
      await page.evaluate(() => document.querySelector('[data-a11y-kbd]').blur());
      const u = await page.screenshot({ clip });
      await page.evaluate(() => document.querySelector('[data-a11y-kbd]').focus({ focusVisible: true, preventScroll: true })); await page.waitForTimeout(30);
      const d = pngDiff(f, u); res.push({ sel: w.sel, changed: d.changed });
      if (d.changed > 0) { const shot = `${base}-w${k}.png`; save(kdir, shot, f); res[res.length - 1].shot = shot; break; }
    } catch (e) { res.push({ sel: w.sel, error: String(e).slice(0, 120) }); }
  }
  return { tried: res, visibleOnWrapper: res.some(r => r.changed > 0) };
}

async function hoverContrast(page) {
  const client = await page.context().newCDPSession(page);
  await client.send('DOM.enable'); await client.send('CSS.enable');
  const n = await page.evaluate(() => { let k = 0; document.querySelectorAll('a[href],button,[role=button],input[type=submit],summary,label').forEach(e => { if (window.__a11y.vis(e) && e.innerText && e.innerText.trim()) e.setAttribute('data-a11y-h', k++); }); return k; });
  const { root } = await client.send('DOM.getDocument', { depth: -1 });
  const out = [];
  for (let k = 0; k < n; k++) {
    const { nodeId } = await client.send('DOM.querySelector', { nodeId: root.nodeId, selector: `[data-a11y-h="${k}"]` });
    if (!nodeId) continue;
    await client.send('CSS.forcePseudoState', { nodeId, forcedPseudoClasses: ['hover'] });
    await page.waitForTimeout(250);      // transitions (Tailwind 150–200 ms) must finish before measuring
    const r = await page.evaluate(async (k) => {
      const el = document.querySelector(`[data-a11y-h="${k}"]`);
      const res = await window.axe.run(el, { runOnly: { type: 'rule', values: ['color-contrast'] }, resultTypes: ['violations'] });
      return { el: window.__a11y.describe(el), v: res.violations.flatMap(v => v.nodes.map(n => ({ target: n.target, msg: n.any.map(a => a.message).join(' ') }))) };
    }, k);
    await client.send('CSS.forcePseudoState', { nodeId, forcedPseudoClasses: [] });
    if (r.v.length) out.push(r);
  }
  await client.detach();
  return out;
}

async function forcedStates(page) {
  const pairs = await page.evaluate(() => window.__a11y.statePairs());
  if (!pairs.length) return { pairs: [], findings: [] };
  const normal = await page.evaluate(() => window.__a11y.pairSigs());
  await page.emulateMedia({ forcedColors: 'active', colorScheme: 'dark' }); await page.waitForTimeout(300);
  const forced = await page.evaluate(() => window.__a11y.pairSigs());
  await page.emulateMedia({ forcedColors: 'none', colorScheme: 'light' });
  const findings = pairs.map(p => {
    const nDiff = normal[p.i + '-s'] !== normal[p.i + '-p'], fDiff = forced[p.i + '-s'] !== forced[p.i + '-p'];
    return { ...p, normalDiffers: nDiff, forcedDiffers: fDiff,
      verdict: !nDiff ? 'no visual state indicator in either mode' : !fDiff ? 'INDICATOR LOST in forced colours' : 'ok' };
  });
  return { pairs: findings, findings: findings.filter(f => f.verdict !== 'ok') };
}

// One load with the site's own Content-Security-Policy in force (the main context bypasses it so that the engines can
// inject their scripts). an audited site 2026-10-05: `default-src 'none'` without `media-src` blocked the only video for every
// user, while the harness played it.
async function cspCheck(browser, st, ctxOpts) {
  const ctx = await browser.newContext({ ...ctxOpts, bypassCSP: false });
  if (st.banner) await ctx.addInitScript(UNMASK_WEBDRIVER);
  await ctx.addInitScript(() => { window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push({ directive: e.effectiveDirective || e.violatedDirective, blocked: String(e.blockedURI || '').slice(0, 160), source: (e.sourceFile || '').slice(0, 120), line: e.lineNumber }), true); });
  const page = await ctx.newPage(); const consoleCsp = [];
  page.on('console', m => { const t = m.text(); if (/Content Security Policy/i.test(t)) consoleCsp.push(t.slice(0, 300)); });
  try {
    await page.goto(st.url.startsWith('http') ? st.url : BASE + st.url, { waitUntil: 'load', timeout: 60000 });
    await page.waitForTimeout(st.wait || 800);
    if (st.setup) { try { await st.setup(page, { BASE, fixtures: FIXTURES }); } catch (e) { } }
    await page.waitForTimeout(1500);
    const v = await page.evaluate(() => window.__csp || []);
    const seen = new Set(); const violations = v.filter(x => { const k = x.directive + ' ' + x.blocked; if (seen.has(k)) return false; seen.add(k); return true; });
    return { violations, console: consoleCsp.slice(0, 20) };
  } finally { await ctx.close().catch(() => {}); }
}

async function runState(browser, st) {
  const dir = path.join(OUT, st.label); fs.mkdirSync(dir, { recursive: true });
  const ctxOpts = { ...IDENTITY, viewport: st.viewport || { width: 1280, height: 900 }, bypassCSP: true, locale: st.locale || 'sk-SK', reducedMotion: 'no-preference' };
  if (AUTH && st.auth !== false) ctxOpts.storageState = AUTH;      // read-only: the harness never writes the session
  const ctx = await browser.newContext(ctxOpts);
  if (st.banner) await ctx.addInitScript(UNMASK_WEBDRIVER);
  const blocked = [];
  if (!KEEP_OVERLAYS && !st.overlay) await ctx.route(u => OVERLAYS.some(re => re.test(u.href || String(u))), r => { blocked.push(r.request().url().slice(0, 150)); return r.abort(); });
  const page = await ctx.newPage();
  const consoleMsgs = []; page.on('console', m => consoleMsgs.push(`${m.type()}: ${m.text()}`.slice(0, 300)));
  page.on('dialog', d => { consoleMsgs.push(`DIALOG ${d.type()}: ${d.message()}`); d.dismiss().catch(() => {}); });
  const S = { label: st.label, url: st.url, auth: !!(AUTH && st.auth !== false), browser: BROWSER_INFO };
  try {
    await goto(page, st); S.finalUrl = page.url();
    S.botHiddenBanner = await page.evaluate(() => { try { const cc = window.CookieConsent; if (cc && cc.getConfig && navigator.webdriver) { const c = cc.getConfig() || {}; if (c.hideFromBots !== false && !document.querySelector('#cc-main .cm')) return 'vanilla-cookieconsent (hideFromBots): banner hidden from the harness — use {banner: true}'; } } catch (e) { } return null; }) || undefined;
    if (!skip.has('axe')) {
      let b = new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice']).options({ resultTypes: ['violations', 'incomplete'] });
      if (NO_FRAMES || st.noFrames) b = b.disableFrame('iframe');
      const r = await b.analyze();
      save(dir, 'axe.json', { violations: r.violations, incomplete: r.incomplete, testEngine: r.testEngine });
      S.axe = r.violations.map(v => `${v.id}(${v.impact})x${v.nodes.length}`);
    }
    await page.addScriptTag({ path: AXE_SRC });
    if (!skip.has('htmlcs')) {
      await page.addScriptTag({ path: HTMLCS });
      const msgs = await page.evaluate(() => new Promise(res => window.HTMLCS.process('WCAG2AA', window.document, () => res(window.HTMLCS.getMessages().map(m => ({ type: m.type, code: m.code, msg: m.msg, sel: m.element && m.element.nodeType === 1 ? window.__a11y.sel(m.element) : '', snip: m.element && m.element.nodeType === 1 ? window.__a11y.snip(m.element, 200) : '' }))))));
      save(dir, 'htmlcs.json', msgs);
      S.htmlcsErrors = [...new Set(msgs.filter(m => m.type === 1).map(m => m.code.split('.').slice(3, 5).join('.')))];
    }
    if (!skip.has('ibm')) {
      try {
        const aChecker = require('accessibility-checker');
        const r = await withTimeout(aChecker.getCompliance(page, st.label), 90000, 'IBM checker');
        const res = (r.report.results || []).filter(x => ['violation', 'potentialviolation'].includes(x.level));
        save(dir, 'ibm.json', res.map(x => ({ ruleId: x.ruleId, level: x.level, message: x.message, path: x.path && x.path.dom, snippet: x.snippet })));
        S.ibm = [...new Set(res.map(x => `${x.ruleId}:${x.level === 'violation' ? 'V' : 'PV'}`))];
      } catch (e) { S.ibmError = String(e).slice(0, 200); }
    }
    save(dir, 'struct.json', await page.evaluate(() => window.__a11y.structure()));
    if (!skip.has('patterns')) { const pt = await page.evaluate(() => window.__a11y.patterns()); save(dir, 'patterns.json', pt);
      S.patterns = [...new Set(pt.filter(x => x.cls !== 'info').map(x => x.check))]; }
    await collectSecrets(page);
    save(dir, 'dom.html', await page.content());
    try { save(dir, 'aria.yml', await page.locator('body').ariaSnapshot()); } catch (e) { }
    if (!skip.has('shots')) save(dir, 'desktop.png', await page.screenshot({ fullPage: true }));
    if (!skip.has('target')) { const t = await page.evaluate(() => window.__a11y.targets()); save(dir, 'target.json', t); S.targetFails = t.filter(x => !x.pass).length; }
    if (!skip.has('borders')) { const b = await page.evaluate(() => window.__a11y.fieldBorders()); save(dir, 'borders.json', b); S.borderFails = b.filter(x => !x.pass).length; }
    if (!skip.has('forcedstates')) { const f = await forcedStates(page); save(dir, 'forced-states.json', f); S.forcedStateFindings = f.findings.map(x => `${x.kind}: ${x.verdict}`); }
    if (!skip.has('hover')) { try { const h = await hoverContrast(page); save(dir, 'hover.json', h); S.hoverContrastFails = h.length; } catch (e) { S.hoverError = String(e).slice(0, 200); } }
    if (!skip.has('kbd')) {
      await goto(page, st); await page.addScriptTag({ path: AXE_SRC });
      const k = await kbdWalk(page, dir); save(dir, 'kbd.json', k);
      const real = k.filter(s => s.sel); const last = k[k.length - 1] || {};
      S.kbd = { stops: real.length, noVisibleChange: real.filter(s => s.diff && s.diff.changed === 0 && !(s.wrapper && s.wrapper.visibleOnWrapper)).length, invisible: real.filter(s => !s.visible).length,
        obscured: real.filter(s => s.obscured && s.obscured.ratio >= 0.5).length, focusContrast: real.filter(s => Array.isArray(s.focusContrast) && s.focusContrast.length).length,
        end: last.cycledTo ? 'cycled' : last.trapSuspect ? 'TRAP?' : last.body ? 'body' : 'max' };
    }
    if (!skip.has('interact')) {
      try {
        const it = await interactions(page, { gotoFresh: () => goto(page, st), max: INTERACT_MAX, skip: INTERACT_SKIP });
        save(dir, 'interact.json', it); S.interact = [...new Set(it.candidates.filter(c => c.cls !== 'info').map(c => c.check))];
      } catch (e) { S.interactError = String(e).slice(0, 300); }
    }
    for (const [check, css, file] of [['spacing', null, 'spacing'], ['textzoom', 'html{font-size:200%!important}', 'textzoom']]) {
      if (skip.has(check)) continue;
      await goto(page, st);
      const base = await page.evaluate(() => window.__a11y.clipping());
      await page.addStyleTag({ content: css || await page.evaluate(() => window.__a11y.textSpacingCSS) }); await page.waitForTimeout(300);
      const after = await page.evaluate(() => window.__a11y.clipping()); const was = new Set(base.map(b => b.sel));
      save(dir, file + '.json', { newlyClipped: after.filter(a => !was.has(a.sel)), clippedAlready: base });
      if (!skip.has('shots')) save(dir, file + '.png', await page.screenshot({ fullPage: true }));
      S[check + 'NewClips'] = after.filter(a => !was.has(a.sel)).length;
    }
    if (!skip.has('forced')) {
      await goto(page, st); await page.emulateMedia({ forcedColors: 'active', colorScheme: 'dark' }); await page.waitForTimeout(300);
      save(dir, 'forced.png', await page.screenshot({ fullPage: true })); await page.emulateMedia({ forcedColors: 'none', colorScheme: 'light' });
    }
    if (!skip.has('reflow')) {
      await page.setViewportSize({ width: 320, height: 640 }); await goto(page, st);
      const rf = await page.evaluate(() => window.__a11y.reflow()); save(dir, 'reflow.json', rf); S.reflow320 = rf.horizontalScroll ? `HSCROLL ${rf.scrollWidth}px` : 'ok';
      const t = await page.evaluate(() => window.__a11y.targets()); save(dir, 'target-mobile.json', t); S.targetFailsMobile = t.filter(x => !x.pass).length;
      if (!skip.has('shots')) save(dir, 'mobile320.png', await page.screenshot({ fullPage: true }));
    }
    if (!skip.has('csp')) { try { const c = await cspCheck(browser, st, ctxOpts); save(dir, 'csp.json', c); S.cspViolations = c.violations.map(v => `${v.directive} ${v.blocked}`).slice(0, 10); } catch (e) { S.cspError = String(e).slice(0, 200); } }
  } catch (e) {
    S.error = String(e.stack || e).slice(0, 600);
    try { save(dir, 'error.png', await page.screenshot({ fullPage: true })); } catch (_) { }
  }
  if (blocked.length) S.overlaysBlocked = [...new Set(blocked)];
  if (st.overlay) S.overlayKept = true;
  S.console = consoleMsgs.filter(m => !/^(debug|log): /.test(m)).slice(0, 20);
  save(dir, 'summary.json', S);
  await ctx.close().catch(() => {});
  return S;
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const states = STATES.filter(s => !only.length || only.includes(s.label));
  const { browser, contextOptions, info } = await BROWSER.launch(chromium, BROWSER.browserArgs(args), { args: ['--enable-blink-features=ComputedAccessibilityInfo'] });
  IDENTITY = contextOptions; BROWSER_INFO = info;
  log('browser', info.browser, info.version, info.headed ? 'headed (real window)' : 'headless', '—', info.userAgent);
  const all = [];
  for (const st of states) {
    log('▶', st.label, st.url);
    let s;
    try { s = await withTimeout(runState(browser, st), TIMEOUT, 'state ' + st.label); }
    catch (e) { s = { label: st.label, url: st.url, error: String(e).slice(0, 300) }; save(path.join(OUT, st.label), 'summary.json', s); }
    log('  ', JSON.stringify(s).slice(0, 700)); all.push(s);
  }
  await browser.close();
  try { require('accessibility-checker').close(); } catch (e) { }
  const idx = path.join(OUT, '_summary-' + path.basename(statesFile).replace(/\.c?js$/, '') + '.json');
  let prev = []; try { prev = JSON.parse(fs.readFileSync(idx, 'utf8')); } catch (e) { }
  fs.writeFileSync(idx, redact(JSON.stringify([...prev.filter(p => !all.some(a => a.label === p.label)), ...all], null, 1)));
  log('done', all.length, 'states →', OUT);
  process.exit(0);
})();
