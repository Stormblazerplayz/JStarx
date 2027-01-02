/* Star Paint: a sheet of 1440 by 900 dots. What a stroke changes is kept in squares of 64 dots, so undoing is quick and
   does not fill the memory of the Jetson. The sheet on the desk is still there the next time. */
(function () {
  'use strict';
  const S = window.StarX, { $, $$ } = S, W = 1440, H = 900, Q = 64, COLS = Math.ceil(W / Q);
  const paper = $('#paper'), top = $('#top'), kept = document.createElement('canvas'); kept.width = W; kept.height = H;
  const c = paper.getContext('2d'), t = top.getContext('2d'), k = kept.getContext('2d'), INK = '#14181a';
  const PANS = [['Black', '#14181a'], ['Grey', '#8a9396'], ['White', '#ffffff'], ['Brown', '#8a5a2b'], ['Red', '#d6402b'], ['Orange', '#f28a1e'], ['Yellow', '#ffc52e'], ['Green', '#41c26b'], ['Dark green', '#1b6f46'], ['Light blue', '#7cc4f2'], ['Blue', '#2f6fd6'], ['Pink', '#f08bb0']];
  const SIZES = [4, 10, 22, 46];
  let tool = 'pen', size = 1, colour = PANS[0][1], filled = false, unsaved = false, changed = false;

  /* ------------------------------------------------------------------ stamps, drawn around 0,0 about 80 dots wide */
  const shape = (g, d, fill, width = 4) => { const p = new Path2D(d); if (fill) { g.fillStyle = fill; g.fill(p); } if (width) { g.strokeStyle = INK; g.lineWidth = width; g.stroke(p); } };
  const round = (g, x, y, r, fill, width = 4) => { g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = fill; g.fill(); if (width) { g.strokeStyle = INK; g.lineWidth = width; g.stroke(); } };
  const gear = (() => { let d = ''; for (let i = 0; i < 40; i++) { const a = i / 40 * 6.28319, r = Math.floor(i / 2) % 2 ? 31 : 40; d += (i ? 'L' : 'M') + (r * Math.cos(a)).toFixed(1) + ' ' + (r * Math.sin(a)).toFixed(1); } return d + 'z'; })();
  const STAMPS = {
    wheel: ['Wheel', g => { round(g, 0, 0, 39, '#242c2f'); for (let i = 0; i < 12; i++) { g.save(); g.rotate(i * Math.PI / 6); shape(g, 'M0 -38v8', null, 3); g.restore(); } round(g, 0, 0, 25, colour); shape(g, 'M0 -24V24M-21 -12L21 12M-21 12L21 -12'); round(g, 0, 0, 7, '#cfd3d5', 3); }],
    gear: ['Gear', g => { shape(g, gear, colour); round(g, 0, 0, 18, '#ffffff'); round(g, 0, 0, 7, '#596163', 3); }],
    motor: ['Motor', g => { shape(g, 'M28 -6h16v12H28z', '#cfd3d5'); shape(g, 'M-28 -20h12v40h-12z', '#cfd3d5'); shape(g, 'M-18 -25h46v50h-46z', colour); shape(g, 'M-8 -25v50M4 -25v50M16 -25v50', null, 3); shape(g, 'M-28 -10h-14M-28 10h-14', null, 5); }],
    bolt: ['Bolt', g => { shape(g, 'M-40 -19h18v11h54l9 8-9 8h-54v11h-18z', '#cfd3d5'); shape(g, 'M-10 -8l6 16M2 -8l6 16M14 -8l6 16', null, 3); }],
    lamp: ['Light', g => { shape(g, 'M-7 14v26M7 14v20', null, 5); shape(g, 'M-20 8v-20a20 20 0 0 1 40 0v20z', colour); shape(g, 'M-25 6h50v11h-50z', colour); shape(g, 'M-10 -4v-8a10 10 0 0 1 6-9', null, 0); g.strokeStyle = '#ffffff'; g.lineWidth = 4; g.stroke(new Path2D('M-10 -4v-8a10 10 0 0 1 6-9')); }],
    battery: ['Battery', g => { shape(g, 'M-8 -40h16v8h-16z', '#cfd3d5'); shape(g, 'M-20 -32h40v70h-40z', INK); shape(g, 'M-20 4h40v34h-40z', colour); g.strokeStyle = '#ffffff'; g.lineWidth = 5; g.stroke(new Path2D('M0 -22v14M-7 -15h14')); }],
  };
  const art = body => `<svg viewBox="0 0 40 40" fill="none" stroke="#14181a" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">${body}</svg>`, P = 'fill="var(--paint)"';
  const TOOLS = {
    pen: ['Pen', art(`<path d="M6 34l3-10L26 7l7 7-17 17z" fill="#fbfbf7"/><path d="M6 34l3-10 7 7z" ${P}/><path d="M22 11l7 7"/>`)],
    spray: ['Spray can', art(`<path d="M12 15h16v20H12z" ${P}/><path d="M15 15c0-4 2-5 5-5s5 1 5 5" fill="#cfd3d5"/><path d="M18 10V6h4v4" fill="#fbfbf7"/><path d="M30 6h.1M34 4h.1M34 9h.1M30 11h.1" stroke-width="3.500"/>`)],
    bucket: ['Bucket: fill a closed shape', art(`<path d="M8 17L20 6l13 13-12 12z" fill="#cfd3d5"/><path d="M9 18h23L21 31z" ${P}/><path d="M34 24c2 3 3 5 3 7a3 3 0 0 1-6 0c0-2 1-4 3-7z" ${P}/>`)],
    eraser: ['Eraser', art(`<path d="M5 26L20 8l14 11-13 15H11z" fill="#f08bb0"/><path d="M13 17l14 11" /><path d="M5 26l8-9 14 11-6 6H11z" fill="#fbfbf7"/>`)],
    line: ['Line', art('<path d="M7 33L33 7" stroke="var(--paint)" stroke-width="6"/><path d="M4 30l6 6M30 4l6 6"/>')],
    box: ['Box', art(`<path d="M7 9h26v22H7z" ${P}/>`)],
    circle: ['Circle', art(`<ellipse cx="20" cy="20" rx="14.500" ry="12.500" ${P}/>`)],
    full: ['Filled shapes', art(`<path d="M5 12h18v18H5z"/><path d="M17 9h18v18H17z" ${P}/>`)],
  };

  /* ------------------------------------------------------------------ undo: the squares a stroke has changed */
  let touched = new Set(), back = [], forth = [], weight = 0;
  function touch(x0, y0, x1, y1) { for (let y = Math.max(0, Math.floor(y0 / Q)); y <= Math.min(Math.ceil(H / Q) - 1, Math.floor(y1 / Q)); y++) for (let x = Math.max(0, Math.floor(x0 / Q)); x <= Math.min(COLS - 1, Math.floor(x1 / Q)); x++) touched.add(y * COLS + x); }
  const place = i => { const x = i % COLS * Q, y = Math.floor(i / COLS) * Q; return [x, y, Math.min(Q, W - x), Math.min(Q, H - y)]; };
  /** A square in one colour is kept as that colour only. */
  function pack(d) { const a = new Uint32Array(d.data.buffer); for (let i = 1; i < a.length; i++) if (a[i] !== a[0]) return d; return a[0]; }
  function unpack(d, w, h) { if (typeof d !== 'number') return d; const o = new ImageData(w, h); new Uint32Array(o.data.buffer).fill(d); return o; }
  const cost = list => list.reduce((n, s) => n + (typeof s.d === 'number' ? 40 : s.d.data.length), 0);
  function commit() {
    const list = [];
    for (const i of touched) {
      const r = place(i), before = k.getImageData(...r), now = c.getImageData(...r), a = new Uint32Array(before.data.buffer), b = new Uint32Array(now.data.buffer); let same = true;
      for (let j = 0; j < a.length; j++) if (a[j] !== b[j]) { same = false; break; }
      if (!same) { list.push({ i, d: pack(before) }); k.putImageData(now, r[0], r[1]); }
    }
    touched = new Set(); if (!list.length) return;
    back.push(list); weight += cost(list); forth.forEach(l => { weight -= cost(l); }); forth = [];
    while (weight > 9e7 && back.length > 1) weight -= cost(back.shift());     // 90 MB is hundreds of steps
    unsaved = changed = true; buttons();
  }
  function step(from, to) {
    finish(); const list = from.pop(); if (!list) return; weight -= cost(list);
    const other = list.map(s => { const r = place(s.i), now = pack(k.getImageData(...r)), d = unpack(s.d, r[2], r[3]); c.putImageData(d, r[0], r[1]); k.putImageData(d, r[0], r[1]); return { i: s.i, d: now }; });
    to.push(other); weight += cost(other); unsaved = changed = true; buttons();
  }
  const buttons = () => { $('#undo').disabled = !back.length; $('#redo').disabled = !forth.length; };

  /* ------------------------------------------------------------------ strokes */
  let now = null, spraying = null, at = null;
  const mid = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });
  function segment(a, ctrl, b, w, ink) {
    c.strokeStyle = ink; c.lineWidth = w; c.lineCap = c.lineJoin = 'round'; c.beginPath(); c.moveTo(a.x, a.y); c.quadraticCurveTo(ctrl.x, ctrl.y, b.x, b.y); c.stroke();
    const r = w / 2 + 2; touch(Math.min(a.x, ctrl.x, b.x) - r, Math.min(a.y, ctrl.y, b.y) - r, Math.max(a.x, ctrl.x, b.x) + r, Math.max(a.y, ctrl.y, b.y) + r);
  }
  function spray() {
    if (!now) return; const r = SIZES[size] * 1.5 + 8, n = Math.round(8 + r * r / 55); c.fillStyle = colour;
    for (let i = 0; i < n; i++) { const a = Math.random() * 6.2832, d = r * Math.sqrt(Math.random()); c.fillRect(Math.round(at.x + Math.cos(a) * d), Math.round(at.y + Math.sin(a) * d), 2, 2); }
    touch(at.x - r - 2, at.y - r - 2, at.x + r + 3, at.y + r + 3);
  }
  /** Fill what has the same colour around a spot. The soft edge of a line next to it takes the new colour too, so no pale rim stays. */
  function flood(x, y) {
    x = Math.floor(x); y = Math.floor(y); if (x < 0 || y < 0 || x >= W || y >= H) return;
    const img = c.getImageData(0, 0, W, H), d = img.data, s = (y * W + x) * 4, sr = d[s], sg = d[s + 1], sb = d[s + 2], f = [1, 3, 5].map(i => parseInt(colour.slice(i, i + 2), 16));
    const off = i => Math.abs(d[i] - sr) + Math.abs(d[i + 1] - sg) + Math.abs(d[i + 2] - sb), is = i => off(i * 4) < 40;
    if (Math.abs(f[0] - sr) + Math.abs(f[1] - sg) + Math.abs(f[2] - sb) < 3) return;
    const mark = new Uint8Array(W * H), stack = [y * W + x], rim = []; let x0 = x, x1 = x, y0 = y, y1 = y;
    while (stack.length) {
      let i = stack.pop(); if (mark[i]) continue; const row = Math.floor(i / W), a = row * W, b = a + W - 1;
      while (i > a && !mark[i - 1] && is(i - 1)) i--;
      let up = false, down = false; const from = i;
      for (; i <= b && !mark[i] && is(i); i++) {
        mark[i] = 1;
        if (row > 0) { const o = !mark[i - W] && is(i - W); if (o && !up) stack.push(i - W); up = o; }
        if (row < H - 1) { const o = !mark[i + W] && is(i + W); if (o && !down) stack.push(i + W); down = o; }
      }
      x0 = Math.min(x0, from - a); x1 = Math.max(x1, i - 1 - a); y0 = Math.min(y0, row); y1 = Math.max(y1, row);
    }
    // dots beside the filled ones: a mix of the old colour and the line behind them
    for (let yy = Math.max(1, y0 - 1); yy <= Math.min(H - 2, y1 + 1); yy++) for (let xx = Math.max(1, x0 - 1); xx <= Math.min(W - 2, x1 + 1); xx++) {
      const i = yy * W + xx; if (mark[i]) continue;
      for (const step of [1, -1, W, -W]) if (mark[i + step]) { const q = (i - step) * 4, far = off(q), near = off(i * 4); if (far > near) rim.push(i, q, near / far); else rim.push(i, -1, 1); break; }
    }
    const mix = []; for (let n = 0; n < rim.length; n += 3) if (rim[n + 1] >= 0) { const q = rim[n + 1], m = rim[n + 2]; mix.push(rim[n], f[0] + (d[q] - f[0]) * m, f[1] + (d[q + 1] - f[1]) * m, f[2] + (d[q + 2] - f[2]) * m); }
    for (let yy = y0; yy <= y1; yy++) for (let xx = x0, i = yy * W + x0; xx <= x1; xx++, i++) if (mark[i]) { d[i * 4] = f[0]; d[i * 4 + 1] = f[1]; d[i * 4 + 2] = f[2]; d[i * 4 + 3] = 255; }
    for (let n = 0; n < mix.length; n += 4) { const i = mix[n] * 4; d[i] = mix[n + 1]; d[i + 1] = mix[n + 2]; d[i + 2] = mix[n + 3]; }
    x0 = Math.max(0, x0 - 1); y0 = Math.max(0, y0 - 1); x1 = Math.min(W - 1, x1 + 1); y1 = Math.min(H - 1, y1 + 1);
    c.putImageData(img, 0, 0, x0, y0, x1 - x0 + 1, y1 - y0 + 1); touch(x0, y0, x1, y1); commit();
  }
  /** Lines, boxes and circles; with Shift they are straight, square and round. */
  function figure(g, a, b, even) {
    const w = SIZES[size], r = w / 2 + 2; let dx = b.x - a.x, dy = b.y - a.y; g.save(); g.lineWidth = w; g.strokeStyle = g.fillStyle = colour; g.lineCap = g.lineJoin = 'round';
    if (tool === 'line') { if (even) { const ang = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) * Math.PI / 4, l = Math.hypot(dx, dy); dx = Math.cos(ang) * l; dy = Math.sin(ang) * l; } g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(a.x + dx, a.y + dy); g.stroke(); }
    else {
      if (even) { const m = Math.max(Math.abs(dx), Math.abs(dy)); dx = m * (dx < 0 ? -1 : 1); dy = m * (dy < 0 ? -1 : 1); }
      g.beginPath(); if (tool === 'box') g.rect(Math.min(a.x, a.x + dx), Math.min(a.y, a.y + dy), Math.abs(dx), Math.abs(dy)); else g.ellipse(a.x + dx / 2, a.y + dy / 2, Math.abs(dx / 2), Math.abs(dy / 2), 0, 0, 7); if (filled) g.fill(); g.stroke();
    }
    g.restore(); return [Math.min(a.x, a.x + dx) - r, Math.min(a.y, a.y + dy) - r, Math.max(a.x, a.x + dx) + r, Math.max(a.y, a.y + dy) + r];
  }
  const big = () => [.55, 1, 1.7, 2.8][size];
  function stamp(g, p) { const z = big(); g.save(); g.translate(p.x, p.y); g.scale(z, z); g.lineCap = g.lineJoin = 'round'; STAMPS[tool][1](g); g.restore(); const r = 48 * z; return [p.x - r, p.y - r, p.x + r, p.y + r]; }

  /* the sheet above the paper: what you are about to draw */
  let shown = null;
  function clean() { if (shown) t.clearRect(Math.floor(shown[0]) - 2, Math.floor(shown[1]) - 2, Math.ceil(shown[2] - shown[0]) + 5, Math.ceil(shown[3] - shown[1]) + 5); shown = null; }
  function hint(e) {
    clean(); if (!at) return;
    if (STAMPS[tool]) { t.globalAlpha = .55; shown = stamp(t, at); t.globalAlpha = 1; return; }
    if (now && now.a) { shown = figure(t, now.a, at, e && e.shiftKey); return; }
    const r = tool === 'spray' ? SIZES[size] * 1.5 + 8 : tool === 'eraser' ? SIZES[size] : tool === 'pen' ? SIZES[size] / 2 : 0; if (r < 4) return;
    t.lineWidth = 1.5; t.strokeStyle = INK; t.beginPath(); t.arc(at.x, at.y, r, 0, 7); t.stroke(); shown = [at.x - r - 1, at.y - r - 1, at.x + r + 1, at.y + r + 1];
  }

  /* ------------------------------------------------------------------ the pointer */
  const spot = e => { const r = paper.getBoundingClientRect(); return { x: (e.clientX - r.left) * W / r.width, y: (e.clientY - r.top) * H / r.height }; };
  function start(e) {
    if (e.button || now) return; e.preventDefault(); document.activeElement && document.activeElement.blur(); at = spot(e); try { $('#sheet').setPointerCapture(e.pointerId); } catch (x) { }
    if (tool === 'bucket') { flood(at.x, at.y); return; }
    if (STAMPS[tool]) { touch(...stamp(c, at)); commit(); return; }
    if (tool === 'spray') { now = { spray: true }; spray(); spraying = setInterval(spray, 30); }
    else if (tool === 'pen' || tool === 'eraser') { const w = tool === 'eraser' ? SIZES[size] * 2 : SIZES[size], ink = tool === 'eraser' ? '#ffffff' : colour; now = { w, ink, last: at, mid: at }; segment(at, at, { x: at.x + .01, y: at.y }, w, ink); }
    else now = { a: at };
    hint(e);
  }
  function move(e) {
    at = spot(e);
    if (now && now.last) for (const q of (e.getCoalescedEvents && e.getCoalescedEvents().length ? e.getCoalescedEvents() : [e])) { const p = spot(q); if (Math.hypot(p.x - now.last.x, p.y - now.last.y) < 1.5) continue; const m = mid(now.last, p); segment(now.mid, now.last, m, now.w, now.ink); now.mid = m; now.last = p; }
    hint(e);
  }
  /** The stroke is over (or something else wants to happen to the paper). */
  function finish(e) {
    if (!now) return; const n = now; now = null; clearInterval(spraying); spraying = null;
    if (n.last) segment(n.mid, n.mid, n.last, n.w, n.ink); else if (n.a && at) { clean(); if (Math.hypot(at.x - n.a.x, at.y - n.a.y) > 2) touch(...figure(c, n.a, at, e && e.shiftKey)); }
    commit();
  }
  const sheet = $('#sheet');
  sheet.addEventListener('pointerdown', start); sheet.addEventListener('pointermove', move); sheet.addEventListener('pointerup', finish); sheet.addEventListener('pointercancel', finish);
  sheet.addEventListener('pointerleave', () => { if (!now) { at = null; clean(); } });

  /* ------------------------------------------------------------------ tray and paint box */
  function draw() {
    document.documentElement.style.setProperty('--paint', colour);
    const b = (id, name, pic) => `<button data-tool="${id}" class="${id === 'full' ? (filled ? 'on' : '') : id === tool ? 'on' : ''}" title="${name}" aria-label="${name}">${pic}</button>`;
    $('#tools').innerHTML = `<h2>Draw</h2><div class="set2">${Object.entries(TOOLS).map(([id, [name, pic]]) => b(id, name, pic)).join('')}</div>
      <h2>Stamps</h2><div class="set2">${Object.entries(STAMPS).map(([id, [name]]) => b(id, name, `<canvas width="88" height="88" data-stamp="${id}" style="width:2.5rem;height:2.5rem"></canvas>`)).join('')}</div>
      <h2>Size</h2><div class="set2" id="sizes">${SIZES.map((s, i) => `<button data-size="${i}" class="${i === size ? 'on' : ''}" title="Size ${i + 1}" aria-label="Size ${i + 1}"><i style="width:${[.35, .7, 1.15, 1.75][i]}rem;height:${[.35, .7, 1.15, 1.75][i]}rem"></i></button>`).join('')}</div>`;
    $$('[data-stamp]').forEach(cv => { const g = cv.getContext('2d'); g.translate(44, 44); g.scale(.92, .92); g.lineCap = g.lineJoin = 'round'; STAMPS[cv.dataset.stamp][1](g); });
    $('#pans').innerHTML = PANS.map(([name, hex]) => `<button data-pan="${hex}" style="--pan:${hex}" class="${hex === colour ? 'on' : ''}" title="${name}" aria-label="${name}"></button>`).join('');
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
    if (d.tool === 'full') { filled = !filled; if (!['box', 'circle'].includes(tool)) tool = 'box'; draw(); } else if (d.tool) { tool = d.tool; draw(); } else if (d.size) { size = +d.size; draw(); } else if (d.pan) { colour = d.pan; if (tool === 'eraser') tool = 'pen'; draw(); }
    else if (b.id === 'undo') step(back, forth); else if (b.id === 'redo') step(forth, back); else if (b.id === 'save') save(); else if (b.id === 'fresh') { finish(); c.fillStyle = '#ffffff'; c.fillRect(0, 0, W, H); touch(0, 0, W - 1, H - 1); commit(); }
  });
  const KEYS = { p: 'pen', s: 'spray', b: 'bucket', e: 'eraser', l: 'line', r: 'box', c: 'circle' };
  document.addEventListener('keydown', e => {
    const key = e.key.toLowerCase(), typing = e.target.tagName === 'INPUT';
    if (e.ctrlKey && key === 's') { e.preventDefault(); save(); return; } if (typing) { if (key === 'enter') save(); return; }
    if (e.ctrlKey && (key === 'y' || (key === 'z' && e.shiftKey))) { e.preventDefault(); step(forth, back); } else if (e.ctrlKey && key === 'z') { e.preventDefault(); step(back, forth); }
    else if (!e.ctrlKey && !e.altKey && KEYS[key]) { finish(); tool = KEYS[key]; draw(); hint(); } else if (key === '+' || key === '=') { size = Math.min(3, size + 1); draw(); hint(); } else if (key === '-') { size = Math.max(0, size - 1); draw(); hint(); }
  });
  async function save() {
    finish(); $('#save').disabled = true;
    try { const path = await S.call('files.save_image', { name: $('#name').value.trim() || 'My drawing', data_url: paper.toDataURL('image/png') }); unsaved = false; S.toast(`Saved in Pictures as “${path.split('/').pop()}”`); } catch (e) { S.toast(e.message); }
    $('#save').disabled = false;
  }
  /** What lies on the desk is kept, also when nobody pressed Save. */
  async function keep() {
    finish(); if (!changed) return; changed = false;
    let pic = paper.toDataURL('image/png'); if (pic.length > 4.5e6) pic = paper.toDataURL('image/jpeg', .92);  // a sheet full of spray
    await S.call('appdata.set', { key: 'sheet', value: { pic, name: $('#name').value } }).catch(() => { changed = true; });
  }
  S.on('closing', keep); document.addEventListener('visibilitychange', () => { if (document.hidden) keep(); }); window.addEventListener('blur', () => finish()); setInterval(keep, 60000);
  $('#name').addEventListener('change', () => { changed = true; });

  function fit() {
    const r = $('#desk').getBoundingClientRect(), gap = Math.max(16, r.height * .03), z = Math.min((r.width - gap * 2 - 14) / W, (r.height - gap * 1.4 - 34) / H, 1), w = Math.round(W * z), h = Math.round(H * z);
    Object.assign(sheet.style, { width: w + 4 + 'px', height: h + 4 + 'px', left: Math.round((r.width - w) / 2 - 7) + 'px', top: Math.round((r.height - h + 20) / 2 - 5) + 'px' });
  }
  (async function () {
    c.fillStyle = k.fillStyle = '#ffffff'; c.fillRect(0, 0, W, H); k.fillRect(0, 0, W, H);
    $('#undo').innerHTML = S.icon('undo'); $('#redo').innerHTML = S.icon('redo'); S.art.under($('#mat')); draw(); buttons(); fit(); new ResizeObserver(fit).observe($('#desk'));
    const old = await S.call('appdata.get', { key: 'sheet' }).catch(() => null);
    if (old && /^data:image\/(png|jpeg)/.test(old.pic || '')) await new Promise(ok => { const i = new Image(); i.onload = () => { c.drawImage(i, 0, 0); k.drawImage(i, 0, 0); ok(); }; i.onerror = ok; i.src = old.pic; });
    if (old && old.name) $('#name').value = old.name;
    window.__paint = { get steps() { return [back.length, forth.length, weight]; } }; document.body.dataset.ready = '1';
  })();
})();
