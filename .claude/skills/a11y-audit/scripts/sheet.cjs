// node sheet.cjs out.png w img1 img2 ... — vertical contact sheet, each image scaled to width w, separated by a red bar
const { PNG } = require('pngjs'); const fs = require('fs'); const path = require('path');
// relative paths are resolved against the folder the a11y wrapper was called from (A11Y_CWD), not the tools dir
const at = (f) => path.resolve(process.env.A11Y_CWD || process.cwd(), f);
const [outArg, W, ...imgArgs] = process.argv.slice(2); const w = +W;
if (!outArg || !w || !imgArgs.length) { console.error('usage: a11y sheet.cjs out.png width img1 img2 …'); process.exit(2); }
const out = at(outArg), imgs = imgArgs.map(at);
const scaled = imgs.map(f => { const s = PNG.sync.read(fs.readFileSync(f)); const k = Math.min(1, w / s.width); const o = new PNG({ width: Math.round(s.width * k), height: Math.round(s.height * k) });
  for (let y = 0; y < o.height; y++) for (let x = 0; x < o.width; x++) { const si = (Math.floor(y / k) * s.width + Math.floor(x / k)) * 4, di = (y * o.width + x) * 4; for (let c = 0; c < 4; c++) o.data[di + c] = s.data[si + c]; } return o; });
const H = scaled.reduce((a, s) => a + s.height + 6, 0); const sheet = new PNG({ width: w, height: H }); sheet.data.fill(255);
let y0 = 0; for (const s of scaled) { for (let y = 0; y < s.height; y++) for (let x = 0; x < s.width; x++) { const si = (y * s.width + x) * 4, di = ((y0 + y) * w + x) * 4; for (let c = 0; c < 4; c++) sheet.data[di + c] = s.data[si + c]; }
  y0 += s.height; for (let y = 0; y < 6; y++) for (let x = 0; x < w; x++) { const di = ((y0 + y) * w + x) * 4; sheet.data[di] = 200; sheet.data[di + 1] = 0; sheet.data[di + 2] = 0; sheet.data[di + 3] = 255; } y0 += 6; }
fs.writeFileSync(out, PNG.sync.write(sheet)); console.log(w + 'x' + H);
