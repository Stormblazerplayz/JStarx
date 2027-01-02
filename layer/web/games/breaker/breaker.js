/* Block Breaker: a steel ball bounces in a wooden tray and knocks painted blocks off the wall. A ruler keeps it in.
   Metal plates need two hits. Strips of tape fall out of some blocks: a longer ruler, three balls, a spare ball. */
(function () {
  'use strict';
  const G = window.Game, S = window.StarX, { INK, GREEN, RED, YELLOW, BLUE, STEEL, PAPER, WOOD } = G;
  const W = 1120, H = 900, EDGE = 34, TOP = 34, COLS = 12, BW = (W - EDGE * 2 - 60) / COLS, BH = 38, X0 = EDGE + 30, Y0 = TOP + 70, R = 12, RULER = H - 64;
  const PAINT = { r: RED, y: YELLOW, b: BLUE, g: GREEN, w: PAPER, o: WOOD, m: '#aeb6b8' };
  // every wall is a picture made of blocks; m is a metal plate
  const WALLS = [
    ['rrrrrrrrrrrr', 'yyyyyyyyyyyy', 'bbbbbbbbbbbb', 'gggggggggggg'],                                                           // stripes
    ['r.r.r.r.r.r.', '.y.y.y.y.y.y', 'b.b.b.b.b.b.', '.g.g.g.g.g.g', 'r.r.r.r.r.r.', '.y.y.y.y.y.y'],                           // a checkerboard
    ['.....rr.....', '....ryyr....', '...ryyyyr...', '..rmmmmmmr..', '..obboobbo..', '..obboobbo..', '..oooooooo..'],           // a house
    ['.....rr.....', '..bbbbbbbb..', '.bbwwbbwwbb.', '.bbwwbbwwbb.', '.bbbbbbbbbb.', '..bmmmmmmb..', '...bbbbbb...'],           // a robot
    ['.....yy.....', '.....yy.....', '....yyyy....', '.yyyyyyyyyy.', '....yyyy....', '.....yy.....', '.....yy.....'],           // the JStarx star
    ['mmmmmmmmmmmm', 'r.b.g..g.b.r', 'r.b.g..g.b.r', 'r.b.g..g.b.r', 'yyyyyyyyyyyy', 'oooooooooooo'],                           // a fence
    ['..rr....rr..', '.rrrr..rrrr.', '.rrrrrrrrrr.', '..rrrrrrrr..', '...rrmmrr...', '....rrrr....', '.....rr.....'],           // a heart
    ['mbmbmbmbmbmb', 'bmbmbmbmbmbm', 'yyyyyyyyyyyy', 'rrrrrrrrrrrr', 'mgmgmgmgmgmg', 'gmgmgmgmgmgm'] ];                         // the hard one
  const TAPES = { ruler: 'Long ruler', balls: 'Three balls', spare: 'Spare ball' };
  let ruler, balls, blocks, tapes, spare, level, row, longer, hard, worth, idle;

  /* ---------------------------------------------------------------- the rules */
  const pace = () => Math.min(900, (470 + level * 34) * hard);
  function build() {
    blocks = []; tapes = []; const wall = WALLS[(level - 1) % WALLS.length];
    wall.forEach((line, r) => line.split('').forEach((k, i) => { if (k !== '.') blocks.push({ x: X0 + i * BW, y: Y0 + r * BH, kind: k, left: k === 'm' ? 2 : 1 }); }));
  }
  const serve = () => { balls = [{ x: ruler.x, y: RULER - R - 2, vx: 0, vy: 0, held: true }]; row = 0; idle = 0; };
  function reset(choice) { hard = [.82, 1, 1.22][choice]; worth = choice + 1; ruler = { x: W / 2, w: 168, bend: 0 }; longer = 0; spare = 2; level = 1; build(); serve(); extra(); }
  function throwBall(b, a) { b.held = false; b.vx = Math.cos(a) * pace(); b.vy = Math.sin(a) * pace(); }
  const BALL = on => `<svg viewBox="0 0 32 35" class="${on ? '' : 'off'}"><circle cx="16" cy="18" r="12" fill="#cfd3d5" stroke="var(--line)" stroke-width="2.500"/><path d="M9.500 17a7 7 0 0 1 5-6.500" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round"/></svg>`;
  const extra = () => G.extra(`<b>Wall ${level}</b><div class="things">${Array.from({ length: Math.max(3, spare) }, (_, i) => BALL(i < spare)).join('')}</div><span class="muted">${spare === 1 ? 'One spare ball' : spare ? spare + ' spare balls' : 'No spare balls'}</span>`);
  function knock(b, ball) {
    b.left--; b.gone = !b.left; row++; idle = 0; G.redo(b.x, b.y, BW + 4, BH + 4);
    if (b.left > 0) { G.add(5 * worth); return; }
    G.add((10 + Math.min(20, (row - 1) * 2)) * worth); G.burst(b.x + BW / 2, b.y + BH / 2, PAINT[b.kind], 9);
    if (row === 5 || row === 10 || row === 20) G.pop(b.x + BW / 2, b.y, `${row} in a row`);
    if (Math.random() < .13) { const kinds = Object.keys(TAPES), k = Math.random() < .08 ? 'spare' : kinds[Math.random() < .55 ? 0 : 1]; tapes.push({ x: Math.max(EDGE + 80, Math.min(W - EDGE - 80, b.x + BW / 2)), y: b.y, kind: k }); }
  }
  /** Move a ball in small steps, so a fast one never jumps through a block. */
  function move(b, dt) {
    const steps = Math.max(1, Math.ceil(Math.hypot(b.vx, b.vy) * dt / 8)), h = dt / steps;
    for (let i = 0; i < steps; i++) {
      b.x += b.vx * h; b.y += b.vy * h;
      if (b.x < EDGE + R) { b.x = EDGE + R; b.vx = Math.abs(b.vx); } if (b.x > W - EDGE - R) { b.x = W - EDGE - R; b.vx = -Math.abs(b.vx); } if (b.y < TOP + R) { b.y = TOP + R; b.vy = Math.abs(b.vy); }
      if (b.vy > 0 && b.y > RULER - R && b.y < RULER + 24 && Math.abs(b.x - ruler.x) < ruler.w / 2 + R * .7) {
        const f = Math.max(-1, Math.min(1, (b.x - ruler.x) / (ruler.w / 2))), a = -Math.PI / 2 + f * 1.05, v = pace(); b.vx = Math.cos(a) * v; b.vy = Math.sin(a) * v; b.y = RULER - R; ruler.bend = 1; row = 0; idle++;
      }
      for (const k of blocks) {
        if (k.gone) continue; const nx = Math.max(k.x + 2, Math.min(k.x + BW - 2, b.x)), ny = Math.max(k.y + 2, Math.min(k.y + BH - 2, b.y)), dx = b.x - nx, dy = b.y - ny;
        if (dx * dx + dy * dy >= R * R) continue;
        // it bounces off the side it came from
        if (Math.abs(dx) > Math.abs(dy)) { b.vx = Math.abs(b.vx) * Math.sign(dx); b.x = nx + Math.sign(dx) * R; } else { const s = Math.sign(dy) || -Math.sign(b.vy); b.vy = Math.abs(b.vy) * s; b.y = ny + s * R; }
        knock(k, b); break;
      }
      const v = Math.hypot(b.vx, b.vy), low = v * .22; if (v && Math.abs(b.vy) < low) { b.vy = (b.vy < 0 ? -1 : 1) * low; b.vx = Math.sign(b.vx || 1) * Math.sqrt(v * v - low * low); }   // never sideways for ever
    }
  }
  function update(dt) {
    longer = Math.max(0, longer - dt); ruler.w += ((longer > 0 ? 268 : 168) - ruler.w) * Math.min(1, dt * 9); ruler.bend = Math.max(0, ruler.bend - dt * 6);
    if (G.left() || G.right()) { ruler.x += (G.left() ? -1 : 1) * 980 * dt; G.pointer = null; } else if (G.pointer) ruler.x += (G.pointer.x - ruler.x) * Math.min(1, dt * 22);
    ruler.x = Math.max(EDGE + ruler.w / 2, Math.min(W - EDGE - ruler.w / 2, ruler.x));
    for (const b of balls) { if (b.held) { b.x = ruler.x; b.y = RULER - R - 2; if (G.pressed.has('Space') || G.pressed.has('ArrowUp')) throwBall(b, -Math.PI / 2 + (Math.random() - .5) * .7); } else move(b, dt); }
    blocks = blocks.filter(b => !b.gone);
    // the last blocks can take for ever to hit: after eight times back on the ruler for nothing, there is help
    if (idle >= 8 && !tapes.length) { idle = 0; tapes.push({ x: EDGE + 80 + Math.random() * (W - EDGE * 2 - 160), y: TOP + 24, kind: 'balls' }); }
    for (const t of tapes) {
      t.y += 190 * dt; if (Math.abs(t.y - RULER - 8) > 26 || Math.abs(t.x - ruler.x) > ruler.w / 2 + 50) continue;
      t.gone = true; G.burst(t.x, t.y, INK, 8, 200);
      if (t.kind === 'ruler') longer = 14; else if (t.kind === 'spare') { spare = Math.min(5, spare + 1); extra(); G.pop(t.x, RULER - 50, 'One more ball'); }
      else { const from = balls.find(b => !b.held) || balls[0]; for (const a of [-.5, .5]) { if (balls.length >= 9) break; const b = { x: from.x, y: from.y }; throwBall(b, -Math.PI / 2 + a); balls.push(b); } }
    }
    tapes = tapes.filter(t => !t.gone && t.y < H + 40); balls = balls.filter(b => b.y < H + 30);
    if (!blocks.length) { level++; G.add(50 * worth); build(); serve(); extra(); G.next(`Wall ${level - 1} is down`, `${50 * worth} extra points. Wall ${level} is next, and the ball gets a little faster.`); return; }
    if (!balls.length) { G.shake(12); if (spare) { spare--; serve(); extra(); } else { G.over('The last ball fell off', `You got to wall ${level}.`); } }
  }

  /* ---------------------------------------------------------------- the picture */
  function paint(c) {
    G.box(c, 0, 0, W, H, '#f6f4ea'); c.fillStyle = '#dbe5ea'; for (let x = EDGE; x < W - EDGE; x += 30) c.fillRect(x, TOP, 1.5, H); for (let y = TOP; y < H; y += 30) c.fillRect(EDGE, y, W - EDGE * 2, 1.5);
    G.box(c, 0, 0, EDGE, H, '#c99b62'); G.box(c, W - EDGE, 0, EDGE, H, '#c99b62'); G.box(c, 0, 0, W, TOP, '#c99b62');
    c.strokeStyle = '#a97c44'; c.lineWidth = 2; c.beginPath(); for (const x of [10, 22, W - 24, W - 11]) { c.moveTo(x, 50); c.bezierCurveTo(x + 7, H * .3, x - 7, H * .6, x + 3, H); } c.moveTo(60, 12); c.bezierCurveTo(W * .3, 20, W * .6, 6, W - 60, 14); c.stroke();
    G.path(c, `M${EDGE} ${H}V${TOP}H${W - EDGE}V${H}`, null, INK, 4); G.path(c, `M0 0L${EDGE} ${TOP}M${W} 0L${W - EDGE} ${TOP}`, null, INK, 3);
    for (const [x, y] of [[EDGE / 2, 70], [W - EDGE / 2, 70], [EDGE / 2, H - 60], [W - EDGE / 2, H - 60]]) { G.disc(c, x, y, 8, STEEL, INK, 2.5); G.path(c, `M${x - 4} ${y - 4}l8 8`, null, INK, 2.5); }
  }
  function block(c, b) {
    const w = BW - 6, h = BH - 6; c.save(); c.translate(b.x + BW / 2, b.y + BH / 2);
    c.fillStyle = 'rgba(20,24,26,.16)'; c.fillRect(-w / 2 + 5, -h / 2 + 5, w, h); G.box(c, -w / 2, -h / 2, w, h, PAINT[b.kind], INK, 3);
    if (b.kind === 'm') { for (const s of [-1, 1]) { G.disc(c, s * (w / 2 - 11), 0, 5, '#dfe3e4', INK, 2); } if (b.left < 2) G.path(c, `M-14 ${-h / 2 + 2}l8 11l-7 6l12 ${h / 2 - 5}M-6 -3l14 -5`, null, INK, 2.5); }
    else { c.fillStyle = 'rgba(255,255,255,.34)'; c.fillRect(-w / 2 + 5, -h / 2 + 5, w - 10, 5); }
    c.restore();
  }
  const things = c => { for (const b of blocks) if (!b.gone) block(c, b); };
  function draw(c) {
    for (const t of tapes) { G.area(t.x - 68, t.y - 24, 136, 48); c.save(); c.translate(t.x, t.y); c.rotate(-.03); G.box(c, -62, -18, 124, 36, INK); G.text(c, TAPES[t.kind], 0, 1, 23, '#fbfbf7', 'center'); c.restore(); }
    // the ruler, with its centimeters
    const w = ruler.w; G.area(ruler.x - w / 2 - 4, RULER - 4, w + 8, 44); c.save(); c.translate(ruler.x, RULER + ruler.bend * 5); G.box(c, -w / 2, 0, w, 30, longer > 0 && longer < 3 && Math.floor(longer * 5) % 2 ? PAPER : WOOD, INK, 3.5); c.fillStyle = INK;
    const n = Math.round((w - 16) / 8); for (let i = 0; i <= n; i++) c.fillRect(-w / 2 + 8 + i * (w - 16) / n - 1, 2, 2, i % 5 ? 7 : 13); c.restore();
    for (const b of balls) { G.area(b.x - R - 3, b.y - R - 3, R * 2 + 6, R * 2 + 6); G.disc(c, b.x, b.y, R, STEEL, INK, 3); c.beginPath(); c.arc(b.x, b.y, R * .55, Math.PI * .95, Math.PI * 1.5); c.strokeStyle = '#ffffff'; c.lineWidth = 3; c.stroke(); }
    if (G.state === 'play' && balls.some(b => b.held)) { G.area(W / 2 - 130, RULER - 192, 260, 46); G.box(c, W / 2 - 128, RULER - 190, 256, 42, INK); G.text(c, 'Space or click throws the ball', W / 2, RULER - 168, 21, '#fbfbf7', 'center'); }
  }
  G.init({
    id: 'breaker', name: 'Block Breaker', size: [W, H], title: 'Knock the wall down', counts: 'Score',
    about: 'Keep the steel ball in the tray with your ruler. Metal plates need two hits. Catch the strips of tape, they help you.',
    keys: [[[S.icon('chevronL'), S.icon('chevronR')], 'Move, or use the mouse'], [['Space'], 'Throw the ball']],
    choices: [['Slow', '10 points a block'], ['Normal', '20 points'], ['Fast', '30 points']], reset, update, paint, things, draw,
  });
  G.peek = () => ({ ruler, balls, blocks, tapes, spare, level, longer, W, H, EDGE, TOP, R, RULER, WALLS, BW, BH });
})();
