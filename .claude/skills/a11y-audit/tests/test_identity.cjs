// Identity test for lib/browsers.cjs: serves a page on localhost that echoes the request headers, opens it with each
// --ua mode and checks what the site sees — the User-Agent header, navigator.userAgent and the client-hint brands
// (Sec-CH-UA, navigator.userAgentData). `normal` must never say "Headless", `headless` must when the browser runs
// headless, and a custom string must arrive verbatim. Why: an audited app refused HeadlessChrome (2026-10-07).
//   cd <skill> && a11y tests/test_identity.cjs [--browser cft] [--headed]
'use strict';
const http = require('http');
const { chromium } = require('playwright');
const { browserArgs, launch } = require('../scripts/lib/browsers.cjs');

const srv = http.createServer((req, res) => {
  res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'accept-ch': 'Sec-CH-UA-Full-Version-List' });
  res.end(`<!doctype html><html lang="en"><title>identity</title><script>window.__h=${JSON.stringify(req.headers)}</script>`);
});

const CUSTOM = 'Mozilla/5.0 (a11y-audit identity test)';
let pass = 0, fail = 0;
const check = (ok, what) => { console.log(`  ${ok ? 'ok  ' : 'FAIL'} ${what}`); ok ? pass++ : fail++; };

srv.listen(0, '127.0.0.1', async () => {
  const url = `http://127.0.0.1:${srv.address().port}/`;
  const base = browserArgs();
  try {
    for (const ua of ['normal', 'headless', CUSTOM]) {
      const { browser, contextOptions, info } = await launch(chromium, { ...base, ua });
      const ctx = await browser.newContext(contextOptions);
      const page = await ctx.newPage();
      await page.goto(url);
      const seen = await page.evaluate(async () => ({
        header: window.__h['user-agent'], chUa: window.__h['sec-ch-ua'] || '', nav: navigator.userAgent,
        brands: navigator.userAgentData ? navigator.userAgentData.brands.map(b => b.brand).join(', ') : '',
      }));
      console.log(`\n--ua ${ua === CUSTOM ? 'custom' : ua}  (${info.browser} ${info.version}, ${info.headed ? 'headed' : 'headless'})`);
      console.log(`  header ${seen.header}\n  sec-ch-ua ${seen.chUa || '—'}\n  brands ${seen.brands || '—'}`);
      const headless = /Headless/i;
      if (ua === 'normal') {
        check(!headless.test(seen.header) && !headless.test(seen.nav), 'User-Agent header and navigator.userAgent without "Headless"');
        check(!headless.test(seen.chUa) && !headless.test(seen.brands), 'client hints without "Headless"');
        check(info.userAgent === seen.header, 'info.userAgent is what the site received');
      } else if (ua === 'headless') {
        if (base.headed) check(!headless.test(seen.header), 'a headed browser has no headless identity to keep');
        else check(headless.test(seen.header), 'the old HeadlessChrome identity is kept');
      } else {
        check(seen.header === CUSTOM && seen.nav === CUSTOM, 'a custom user agent arrives verbatim');
      }
      await browser.close();
    }
  } catch (e) { console.log('ERROR', e.message); fail++; }
  srv.close();
  console.log(`\n${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
});
