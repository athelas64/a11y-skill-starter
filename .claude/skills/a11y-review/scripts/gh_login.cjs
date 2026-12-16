// One-time GitHub sign-in for image uploads: opens a visible Chrome window with a dedicated profile kept OUTSIDE
// a cloud-synced folder (default %USERPROFILE%\.cache\a11y-audit\gh-profile, or the brief's github.profile). The user signs in
// (incl. 2FA); the script waits for the logged_in cookie (max 25 min), prints the account and closes.
// Needs playwright: run with the a11y-audit tools (NODE_PATH=<tools>/node_modules), in the audit folder.
//   node gh_login.cjs
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');

// The brief's github block: audit.yaml (or an older AUDIT.md) through a11y-audit's audit_config.py; oldest folders: audit.json.
function briefGithub() {
  if (fs.existsSync('audit.yaml') || fs.existsSync('AUDIT.md')) {
    const conf = path.join(__dirname, '..', '..', 'a11y-audit', 'scripts', 'audit_config.py');
    return JSON.parse(execFileSync('python', [conf, 'get', 'github', '.'], { encoding: 'utf8' }) || '{}');
  }
  return fs.existsSync('audit.json') ? (JSON.parse(fs.readFileSync('audit.json', 'utf8')).github || {}) : {};
}

const PROFILE = briefGithub().profile || path.join(os.homedir(), '.cache', 'a11y-audit', 'gh-profile');

(async () => {
  fs.mkdirSync(PROFILE, { recursive: true });
  const ctx = await chromium.launchPersistentContext(PROFILE, { channel: 'chrome', headless: false, viewport: null });
  const page = ctx.pages()[0] || await ctx.newPage();
  await page.goto('https://github.com/login');
  const until = Date.now() + 25 * 60 * 1000;
  while (Date.now() < until) {
    const cookies = await ctx.cookies('https://github.com');
    if ((cookies.find(c => c.name === 'logged_in') || {}).value === 'yes') {
      console.log('LOGGED IN as', (cookies.find(c => c.name === 'dotcom_user') || {}).value || '(unknown)', '| profile', PROFILE);
      await ctx.close(); process.exit(0);
    }
    await new Promise(r => setTimeout(r, 3000));
  }
  console.log('TIMEOUT – no login'); await ctx.close(); process.exit(1);
})();
