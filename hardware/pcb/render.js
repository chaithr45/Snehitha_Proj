// Board renders for README.md: stacks per-layer SVG exports (copper, mask openings, silkscreen) into photo-like board images.
const { chromium } = require('playwright');
const fs = require('fs');
const [,, dir, out] = process.argv;          // node render.js <dir with L_*.svg> <output dir>
const K = 30, W = 46, H = 37, M = 1.5;                 // px per mm, board size, margin (mm)
const PAGE_W = 297.0022;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: Math.round((W + 2 * M) * K), height: Math.round((H + 2 * M) * K) }, deviceScaleFactor: 1 });
  for (const [side, x0] of [['F', 100], ['B', PAGE_W - 100 - W]]) {
    const layers = ['Cu', 'Mask', 'Holes', 'SilkS'].map(l => fs.readFileSync(`${dir}/L_${side}.${l === 'Holes' ? 'Cu' : l}.svg`, 'utf8')
      .replace(/#2E783E/g, l === 'Holes' ? 'none' : '#2E783E')        // holes layer: copper made transparent
      .replace(/<\?xml[^>]*>|<!DOCTYPE[^>]*>/g, '')
      .replace(/width="[^"]*mm" height="[^"]*mm" viewBox="[^"]*"/, `width="${(W + 2 * M) * K}" height="${(H + 2 * M) * K}" viewBox="${x0 - M} ${80 - M} ${W + 2 * M} ${H + 2 * M}"`)
      .replace(/#FFFFFF/g, '#1d2a20'));                 // drilled holes: dark
    const stack = layers.map(s => `<div style="position:absolute;left:0;top:0">${s}</div>`).join('');
    await p.setContent(`<html><body style="margin:0;background:#fff">
      <div style="position:absolute;left:${M * K}px;top:${M * K}px;width:${W * K}px;height:${H * K}px;border-radius:${2 * K}px;background:#1f5a2e;box-shadow:0 6px 18px rgba(0,0,0,.35)"></div>
      <div style="position:absolute;left:0;top:0;width:100%;height:100%;clip-path:inset(${M * K}px round ${2 * K}px)">${stack}</div></body></html>`);
    await p.screenshot({ path: `${out}/${side === 'F' ? 'top' : 'bottom'}.png` });
  }
  await b.close();
})();
