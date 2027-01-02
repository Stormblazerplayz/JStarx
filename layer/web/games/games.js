/* What the three JStarx games share: the field and its size, the clock, keys, mouse and gamepad, the sheets
   (start, pause, end), flying bits, and the score sheet with the five best runs.
   A game calls Game.init({ id, name, size, about, keys, choices, reset, update, paint, things, draw }). Everything in a
   game is measured in units of its own field, so it is equally hard on every screen.

   The Jetson draws without a graphics chip, so a game paints in three steps and only touches what changed:
     paint(c)   the empty field, once
     things(c)  what stands still most of the time (blocks, chips); Game.redo(x, y, w, h) when something there changed
     draw(c)    what moves, every frame; it says with Game.area(x, y, w, h) where it draws (or Game.all() for everywhere) */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$, esc = S.esc;
  const G = window.Game = {
    state: 'ready',          // ready, play, pause, end (the last second), over
    w: 0, h: 0, time: 0, points: 0, best: 0, choice: 0, pointer: null, top: [],
    keys: new Set(), pressed: new Set(), pad: {},
    INK: '#14181a', YELLOW: '#ffc52e', RED: '#d6402b', GREEN: '#41c26b', BLUE: '#2f6fd6', STEEL: '#cfd3d5', PAPER: '#fbfbf7', WOOD: '#ecd3a0', BROWN: '#8a5a2b', RUBBER: '#242c2f',
  };
  const INK = G.INK, calm = () => (document.documentElement.dataset.motion || 'full') !== 'full';
  let game, base, back, front, loop = 0, last = 0, left = 0, ending = null, bits = [], pops = [], shake = 0, lives = '';
  let F = { x: 0, y: 0, w: 1, h: 1, s: 1 }, was = [], now = [], whole = true, shook = false;   // the field on the canvas, in pixels

  /* ---------------------------------------------------------------- drawing */
  G.path = (c, d, fill, stroke, width) => {
    const p = typeof d === 'string' ? new Path2D(d) : d;
    if (fill) { c.fillStyle = fill; c.fill(p); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = width || 3; c.stroke(p); }
  };
  G.disc = (c, x, y, r, fill, stroke, width) => {
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2);
    if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = width || 3; c.stroke(); }
  };
  G.box = (c, x, y, w, h, fill, stroke, width) => {
    if (fill) { c.fillStyle = fill; c.fillRect(x, y, w, h); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = width || 3; c.strokeRect(x, y, w, h); }
  };
  G.text = (c, words, x, y, size, colour, align, weight) => {
    c.font = `${weight || 600} ${size}px "Barlow Semi Condensed", sans-serif`; c.fillStyle = colour; c.textAlign = align || 'left'; c.textBaseline = 'middle'; c.fillText(words, x, y);
  };
  /** Little squares fly away from here. */
  G.burst = (x, y, colour, n = 12, speed = 260) => {
    if (calm()) return;
    for (let i = 0; i < n; i++) { const a = Math.random() * 6.283, v = speed * (.35 + Math.random() * .9); bits.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 60, r: 4 + Math.random() * 6, turn: Math.random() * 6, spin: (Math.random() - .5) * 14, life: .45 + Math.random() * .35, colour }); }
  };
  /** A piece of label tape that says something for a moment. */
  G.pop = (x, y, words) => { pops.push({ x, y, words, life: .85 }); };
  G.shake = n => { if (!calm()) shake = n; };
  G.shaking = () => shake > .5;

  /* ---------------------------------------------------------------- size */
  function fit() {
    const stage = $('.stage'), W = stage.clientWidth, H = stage.clientHeight, edge = Math.max(18, Math.min(W, H) * .035), dpr = window.devicePixelRatio || 1;
    if (!W || !H) return;
    const scale = Math.min((W - edge * 2 - 10) / G.w, (H - edge * 2 - 34) / G.h);   // the island's tab reaches into the top of the window
    const w = Math.floor(G.w * scale), h = Math.floor(G.h * scale), x = Math.round((W - w) / 2 - 7), y = Math.round((H - h) / 2 + 9);
    Object.assign($('.ground').style, { left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px' });
    F = { x: Math.round(x * dpr), y: Math.round(y * dpr), w: Math.round(w * dpr), h: Math.round(h * dpr) }; F.s = F.w / G.w;
    S.art.paintMat(base, S.settings.appearance && S.settings.appearance.mat || 'mat', { w: Math.round(W * dpr), h: Math.round(H * dpr), unit: 40 * dpr, things: false, markX: 1e5 });
    const c = base.getContext('2d'), e = Math.round(3 * dpr), d = 12 * dpr;
    c.fillStyle = 'rgba(20,24,26,.3)'; c.fillRect(F.x - e + d, F.y - e + d, F.w + e * 2, F.h + e * 2); c.fillStyle = INK; c.fillRect(F.x - e, F.y - e, F.w + e * 2, F.h + e * 2);
    inField(c, () => game.paint(c));
    for (const cv of [back, front]) { cv.width = base.width; cv.height = base.height; cv.getContext('2d').drawImage(base, 0, 0); }
    redraw();
  }
  /** Draw in units of the field, and nothing outside of it. */
  function inField(c, job, dx = 0, dy = 0) {
    c.save(); c.beginPath(); c.rect(F.x, F.y, F.w, F.h); c.clip(); c.setTransform(F.s, 0, 0, F.h / G.h, F.x + dx, F.y + dy); c.lineJoin = 'round'; c.lineCap = 'round'; job(); c.restore();
  }
  /** A place of the field in whole pixels, with a little room around it. */
  function pixels(x, y, w, h) {
    const a = Math.max(0, Math.floor(x * F.s) - 2), b = Math.max(0, Math.floor(y * F.s) - 2); return [a, b, Math.min(F.w, Math.ceil((x + w) * F.s) + 2) - a, Math.min(F.h, Math.ceil((y + h) * F.s) + 2) - b];
  }
  const copy = (to, from, [x, y, w, h], dx = 0, dy = 0) => { if (w > 0 && h > 0) to.getContext('2d').drawImage(from, F.x + x, F.y + y, w, h, F.x + x + dx, F.y + y + dy, w, h); };
  /** The next frame draws here. */
  G.area = (x, y, w, h) => { now.push(pixels(x, y, w, h)); };
  G.all = () => { now.push([0, 0, F.w, F.h]); };
  /** Something that stands still has changed here. */
  G.redo = (x, y, w, h) => {
    if (!back) return; const r = pixels(x, y, w, h); if (r[2] <= 0 || r[3] <= 0) return; copy(back, base, r);
    if (game.things) { const c = back.getContext('2d'); c.save(); c.beginPath(); c.rect(F.x + r[0], F.y + r[1], r[2], r[3]); c.clip(); inField(c, () => game.things(c)); c.restore(); }
    was.push(r);
  };
  /** Everything from scratch. */
  const redraw = G.redraw = () => { G.redo(0, 0, G.w, G.h); whole = true; render(); };
  const render = G.render = () => {
    const c = front.getContext('2d'), everything = [0, 0, F.w, F.h], quake = shake > .5;
    // first put back what the last frame covered, then draw the moving things at their new places
    if (quake || shook || whole || was.length > 40 || was.reduce((n, r) => n + r[2] * r[3], 0) > F.w * F.h * .7) copy(front, back, everything); else for (const r of was) copy(front, back, r);
    const dx = quake ? Math.round((Math.random() - .5) * shake * F.s) : 0, dy = quake ? Math.round((Math.random() - .5) * shake * F.s) : 0;
    now = []; whole = false; shook = quake;
    inField(c, () => {
      if (quake) { c.save(); c.setTransform(1, 0, 0, 1, 0, 0); copy(front, back, everything, dx, dy); c.restore(); }
      game.draw(c);
      for (const b of bits) { G.area(b.x - b.r - 2, b.y - b.r - 2, b.r * 2 + 4, b.r * 2 + 4); c.save(); c.translate(b.x, b.y); c.rotate(b.turn); G.box(c, -b.r / 2, -b.r / 2, b.r, b.r, b.colour, INK, 2); c.restore(); }
      for (const p of pops) {
        c.font = '600 24px "Barlow Semi Condensed", sans-serif'; const w = c.measureText(p.words).width + 22, x = Math.max(w / 2, Math.min(G.w - w / 2, p.x));
        G.area(x - w / 2 - 4, p.y - 24, w + 8, 48); c.save(); c.translate(x, p.y); c.rotate(-.025); G.box(c, -w / 2, -18, w, 36, INK); G.text(c, p.words, 0, 1, 24, '#fbfbf7', 'center'); c.restore();
      }
    }, dx, dy);
    was = now;
  };

  /* ---------------------------------------------------------------- the clock */
  /** One step of the game; the loop below calls it, and so do the tests. */
  G.tick = dt => {
    G.time += dt;
    if (G.state === 'play') game.update(dt);
    for (const b of bits) { b.life -= dt; b.x += b.vx * dt; b.y += b.vy * dt; b.vy += 620 * dt; b.turn += b.spin * dt; }
    for (const p of pops) { p.life -= dt; p.y -= 42 * dt; }
    bits = bits.filter(b => b.life > 0); pops = pops.filter(p => p.life > 0); shake = Math.max(0, shake - 46 * dt);
    G.pressed.clear();
    if (G.state === 'end' && (left -= dt) <= 0) finish();
  };
  function frame(t) {
    if (G.state !== 'play' && G.state !== 'end') return;
    const dt = Math.min(.05, Math.max(0, (t - last) / 1000)); last = t; pads();
    if (G.state === 'play' && (G.pressed.has('KeyP') || G.pressed.has('Escape'))) { G.pause(); return; }
    G.tick(dt); render(); loop = requestAnimationFrame(frame);
  }
  const run = () => { cancelAnimationFrame(loop); last = performance.now(); loop = requestAnimationFrame(frame); };  // never two at once ("Start over")

  /* ---------------------------------------------------------------- keys, mouse, gamepad */
  const KEYS = { left: ['ArrowLeft', 'KeyA'], right: ['ArrowRight', 'KeyD'], up: ['ArrowUp', 'KeyW'], down: ['ArrowDown', 'KeyS'] };
  for (const k of Object.keys(KEYS)) G[k] = () => KEYS[k].some(x => G.keys.has(x)) || !!G.pad[k];
  function pads() {
    const p = navigator.getGamepads ? Array.from(navigator.getGamepads()).find(Boolean) : null; if (!p) return;
    const b = i => !!(p.buttons[i] && p.buttons[i].pressed), x = p.axes[0] || 0, y = p.axes[1] || 0, was = G.pad;
    G.pad = { left: x < -.4 || b(14), right: x > .4 || b(15), up: y < -.4 || b(12), down: y > .4 || b(13), a: b(0), start: b(9) };
    if (G.pad.a && !was.a) G.pressed.add('Space'); if (G.pad.start && !was.start) G.pressed.add('KeyP');
  }
  /** While a sheet is open nothing moves, so the gamepad is looked at a few times a second. */
  function waiting() {
    if (G.state === 'play' || G.state === 'end' || document.hidden) return;
    const was = G.pad; pads(); if ((G.pad.a && !was.a) || (G.pad.start && !was.start)) go(); else { if (G.pad.left && !was.left) choose(-1); if (G.pad.right && !was.right) choose(1); }
  }
  function listen() {
    window.addEventListener('keydown', e => {
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      if (/^(Arrow|Space|Page)/.test(e.code) && !e.target.closest('.seg')) e.preventDefault();
      if (!G.keys.has(e.code)) G.pressed.add(e.code); G.keys.add(e.code);
      if (G.state === 'play' || G.state === 'end' || e.repeat) return;
      if (e.code === 'ArrowLeft') choose(-1); else if (e.code === 'ArrowRight') choose(1);
      else if (e.code === 'Enter' || e.code === 'Space' || (G.state === 'pause' && (e.code === 'KeyP' || e.code === 'Escape'))) { e.preventDefault(); go(); }
    });
    window.addEventListener('keyup', e => G.keys.delete(e.code));
    window.addEventListener('blur', () => { G.keys.clear(); G.pause(); });
    document.addEventListener('visibilitychange', () => { if (document.hidden) G.pause(); });
    const where = e => { const r = $('.ground').getBoundingClientRect(); G.pointer = { x: (e.clientX - r.left) / r.width * G.w, y: (e.clientY - r.top) / r.height * G.h }; };
    $('.stage').addEventListener('pointermove', where);
    let from = null;
    $('.stage').addEventListener('pointerdown', e => { where(e); from = { x: e.clientX, y: e.clientY }; if (G.state === 'play' && !e.target.closest('#sheet')) G.pressed.add('Space'); });
    $('.stage').addEventListener('pointerup', e => {   // a swipe is an arrow key
      if (!from || G.state !== 'play') return; const dx = e.clientX - from.x, dy = e.clientY - from.y; from = null;
      if (Math.max(Math.abs(dx), Math.abs(dy)) > 30) G.pressed.add('Swipe' + (Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'Right' : 'Left') : dy > 0 ? 'Down' : 'Up'));
    });
    document.body.addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return; b.blur();
      if (b.dataset.pick != null) choose(+b.dataset.pick - G.choice); else if ('go' in b.dataset) go();
      else if (b.id === 'b-pause') { if (G.state === 'play') G.pause(); else if (G.state === 'pause') go(); } else if (b.id === 'b-new') begin();
    });
    setInterval(waiting, 120);
  }

  /* ---------------------------------------------------------------- the sheets */
  function sheet(name, title, words, button) {
    const picks = game.choices && (G.state === 'ready' || G.state === 'over') ? `<div class="seg" role="group" aria-label="How hard">${game.choices.map((c, i) => `<button data-pick="${i}" class="${i === G.choice ? 'on' : ''}">${esc(c[0])}<small>${esc(c[1])}</small></button>`).join('')}</div>` : '';
    $('#sheet').hidden = false; $('#sheet').innerHTML = `<div class="card"><span class="tape">${esc(name)}</span><h2>${esc(title)}</h2><p>${esc(words)}</p>${picks}<button class="btn primary" data-go>${S.icon('play')}${esc(button)}</button></div>`;
    S.spring($('#sheet .card'), { y: 34 }, { y: 0 }, { stiffness: 420, keep: false }); buttons();
  }
  const buttons = () => { const b = $('#b-pause'); b.disabled = G.state !== 'play' && G.state !== 'pause'; b.innerHTML = G.state === 'pause' ? S.icon('play') + 'Go on' : S.icon('pause') + 'Pause'; $('#b-new').disabled = G.state === 'ready'; };
  function choose(by) {
    if (!game.choices || !$('#sheet .seg')) return;
    G.choice = Math.max(0, Math.min(game.choices.length - 1, G.choice + by)); S.$$('#sheet .seg button').forEach((b, i) => b.classList.toggle('on', i === G.choice));
    S.call('appdata.set', { key: 'choice', value: G.choice }).catch(() => {});
  }
  function begin() {
    $('#sheet').hidden = true; bits = []; pops = []; shake = 0; ending = null; G.time = 0; G.pressed.clear(); G.score(0);
    G.state = 'play'; game.reset(G.choice); redraw(); list(); buttons(); run();
  }
  function go() { if (G.state === 'pause') { $('#sheet').hidden = true; G.state = 'play'; G.pressed.clear(); buttons(); run(); } else if (G.state === 'ready' || G.state === 'over') begin(); else if (G.state === 'next') { $('#sheet').hidden = true; G.state = 'play'; G.pressed.clear(); buttons(); run(); } }
  G.pause = () => { if (G.state !== 'play') return; G.state = 'pause'; sheet('Pause', 'Everything stands still', 'Press Space or P when you are ready.', 'Go on'); };
  /** A break between two levels. */
  G.next = (title, words) => { G.state = 'next'; redraw(); sheet(game.name, title, words, 'Go on'); };
  /** The game is lost: bits fly for a moment, then the sheet comes. */
  G.over = (title, words) => { if (G.state !== 'play') return; G.state = 'end'; left = .9; ending = { title, words }; buttons(); };
  function finish() {
    G.state = 'over'; const s = Math.floor(G.points), run = { s, t: Math.floor(Date.now() / 1000) }, before = G.best;
    if (s > 0) { G.top = G.top.concat(run).sort((a, b) => b.s - a.s || a.t - b.t).slice(0, 5); G.best = G.top[0].s; S.call('appdata.set', { key: 'top', value: G.top }).catch(() => {}); S.call('appdata.set', { key: 'best', value: G.best }).catch(() => {}); }
    list(G.top.includes(run) ? run : null); render();
    sheet(game.name, ending.title, `${ending.words} ${s > before && s > 0 ? (before ? `That beats your old best of ${before}.` : 'That is your first score.') : before ? `Your best is ${before}.` : ''}`.trim(), 'Play again');
  }

  /* ---------------------------------------------------------------- the score sheet */
  G.score = n => { G.points = n; const t = String(Math.floor(n)), b = $('#pts'); if (b.textContent !== t) b.textContent = t; };
  G.add = n => G.score(G.points + n);
  /** What a game shows under the score: html, changed only when it is different. */
  G.extra = html => { if (html !== lives) { lives = html; $('#extra').innerHTML = html; } };
  function list(fresh) { $('#top').innerHTML = G.top.map(r => `<li class="${r === fresh ? 'new' : ''}"><b class="num">${r.s}</b><span class="muted">${r.t ? esc(S.ago(r.t)) : 'Before'}</span></li>`).join('') || '<li><span class="muted">Nobody has played yet.</span></li>'; }

  G.init = async function (g) {
    game = g; [G.w, G.h] = g.size; G.choice = g.choices ? 1 : 0;
    document.body.innerHTML = `<main class="stage"><canvas id="game"></canvas><div class="ground"><div id="sheet" hidden></div></div></main>
      <aside class="score"><h1>${esc(g.name)}</h1><div class="lcd"><span>${esc(g.counts || 'Score')}</span><b id="pts" class="num">0</b></div><div id="extra"></div>
      <h2>Your best</h2><ol class="top" id="top"></ol><h2>Keys</h2><dl class="caps">${g.keys.map(([k, what]) => `<dt>${k.map(x => `<kbd>${x}</kbd>`).join('')}</dt><dd>${esc(what)}</dd>`).join('')}<dt><kbd>P</kbd></dt><dd>Pause</dd></dl>
      <div class="end"><button class="btn small" id="b-pause"></button><button class="btn small" id="b-new">${S.icon('restart')}Start over</button></div></aside>`;
    front = $('#game'); base = document.createElement('canvas'); back = document.createElement('canvas');
    await S.art.ready();
    const kept = await S.call('appdata.get').catch(() => ({})) || {};
    G.top = Array.isArray(kept.top) ? kept.top : kept.best ? [{ s: kept.best, t: 0 }] : []; G.best = G.top.length ? G.top[0].s : 0;
    if (game.choices && kept.choice != null) G.choice = Math.max(0, Math.min(game.choices.length - 1, +kept.choice || 0));
    game.reset(G.choice); G.score(0); listen(); list(); fit(); new ResizeObserver(fit).observe($('.stage')); S.on('settings-changed', () => setTimeout(fit, 30));
    sheet(g.name, g.title, g.about, 'Play'); document.body.dataset.ready = '1';
  };
})();
