/* Bolt Dodge: a robot car drives over the bench while nuts, bolts and tools rain down. The car has four wheels, and
   every hit knocks one off. A spare wheel puts it back; batteries and near misses give points. */
(function () {
  'use strict';
  const G = window.Game, S = window.StarX, { INK, GREEN, RED, YELLOW, BLUE, STEEL, PAPER, RUBBER } = G;
  const W = 1000, H = 940, EDGE = 54, CAR = H - 120;
  const HARD = [.8, 1, 1.25];
  let car, things, next, gift, wheels, safe, speed, hard, roll, marks;

  /* ---------------------------------------------------------------- what falls down: a line (from, to) with a thickness, for fair hits */
  const KINDS = {
    nut: { len: 0, r: 22, from: 0, odds: 5 }, bolt: { len: 54, r: 13, from: 0, odds: 6 }, screw: { len: 66, r: 7, from: 12, odds: 4, fast: 1.35 },
    gear: { len: 0, r: 42, from: 30, odds: 2.5, fast: .85 }, wrench: { len: 128, r: 16, from: 45, odds: 2, fast: .8 },
    battery: { len: 0, r: 26, good: true }, wheel: { len: 0, r: 30, good: true } };
  function drop(kind) {
    const k = KINDS[kind], x = EDGE + 40 + Math.random() * (W - EDGE * 2 - 80);
    things.push({ kind, x, y: -90, turn: k.good ? 0 : Math.random() * 6.28, spin: k.good ? 0 : (Math.random() - .5) * (kind === 'wrench' ? 2 : 4), side: k.good || Math.random() < .6 ? 0 : (Math.random() - .5) * 120, v: (k.fast || 1) * (.85 + Math.random() * .35) });
  }
  function pick() {
    const list = Object.entries(KINDS).filter(([, k]) => !k.good && G.time >= k.from); let n = Math.random() * list.reduce((s, [, k]) => s + k.odds, 0);
    for (const [name, k] of list) if ((n -= k.odds) <= 0) return name; return 'nut';
  }
  /** How far the thing is from the car's body (two circles), 0 or less is a hit. */
  function gap(t) {
    const k = KINDS[t.kind], dx = Math.cos(t.turn) * k.len / 2, dy = Math.sin(t.turn) * k.len / 2; let best = 1e9;
    for (const oy of [-20, 20]) {
      const px = car.x - (t.x - dx), py = CAR + oy - (t.y - dy), l = k.len * k.len, f = l ? Math.max(0, Math.min(1, (px * dx * 2 + py * dy * 2) / l)) : 0;
      best = Math.min(best, Math.hypot(px - dx * 2 * f, py - dy * 2 * f) - k.r - 27);
    }
    return best;
  }

  /* ---------------------------------------------------------------- the rules */
  function reset(choice) { car = { x: W / 2, v: 0 }; things = []; next = .6; gift = 3; wheels = [1, 1, 1, 1]; safe = 0; hard = HARD[choice]; speed = 230 * hard; roll = 0; marks = 0; extra(); }
  const left = () => wheels.filter(Boolean).length;
  function hit(t) {
    if (safe > 0) return;
    const i = wheels.lastIndexOf(1); wheels[i] = 0; safe = 1.7; G.shake(18); G.burst(t.x, t.y, STEEL, 14, 320);
    const w = spot(i); things.push({ kind: 'lost', x: car.x + w[0], y: CAR + w[1], turn: 0, spin: 9, side: w[0] * 9, v: -1.6 });
    extra(); if (!left()) G.over('The car is out of wheels', `You drove ${Math.floor(marks)} meters.`);
  }
  const spot = i => [[-36, -25], [36, -25], [-36, 29], [36, 29]][i];
  const WHEEL = on => `<svg viewBox="0 0 32 35" class="${on ? '' : 'off'}"><circle cx="16" cy="17.500" r="13.500" fill="#242c2f" stroke="var(--line)" stroke-width="2.500"/><circle cx="16" cy="17.500" r="7" fill="#ffc52e" stroke="#14181a" stroke-width="2"/><circle cx="16" cy="17.500" r="2" fill="#14181a"/></svg>`;
  const extra = () => G.extra(`<b>${left() === 1 ? 'The last wheel' : (left() || 'No') + ' wheels'}</b><div class="things">${wheels.slice().sort((a, b) => b - a).map(WHEEL).join('')}</div>`);

  function update(dt) {
    const t = G.time; speed = Math.min(620, 230 + t * 3.1) * hard; roll += speed * dt; marks += speed * dt / 110; G.add(speed * dt / 110 * hard);
    // steering: keys, or the mouse when it was moved last
    if (G.left() || G.right()) { car.v += (G.left() ? -1 : 1) * 4200 * dt; G.pointer = null; } else if (G.pointer) car.v += ((G.pointer.x - car.x) * 11 - car.v) * Math.min(1, dt * 14);
    car.v *= Math.pow(G.pointer ? .4 : .006, dt); car.v = Math.max(-820, Math.min(820, car.v)); car.x += car.v * dt;
    const a = EDGE + 48, b = W - EDGE - 48; if (car.x < a || car.x > b) { car.x = Math.max(a, Math.min(b, car.x)); car.v = 0; }
    safe = Math.max(0, safe - dt);
    if ((next -= dt) <= 0) { drop(pick()); next = Math.max(.2, .82 - t / 110) / hard * (.7 + Math.random() * .6); }
    if ((gift -= dt) <= 0) { drop(left() < 4 && Math.random() < .3 ? 'wheel' : 'battery'); gift = 2.6 + Math.random() * 2; }
    for (const o of things) {
      o.y += speed * o.v * dt; o.x += o.side * dt; o.turn += o.spin * dt;
      if (o.kind === 'lost') { o.v += 3.4 * dt; continue; }
      if (o.x < EDGE + 30 || o.x > W - EDGE - 30) o.side = -o.side * .8, o.x = Math.max(EDGE + 30, Math.min(W - EDGE - 30, o.x));
      const g = gap(o), good = KINDS[o.kind].good;
      if (g <= 0) {
        if (good) { o.gone = true; if (o.kind === 'battery') { G.add(20); G.pop(o.x, CAR - 90, '+20'); G.burst(o.x, o.y, YELLOW, 12); } else { const i = wheels.indexOf(0); if (i >= 0) wheels[i] = 1; G.pop(o.x, CAR - 90, 'A wheel is back'); G.burst(o.x, o.y, GREEN, 14); extra(); } }
        else if (safe <= 0) { o.gone = true; hit(o); }
      } else if (!good) { o.near = Math.min(o.near == null ? 1e9 : o.near, g); if (!o.passed && o.y > CAR + 74) { o.passed = true; if (o.near < 15 && safe <= 0) { G.add(5); G.pop(o.x, CAR - 60, 'Close! +5'); } } }
    }
    things = things.filter(o => !o.gone && o.y < H + 120 && o.y > -400);
  }

  /* ---------------------------------------------------------------- the picture */
  function paint(c) {
    G.box(c, 0, 0, W, H, '#dfe3dd'); for (let y = 0; y <= H; y += 47) G.box(c, EDGE, y, W - EDGE * 2, 1.5, '#cdd2cb'); for (let x = EDGE; x <= W - EDGE; x += 89.2) G.box(c, x, 0, 1.5, H, '#cdd2cb');
    for (const x of [0, W - EDGE]) {                                               // striped tape along both edges
      G.box(c, x, 0, EDGE, H, YELLOW); c.save(); c.beginPath(); c.rect(x, 0, EDGE, H); c.clip(); c.fillStyle = INK;
      for (let y = -60; y < H + 60; y += 76) { c.beginPath(); c.moveTo(x, y + 54); c.lineTo(x + EDGE, y); c.lineTo(x + EDGE, y + 36); c.lineTo(x, y + 90); c.fill(); } c.restore();
      G.box(c, x ? x - 3 : EDGE, 0, 3, H, INK);
    }
  }
  const NUT = new Path2D('M22 0L11 19L-11 19L-22 0L-11 -19L11 -19z'), BOLT = new Path2D('M-40 -17h17v9h54l8 8-8 8h-54v9h-17z'), SCREW = new Path2D('M-40 -13l12 7h56l14 6-14 6h-56l-12 7z'), WRENCH = new Path2D('M-52 -10H44a24 24 0 0 1 36 -11L62 -8V8L80 21a24 24 0 0 1 -36 -11H-52a24 24 0 1 1 0 -20z');
  const GEAR = (() => { let d = ''; for (let i = 0; i < 40; i++) { const a = i / 40 * 6.2832, r = Math.floor(i / 2) % 2 ? 33 : 44; d += (i ? 'L' : 'M') + (r * Math.cos(a)).toFixed(1) + ' ' + (r * Math.sin(a)).toFixed(1); } return new Path2D(d + 'z'); })();
  const DRAW = {
    nut: c => { G.path(c, NUT, STEEL, INK, 3.5); G.disc(c, 0, 0, 9, '#596163', INK, 3); },
    bolt: c => { G.path(c, BOLT, STEEL, INK, 3.5); G.path(c, 'M-10 -8l6 16M2 -8l6 16M14 -8l6 16M-40 -5h17M-40 6h17', null, '#7d8789', 2.5); },
    screw: c => { G.path(c, SCREW, '#e0b04a', INK, 3); G.path(c, 'M-18 -6l6 12M-6 -6l6 12M6 -6l6 12M18 -5l4 9', null, '#8a5a2b', 2.5); },
    gear: c => { G.path(c, GEAR, '#e0b04a', INK, 3.5); G.disc(c, 0, 0, 20, '#c9922a', INK, 3); G.disc(c, 0, 0, 8, '#596163', INK, 3); },
    wrench: c => { G.path(c, WRENCH, RED, INK, 4); G.disc(c, -58, 0, 10, '#dfe3dd', INK, 3.5); G.box(c, -28, -4, 60, 8, '#fbfbf7', INK, 2); },
    battery: c => { G.box(c, -17, -24, 34, 50, INK); G.box(c, -17, 0, 34, 26, YELLOW, INK, 3.5); G.box(c, -17, -24, 34, 50, null, INK, 3.5); G.box(c, -7, -31, 14, 8, STEEL, INK, 3); G.path(c, 'M0 -18v12M-6 -12h12', null, '#fbfbf7', 3.5); },
    wheel: c => tyre(c), lost: c => tyre(c),
  };
  function tyre(c) { G.disc(c, 0, 0, 26, RUBBER, INK, 3.5); G.disc(c, 0, 0, 15, YELLOW, INK, 3); G.path(c, 'M0 -14v28M-14 0h28', null, INK, 3); G.disc(c, 0, 0, 5, STEEL, INK, 2.5); }
  const ROOM = { nut: 27, bolt: 46, screw: 47, gear: 49, wrench: 104, battery: 40, wheel: 31, lost: 31 };   // how far each picture reaches, however it is turned
  function draw(c) {
    // dashes on the floor run past: that is what makes the car drive
    G.area(W / 2 - 170, 0, 12, H); G.area(W / 2 + 158, 0, 12, H); c.fillStyle = '#b7beb6'; const o = roll % 150; for (let y = -150 + o; y < H; y += 150) { c.fillRect(W / 2 - 170, y, 12, 72); c.fillRect(W / 2 + 158, y, 12, 72); }
    for (const t of things) { const r = ROOM[t.kind]; G.area(t.x - r, t.y - r, r * 2, r * 2); c.save(); c.translate(t.x, t.y); c.rotate(t.turn); DRAW[t.kind](c); c.restore(); }
    if (safe > 0 && left() && Math.floor(G.time * 11) % 2) return;
    G.area(car.x - 62, CAR - 74, 124, 138); c.save(); c.translate(car.x, CAR); const wobble = left() < 4 && G.state === 'play' ? Math.sin(G.time * 22) * (4 - left()) * .012 : 0; c.rotate(car.v / 5200 + wobble);
    wheels.forEach((w, i) => { const [x, y] = spot(i); if (!w) { G.box(c, x - 5, y - 4, 10, 8, STEEL, INK, 2.5); return; } G.box(c, x - 9, y - 17, 18, 34, RUBBER, INK, 3.5); c.fillStyle = '#5b686c'; for (let k = 0; k < 3; k++) c.fillRect(x - 7, y - 15 + ((k * 11 + roll * .35) % 31), 14, 3); });
    G.path(c, 'M-18 -50h36l11 17v84h-58v-84z', BLUE, INK, 4); G.box(c, -18, -14, 36, 25, '#bfd6f4', INK, 3.5); G.path(c, 'M-15 30h30M-15 39h30', null, PAPER, 4);
    for (const s of [-1, 1]) { G.disc(c, s * 15, -36, 6.5, YELLOW, INK, 3); } G.box(c, -7, -60, 14, 11, RED, INK, 3); c.restore();
  }
  G.init({
    id: 'dodge', name: 'Bolt Dodge', size: [W, H], title: 'Keep your wheels on', counts: 'Score',
    about: 'Nuts, bolts and tools fall on the bench. Every hit costs a wheel, and the car has four. Batteries give 20 points, a near miss 5.',
    keys: [[[S.icon('chevronL'), S.icon('chevronR')], 'Steer, or use the mouse']],
    choices: [['Slow', 'fewer bolts'], ['Normal', 'as it should be'], ['Fast', 'more points']], reset, update, paint, draw,
  });
  G.peek = () => ({ car, things, wheels, safe, speed, CAR, W, H, EDGE, gap, KINDS });
})();
