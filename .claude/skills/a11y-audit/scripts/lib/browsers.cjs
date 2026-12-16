// Browser selection and identity for the harness, the probes and the evidence screenshots. The launchers take
//   --browser chrome | cft   chrome = the installed Google Chrome (default); cft = the portable Chrome for Testing in
//                            <skill>/tools/browsers (setup_browsers.sh) — one fixed version for the whole audit
//   --headed                 a real, visible browser window instead of headless
//   --ua normal | headless | "<user agent>"   the identity the browser sends; default normal
// or the same through the environment (A11Y_BROWSER, A11Y_HEADED=1, A11Y_UA), which also reaches the scripts other
// scripts start (the fixture suite, per-audit specs and probes).
// Identity: headless Chrome sends "HeadlessChrome/<version>" as its user agent, and some sites refuse it. an audited app
// (2026-10-07): its sign-in server answered 403 and its API refused the request, so the harness saw two
// "Spojenie so serverom zlyhalo" alerts instead of the app. `normal` gives a headless run the user agent the same
// browser sends in a window (HeadlessChrome → Chrome, nothing else); `headless` keeps the old one. navigator.webdriver
// stays true in every mode (audit.cjs unmasks it only for {banner: true}). A headed run is the real browser — use it
// when the brief asks for it, and whenever a site still behaves differently headless.
// The browser's own interface language is Slovak like the persona and the portable Firefox (A11Y_UI_LANG overrides):
// a headed Chrome with an English interface offered Google Translate on every Slovak page (an audited app, 2026-10-07) —
// Playwright's --disable-features=Translate no longer stops it in Chrome 154, and the translate.enabled preference
// cannot be set on a Playwright launch. Pages in other languages still get the offer; it is browser UI, missing from
// page screenshots and harmless, unless someone clicks it — a translated page is a different page for every check.
// The portable Firefox is driven through Puppeteer (WebDriver BiDi; checked 2026-10-07 with Firefox 157 in a window):
// Playwright drives only its own patched Firefox builds, so the harness and the Playwright tools are Chromium-only.
const fs = require('fs');
const path = require('path');
const ROOT = path.join(__dirname, '..', '..', 'tools', 'browsers');
const CFT = path.join(ROOT, 'chrome', 'chrome-win64', 'chrome.exe');
const FIREFOX = [path.join(ROOT, 'firefox', 'core', 'firefox.exe'), path.join(ROOT, 'firefox', 'firefox.exe')].find(p => fs.existsSync(p)) || null;

function launchOptions(kind, extra = {}) {
  if (kind === 'cft') {
    if (!fs.existsSync(CFT)) throw new Error(`portable Chrome not found at ${CFT} — run: bash scripts/setup_browsers.sh chrome`);
    return { executablePath: CFT, ...extra };
  }
  return { channel: 'chrome', ...extra };
}

// Reads --browser, --headed and --ua (environment as fallback); `rest` = the other arguments, in order.
function browserArgs(argv = process.argv.slice(2)) {
  const o = {}, rest = [];
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--browser' || argv[i] === '--ua') o[argv[i].slice(2)] = argv[++i];
    else if (argv[i] === '--headed') o.headed = true;
    else rest.push(argv[i]);
  }
  const kind = o.browser || process.env.A11Y_BROWSER || 'chrome';
  if (!['chrome', 'cft'].includes(kind)) throw new Error(`--browser ${kind}: the Playwright tools drive chrome or cft; the portable Firefox goes through Puppeteer (lib/browsers.cjs)`);
  return { kind, headed: !!o.headed || process.env.A11Y_HEADED === '1', ua: o.ua || process.env.A11Y_UA || 'normal', rest };
}

// Launches the browser the arguments name. Spread `contextOptions` into every newContext() so that the identity
// applies to every page; `info` (browser, version, headed, the user agent sent) goes into the results.
async function launch(chromium, b, extra = {}) {
  const args = [...(extra.args || []), `--lang=${process.env.A11Y_UI_LANG || 'sk'}`];
  const browser = await chromium.launch(launchOptions(b.kind, { ...extra, args, headless: !b.headed }));
  const cdp = await browser.newBrowserCDPSession();
  const own = (await cdp.send('Browser.getVersion')).userAgent;
  await cdp.detach().catch(() => {});
  const ua = b.ua === 'headless' ? null : b.ua === 'normal' ? (/HeadlessChrome\//.test(own) ? own.replace('HeadlessChrome/', 'Chrome/') : null) : b.ua;
  return { browser, contextOptions: ua ? { userAgent: ua } : {},
    info: { browser: b.kind, version: browser.version(), headed: b.headed, userAgent: ua || own } };
}

module.exports = { launchOptions, browserArgs, launch, CFT, FIREFOX };
