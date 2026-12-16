// Make a properly tagged test PDF (H1/H2/P/L structure, /Lang, title, DisplayDocTitle) from Slovak HTML with
// Chrome's tagged-PDF output. Use it as INPUT when testing what an application does to accessible documents
// (stamping, merging, adding signature fields): an untagged input proves nothing.
//   a11y tagged_pdf.cjs out.pdf
// Page size: Chrome writes A4 as 595.92 x 842.88 pt (and @page 595pt x 842pt as 594.96 pt). If the application
// under test needs exact sizes, set the MediaBox afterwards with pikepdf — the tags are untouched:
//   python -c "import pikepdf; p=pikepdf.open('in.pdf'); [setattr(pg,'MediaBox',pikepdf.Array([0,0,595,842])) for pg in p.pages]; p.save('out.pdf')"
// Check any PDF with:  python pdfcheck.py file.pdf ...
'use strict';
const path = require('path');
const { chromium } = require('playwright');
const out = path.resolve(process.env.A11Y_CWD || process.cwd(), process.argv[2] || 'tagovany-test.pdf');
(async () => {
  const b = await chromium.launch({ channel: 'chrome' }); const p = await b.newPage();
  await p.setContent(`<!doctype html><html lang="sk"><head><meta charset="utf-8"><title>Zmluva o poskytovaní služieb (prístupný test)</title>
  <style>body{font-family:Arial,sans-serif;margin:2cm} h1{font-size:20pt} p{font-size:11pt}</style></head><body>
  <h1>Zmluva o poskytovaní služieb</h1><p>Táto zmluva slúži na overenie, či aplikácia zachová štruktúru prístupného PDF dokumentu.</p>
  <h2>Článok 1 – Predmet zmluvy</h2><p>Predmetom zmluvy je testovanie prístupnosti.</p>
  <ul><li>Prvá položka zoznamu</li><li>Druhá položka zoznamu</li></ul>
  <h2>Článok 2 – Podpisy</h2><p>Zmluvné strany svojím podpisom potvrdzujú súhlas s obsahom.</p></body></html>`);
  await p.pdf({ path: out, format: 'A4', tagged: true, outline: true });
  await b.close(); console.log('tagged PDF:', out);
})();
