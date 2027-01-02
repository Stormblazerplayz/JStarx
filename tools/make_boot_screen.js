// Make the pictures of the JStarx boot screen (Plymouth theme "jstarx"): your cutting mat with the JStarx
// label on it, and a tape measure that is pulled out while the system starts. Its numbers are the percent.
// Usage: NODE_PATH=$(npm root -g) node tools/make_boot_screen.js   (needs Playwright + Chromium)
// Writes os/plymouth/jstarx/*.png, the same files in os-22/, and layer/assets/mat.png: a piece of the mat that is
// laid side by side until the desktop is there.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');
const OUT = ['os', 'os-22'].map(d => path.join(ROOT, d, 'plymouth', 'jstarx'));
const WEB = 'file://' + path.join(ROOT, 'layer', 'web');

/* This part runs in the page: everything is drawn at the size it has on a 1920x1080 screen. */
function draw() {
  const S = window.StarX, INK = '#14181a', YELLOW = '#ffc52e', FONT = '"Barlow Semi Condensed"', out = {};
  const sheet = (name, w, h, paint) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); g.lineJoin = g.lineCap = 'round'; paint(g, w, h); out[name] = c.toDataURL('image/png'); return c; };
  const star = (g, x, y, r, light, dark) => {
    for (let q = 0; q < 4; q++) {
      g.save(); g.translate(x, y); g.rotate(q * Math.PI / 2); const k = r * .13, h = (r + 2 * k) / 4;
      g.fillStyle = dark; g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -r); g.quadraticCurveTo(k / 2, -(r + k) / 2, h, -h); g.fill();
      g.fillStyle = light; g.beginPath(); g.moveTo(0, 0); g.lineTo(h, -h); g.quadraticCurveTo((r + k) / 2, -k / 2, r, 0); g.fill(); g.restore();
    }
  };

  // left: 82 dots stay free for the tool rail. So every line already lies where the desk will draw it, and nothing jumps.
  const mat = document.createElement('canvas'); S.art.paintMat(mat, 'mat', { w: 1920, h: 1080, unit: 40, left: 82, things: false }); out.background = mat.toDataURL('image/png');

  // the label: a tile with the folded star. The small star is a picture of its own, because it twinkles.
  sheet('logo', 244, 244, g => { g.fillStyle = 'rgba(6,20,18,.42)'; g.fillRect(12, 12, 232, 232); g.fillStyle = INK; g.fillRect(0, 0, 232, 232); star(g, 104, 128, 92, YELLOW, '#dd9a12'); });
  sheet('spark', 64, 64, g => star(g, 32, 32, 30, '#fbfbf7', '#9aa3a6'));
  sheet('title', 260, 92, (g, w) => { g.font = `700 84px ${FONT}`; g.textAlign = 'center'; g.fillStyle = '#fbfbf7'; g.fillText('JStarx', w / 2, 70); });

  // the tape: 8 dots for one percent. 0 is at the hook (right), so the mouth of the case reads the percent.
  const PER = 8, L = PER * 100, BH = 54;
  sheet('blade', L, BH, g => {
    g.fillStyle = YELLOW; g.fillRect(0, 0, L, BH); g.fillStyle = INK; g.fillRect(0, 0, L, 3); g.fillRect(0, BH - 3, L, 3);
    for (let i = 1; i < 100; i++) g.fillRect(L - i * PER - 1, 3, i % 10 ? 2 : 3, i % 10 === 0 ? 30 : i % 5 === 0 ? 17 : 9);
    g.font = `700 25px ${FONT}`; for (let i = 10; i < 100; i += 10) { g.textAlign = 'left'; g.fillText(i, L - i * PER + 6, 43); }
  });
  sheet('hook', 16, 74, g => { g.fillStyle = '#cfd3d5'; g.strokeStyle = INK; g.lineWidth = 3; g.beginPath(); g.rect(1.5, 1.5, 11, 70); g.fill(); g.stroke(); g.fillStyle = INK; g.fillRect(5, 16, 4, 4); g.fillRect(5, 36, 4, 4); });
  // the case, seen from the side: the mouth is at the bottom right
  sheet('case', 190, 182, g => {
    const body = new Path2D('M30 12H112Q166 12 166 66V166H12V30Q12 12 30 12z'); g.save(); g.translate(12, 12); g.fillStyle = 'rgba(6,20,18,.42)'; g.fill(body); g.restore();
    g.fillStyle = YELLOW; g.fill(body); g.save(); g.clip(body); g.fillStyle = '#242c2f'; g.fillRect(0, 0, 34, 182); g.fillRect(0, 146, 190, 30); g.restore();
    g.strokeStyle = INK; g.lineWidth = 5; g.stroke(body);
    g.fillStyle = '#d6402b'; g.beginPath(); g.rect(124, 4, 30, 16); g.fill(); g.lineWidth = 4; g.stroke();        // the lock
    g.fillStyle = INK; g.beginPath(); g.arc(98, 80, 45, 0, 7); g.fill(); star(g, 98, 80, 37, YELLOW, '#dd9a12');
  });
  // pencilled on the mat: how far the tape has to go
  sheet('goal', L + 20, 74, (g, w) => { g.strokeStyle = '#7fb5a9'; g.lineWidth = 2; g.setLineDash([10, 10]); g.beginPath(); g.moveTo(2, BH - 1); g.lineTo(L, BH - 1); g.stroke(); g.setLineDash([]); g.lineWidth = 3; g.beginPath(); g.moveTo(L + 1, 4); g.lineTo(L + 1, 72); g.stroke(); });
  sheet('ink', 8, 8, g => { g.fillStyle = INK; g.fillRect(0, 0, 8, 8); });
  return out;
}

/* One piece of the cutting mat, five by five squares. Its lines lie exactly where the desktop draws them on a screen
   of 1920x1080, where the first ones are at 114 and 32 dots. */
function tile() {
  const n = 200, c = document.createElement('canvas'), g = c.getContext('2d'), at = (p, from) => ((p - from) % n + n) % n; c.width = c.height = n;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const a = at(x, 114), b = at(y, 32); g.fillStyle = a < 2 || b < 2 ? '#47877b' : a % 40 && b % 40 ? '#1d5850' : '#2a675e'; g.fillRect(x, y, 1, 1);
  }
  return c.toDataURL('image/png');
}

(async () => {
  const browser = await chromium.launch({ args: ['--allow-file-access-from-files'] });
  const page = await browser.newPage();
  await page.addInitScript(web => { window.STARX_CONTEXT = { web, settings: { appearance: {} }, screen: { width: 1920, height: 1080 } }; }, WEB);
  await page.goto(WEB + '/apps/settings/index.html');
  await page.waitForFunction(() => window.StarX && window.StarX.art);
  await page.evaluate(() => Promise.all(['500', '600', '700'].map(w => document.fonts.load(`${w} 40px "Barlow Semi Condensed"`))));
  const pictures = await page.evaluate(draw), piece = await page.evaluate(tile);
  await browser.close();
  for (const dir of OUT) for (const [name, url] of Object.entries(pictures)) fs.writeFileSync(path.join(dir, name + '.png'), Buffer.from(url.split(',')[1], 'base64'));
  fs.writeFileSync(path.join(ROOT, 'layer', 'assets', 'mat.png'), Buffer.from(piece.split(',')[1], 'base64'));
  console.log('boot screen:', Object.keys(pictures).join(', '));
})().catch(e => { console.error(e.message); process.exit(1); });
