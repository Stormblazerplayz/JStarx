/* Drawings used by the desktop and the apps: the mats (wallpapers), the things lying on them, and the
   robot board. Mats are painted once on a canvas at the exact size of the screen: lines stay sharp on
   every screen, and there are no picture files to load. */
(function () {
  'use strict';
  const S = window.StarX;
  const A = S.art = {};
  const INK = '#14181a', YELLOW = '#ffc52e', RED = '#d6402b', GREEN = '#41c26b', BLUE = '#2f6fd6', STEEL = '#cfd3d5', PAPER = '#fbfbf7';
  const FONT = '"Barlow Semi Condensed", sans-serif';

  /** The names shown in Settings and Welcome. */
  A.mats = [
    { id: 'mat', name: 'Cutting mat' },
    { id: 'blueprint', name: 'Blueprint' },
    { id: 'plywood', name: 'Wooden bench' },
    { id: 'graph', name: 'Graph paper' },
    { id: 'slate', name: 'Night mat' },
  ];

  /* ------------------------------------------------------------------ small canvas helpers */
  function path(c, d, fill, stroke, width) {
    const p = new Path2D(d);
    if (fill) { c.fillStyle = fill; c.fill(p); }
    if (stroke) { c.strokeStyle = stroke; c.lineWidth = width || 2; c.stroke(p); }
  }
  function disc(c, x, y, r, fill, stroke, width) {
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2);
    if (fill) { c.fillStyle = fill; c.fill(); }
    if (stroke) { c.strokeStyle = stroke; c.lineWidth = width || 2; c.stroke(); }
  }
  function line(c, pts, stroke, width, dash) {
    c.beginPath(); pts.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]));
    c.setLineDash(dash || []); c.strokeStyle = stroke; c.lineWidth = width || 1; c.stroke(); c.setLineDash([]);
  }
  function text(c, str, x, y, size, color, align, weight) {
    c.font = `${weight || 600} ${size}px ${FONT}`; c.fillStyle = color; c.textAlign = align || 'left'; c.textBaseline = 'alphabetic';
    c.fillText(str, x, y);
  }
  /** Draw something at (x, y), turned and scaled. `shadow` paints its outline once, hard, on the desk. */
  function put(c, x, y, turn, scale, outline, draw) {
    c.save(); c.translate(x, y); c.rotate(turn * Math.PI / 180); c.scale(scale, scale);
    if (outline) {
      c.save();
      const a = -turn * Math.PI / 180, d = 7 / scale * Math.max(.6, scale);  // the light always comes from the top left
      c.translate(d * (Math.cos(a) - Math.sin(a)), d * (Math.sin(a) + Math.cos(a)));
      outline(c, 'rgba(6,20,18,.42)'); c.restore();
    }
    draw(c); c.restore();
  }
  function random(seed) { let n = seed; return () => { n = (n * 16807) % 2147483647; return (n - 1) / 2147483646; }; }

  /* ------------------------------------------------------------------ things on the bench */
  const DRIVER = 'M-150 -14a10 10 0 0 1 10-10h88l16 9h22v10h142l14-4h12v18h-12l-14-4h-142v10h-22l-16 9h-88a10 10 0 0 1-10-10z';
  function screwdriver(c, x, y, turn, scale) {
    put(c, x, y, turn, scale, (k, col) => path(k, DRIVER, col), k => {
      path(k, 'M-14 -5h142l14-4h12v18h-12l-14-4h-142z', STEEL, INK, 2);
      path(k, 'M-150 -14a10 10 0 0 1 10-10h88l16 9h22v30h-22l-16 9h-88a10 10 0 0 1-10-10z', YELLOW, INK, 2.5);
      path(k, 'M-136 -12h78M-136 0h84M-136 12h78', null, '#b98503', 5);
      path(k, 'M-36 -15h22v30h-22z', INK);
    });
  }
  function wheel(c, x, y, scale) {
    put(c, x, y, 12, scale, (k, col) => disc(k, 0, 0, 74, col), k => {
      disc(k, 0, 0, 74, '#20272a', INK, 2.5);
      for (let i = 0; i < 28; i++) { k.save(); k.rotate(i * Math.PI / 14); k.fillStyle = '#39434750'; k.fillRect(-3, -72, 6, 13); k.restore(); }
      disc(k, 0, 0, 50, YELLOW, INK, 2.5);
      for (let i = 0; i < 5; i++) {
        k.save(); k.rotate(i * Math.PI * 2 / 5);
        path(k, 'M-9 -18L-15 -40A43 43 0 0 1 15 -40L9 -18A20 20 0 0 0 -9 -18z', '#20272a', INK, 2); k.restore();
      }
      disc(k, 0, 0, 9, STEEL, INK, 2); k.fillStyle = INK; k.fillRect(-5, -1.5, 10, 3);
    });
  }
  function servo(c, x, y, turn, scale) {
    const body = 'M-44 -26h88v52h-88zM-64 -14h128v10h-128z';
    put(c, x, y, turn, scale, (k, col) => path(k, body, col), k => {
      [['#8a5a2b', -8], [RED, 0], [YELLOW, 8]].forEach(([col, dy]) => path(k, `M44 ${6 + dy}C96 ${6 + dy} 92 ${62 + dy} 150 ${56 + dy}`, null, col, 6));
      path(k, 'M146 40h26v34h-26z', INK);
      path(k, 'M-64 -14h128v10h-128z', '#2459b3', INK, 2); path(k, 'M-44 -26h88v52h-88z', BLUE, INK, 2.5);
      disc(k, -54, -9, 3, PAPER); disc(k, 54, -9, 3, PAPER);
      path(k, 'M-34 4h44v14h-44z', PAPER, INK, 1.5); path(k, 'M-28 11h32', null, INK, 2);
      disc(k, -18, -26, 15, '#2459b3', INK, 2);
      path(k, 'M-25 -28L-18 -88A7 7 0 0 1 -4 -88L-9 -24A9 9 0 0 1 -25 -28z', PAPER, INK, 2);
      [-82, -68, -54].forEach((y2, i) => disc(k, -11.5 - i * 1.4, y2, 2.4, INK));
    });
  }
  function led(c, x, y, turn, scale) {
    put(c, x, y, turn, scale, (k, col) => path(k, 'M-16 14v-22a16 16 0 0 1 32 0v22h5v8h-42v-8z', col), k => {
      path(k, 'M-7 20v46M7 20v32l6 6v14', null, STEEL, 4);
      path(k, 'M-16 14v-22a16 16 0 0 1 32 0v22z', RED, INK, 2); path(k, 'M-21 14h42v8h-42z', '#b93321', INK, 2);
      path(k, 'M-8 6v-13a8 8 0 0 1 5-7', null, '#ffb3a6', 3);
    });
  }
  function resistor(c, x, y, turn, scale) {
    const body = 'M-30 -9a9 9 0 0 1 9-3l7 3h28l7-3a9 9 0 0 1 9 3v18a9 9 0 0 1-9 3l-7-3h-28l-7 3a9 9 0 0 1-9-3z';
    put(c, x, y, turn, scale, (k, col) => { path(k, body, col); path(k, 'M-90 0h180', null, col, 4); }, k => {
      path(k, 'M-90 0h180', null, STEEL, 4); path(k, body, '#ecd3a0', INK, 2);
      [[-20, '#8a5a2b'], [-8, INK], [4, RED], [18, YELLOW]].forEach(([dx, col]) => { k.fillStyle = col; k.fillRect(dx, -9, 5, 18); });
    });
  }
  const hex = r => 'M' + [0, 1, 2, 3, 4, 5].map(i => `${(r * Math.cos(i * Math.PI / 3)).toFixed(1)} ${(r * Math.sin(i * Math.PI / 3)).toFixed(1)}`).join('L') + 'z';
  function nut(c, x, y, turn, scale) {
    put(c, x, y, turn, scale, (k, col) => path(k, hex(20), col), k => { path(k, hex(20), STEEL, INK, 2.5); disc(k, 0, 0, 13, '#aeb5b8', INK, 1.5); disc(k, 0, 0, 9, '#26302f', INK, 2); });
  }
  function bolt(c, x, y, turn, scale) {
    const shape = 'M-34 -14h14v9h50l6 5-6 5h-50v9h-14z';
    put(c, x, y, turn, scale, (k, col) => path(k, shape, col), k => {
      path(k, shape, STEEL, INK, 2.5); path(k, 'M-34 -5h14M-34 5h14', null, '#8b9294', 2);
      path(k, 'M-12 -5l4 10M-3 -5l4 10M6 -5l4 10M15 -5l4 10M24 -5l3 8', null, '#8b9294', 2);
    });
  }
  function wires(c, x, y, scale) {
    put(c, x, y, 0, scale, null, k => {
      const runs = [[RED, 'M0 0C70 -60 130 50 210 -8'], [YELLOW, 'M2 16C60 90 150 10 206 70'], [BLUE, 'M-4 34C30 130 110 120 196 128']];
      runs.forEach(([, d]) => { k.save(); k.translate(6, 7); path(k, d, null, 'rgba(6,20,18,.42)', 8); k.restore(); });
      runs.forEach(([col, d]) => { path(k, d, null, INK, 10); path(k, d, null, col, 6.5); });
      [[0, 0, -40], [210, -8, -12], [2, 16, 42], [206, 70, 46], [-4, 34, 68], [196, 128, 8]].forEach(([px, py, a], i) => {
        k.save(); k.translate(px, py); k.rotate((a + (i % 2 ? 0 : 180)) * Math.PI / 180);
        path(k, 'M24 -2h12v4h-12z', '#c9a227'); path(k, 'M-2 -6h27v12h-27z', INK); k.restore();
      });
    });
  }
  function pencil(c, x, y, turn, scale) {
    const all = 'M-150 -11h252l34 11-34 11h-252z';
    put(c, x, y, turn, scale, (k, col) => path(k, all, col), k => {
      path(k, 'M102 -11l34 11-34 11z', '#ecd3a0', INK, 2); path(k, 'M124 -3.9l12 3.9-12 3.9z', INK);
      path(k, 'M-112 -11h214v22h-214z', GREEN, INK, 2); path(k, 'M-112 -4h214', null, '#2f9a52', 7);
      path(k, 'M-130 -11h18v22h-18z', STEEL, INK, 2); path(k, 'M-150 -11h20v22h-20z', RED, INK, 2);
    });
  }

  /* ------------------------------------------------------------------ the robot, as a line drawing */
  function robotPlan(c, x, y, scale, col, soft) {
    c.save(); c.translate(x, y); c.scale(scale, scale); c.lineJoin = 'round'; c.lineCap = 'round';
    const p = (d, w) => path(c, d, null, col, w || 2.5);
    // body: two plates on posts
    p('M70 262h372v16h-372zM96 210h320v14h-320zM112 224v38M256 224v38M400 224v38M70 278l14 34h344l14-34');
    // wheels
    [[146, 326], [366, 326]].forEach(([wx, wy]) => {
      disc(c, wx, wy, 58, null, col, 3); disc(c, wx, wy, 42, null, col, 2); disc(c, wx, wy, 9, null, col, 2);
      for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3; disc(c, wx + 26 * Math.cos(a), wy + 26 * Math.sin(a), 6, null, col, 1.6); }
      line(c, [[wx - 72, wy], [wx + 72, wy]], soft, 1.4, [14, 5, 3, 5]); line(c, [[wx, wy - 72], [wx, wy + 72]], soft, 1.4, [14, 5, 3, 5]);
    });
    // the Jetson with its cooling fins
    p('M120 196h128v14h-128zM132 156h104v40h-104z'); for (let i = 1; i < 10; i++) p(`M${132 + i * 10.4} 156v32`, 1.6);
    // the arm
    p('M306 176h84v34h-84z'); disc(c, 348, 158, 20, null, col, 3); disc(c, 348, 158, 6, null, col, 2);
    p('M330 150L270 46M364 148L304 30'); disc(c, 287, 36, 19, null, col, 3); disc(c, 287, 36, 6, null, col, 2);
    p('M294 18L444 -14M296 54L448 18'); disc(c, 448, 2, 16, null, col, 3); disc(c, 448, 2, 5, null, col, 2);
    p('M462 -6l34-16 40 8M462 12l36 20 38-10M536 -14v10M536 22v-10');
    // the camera and what it sees
    p('M416 217h26v-9M424 176h44v32h-44zM468 182l16-6v32l-16-6z'); line(c, [[484, 180], [600, 120]], soft, 1.6, [9, 7]); line(c, [[484, 204], [600, 262]], soft, 1.6, [9, 7]);
    // measurements
    const arrow = (ax, ay, dx, dy) => p(`M${ax + dx * 10 - dy * 5} ${ay + dy * 10 - dx * 5}L${ax} ${ay}L${ax + dx * 10 + dy * 5} ${ay + dy * 10 + dx * 5}`, 2);
    line(c, [[88, 400], [88, 440]], soft, 1.6); line(c, [[424, 400], [424, 440]], soft, 1.6); line(c, [[88, 428], [424, 428]], col, 1.8);
    arrow(88, 428, 1, 0); arrow(424, 428, -1, 0);
    line(c, [[20, 384], [46, 384]], soft, 1.6); line(c, [[20, 17], [262, 17]], soft, 1.4, [5, 6]); line(c, [[32, 17], [32, 384]], col, 1.8);
    arrow(32, 17, 0, 1); arrow(32, 384, 0, -1);
    text(c, '25 cm', 256, 421, 21, col, 'center');
    c.save(); c.translate(25, 206); c.rotate(-Math.PI / 2); text(c, '27 cm', 0, 0, 21, col, 'center'); c.restore();
    [['Jetson Nano', 118, 112, 160, 156], ['Arm', 176, -14, 262, 22], ['Camera', 516, 300, 446, 208], ['Gripper', 560, -40, 524, -12]].forEach(([t, tx, ty, lx, ly]) => {
      const right = tx > lx; line(c, [[tx + (right ? -6 : 8), ty + 6], [lx, ly]], soft, 1.6); disc(c, lx, ly, 3.4, col);
      text(c, t, tx, ty, 21, col, right ? 'left' : 'center');
    });
    c.restore();
  }

  /* ------------------------------------------------------------------ rulers and grids */
  function grid(c, o, minor, major) {
    const { x0, y0, w, h, u } = o;
    for (let i = 0, x = x0; x <= w; i++, x += u) { c.fillStyle = i % 5 ? minor : major; c.fillRect(x, y0, i % 5 ? 1 : 2, h - y0); }
    for (let i = 0, y = y0; y <= h; i++, y += u) { c.fillStyle = i % 5 ? minor : major; c.fillRect(x0, y, w - x0, i % 5 ? 1 : 2); }
  }
  function rulers(c, o, col, numbers) {
    const { x0, y0, w, h, u } = o, t = u / 5;
    c.fillStyle = col;
    for (let i = 0; x0 + i * t <= w; i++) { const l = i % 5 ? .2 : .36; c.fillRect(Math.round(x0 + i * t), Math.round(y0 - u * l), 1, Math.round(u * l)); }
    for (let i = 0; y0 + i * t <= h; i++) { const l = i % 5 ? .2 : .36; c.fillRect(Math.round(x0 - u * l), Math.round(y0 + i * t), Math.round(u * l), 1); }
    if (!numbers) return;
    for (let i = 5; x0 + i * u < w; i += 5) text(c, i, x0 + i * u + 4, y0 - u * .4, u * .36, col, 'left', 500);
    for (let i = 5; y0 + i * u < h; i += 5) text(c, i, x0 - u * .42, y0 + i * u + u * .36, u * .36, col, 'right', 500);
  }
  function brand(c, o, col, line2) {
    const { u } = o, x = o.bx, y = o.by;
    text(c, 'JStarx', x, y, u * .72, col, 'right', 700); text(c, line2, x, y + u * .48, u * .36, col, 'right', 500);
    c.save(); c.translate(x - c.measureText(line2).width - u * .9, y - u * .1); c.scale(u / 130, u / 130);
    path(c, 'M0 -60Q8 -8 60 0Q8 8 0 60Q-8 8 -60 0Q-8 -8 0 -60z', col); c.restore();
  }
  /** Angle lines and a quarter protractor in the bottom left corner, like on a real cutting mat. */
  function angles(c, o, col) {
    const { x0, w, h, u } = o, L = Math.hypot(w, h), x = x0, y = h - u * .5;
    c.save(); c.beginPath(); c.rect(x0, o.y0, w, h); c.clip();
    [30, 45, 60].forEach(a => {
      const r = a * Math.PI / 180; line(c, [[x, y], [x + L * Math.cos(r), y - L * Math.sin(r)]], col, 1.3);
      const d = u * (a === 45 ? 13.4 : 12.6); text(c, a + '\u00b0', x + d * Math.cos(r) + 5, y - d * Math.sin(r) - 5, u * .4, col);
    });
    [5.5, 11].forEach(r => { c.beginPath(); c.arc(x, y, r * u, -Math.PI / 2, 0); c.strokeStyle = col; c.lineWidth = 1.3; c.stroke(); });
    for (let a = 0; a <= 90; a += 2.5) { const r = a * Math.PI / 180, l = a % 10 ? .18 : .36; line(c, [[x + 5.5 * u * Math.cos(r), y - 5.5 * u * Math.sin(r)], [x + (5.5 - l) * u * Math.cos(r), y - (5.5 - l) * u * Math.sin(r)]], col, 1); }
    [3, 2, 1].forEach(r => { c.beginPath(); c.arc(w - u * 6, h - u * 5, r * u, 0, Math.PI * 2); c.strokeStyle = col; c.lineWidth = 1.3; c.stroke(); });
    c.restore();
  }

  /* ------------------------------------------------------------------ the five mats */
  const PAINT = {
    mat(c, o) {
      c.fillStyle = '#1d5850'; c.fillRect(0, 0, o.w, o.h);
      grid(c, o, '#2a675e', '#47877b'); angles(c, o, '#47877b'); rulers(c, o, '#b9dcd4', true);
      brand(c, o, '#7fb5a9', 'Cutting mat, 1 cm squares');
    },
    slate(c, o) {
      c.fillStyle = '#1f2528'; c.fillRect(0, 0, o.w, o.h);
      grid(c, o, '#2a3236', '#3f4a4f'); angles(c, o, '#3f4a4f'); rulers(c, o, '#8d999c', true);
      brand(c, o, '#69767a', 'Night mat, 1 cm squares');
    },
    blueprint(c, o) {
      c.fillStyle = '#1d4b85'; c.fillRect(0, 0, o.w, o.h);
      grid(c, o, '#27588f', '#35689f'); rulers(c, o, '#b8d3f3', true);
      const { x0, y0, w, h, u } = o, white = '#cfe2fa';
      line(c, [[x0 + u * .5, y0 + u * .5], [w - u * .5, y0 + u * .5], [w - u * .5, h - u * .5], [x0 + u * .5, h - u * .5], [x0 + u * .5, y0 + u * .5]], '#7fa8d8', 1.6);
      const bx = o.bx - u * 8, by = o.by - u * 1.5;
      c.fillStyle = '#1d4b85'; c.fillRect(bx, by, u * 8, u * 2);
      line(c, [[bx, by], [bx + u * 8, by], [bx + u * 8, by + u * 2], [bx, by + u * 2], [bx, by]], '#7fa8d8', 1.6);
      line(c, [[bx, by + u], [bx + u * 8, by + u]], '#7fa8d8', 1.2); line(c, [[bx + u * 5, by], [bx + u * 5, by + u * 2]], '#7fa8d8', 1.2);
      text(c, 'Robot with arm', bx + u * .3, by + u * .68, u * .5, white); text(c, 'JStarx', bx + u * 5.3, by + u * .68, u * .5, white);
      text(c, 'Side view', bx + u * .3, by + u * 1.66, u * .42, white, 'left', 500); text(c, 'Scale 1 : 4', bx + u * 5.3, by + u * 1.66, u * .42, white, 'left', 500);
    },
    graph(c, o) {
      c.fillStyle = '#f4f5ee'; c.fillRect(0, 0, o.w, o.h);
      grid(c, o, '#dbe6ea', '#b9d0dc'); rulers(c, o, '#7f99a6', true);
      line(c, [[o.x0 + o.u * 1.5, 0], [o.x0 + o.u * 1.5, o.h]], '#e59a8e', 2);
      brand(c, o, '#8fa8b4', 'Graph paper, 1 cm squares');
    },
    plywood(c, o) {
      const { w, h, u, x0, y0 } = o, rnd = random(77), tones = ['#d8ac71', '#d2a466', '#dcb37c', '#d5a96d'];
      const board = Math.round(u * 5.4);
      for (let i = 0, y = y0; y < h; i++, y += board) {
        c.fillStyle = tones[i % 4]; c.fillRect(0, y, w, board);
        c.save(); c.beginPath(); c.rect(0, y, w, board); c.clip();
        const kx = x0 + (w - x0) * (.15 + .7 * rnd()), ky = y + board * (.3 + .4 * rnd());  // a knot, with the grain flowing around it
        for (let g = 0; g < 13; g++) {
          const gy = y + board * (g + .5) / 13, side = gy < ky ? -1 : 1, near = Math.exp(-Math.pow((gy - ky) / (board * .2), 2)), push = side * near * board * .17;
          const wob = () => (rnd() - .5) * board * .05;
          c.beginPath(); c.moveTo(0, gy + wob());
          c.bezierCurveTo(w * .12, gy + wob(), kx - u * 2.9, gy - push * .31, kx - u * 1.7, gy + push * .35);
          c.quadraticCurveTo(kx, gy + push * 1.3, kx + u * 1.7, gy + push * .35);
          c.bezierCurveTo(kx + u * 2.9, gy - push * .31, w * .9, gy + wob(), w, gy + wob());
          c.strokeStyle = g % 3 ? '#c4935388' : '#b9854599'; c.lineWidth = g % 3 ? 1.4 : 2.4; c.stroke();
        }
        c.save(); c.translate(kx, ky); c.scale(1.5, 1);
        disc(c, 0, 0, u * .42, '#b07c40'); disc(c, 0, 0, u * .24, '#8e5f2d'); c.restore();
        c.restore();
        c.fillStyle = '#a5763c'; c.fillRect(0, y, w, 2);
        [x0 + u * .7, w - u * .7].forEach(sx => [.2, .8].forEach(f => {
          const sy = y + board * f; disc(c, sx, sy, u * .2, '#b98a4f'); disc(c, sx, sy, u * .15, STEEL, '#7d5a2e', 1.5);
          c.save(); c.translate(sx, sy); c.rotate(rnd() * 3); c.fillStyle = '#59636680'; c.fillRect(-u * .1, -1, u * .2, 2); c.fillRect(-1, -u * .1, 2, u * .2); c.restore();
        }));
      }
      c.fillStyle = '#dfe2e1'; c.fillRect(0, 0, w, y0); c.fillRect(0, 0, x0, h); c.fillStyle = '#8b9294'; c.fillRect(x0, y0, w, 2); c.fillRect(x0, y0, 2, h);
      rulers(c, o, '#3c4548', true);
    },
  };
  /** What lies in the free corner at the bottom left of each mat (bx, by = the corner; s = size). */
  const THINGS = {
    mat(c, x, y, s) {
      screwdriver(c, x + 190 * s, y - 70 * s, -9, s); wheel(c, x + 92 * s, y - 218 * s, s); led(c, x + 226 * s, y - 262 * s, 18, s * .9);
      wires(c, x + 300 * s, y - 300 * s, s * .9); servo(c, x + 470 * s, y - 64 * s, -7, s); nut(c, x + 712 * s, y - 118 * s, 10, s);
      bolt(c, x + 640 * s, y - 196 * s, -24, s); resistor(c, x + 610 * s, y - 282 * s, -28, s * .9);
    },
    slate(c, x, y, s) { THINGS.mat(c, x, y, s); },
    plywood(c, x, y, s) { pencil(c, x + 210 * s, y - 62 * s, -5, s); wheel(c, x + 110 * s, y - 210 * s, s); servo(c, x + 330 * s, y - 190 * s, -6, s); bolt(c, x + 470 * s, y - 74 * s, -20, s); nut(c, x + 548 * s, y - 92 * s, 0, s); nut(c, x + 590 * s, y - 58 * s, 24, s * .8); },
    blueprint(c, x, y, s) { robotPlan(c, x + 10 * s, y - 470 * s, s * .98, '#cfe2fa', '#8db4e2'); },
    graph(c, x, y, s) { robotPlan(c, x + 30 * s, y - 470 * s, s * .98, '#46525a', '#93a3ab'); pencil(c, x + 560 * s, y - 44 * s, -24, s); },
  };

  /** Paint a mat on a canvas. o: {w, h} size in pixels, unit: one square, left: where the desk starts
      (right of the tool rail), things: false for the plain mat, floor: room kept free under the things
      (the strips at the bottom of the desk), tall: how high the free corner for the things is,
      markX, markY: where the maker's mark of the mat ends. */
  A.paintMat = function (canvas, id, o = {}) {
    const w = o.w || canvas.width, h = o.h || canvas.height, u = Math.max(4, Math.round(o.unit || 40));
    canvas.width = w; canvas.height = h;
    const c = canvas.getContext('2d');
    const geo = { w, h, u, x0: Math.round((o.left || 0) + u * .8), y0: Math.round(u * .8), bx: o.markX || w - u * .7, by: o.markY || h - u * .9 };
    (PAINT[id] || PAINT.mat)(c, geo);
    if (o.things === false) return;
    const s = Math.min(u / 40, (o.tall || 1e9) / (id === 'blueprint' || id === 'graph' ? 500 : 350));
    if (s > u / 95) (THINGS[id] || THINGS.mat)(c, geo.x0 + u * .6, h - (o.floor || 0) - u * .2, s);
  };
  /** The user's own mat under a whole page (the games and the small apps lie on it). Follows the window and the settings. */
  A.under = function (canvas) {
    let before = '';
    const paint = () => {
      const k = window.devicePixelRatio || 1, w = Math.round(innerWidth * k), h = Math.round(innerHeight * k), id = (S.settings.appearance || {}).mat || 'mat', key = [w, h, id].join();
      if (key === before || !w || !h) return; before = key;
      A.paintMat(canvas, id, { w, h, unit: 40 * k, things: false, markX: 1e5 });
    };
    A.ready().then(paint); window.addEventListener('resize', paint); S.on('settings', paint);
  };
  /* ------------------------------------------------------------------ the board on the "My Jetson" card */
  /** The Jetson on its board, as SVG. kind: "robot" (the carrier board with motors) or "kit" (the bare developer kit).
      Parts that show live numbers have an id, so A.boardLive can fill them in. */
  A.board = function (kind, cores) {
    const n = Math.max(1, Math.min(8, cores || 4)), robot = kind !== 'kit';
    const B = '#1c2428', TRACE = '#2f4a47', GOLD = '#c9a227';
    const label = (x, y, t, end) => `<text x="${x}" y="${y}" class="lab"${end ? ' text-anchor="end"' : ''}>${t}</text>`;
    const lead = (x1, y1, x2, y2) => `<path d="M${x1} ${y1}L${x2} ${y2}" class="lead"/><circle cx="${x1}" cy="${y1}" r="4" class="dot"/>`;
    const port = (x, y, w, h, inner) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3" fill="${STEEL}" stroke="${INK}" stroke-width="2"/>${inner}`;
    const plug = (id, x, w, y) => `<g id="${id}" class="plug" hidden><path d="M${x + w / 2} ${y - 14}V-4" stroke="#39434a" stroke-width="9"/>
      <rect x="${x + 7}" y="${y - 18}" width="${w - 14}" height="22" rx="2" fill="#39434a" stroke="${INK}" stroke-width="2"/></g>`;
    let s = `<svg viewBox="0 0 680 344" class="board" role="img" aria-label="The parts of this Jetson">`;
    // cables first, so the ports sit over them
    s += plug('plug-usb1', 146, 50, 42) + plug('plug-usb2', 204, 50, 42) + plug('plug-hdmi', 304, 72, 46) + plug('plug-eth', 434, 58, 40);
    s += `<rect x="96" y="58" width="490" height="264" rx="12" fill="${B}" stroke="${INK}" stroke-width="3"/>`;
    for (const y of [104, 122, 140, 236, 254]) s += `<path d="M118 ${y}h56l16 16h30M462 ${y + 6}h28l16-16h26" stroke="${TRACE}" stroke-width="3" fill="none"/>`;
    for (const x of [232, 268, 304, 340, 376, 412]) s += `<path d="M${x} 62v28l10 10v14" stroke="${TRACE}" stroke-width="3" fill="none"/>`;
    for (const [x, y] of [[116, 78], [566, 78], [116, 302], [566, 302]]) s += `<circle cx="${x}" cy="${y}" r="8" fill="${PAPER}" stroke="${GOLD}" stroke-width="5"/>`;
    // ports along the top
    s += `<g id="part-usb">${[146, 204].map(x => port(x, 42, 50, 44, `<rect x="${x + 8}" y="50" width="34" height="11" fill="${BLUE}"/><rect x="${x + 8}" y="68" width="34" height="11" fill="${BLUE}"/>`)).join('')}</g>`;
    s += `<g id="part-hdmi">${port(304, 46, 72, 32, `<path d="M316 54h48v8l-7 8h-34l-7-8z" fill="${INK}"/>`)}</g>`;
    s += `<g id="part-eth">${port(434, 40, 58, 50, `<path d="M444 50h38v22h-8v8h-22v-8h-8z" fill="${INK}"/><rect id="eth-lamp" x="446" y="83" width="10" height="4" fill="#8b9092"/>`)}</g>`;
    s += label(262, 34, 'USB') + label(383, 34, 'HDMI') + label(500, 34, 'Ethernet');
    // the Jetson module: memory chips, cooling fins, the processor with a bar for every core
    s += `<rect x="208" y="112" width="264" height="140" rx="6" fill="#1d6b56" stroke="#0c0f10" stroke-width="2.5"/>`;
    s += `<g id="part-mem">${[[218, 122], [218, 184], [418, 122], [418, 184]].map(([x, y], i) =>
      `<rect x="${x}" y="${y}" width="44" height="52" rx="2" fill="#0f1517" stroke="#0c0f10" stroke-width="2"/><rect class="ram" data-i="${i}" x="${x + 5}" y="${y + 47}" width="34" height="0" fill="${BLUE}"/>`).join('')}</g>`;
    s += `<g id="part-heat"><rect x="272" y="118" width="136" height="128" rx="3" fill="#0f1517" stroke="#0c0f10" stroke-width="2"/>`;
    for (let i = 0; i < 4; i++) s += `<path d="M${279 + i * 6} 124v116M${383 + i * 6} 124v116" class="fin"/>`;
    s += `</g><g id="part-cpu"><rect x="302" y="134" width="76" height="96" rx="3" fill="#3a444a" stroke="#9aa2a5" stroke-width="5" stroke-dasharray="3 4"/>`;
    const gap = n > 4 ? 3 : 5, bw = (64 - gap * (n - 1)) / n;
    for (let i = 0; i < n; i++) {
      const x = (308 + i * (bw + gap)).toFixed(1);
      s += `<rect x="${x}" y="142" width="${bw.toFixed(1)}" height="80" fill="#14191b"/><rect class="core" data-i="${i}" x="${x}" y="221" width="${bw.toFixed(1)}" height="1" fill="${YELLOW}"/>`;
    }
    s += `</g><g id="part-disk"><path d="M${robot ? 484 : 484} 196h34l8 8v34h-42z" fill="${YELLOW}" stroke="${INK}" stroke-width="2.5"/><path d="M491 202v8M498 202v8M505 202v8M512 202v8" stroke="${INK}" stroke-width="2.5"/>
      <text x="505" y="230" text-anchor="middle" class="on" fill="${INK}" style="fill:${INK}">SD</text></g>`;
    // the long row of pins
    let pins = '';
    for (let i = 0; i < (robot ? 13 : 15); i++) pins += `<circle cx="546" cy="${104 + i * 14.4}" r="4.3"/><circle cx="562" cy="${104 + i * 14.4}" r="4.3"/>`;
    s += `<g id="part-pins"><rect x="535" y="93" width="38" height="${robot ? 196 : 224}" rx="3" fill="#0f1517"/><g fill="${GOLD}">${pins}</g></g>` + lead(574, 190, 612, 190) + label(618, 196, 'Pins');
    if (robot) {
      s += `<g id="part-battery"><rect x="78" y="104" width="58" height="58" fill="${BLUE}" stroke="${INK}" stroke-width="2"/><circle cx="107" cy="120" r="9" fill="${STEEL}"/><circle cx="107" cy="146" r="9" fill="${STEEL}"/>
        <path d="M102 120h10M102 146h10" stroke="${INK}" stroke-width="2.5"/></g>` + label(70, 139, 'Battery', true);
      s += `<g id="part-buzzer"><circle cx="164" cy="222" r="30" fill="#0c0f10" stroke="#39434a" stroke-width="2"/><circle cx="164" cy="222" r="6" fill="#8b9092"/></g>` + lead(136, 222, 76, 222) + label(70, 228, 'Buzzer', true);
      for (let i = 0; i < 4; i++) {
        const x = 140 + i * 100;
        s += `<text x="${x + 38}" y="296" text-anchor="middle" class="on">Motor ${i + 1}</text><rect x="${x}" y="304" width="76" height="28" rx="2" fill="#eceee8" stroke="${INK}" stroke-width="2"/>` +
          [0, 1, 2, 3].map(k => `<rect x="${x + 11 + k * 15}" y="311" width="7" height="14" fill="#8b9092"/>`).join('');
      }
    } else {
      s += `<g id="part-battery"><rect x="80" y="104" width="52" height="44" rx="3" fill="#0f1517" stroke="${INK}" stroke-width="2"/><circle cx="98" cy="126" r="12" fill="#39434a"/><circle cx="98" cy="126" r="4" fill="${GOLD}"/></g>` + label(72, 132, 'Power', true);
      s += `<g id="part-camera"><rect x="128" y="196" width="18" height="78" fill="#eceee8" stroke="${INK}" stroke-width="2"/><rect x="146" y="202" width="8" height="66" fill="#8a5a2b"/></g>` + lead(126, 236, 76, 236) + label(70, 242, 'Camera', true);
      s += port(292, 304, 46, 24, `<rect x="302" y="310" width="26" height="9" fill="${INK}"/>`) + `<text x="348" y="312" class="on">Micro USB</text>`;
    }
    return s + '</svg>';
  };
  /** Show live numbers on a board: every core's bar, filled memory chips, warm fins, plugged-in cables. */
  A.boardLive = function (svg, stats, plugged) {
    const $ = sel => svg.querySelector(sel);
    if (stats) {
      svg.querySelectorAll('.core').forEach((el, i) => {
        const use = Math.max(1, .8 * ((stats.cores || [])[i] || 0));
        el.setAttribute('height', use.toFixed(1)); el.setAttribute('y', (222 - use).toFixed(1));
      });
      const m = stats.memory || {}, part = m.total ? 4 * m.used / m.total : 0;
      svg.querySelectorAll('.ram').forEach((el, i) => {
        const h = 42 * Math.max(0, Math.min(1, part - i)), base = i % 2 ? 231 : 169;
        el.setAttribute('height', h.toFixed(1)); el.setAttribute('y', (base - h).toFixed(1));
      });
      const t = stats.temp;
      $('#part-heat').style.setProperty('--fin', t == null || t < 60 ? '#5f6b6f' : t < 75 ? YELLOW : RED);
    }
    if (plugged) {
      const show = (id, on) => { const el = $('#' + id); if (on) el.removeAttribute('hidden'); else el.setAttribute('hidden', ''); };
      show('plug-usb1', plugged.usb.length > 0); show('plug-usb2', plugged.usb.length > 1);
      show('plug-hdmi', plugged.hdmi); show('plug-eth', plugged.ethernet === 'cable');
      $('#eth-lamp').setAttribute('fill', plugged.ethernet === 'cable' ? GREEN : '#8b9092');
    }
  };

  /** The fonts must be there before text is painted on a canvas. */
  A.ready = () => S.fonts;
})();
