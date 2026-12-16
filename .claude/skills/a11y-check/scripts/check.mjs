// Opens one page in a real browser, runs every check in ../checks/ on it and writes a report.
//
//   node check.mjs                      checks demo/broken.html
//   node check.mjs demo/fixed.html      checks a file
//   node check.mjs https://example.org  checks a live page
//
// You do not need to change this file to add a check: put a new file in the checks/ folder.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const here = path.dirname(fileURLToPath(import.meta.url));
const checksDir = path.join(here, '..', 'checks');
const wcag = JSON.parse(fs.readFileSync(path.join(here, '..', 'references', 'wcag.json'), 'utf8'));

// A finding is one of these three. The order is the order in the report.
const TYPES = {
  violation: 'Violations (the tool is sure, but read the evidence)',
  review: 'To review (the tool cannot decide, a person must)',
  advice: 'Good practice (not required by WCAG)',
};

function stop(message) {
  console.error(message);
  process.exit(2);
}

function toUrl(target) {
  if (/^https?:\/\//i.test(target)) return target;
  const file = path.resolve(target);
  if (fs.existsSync(file)) return pathToFileURL(file).href;
  return stop(`"${target}" is not a file here. For a live page, write the whole address, starting with https://`);
}

function reportName(url) {
  const u = new URL(url);
  const name = u.protocol === 'file:' ? path.basename(fileURLToPath(u), '.html') : u.host + u.pathname;
  return name.replace(/[^a-z0-9]+/gi, '-').replace(/^-+|-+$/g, '').slice(0, 80) || 'page';
}

// Chrome or Edge if the computer has one of them, otherwise the browser that Playwright can download.
async function openBrowser() {
  for (const channel of ['chrome', 'msedge', undefined]) {
    try {
      const browser = await chromium.launch({ channel });
      return { browser, name: `${channel ?? 'chromium'} ${browser.version()}` };
    } catch { /* not installed: try the next one */ }
  }
  return stop('No browser found. Install one with:  npx playwright install --only-shell chromium');
}

async function loadChecks() {
  const files = fs.readdirSync(checksDir).filter((f) => f.endsWith('.mjs') && !f.startsWith('_')).sort();
  const checks = [];
  for (const file of files) {
    try {
      const check = await import(pathToFileURL(path.join(checksDir, file)).href);
      if (typeof check.run !== 'function') throw new Error('the file has no "export async function run(page)"');
      checks.push({ file, name: check.name ?? file, run: check.run });
    } catch (e) {
      // A typo in one check must not stop the others. "node --check" knows which line it is in.
      const line = e instanceof SyntaxError
        && /\.mjs:(\d+)/.exec(spawnSync(process.execPath, ['--check', path.join(checksDir, file)], { encoding: 'utf8' }).stderr)?.[1];
      errors.push({ check: file, message: e.message.split('\n')[0] + (line ? ` (line ${line})` : '') });
    }
  }
  return checks;
}

// In Markdown, <label> in a sentence would be read as HTML and disappear.
const text = (s) => s.replaceAll('<', '\\<');

function writeReport({ page, title, browser, date, findings, errors, checks }) {
  const lines = [`# Accessibility check: ${text(title || '(page without a title)')}`, '',
    `- Page: ${page}`, `- Date: ${date}`, `- Browser: ${browser}`, `- Checks: ${checks.join(', ')}`, '',
    'An automatic check finds only some of the barriers. No findings does not mean that the page is accessible.', ''];
  for (const e of errors) lines.push(`**The check ${e.check} failed to run:** ${text(e.message)}`, '');
  for (const [type, heading] of Object.entries(TYPES)) {
    const group = findings.filter((f) => f.type === type);
    if (!group.length) continue;
    lines.push(`## ${heading}`, '');
    for (const f of group) {
      lines.push(`### ${text(f.title)}`, '', `- Check: ${f.check} (\`${f.id}\`)`);
      if (f.wcag.length) lines.push(`- WCAG: ${f.wcag.map((n) => `${n} ${wcag.criteria[n]?.name ?? ''}`.trim()).join('; ')}`);
      if (f.help) lines.push(`- More: <${f.help}>`);
      lines.push(`- Found: ${f.where.length}×`, '');
      for (const w of f.where.slice(0, 5)) {
        lines.push('```html', w.html.replaceAll('```', "'''"), '```', '');
        if (w.note) lines.push(text(w.note), '');
      }
      if (f.where.length > 5) lines.push(`… and ${f.where.length - 5} more in results.json.`, '');
    }
  }
  const used = [...new Set(findings.flatMap((f) => f.wcag))].filter((n) => wcag.criteria[n])
    .sort((a, b) => a.localeCompare(b, 'en', { numeric: true }));
  if (used.length) {
    lines.push('## What W3C says about these criteria', '',
      'Common failures published by W3C. Find the one that matches, and use its page to explain the problem.', '');
    for (const n of used) {
      const c = wcag.criteria[n];
      lines.push(`### ${n} ${c.name} (Level ${c.level})`, '', `- [Understanding ${n}](${c.understanding})`);
      for (const id of c.failures) lines.push(`- [${id}](${wcag.failureUrl}${id}): ${wcag.failures[id]}`);
      lines.push('');
    }
    lines.push(wcag.notice, '');
  }
  return lines.join('\n');
}

const target = process.argv[2] ?? 'demo/broken.html';
const url = toUrl(target);
const out = path.join('reports', reportName(url));
const findings = [];
const errors = [];
const checks = await loadChecks();
const { browser, name: browserName } = await openBrowser();
let title = '';
try {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce' });
  // Every check gets a freshly loaded page, so one check cannot disturb the next one.
  const open = async () => {
    const page = await context.newPage();
    const response = await page.goto(url, { waitUntil: 'load', timeout: 45000 });
    if (response && response.status() >= 400) throw new Error(`the server answered ${response.status()}`);
    await page.waitForTimeout(500);
    return page;
  };
  let page;
  try { page = await open(); } catch (e) { await browser.close(); stop(`Cannot open ${url}: ${e.message.split('\n')[0]}`); }
  title = await page.title();
  fs.mkdirSync(out, { recursive: true });
  await page.screenshot({ path: path.join(out, 'page.png'), fullPage: true });
  fs.writeFileSync(path.join(out, 'page.html'), await page.content());
  await page.close();
  for (const check of checks) {
    let tab;
    try {
      tab = await open();
      for (const f of await check.run(tab)) {
        if (!(f.type in TYPES)) throw new Error(`unknown type "${f.type}", use ${Object.keys(TYPES).join(', ')}`);
        findings.push({ check: check.name, wcag: [], where: [], ...f });
      }
    } catch (e) {
      errors.push({ check: check.file, message: e.message.split('\n')[0] });
    } finally {
      await tab?.close();
    }
  }
} finally {
  await browser.close();
}

const order = Object.keys(TYPES);
findings.sort((a, b) => order.indexOf(a.type) - order.indexOf(b.type));

// The page is written as you typed it, so a report that you share does not show the folders on your computer.
const result = { page: target, title, browser: browserName, date: new Date().toISOString().slice(0, 10),
  checks: checks.map((c) => c.name), errors, findings };
fs.writeFileSync(path.join(out, 'results.json'), JSON.stringify(result, null, 2));
fs.writeFileSync(path.join(out, 'report.md'), writeReport(result));

console.log(`Checked: ${title || url}\n`);
for (const f of findings) console.log(`  ${f.type.padEnd(9)}  ${(f.wcag.join(', ') || '-').padEnd(14)}  ${f.title} (${f.where.length}×)`);
if (!findings.length) console.log('  The checks found nothing. That does not mean the page is accessible.');
for (const e of errors) console.log(`  ERROR      ${e.check}: ${e.message}`);
console.log(`\nReport: ${path.join(out, 'report.md')}`);
if (errors.length) process.exitCode = 1;
