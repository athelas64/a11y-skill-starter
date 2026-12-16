// Exploration helper: open a URL (optionally with a saved session), run steps, print the ARIA snapshot and save a
// screenshot to reports/_explore/. Use it to map flows before writing states and to look at a page as a screen
// reader gets it (roles, names, states).
//   a11y explore.cjs <url> [step ...] [--browser chrome|cft] [--headed] [--ua normal|headless|<string>]
//   env: A11Y_BASE (for relative URLs), A11Y_AUTH (storageState file); browser flags and their env: lib/browsers.cjs
// steps: click:<text> | clickrole:<role>:<name> | css:<selector> | fill:<label>=<value> | fillcss:<selector>::<value>
//        | file:<path> | press:<key> | wait:<ms> | goto:<url> | shot:<name>
// The session file is only READ unless A11Y_SAVE_AUTH=1 (e.g. right after a login flow) — an anonymous run must
// never overwrite a saved login (that happened once and silently logged the whole audit out).
'use strict';
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
const { browserArgs, launch } = require('./lib/browsers.cjs');

const CWD = process.env.A11Y_CWD || process.cwd();
const BASE = process.env.A11Y_BASE || '';
const STATE = process.env.A11Y_AUTH ? path.resolve(CWD, process.env.A11Y_AUTH) : null;   // ANON=1 ignores it
const OUT = path.resolve(CWD, 'reports', '_explore');
fs.mkdirSync(OUT, { recursive: true });

(async () => {
  const B = browserArgs();
  const [url, ...steps] = B.rest;
  const { browser, contextOptions } = await launch(chromium, B, { args: ['--enable-blink-features=ComputedAccessibilityInfo'] });
  const ctx = await browser.newContext({ ...contextOptions, viewport: { width: 1280, height: 900 }, locale: 'sk-SK', ...(STATE && !process.env.ANON ? { storageState: STATE } : {}) });
  const page = await ctx.newPage();
  page.on('dialog', d => { console.log('DIALOG:', d.type(), d.message()); d.accept(); });
  await page.goto(url.startsWith('http') ? url : BASE + url, { waitUntil: 'load' });
  await page.waitForTimeout(800);
  for (const s of steps) {
    const [k, ...rest] = s.split(':'); const v = rest.join(':');
    if (k === 'click') await page.getByText(v, { exact: false }).first().click();
    else if (k === 'clickrole') { const [role, ...n] = v.split(':'); await page.getByRole(role, { name: n.join(':') }).first().click(); }
    else if (k === 'css') await page.locator(v).first().click();
    else if (k === 'fill') { const [lab, val] = v.split('='); await page.getByLabel(lab).first().fill(val); }
    else if (k === 'fillcss') { const i = v.lastIndexOf('::'); await page.locator(v.slice(0, i)).first().fill(v.slice(i + 2)); }
    else if (k === 'file') await page.setInputFiles('input[type=file]', v.split(','));
    else if (k === 'press') await page.keyboard.press(v);
    else if (k === 'wait') await page.waitForTimeout(+v);
    else if (k === 'goto') await page.goto(v.startsWith('http') ? v : BASE + v, { waitUntil: 'load' });
    else if (k === 'shot') await page.screenshot({ path: path.join(OUT, v + '.png'), fullPage: true });
    await page.waitForTimeout(700);
  }
  console.log('URL:', page.url(), '| TITLE:', await page.title());
  // the aria snapshot prints a filled password field's value in clear (2026-10-24): mask password values and A11Y_SECRET_* values
  const secrets = new Set(Object.entries(process.env).filter(([k, v]) => /^A11Y_SECRET_/.test(k) && v && v.length >= 4).map(([, v]) => v));
  for (const f of page.frames()) { try { (await f.evaluate(() => [...document.querySelectorAll('input[type=password]')].map(i => i.value).filter(v => v.length >= 4))).forEach(v => secrets.add(v)); } catch (e) { } }
  console.log([...secrets].reduce((t, s) => t.split(s).join('[password]'), await page.locator('body').ariaSnapshot()));
  await page.screenshot({ path: path.join(OUT, 'last.png'), fullPage: true });
  if (STATE && process.env.A11Y_SAVE_AUTH === '1') await ctx.storageState({ path: STATE });
  await browser.close();
})();
