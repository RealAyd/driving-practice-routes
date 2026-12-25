// Renders SVG files to PNG at a given width (height follows the viewBox).
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const jobs = JSON.parse(process.argv[2]);
(async () => {
  const b = await chromium.launch();
  for (const [src, out, width, bg] of jobs) {
    const svg = fs.readFileSync(src, 'utf8'); const m = svg.match(/viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"/);
    const h = Math.round(width * (+m[2]) / (+m[1]));
    const p = await b.newPage({ viewport: { width, height: h } });
    await p.setContent(`<body style="margin:0;background:${bg || 'transparent'}"><img src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}" style="width:${width}px;height:${h}px;display:block"></body>`);
    await p.waitForTimeout(150);
    await p.screenshot({ path: out, omitBackground: !bg }); await p.close();
  }
  await b.close();
})();
