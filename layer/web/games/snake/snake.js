/* Wire Snake: a green wire crawls over a breadboard and collects lights. Every eight lights somebody plugs a chip
   into the board, and a battery that turns up now and then is worth five lights. */
(function () {
  'use strict';
  const G = window.Game, S = window.StarX, { INK, GREEN, RED, YELLOW, BLUE, STEEL, PAPER } = G;
  const C = 40, COLS = 32, ROWS = 20, X0 = 44, Y0 = 84, W = COLS * C + X0 * 2, H = ROWS * C + Y0 * 2;
  const LIGHTS = [RED, YELLOW, BLUE, '#ffffff'], CHIPS = ['NE555', 'LM358', 'L298N', 'ATTINY85', '74HC595', 'ULN2003'], PER_CHIP = 8;
  const PACE = [.15, .115, .088];
  let wire, tail, dir, turns, light, battery, chips, eaten, pace, clock, why, worth;
  const mid = (x, o) => o + x * C + C / 2, X = x => mid(x, X0), Y = y => mid(y, Y0);
  const cellAt = p => G.redo(X0 + p.x * C, Y0 + p.y * C, C, C), spot = (p, r) => G.area(p.x - r, p.y - r, r * 2, r * 2);
  const on = (p, c) => p.x >= c.x && p.x < c.x + c.w && p.y >= c.y && p.y < c.y + c.h;

  /* ---------------------------------------------------------------- the rules */
  const taken = p => wire.some(s => s.x === p.x && s.y === p.y) || chips.some(c => on(p, c)) || (light && light.x === p.x && light.y === p.y) || (battery && battery.x === p.x && battery.y === p.y);
  function free() { for (let i = 0; i < 4000; i++) { const p = { x: Math.floor(Math.random() * COLS), y: Math.floor(Math.random() * ROWS) }; if (!taken(p)) return p; } return null; }
  const newLight = () => { const old = light; light = null; const p = free(); if (p) light = Object.assign(p, { colour: LIGHTS[Math.floor(Math.random() * LIGHTS.length)] }); if (old) cellAt(old); if (light) cellAt(light); };
  /** A chip needs a free spot that is not right in front of the wire. It is an outline first, so nobody runs into it by surprise. */
  function plug() {
    if (chips.length >= 9) return;
    for (let i = 0; i < 300; i++) {
      const c = { x: 1 + Math.floor(Math.random() * (COLS - 6)), y: 1 + Math.floor(Math.random() * (ROWS - 4)), w: 4, h: 2, wait: 2, name: CHIPS[chips.length % CHIPS.length] };
      const wide = { x: c.x - 1, y: c.y - 1, w: c.w + 2, h: c.h + 2 }, near = Math.abs(wire[0].x - c.x - 2) + Math.abs(wire[0].y - c.y - 1) < 9;
      if (near || wire.some(s => on(s, wide)) || chips.some(o => c.x < o.x + o.w + 1 && o.x < c.x + c.w + 1 && c.y < o.y + o.h + 1 && o.y < c.y + c.h + 1) || (light && on(light, wide)) || (battery && on(battery, wide))) continue;
      chips.push(c); return;
    }
  }
  function turn(x, y) {
    const now = turns.length ? turns[turns.length - 1] : dir;
    if (turns.length < 3 && (x !== 0) !== (now.x !== 0)) turns.push({ x, y });
  }
  function step() {
    if (turns.length) dir = turns.shift();
    const h = { x: wire[0].x + dir.x, y: wire[0].y + dir.y };
    if (h.x < 0 || h.y < 0 || h.x >= COLS || h.y >= ROWS) return lost('That was the edge of the board');
    if (chips.some(c => c.wait <= 0 && on(h, c))) return lost('That was a chip');
    if (wire.slice(0, -1).some(s => s.x === h.x && s.y === h.y)) return lost('You bit your own wire');
    tail = wire[wire.length - 1]; wire.unshift(h); const grow = light && h.x === light.x && h.y === light.y;
    if (!grow) wire.pop(); cellAt(wire[2]); cellAt(wire[wire.length - 1]);
    if (grow) {
      G.add(worth); G.burst(X(h.x), Y(h.y), light.colour, 12); eaten++; pace = Math.max(.055, pace * .985);
      newLight(); if (eaten % PER_CHIP === 0) plug();
      if (!battery && eaten % 5 === 0) { const p = free(); if (p) battery = Object.assign(p, { left: 7 }); }
      extra(); return;
    }
    if (battery && h.x === battery.x && h.y === battery.y) { G.add(worth * 5); G.pop(X(h.x), Y(h.y) - 34, `+${worth * 5}`); G.burst(X(h.x), Y(h.y), YELLOW, 22, 340); battery = null; }   // the wire gets no longer
  }
  function lost(words) { why = words; clock = 0; G.shake(16); wire.forEach((s, i) => { if (i % 3 === 0) G.burst(X(s.x), Y(s.y), GREEN, 3, 200); }); G.over(words, `You collected ${eaten} light${eaten === 1 ? '' : 's'}.`); }
  const LAMP = (on, colour) => `<svg viewBox="0 0 32 35" class="${on ? '' : 'off'}"><path d="M12 24v9M20 24v9" stroke="#9aa3a6" stroke-width="3"/><path d="M7 20v-7a9 9 0 0 1 18 0v7z" fill="${colour}" stroke="var(--line)" stroke-width="2.5" stroke-linejoin="round"/><path d="M5 20h22v5H5z" fill="${colour}" stroke="var(--line)" stroke-width="2.5" stroke-linejoin="round"/></svg>`;
  function extra() {
    const n = eaten % PER_CHIP; G.extra(`<b>${PER_CHIP - n} light${PER_CHIP - n === 1 ? '' : 's'} until the next chip</b><div class="things">${Array.from({ length: PER_CHIP }, (_, i) => LAMP(i < n, LIGHTS[i % 3])).join('')}</div>`);
  }
  function reset(choice) {
    wire = [5, 4, 3, 2].map(x => ({ x, y: 9 })); tail = { x: 1, y: 9 }; dir = { x: 1, y: 0 }; turns = []; chips = []; battery = null; light = null; eaten = 0; clock = 0; why = '';
    pace = PACE[choice]; worth = choice + 1; newLight(); extra();
  }
  function update(dt) {
    const k = G.pressed;
    if (k.has('ArrowLeft') || k.has('KeyA') || k.has('SwipeLeft')) turn(-1, 0); if (k.has('ArrowRight') || k.has('KeyD') || k.has('SwipeRight')) turn(1, 0);
    if (k.has('ArrowUp') || k.has('KeyW') || k.has('SwipeUp')) turn(0, -1); if (k.has('ArrowDown') || k.has('KeyS') || k.has('SwipeDown')) turn(0, 1);
    if (G.pad.left) turn(-1, 0); else if (G.pad.right) turn(1, 0); else if (G.pad.up) turn(0, -1); else if (G.pad.down) turn(0, 1);
    if (battery && (battery.left -= dt) <= 0) battery = null;
    for (const c of chips) if (c.wait > 0 && (c.wait -= dt) <= 0) { if (wire.some(s => on(s, c))) c.wait = .2; else G.redo(X0 + c.x * C, Y0 + c.y * C, c.w * C, c.h * C); }   // never on top of the wire
    clock += dt; while (clock >= pace && !why) { clock -= pace; step(); }
  }

  /* ---------------------------------------------------------------- the picture */
  function paint(c) {
    G.box(c, 0, 0, W, H, '#f1efe6'); G.box(c, 0, Y0 + ROWS * C / 2 - 5, W, 10, '#dcd9cc');
    for (const [y, a] of [[30, 1], [H - 30, -1]]) {                            // the two rails, with their plus and minus lines
      G.box(c, X0, y - 21 - 1.5, COLS * C, 3, RED); G.box(c, X0, y + 21 - 1.5, COLS * C, 3, BLUE);
      G.text(c, '+', 23, y - 21, 26, RED, 'center', 700); G.text(c, '–', 23, y + 20, 26, BLUE, 'center', 700);
      for (let x = 0; x < COLS; x++) if (x % 6 !== 5) { hole(c, X(x), y - 8); hole(c, X(x), y + 8); }
    }
    G.box(c, 0, 60, W, 2, '#cfccbf'); G.box(c, 0, H - 62, W, 2, '#cfccbf');
    for (let x = 0; x < COLS; x++) { for (let y = 0; y < ROWS; y++) hole(c, X(x), Y(y)); if (x % 5 === 4 || !x) { G.text(c, String(x + 1), X(x), Y0 - 10, 15, '#8d8b80', 'center'); G.text(c, String(x + 1), X(x), H - Y0 + 11, 15, '#8d8b80', 'center'); } }
    for (let y = 0; y < ROWS; y++) { const l = 'abcdefghijklmnopqrst'[y]; G.text(c, l, X0 - 18, Y(y), 16, '#8d8b80', 'center'); G.text(c, l, W - X0 + 18, Y(y), 16, '#8d8b80', 'center'); }
  }
  const hole = (c, x, y) => { G.box(c, x - 4, y - 4, 8, 8, '#b9b6a8'); G.box(c, x - 2.5, y - 2.5, 5, 5, '#4a4f50'); };
  function lamp(c, p) {
    const x = X(p.x), y = Y(p.y); c.save(); c.translate(x, y);
    G.path(c, 'M-5 8v10M5 8v10', null, '#9aa3a6', 3); G.path(c, 'M-11 5v-9a11 11 0 0 1 22 0v9z', p.colour, INK, 3); G.path(c, 'M-14 5h28v6h-28z', p.colour, INK, 3); G.path(c, 'M-5.500 -1v-3a5.500 5.500 0 0 1 3-4.500', null, p.colour === '#ffffff' ? '#b9c2c0' : '#ffffff', 2.5); c.restore();
  }
  function cell(c, p) {
    if (p.left < 2 && Math.floor(p.left * 6) % 2) return;
    c.save(); c.translate(X(p.x), Y(p.y)); G.box(c, -13, -11, 26, 28, INK); G.box(c, -13, 3, 26, 14, YELLOW, INK, 3); G.box(c, -13, -11, 26, 28, null, INK, 3); G.box(c, -9, -17, 7, 6, STEEL, INK, 2.5); G.box(c, 2, -17, 7, 6, STEEL, INK, 2.5); G.text(c, '5', 0, -3, 15, '#fff', 'center', 700);
    G.box(c, -16, 21, 32, 5, '#dcd9cc'); G.box(c, -16, 21, 32 * Math.max(0, p.left / 7), 5, RED); c.restore();
  }
  function chip(c, k) {
    const x = X0 + k.x * C, y = Y0 + k.y * C, w = k.w * C, h = k.h * C;
    if (k.wait > 0) { if (Math.floor(k.wait * 5) % 2 === 0) { c.setLineDash([10, 8]); G.box(c, x + 6, y + 10, w - 12, h - 20, null, INK, 3); c.setLineDash([]); } return; }
    for (let i = 0; i < k.w; i++) { G.box(c, x + i * C + C / 2 - 5, y + 2, 10, 12, STEEL, INK, 2.5); G.box(c, x + i * C + C / 2 - 5, y + h - 14, 10, 12, STEEL, INK, 2.5); }
    G.box(c, x + 4, y + 12, w - 8, h - 24, '#262d30', INK, 3); G.disc(c, x + 20, y + h - 24, 4, '#596163'); c.beginPath(); c.arc(x + 4, y + h / 2, 8, -Math.PI / 2, Math.PI / 2); c.fillStyle = '#596163'; c.fill(); G.text(c, k.name, x + w / 2 + 6, y + h / 2 + 1, 24, '#e9ece6', 'center', 600);
  }
  /** Halfway from one hole to the next, and a bit further. */
  const half = (a, b, more) => ({ x: (X(a.x) + X(b.x)) / 2 + (b.x - a.x) * more, y: (Y(a.y) + Y(b.y)) / 2 + (b.y - a.y) * more });
  function strand(c, points) {
    c.lineCap = 'butt'; c.beginPath(); points.forEach((p, i) => i ? c.lineTo(p.x, p.y) : c.moveTo(p.x, p.y)); c.strokeStyle = INK; c.lineWidth = 25; c.stroke(); c.strokeStyle = GREEN; c.lineWidth = 18; c.stroke(); c.lineCap = 'round';
  }
  function things(c) {
    for (const k of chips) if (k.wait <= 0) chip(c, k);
    if (light) lamp(c, light);
    const n = wire.length, mids = []; for (let i = 2; i < n - 1; i++) mids.push({ x: X(wire[i].x), y: Y(wire[i].y) });
    strand(c, [half(wire[1], wire[2], 0), ...mids, half(wire[n - 1], wire[n - 2], 0)]);
  }
  function draw(c) {
    for (const k of chips) if (k.wait > 0) { G.area(X0 + k.x * C, Y0 + k.y * C, k.w * C, k.h * C); chip(c, k); }
    if (battery) { const b = { x: X(battery.x), y: Y(battery.y) }; spot(b, 30); cell(c, battery); }
    // the wire glides: its head is on the way to the next hole, its tail leaves the last one
    const f = why ? 1 : Math.min(1, clock / pace), mix = (a, b) => a + (b - a) * f, n = wire.length, last = wire[n - 1];
    const head = { x: mix(X(wire[1].x), X(wire[0].x)), y: mix(Y(wire[1].y), Y(wire[0].y)) }, end = { x: mix(X(tail.x), X(last.x)), y: mix(Y(tail.y), Y(last.y)) };
    spot({ x: X(last.x), y: Y(last.y) }, 24); spot(end, 28); strand(c, [end, { x: X(last.x), y: Y(last.y) }, half(last, wire[n - 2], 1)]);
    // the plug at the end
    const from = Math.hypot(end.x - X(last.x), end.y - Y(last.y)) > .5 ? { x: X(last.x), y: Y(last.y) } : { x: X(wire[n - 2].x), y: Y(wire[n - 2].y) };
    c.save(); c.translate(end.x, end.y); c.rotate(Math.atan2(end.y - from.y, end.x - from.x)); G.box(c, 8, -2.5, 15, 5, '#c9a227', INK, 1.5); G.box(c, -8, -12.5, 17, 25, INK); c.restore();
    // the head
    spot({ x: X(wire[1].x), y: Y(wire[1].y) }, 24); spot(head, 42); strand(c, [half(wire[2], wire[1], -1), { x: X(wire[1].x), y: Y(wire[1].y) }, head]);
    c.save(); c.translate(head.x, head.y); c.rotate(Math.atan2(dir.y, dir.x));
    if (!why && Math.floor(G.time * 2.2) % 3 === 0) G.path(c, 'M18 0h12M30 0l7-6M30 0l7 6', null, RED, 3.5);
    G.path(c, 'M-12 -16h16a16 16 0 0 1 0 32h-16a6 6 0 0 1-6-6v-20a6 6 0 0 1 6-6z', GREEN, INK, 3.5);
    for (const s of [-1, 1]) { if (why) G.path(c, `M1 ${s * 8 - 4}l8 8M9 ${s * 8 - 4}l-8 8`, null, INK, 3); else { G.disc(c, 5, s * 8, 5.5, PAPER, INK, 2.5); G.disc(c, 7, s * 8, 2.3, INK); } }
    c.restore();
  }
  const A = n => S.icon('chevron' + n);
  G.init({
    id: 'snake', name: 'Wire Snake', size: [W, H], title: 'Light up the board', counts: 'Score',
    about: 'Steer the wire to the lights. It gets longer and faster, and it must not touch the edge, a chip or itself. A battery counts five times.',
    keys: [[[A('L'), A('R'), S.icon('chevronD', 'ico flip'), A('D')], 'Steer']],
    choices: [['Slow', '1 point a light'], ['Normal', '2 points'], ['Fast', '3 points']], reset, update, paint, things, draw,
  });
  G.peek = () => ({ wire, tail, dir, light, battery, chips, eaten, pace, why, COLS, ROWS });
})();
