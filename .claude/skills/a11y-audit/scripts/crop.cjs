// node crop.cjs in.png out.png x y w h [scale]
const { PNG } = require('pngjs'); const fs = require('fs');
const [i, o, x, y, w, h, s] = process.argv.slice(2); const src = PNG.sync.read(fs.readFileSync(i));
const X=+x, Y=+y, W=Math.min(+w, src.width-X), H=Math.min(+h, src.height-Y); const sc = +(s||1);
const out = new PNG({ width: Math.round(W/sc), height: Math.round(H/sc) });
for (let yy=0; yy<out.height; yy++) for (let xx=0; xx<out.width; xx++) {
  const si = ((Y+Math.floor(yy*sc))*src.width + (X+Math.floor(xx*sc)))*4, di=(yy*out.width+xx)*4;
  for (let k=0;k<4;k++) out.data[di+k]=src.data[si+k]; }
fs.writeFileSync(o, PNG.sync.write(out)); console.log(src.width+'x'+src.height, '->', out.width+'x'+out.height);
