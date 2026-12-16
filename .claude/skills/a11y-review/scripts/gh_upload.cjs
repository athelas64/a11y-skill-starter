// Upload the redacted screenshots (shots-public/) to GitHub's attachment storage through the "new issue" editor of
// the brief's github.repo, using the dedicated logged-in profile (gh_login.cjs). GitHub has no API for issue
// attachments; nothing is submitted here — each upload only yields a https://github.com/user-attachments/assets/…
// URL, recorded in gh-images.json (resumable). An uploaded image stays 404 for logged-out visitors until a published
// issue references it; check with `gh_apply.py images` after publishing.
// Needs playwright: run with the a11y-audit tools (NODE_PATH=<tools>/node_modules), in the audit folder.
//   node gh_upload.cjs [--limit N]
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

const cfg = briefGithub();
if (!cfg.repo) { console.error('no github.repo in the brief'); process.exit(1); }
const PROFILE = cfg.profile || path.join(os.homedir(), '.cache', 'a11y-audit', 'gh-profile');
const MAP = 'gh-images.json';
const limit = process.argv.includes('--limit') ? +process.argv[process.argv.indexOf('--limit') + 1] : Infinity;

const files = JSON.parse(fs.readFileSync(path.join('out', '_order.json'), 'utf8'))
  .flatMap(k => JSON.parse(fs.readFileSync(path.join('out', k + '.meta.json'), 'utf8')).shots)
  .map(s => s.replace(/\\/g, '/').replace(/^shots\//, 'shots-public/'));
const missing = files.filter(f => !fs.existsSync(f));
if (missing.length) { console.error('missing redacted copies (capture with PUBLIC=1 first):\n  ' + missing.join('\n  ')); process.exit(1); }
const map = fs.existsSync(MAP) ? JSON.parse(fs.readFileSync(MAP, 'utf8')) : {};

(async () => {
  const todo = files.filter(f => !map[f]).slice(0, limit);
  console.log(`${files.length} images, ${files.length - files.filter(f => !map[f]).length} uploaded earlier, uploading ${todo.length}`);
  if (!todo.length) return;
  const ctx = await chromium.launchPersistentContext(PROFILE, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 900 } });
  const page = ctx.pages()[0] || await ctx.newPage();
  page.on('dialog', d => d.accept());
  await page.goto(`https://github.com/${cfg.repo}/issues/new`, { waitUntil: 'load' });
  await page.waitForTimeout(3000);
  const who = await page.evaluate(() => document.querySelector('meta[name="user-login"]')?.content);
  if (!who) throw new Error('not signed in — run gh_login.cjs');
  console.log('signed in as', who);
  const ta = page.locator('textarea[aria-label="Markdown value"]');
  const urls = (t) => [...t.matchAll(/https:\/\/github\.com\/user-attachments\/assets\/[0-9a-f-]{36}/g)].map(m => m[0]);
  for (const rel of todo) {
    const before = urls(await ta.inputValue());
    const [chooser] = await Promise.all([page.waitForEvent('filechooser'),
      page.getByRole('button', { name: /Paste, drop, or click to add files/ }).click()]);
    await chooser.setFiles(path.resolve(rel));
    let url = null;
    for (let i = 0; i < 60 && !url; i++) { await page.waitForTimeout(500); url = urls(await ta.inputValue()).find(u => !before.includes(u)) || null; }
    if (!url) throw new Error('upload did not finish for ' + rel);
    map[rel] = url; fs.writeFileSync(MAP, JSON.stringify(map, null, 1));
    console.log('ok', rel, '->', url);
  }
  await ta.fill('');            // leave no draft behind
  await page.waitForTimeout(500);
  await ctx.close();
})().catch(e => { console.error('ERROR', e.message); process.exit(1); });
