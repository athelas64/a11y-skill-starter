// Fixture suite for the pattern, interaction and keyboard checks: serves tests/fixtures/ on localhost, runs the
// real harness (audit.cjs) on every page with only struct, patterns, kbd and interact enabled, and compares the
// candidates with tests/expected.json (what must be found, what must not). Every fixture reproduces an issue that
// an audit once missed (the issue numbers are in expected.json).
//   cd <skill> && a11y tests/run_tests.cjs [fixture …]
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const { spawnSync } = require('child_process');

const HERE = __dirname;
const FIX = path.join(HERE, 'fixtures');
const EXPECTED = JSON.parse(fs.readFileSync(path.join(HERE, 'expected.json'), 'utf8'));
const only = process.argv.slice(2);
const names = Object.keys(EXPECTED).filter(k => !k.startsWith('_') && (!only.length || only.includes(k)));
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript' };

const srv = http.createServer((req, res) => {
  const p = path.join(FIX, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(FIX) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end('not found'); }
  res.writeHead(200, { 'content-type': TYPES[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(res);
});

srv.listen(0, '127.0.0.1', () => {
  const base = `http://127.0.0.1:${srv.address().port}/`;
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'a11y-fixtures-'));
  const statesFile = path.join(tmp, 'states.cjs');
  fs.writeFileSync(statesFile, `module.exports = { base: ${JSON.stringify(base)}, states: ${JSON.stringify(names.map(n => ({ label: n, url: n + '.html', wait: 300 })))} };`);
  const skip = 'axe,htmlcs,ibm,target,borders,forcedstates,hover,spacing,textzoom,forced,reflow,shots';
  console.log(`serving ${FIX} at ${base}; running the harness on ${names.length} fixtures…`);
  // the harness runs asynchronously in a child so this process keeps serving the fixtures
  const { spawn } = require('child_process');
  const child = spawn(process.execPath, [path.join(HERE, '..', 'scripts', 'audit.cjs'), statesFile, '--out', path.join(tmp, 'reports'), '--skip', skip, '--interact-max', '12'],
    { env: { ...process.env, A11Y_CWD: tmp, A11Y_SECRET_FIXTURE: 'env-pw-fixture-3K' }, stdio: ['ignore', 'pipe', 'pipe'] });   // the secret shown in password-value.html
  let log = ''; child.stdout.on('data', d => { log += d; }); child.stderr.on('data', d => { log += d; });
  child.on('close', () => {
    srv.close();
    fs.writeFileSync(path.join(tmp, 'harness.log'), log);
    let pass = 0, fail = 0;
    for (const n of names) {
      const dir = path.join(tmp, 'reports', n);
      const read = (f) => { try { return JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')); } catch (e) { return null; } };
      const pt = read('patterns.json') || []; const it = read('interact.json') || {}; const kbd = read('kbd.json') || [];
      const sum = read('summary.json') || {};
      const cands = [...pt, ...(it.candidates || [])];
      kbd.filter(s => s.sel).forEach(s => {
        if (s.diff && s.diff.changed === 0) cands.push({ check: s.wrapper && s.wrapper.visibleOnWrapper ? 'kbd-visible-on-wrapper' : 'kbd-no-visible-focus', sel: s.sel, detail: s.snip || '' });
      });
      const hit = (check, sub) => cands.some(c => c.check === check && (!sub || (c.sel || '').includes(sub) || (c.detail || '').includes(sub) || (c.name || '').includes(sub) || (c.snip || '').includes(sub)));
      const lines = [];
      for (const [check, sub, why] of EXPECTED[n].expect) { const ok = hit(check, sub); ok ? pass++ : fail++; lines.push(`  ${ok ? 'ok  ' : 'MISS'} expect ${check} ${sub ? '[' + sub + ']' : ''}  (${why || ''})`); }
      for (const [check, sub] of EXPECTED[n].forbid) { const ok = !hit(check, sub); ok ? pass++ : fail++; lines.push(`  ${ok ? 'ok  ' : 'FALSE'} forbid ${check} ${sub ? '[' + sub + ']' : ''}`); }
      // files_must_not_contain / files_must_contain: strings checked over every text file the harness wrote for the state (secrets, 2026-10-24)
      const texts = fs.existsSync(dir) ? fs.readdirSync(dir).filter(f => !/\.png$/.test(f) && fs.statSync(path.join(dir, f)).isFile()).map(f => [f, fs.readFileSync(path.join(dir, f), 'utf8')]) : [];
      for (const [s, why] of EXPECTED[n].files_must_not_contain || []) { const where = texts.filter(([, t]) => t.includes(s)).map(([f]) => f); const ok = !where.length; ok ? pass++ : fail++; lines.push(`  ${ok ? 'ok  ' : 'LEAK'} absent [${s}]  (${why || ''})${where.length ? ' — in ' + where.join(', ') : ''}`); }
      for (const [s, why] of EXPECTED[n].files_must_contain || []) { const ok = texts.some(([, t]) => t.includes(s)); ok ? pass++ : fail++; lines.push(`  ${ok ? 'ok  ' : 'MISS'} present [${s}]  (${why || ''})`); }
      console.log(`\n${n}${sum.error ? '  HARNESS ERROR: ' + sum.error.slice(0, 200) : ''}${sum.interactError ? '  INTERACT ERROR: ' + sum.interactError.slice(0, 200) : ''}`);
      console.log(lines.join('\n'));
      if (lines.some(l => /MISS|FALSE|LEAK/.test(l))) console.log('  candidates:', cands.filter(c => c.cls !== 'info').map(c => `${c.check}@${(c.sel || '').slice(0, 40)}`).join(' | '));
    }
    console.log(`\n${pass} passed, ${fail} failed — reports in ${tmp}`);
    process.exit(fail ? 1 : 0);
  });
});
