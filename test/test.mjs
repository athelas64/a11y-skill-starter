// Checks the checker: the broken page must give exactly the known findings, the fixed page none.
//   npm test
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { spawnSync } from 'node:child_process';

function check(page) {
  const run = spawnSync(process.execPath, ['.claude/skills/a11y-check/scripts/check.mjs', `demo/${page}.html`], { encoding: 'utf8' });
  assert.equal(run.status, 0, run.stdout + run.stderr);
  return JSON.parse(fs.readFileSync(`reports/${page}/results.json`, 'utf8'));
}
function compare(page, result, expected) {
  const found = result.findings.map((f) => f.id);
  const missing = expected.filter((id) => !found.includes(id));
  const extra = found.filter((id) => !expected.includes(id));
  assert.ok(!missing.length && !extra.length,
    `${page}.html: not found: ${missing.join(', ') || '-'}; found but not expected: ${extra.join(', ') || '-'}`);
  console.log(`${page}.html: ${found.length} findings, as expected (${result.browser})`);
}

// When you add your own check, add its id to this list.
const EXPECTED = ['click-only', 'color-contrast', 'focus-not-visible', 'html-has-lang', 'image-alt', 'label', 'vague-link'];

try {
  compare('broken', check('broken'), EXPECTED);
  compare('fixed', check('fixed'), []);
} catch (e) {
  console.error(`TEST FAILED\n${e.message}`);
  process.exitCode = 1;
}
