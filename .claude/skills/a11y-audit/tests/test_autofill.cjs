// Autofill probe test: serves tests/fixtures/autofill.html as https://fixtures.test/ (card autofill needs https) and
// checks the 1.3.5 candidates per field id.   cd <skill> && a11y tests/test_autofill.cjs [--browser cft]
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const EXPECT = { 'a-name': null, 'a-email': 'inferred', 'a-tel': 'off', 'a-street': null, 'a-city': 'inferred', 'a-zip': null,
  'a-nick': 'unfilled', 'c-name': null, 'c-number': null, 'c-exp': null };
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'a11y-autofill-'));
fs.writeFileSync(path.join(tmp, 'states.cjs'), "module.exports = { states: [{ label: 'autofill', url: 'autofill.html', wait: 300 }] };");
const extra = process.argv.includes('--browser') ? ['--browser', process.argv[process.argv.indexOf('--browser') + 1]] : [];
const r = spawnSync(process.execPath, [path.join(__dirname, '..', 'scripts', 'autofill.cjs'), 'states.cjs', '--serve', path.join(__dirname, 'fixtures'), '--out', 'out', ...extra],
  { cwd: tmp, env: { ...process.env, A11Y_CWD: tmp }, encoding: 'utf8' });
if (r.status !== 0) { console.log(r.stdout, r.stderr); process.exit(1); }
const fields = JSON.parse(fs.readFileSync(path.join(tmp, 'out', '_autofill.json'), 'utf8'))[0].fields;
let bad = 0;
for (const [id, want] of Object.entries(EXPECT)) {
  const f = fields.find(x => x.id === id); const got = f ? f.candidate : 'MISSING';
  if (got !== want) bad++;
  console.log(`${got === want ? 'ok  ' : 'FAIL'} ${id.padEnd(9)} expected ${want} got ${got}  (chrome=${f && f.chrome}, ${f && f.strategy})`);
}
const search = fields.find(x => x.name === 'q');
if (!search || search.candidate) { bad++; console.log('FAIL search box must not be a candidate'); }
console.log(bad ? `${bad} failure(s)` : 'all autofill checks pass');
process.exit(bad ? 1 : 0);
