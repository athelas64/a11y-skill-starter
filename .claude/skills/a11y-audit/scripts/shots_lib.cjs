// Helpers for evidence screenshots. Write a per-audit spec file (see the example at the bottom) and run it with
//   a11y <your-spec>.cjs [key ...]            A11Y_PUBLIC=1 → output to shots-public/ with redaction (A11Y_REDACT)
//        [--browser chrome|cft] [--headed] [--ua normal|headless|<string>]   (lib/browsers.cjs; env A11Y_BROWSER, …)
// Conventions that worked: one folder per finding key (shots/<key>/), files numbered "1-<what>.png", the offending
// element marked at capture time (mark), crops framed around the element with context (shotAround), full
// viewport when the point is the page state (e.g. focus behind an overlay). Check every image afterwards with a
// contact sheet (sheet.cjs) before publishing.
//
// The marker is a two-colour ring (inner white, outer black) drawn as an overlay, not a style on the element.
// The marker must itself be visible (1.4.11 asks 3 : 1 of graphics that carry meaning), and no single colour
// manages that on every background: the earlier red #d00000 outline fell to about 1.3 : 1 on a blue panel. With
// two colours, for ANY background luminance the better of the two keeps at least
//   min over L of max(contrast(c1, L), contrast(c2, L))
// — 4.58 : 1 for white + black, the highest any pair can reach (red + white only guarantees 2.4 : 1, red + black
// 1.9 : 1). A11Y_MARK_COLORS="inner,outer" overrides the pair; a pair below 3 : 1 is refused. The overlay leaves
// the element's own outline / box-shadow (focus rings!) untouched and follows fixed-position panels.
'use strict';
const fs = require('fs');
const path = require('path');

const MARK = 'a11y-mark';
const RING = 'a11y-mark-ring';
const RING_PX = 3;            // width of each colour band
const GAP_PX = 2;             // space between the element and the inner band
const CWD = process.env.A11Y_CWD || process.cwd();
const COLORS = (process.env.A11Y_MARK_COLORS || '#ffffff,#000000').split(',').map(s => s.trim());

function luminance(hex) {
  let h = hex.replace('#', '');
  if (h.length === 3) h = h.split('').map(c => c + c).join('');
  return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255)
    .map(c => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
    .reduce((s, c, i) => s + c * [0.2126, 0.7152, 0.0722][i], 0);
}

// lowest contrast the better of the two colours can have against any background
function guaranteedContrast(a, b) {
  const la = luminance(a), lb = luminance(b);
  const cr = (x, y) => (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  let worst = Infinity;
  for (let i = 0; i <= 2000; i++) { const L = i / 2000; worst = Math.min(worst, Math.max(cr(la, L), cr(lb, L))); }
  return worst;
}

const FLOOR = guaranteedContrast(COLORS[0], COLORS[1]);
if (FLOOR < 3) throw new Error(`marker colours ${COLORS.join(' + ')} guarantee only ${FLOOR.toFixed(2)} : 1 on some backgrounds — use a pair with at least 3 : 1 (white + black: 4.58)`);

// mark the element(s) matching selector; the rings are drawn by syncMarks (also called by shotAround)
async function mark(page, selector, all = false) {
  const n = await page.evaluate(({ selector, all, MARK }) => {
    const els = all ? [...document.querySelectorAll(selector)] : [document.querySelector(selector)].filter(Boolean);
    els.forEach(e => e.setAttribute(MARK, ''));
    return els.length;
  }, { selector, all, MARK });
  await syncMarks(page);
  return n;
}

// (re)draw one ring per marked element at its current position — call it right before any page.screenshot()
// you take yourself, after scrolling or after the layout changed
async function syncMarks(page) {
  return page.evaluate(({ MARK, RING, COLORS, RING_PX, GAP_PX }) => {
    document.querySelectorAll('.' + RING).forEach(r => r.remove());
    const inFixed = (e) => { for (let x = e; x && x !== document.documentElement; x = x.parentElement) if (getComputedStyle(x).position === 'fixed') return true; return false; };
    let n = 0;
    document.querySelectorAll('[' + MARK + ']').forEach(e => {
      const r = e.getBoundingClientRect();
      if (!r.width && !r.height) return;
      const fixed = inFixed(e), d = GAP_PX + RING_PX, radius = parseFloat(getComputedStyle(e).borderTopLeftRadius) || 0;
      const ring = document.createElement('div');
      ring.className = RING; ring.setAttribute('aria-hidden', 'true');
      const css = {
        position: fixed ? 'fixed' : 'absolute', left: `${r.left - d + (fixed ? 0 : scrollX)}px`, top: `${r.top - d + (fixed ? 0 : scrollY)}px`,
        width: `${r.width + 2 * d}px`, height: `${r.height + 2 * d}px`, 'box-sizing': 'border-box', margin: '0', padding: '0',
        border: `${RING_PX}px solid ${COLORS[0]}`, outline: `${RING_PX}px solid ${COLORS[1]}`, 'outline-offset': '0',
        'border-radius': radius ? `${radius + d}px` : '0', background: 'transparent', 'z-index': '2147483647', 'pointer-events': 'none',
      };
      for (const [k, v] of Object.entries(css)) ring.style.setProperty(k, v, 'important');
      document.documentElement.appendChild(ring); n++;
    });
    return n;
  }, { MARK, RING, COLORS, RING_PX, GAP_PX });
}

async function unmark(page) {
  return page.evaluate(({ MARK, RING }) => {
    document.querySelectorAll('.' + RING).forEach(r => r.remove());
    document.querySelectorAll('[' + MARK + ']').forEach(e => e.removeAttribute(MARK));
  }, { MARK, RING });
}

// screenshot clipped around all elements matching selector, scrolled into view first (the mouse and the clip only
// reach what is inside the viewport — an off-screen element silently produces a wrong or empty shot)
async function shotAround(page, file, selector, pad = 40, extra = {}) {
  const box = async () => page.evaluate((s) => {
    const rs = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect());
    return rs.length ? { x: Math.min(...rs.map(r => r.left)), y: Math.min(...rs.map(r => r.top)), r: Math.max(...rs.map(r => r.right)), b: Math.max(...rs.map(r => r.bottom)) } : null;
  }, selector);
  const first = await box();
  if (!first) throw new Error('no element for ' + selector);
  await page.evaluate((s) => document.querySelector(s).scrollIntoView({ block: 'center' }), selector);
  await page.waitForTimeout(200);
  await syncMarks(page);
  const r = await box(); const vp = page.viewportSize();
  const x = Math.max(0, r.x - pad), y = Math.max(0, r.y - pad);
  await page.screenshot({ path: file, clip: { x, y, width: Math.min(vp.width - x, r.r - r.x + 2 * pad + (extra.w || 0)), height: Math.min(vp.height - y, r.b - r.y + 2 * pad + (extra.h || 0)) } });
}

async function tabTo(page, re, max = 80) {
  for (let i = 0; i < max; i++) {
    await page.keyboard.press('Tab');
    if (re.test(await page.evaluate(() => (document.activeElement && document.activeElement.computedName) || ''))) return true;
  }
  return false;
}

// Run a spec: { key: async (page, dir) => {...}, ... }. options: { base, auth, anonKeys: [...] }
async function runSpecs(specs, { auth, anonKeys = [] } = {}) {
  const { chromium } = require('playwright');
  const { browserArgs, launch } = require('./lib/browsers.cjs');
  const B = browserArgs();                     // --browser, --headed, --ua (or A11Y_BROWSER, A11Y_HEADED, A11Y_UA)
  const only = B.rest;
  const root = path.resolve(CWD, process.env.A11Y_PUBLIC ? 'shots-public' : 'shots');
  const redact = process.env.A11Y_PUBLIC ? fs.readFileSync(path.join(__dirname, 'lib', 'redact.js'), 'utf8') : null;
  const { browser, contextOptions } = await launch(chromium, B, { args: ['--enable-blink-features=ComputedAccessibilityInfo'] });
  for (const [key, fn] of Object.entries(specs)) {
    if (only.length && !only.includes(key)) continue;
    const dir = path.join(root, key); fs.mkdirSync(dir, { recursive: true });
    const ctx = await browser.newContext({ ...contextOptions, viewport: { width: 1280, height: 900 }, locale: 'sk-SK', ...(auth && !anonKeys.includes(key) ? { storageState: path.resolve(CWD, auth) } : {}) });
    if (redact) await ctx.addInitScript({ content: `window.__A11Y_REDACT=${JSON.stringify(process.env.A11Y_REDACT || '')};` + redact });
    const page = await ctx.newPage(); page.on('dialog', d => d.dismiss().catch(() => {}));
    try { await fn(page, dir); console.log('ok  ', key, fs.readdirSync(dir).join(', ')); } catch (e) { console.log('FAIL', key, String(e).split('\n')[0].slice(0, 200)); }
    await ctx.close();
  }
  await browser.close();
}

module.exports = { mark, syncMarks, unmark, shotAround, tabTo, runSpecs, guaranteedContrast, MARK, COLORS };

/* Example spec (save in the audit folder as scripts/shots.cjs):
const { mark, syncMarks, shotAround, runSpecs } = require('<project>/.claude/skills/a11y-audit/scripts/shots_lib.cjs');
const BASE = 'https://example.sk';
runSpecs({
  'recipient-labels': async (p, d) => {
    await p.goto(BASE + '/bundles/123'); await p.waitForTimeout(800);
    await mark(p, '#recipient_email'); await mark(p, '#recipient_mobile_phone');
    await shotAround(p, `${d}/1-formular-adresata.png`, '#recipient_email, #recipient_mobile_phone', 70, { w: 120 });
  },
  'mobile-menu': async (p, d) => {                 // own screenshot call: redraw the rings first
    await p.setViewportSize({ width: 390, height: 844 });
    await p.goto(BASE + '/about'); await p.locator('header button').first().click(); await p.waitForTimeout(500);
    await mark(p, 'header button'); await syncMarks(p);
    await p.screenshot({ path: `${d}/1-ponuka.png`, clip: { x: 0, y: 0, width: 390, height: 520 } });
  },
}, { auth: 'C:/Users/me/.cache/a11y-audit/auth/state.json', anonKeys: [] });
*/
