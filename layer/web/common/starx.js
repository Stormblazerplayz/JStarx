/* StarX web runtime: bridge to the Python host, events, look, motion, icons, helpers.
   Loaded by every shell surface and JStarx app. */
(function () {
  'use strict';
  const pending = new Map();
  const listeners = {};
  let seq = 0;
  const handler = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.starx;

  const StarX = {
    ctx: window.STARX_CONTEXT || {},
    settings: {},

    /** Call a Python method. Returns a Promise with its result. */
    call(method, args = {}) {
      return new Promise((resolve, reject) => {
        if (!handler) { reject(new Error('StarX bridge not available')); return; }
        const id = ++seq;
        pending.set(id, { resolve, reject });
        handler.postMessage(JSON.stringify({ id, method, args }));
      });
    },
    /** Call without waiting for an answer. */
    send(method, args = {}) { this.call(method, args).catch(e => console.warn(method, e.message)); },
    on(name, fn) { (listeners[name] = listeners[name] || []).push(fn); return () => { listeners[name] = listeners[name].filter(f => f !== fn); }; },
    emit(name, data) {
      (listeners[name] || []).forEach(f => { try { f(data); } catch (e) { console.error(name, e); } });
      (listeners['*'] || []).forEach(f => { try { f(name, data); } catch (e) { console.error(e); } });
    },
    __resolve(id, ok, payload) {
      const p = pending.get(id); if (!p) return; pending.delete(id);
      ok ? p.resolve(payload) : p.reject(new Error(payload || 'Something went wrong'));   // some errors of Python have no words
    },
    __event(name, data) {
      if (name !== 'closing') { this.emit(name, data); return; }
      // the window is gone already, and the program behind it waits until everything is saved (app.py)
      Promise.all((listeners.closing || []).map(async f => { try { await f(); } catch (e) { console.error(name, e); } })).then(() => this.send('app.saved'));
    },
  };

  /* ---------------- settings -> look ---------------- */
  /** Everything is sized in rem, so one number fits the whole desktop to the screen:
      16px on a 1920x1080 screen, less on a small one, more on a big one (times the chosen text size). */
  StarX.fit = function () {
    const scr = StarX.ctx.screen || { width: screen.width, height: screen.height };
    const fit = Math.max(.78, Math.min(1.7, Math.min(scr.width / 1920, scr.height / 1080) || 1));
    const size = (StarX.settings.appearance && StarX.settings.appearance.text_size) || 1;
    StarX.rem = Math.round(16 * fit * size * 10) / 10;
    document.documentElement.style.fontSize = StarX.rem + 'px';
    document.documentElement.dataset.wide = innerWidth / StarX.rem > 92 ? 'yes' : 'no';  // room for a second column in an app
    return StarX.rem;
  };
  StarX.applySettings = function (s) {
    if (!s) return;
    StarX.settings = s;
    const a = s.appearance || {};
    const root = document.documentElement;
    root.dataset.paper = a.paper || 'white';
    root.dataset.marker = a.marker || 'yellow';
    root.dataset.motion = a.motion || 'full';
    root.dataset.bounce = String(a.bounce == null ? 0.6 : a.bounce);
    root.dataset.swing = s.dock && s.dock.swing === false ? 'off' : 'on';
    StarX.fit();
    StarX.emit('settings', s);
  };
  StarX.on('settings-changed', s => StarX.applySettings(s));
  window.addEventListener('resize', () => StarX.fit());
  /* The screen has another size now: everything gets bigger or smaller, and is laid out again. */
  StarX.on('screen', d => {
    Object.assign(StarX.ctx, d);
    if (d.rail) StarX.emit('rail', d.rail);
    window.dispatchEvent(new Event('resize'));
  });

  /* Who moves with the Tab key sees where they are, also in the old browser of JetPack. */
  if (!(window.CSS && CSS.supports && CSS.supports('selector(:focus-visible)'))) {
    document.addEventListener('keydown', e => { if (e.key === 'Tab') document.documentElement.dataset.keys = 'yes'; }, true);
    document.addEventListener('pointerdown', () => { delete document.documentElement.dataset.keys; }, true);
  }

  /* A slider's coloured part follows its value. */
  StarX.fillSlider = function (el) {
    const min = +el.min || 0, max = el.max === '' ? 100 : +el.max;
    el.style.setProperty('--v', (max > min ? 100 * (el.value - min) / (max - min) : 0) + '%');
  };
  StarX.fillSliders = (root = document) => root.querySelectorAll('.slider').forEach(StarX.fillSlider);
  document.addEventListener('input', e => { if (e.target.classList && e.target.classList.contains('slider')) StarX.fillSlider(e.target); });

  /* ---------------- spring animations (real bounce physics) ---------------- */
  function springCurve(zeta, w0) {
    const pts = []; const dt = 1 / 60;
    const pos = t => {
      if (zeta < 1) { const wd = w0 * Math.sqrt(1 - zeta * zeta); return 1 - Math.exp(-zeta * w0 * t) * (Math.cos(wd * t) + (zeta * w0 / wd) * Math.sin(wd * t)); }
      return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
    };
    for (let t = 0; t < 2.5; t += dt) {
      const p = pos(t); pts.push(p);
      if (t > 0.15 && Math.abs(1 - p) < 0.0015 && Math.abs(pos(t + dt) - p) < 0.0008) break;
    }
    pts.push(1);
    return pts;
  }
  const lerp = (a, b, t) => a + (b - a) * t;
  function frame(from, to, p) {
    const v = k => lerp(from[k] ?? (k === 'scale' || k === 'sx' || k === 'sy' || k === 'opacity' ? 1 : 0), to[k] ?? (k === 'scale' || k === 'sx' || k === 'sy' || k === 'opacity' ? 1 : 0), p);
    const sx = (from.sx != null || to.sx != null) ? v('sx') : v('scale');
    const sy = (from.sy != null || to.sy != null) ? v('sy') : v('scale');
    const f = { transform: `translate(${v('x')}px, ${v('y')}px) scale(${sx}, ${sy}) rotate(${v('rotate')}deg)` };
    if (from.opacity != null || to.opacity != null) f.opacity = Math.max(0, Math.min(1, v('opacity')));
    return f;
  }
  /** Animate el from state `from` to `to` ({x,y,scale,sx,sy,rotate,opacity}) with a spring. */
  StarX.spring = function (el, from, to, opts = {}) {
    const root = document.documentElement;
    const motion = root.dataset.motion || 'full';
    const bounce = parseFloat(root.dataset.bounce || '0.6');
    if (motion === 'off' || !el.animate) {
      const f = frame(from, to, 1); Object.assign(el.style, f); return Promise.resolve();
    }
    let zeta = opts.damping != null ? opts.damping : Math.max(0.32, 1 - 0.72 * bounce);
    if (motion === 'reduced') zeta = 1;
    const w0 = Math.sqrt((opts.stiffness || 300) / (opts.mass || 1));
    const curve = springCurve(zeta, w0);
    const keys = curve.map(p => frame(from, to, p));
    const anim = el.animate(keys, { duration: (curve.length / 60) * 1000 * (opts.speed || 1), delay: opts.delay || 0, easing: 'linear', fill: 'both' });
    // Safety net: a slow or hidden surface can stall an animation on its first frame, which is often
    // invisible (opacity 0). A timer finishes it, so nothing stays blank.
    const total = (opts.delay || 0) + (curve.length / 60) * 1000 * (opts.speed || 1);
    const guard = setTimeout(() => { if (anim.playState !== 'finished' && anim.playState !== 'idle') anim.finish(); }, total + 800);
    return anim.finished.then(() => { clearTimeout(guard); if (opts.keep !== false) Object.assign(el.style, keys[keys.length - 1]); anim.cancel(); })
      .catch(() => { clearTimeout(guard); });
  };
  /** Little "boing" used when you press something. */
  StarX.boing = function (el, amount = 0.12) {
    return StarX.spring(el, { scale: 1 - amount }, { scale: 1 }, { stiffness: 420, keep: false });
  };
  /** A tool swings on its hook. */
  StarX.swing = function (el, times = 1) {
    const look = document.documentElement.dataset;
    if (!el || !el.animate || (look.motion || 'full') !== 'full' || look.swing === 'off') return Promise.resolve();
    const b = .5 + parseFloat(document.documentElement.dataset.bounce || '.6');
    const keys = [0, 9, -6, 3.5, -1.5, 0].map(d => ({ transform: `rotate(${(d * b).toFixed(2)}deg)`, transformOrigin: '50% 0' }));
    return el.animate(keys, { duration: 720, iterations: times, easing: 'ease-in-out' }).finished.catch(() => {});
  };

  /* ---------------- icons (24px line icons) ---------------- */
  const P = {
    wifi: '<path d="M2.5 9a14 14 0 0 1 19 0"/><path d="M5.5 12.5a9.5 9.5 0 0 1 13 0"/><path d="M8.7 16a5 5 0 0 1 6.6 0"/><circle cx="12" cy="19.5" r="1.2" fill="currentColor"/>',
    wifiOff: '<path d="M3 3l18 18"/><path d="M8.7 16a5 5 0 0 1 6.6 0"/><path d="M5.5 12.5a9.5 9.5 0 0 1 4-2.3M15 10.6a9.5 9.5 0 0 1 3.5 1.9"/><circle cx="12" cy="19.5" r="1.2" fill="currentColor"/>',
    ethernet: '<rect x="3" y="7" width="18" height="11" rx="2"/><path d="M7 18v-3M11 18v-3M15 18v-3M8 7V4h8v3"/>',
    bluetooth: '<path d="M7 7l10 10-5 4V3l5 4L7 17"/>',
    volume: '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
    mute: '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M16 9.5l5 5M21 9.5l-5 5"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.5 1.5M17.2 17.2l1.5 1.5M5.3 18.7l1.5-1.5M17.2 6.8l1.5-1.5"/>',
    moon: '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"/>',
    bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
    bellOff: '<path d="M3 3l18 18"/><path d="M8.5 5.6A6 6 0 0 1 18 11v4M6 11v5l-1.5 2H17"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
    power: '<path d="M12 3v8"/><path d="M6.2 6.8a8 8 0 1 0 11.6 0"/>',
    restart: '<path d="M20 12a8 8 0 1 1-2.5-5.8"/><path d="M20 4v5h-5"/>',
    lock: '<rect x="5" y="10.5" width="14" height="10" rx="1"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
    logout: '<path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4"/><path d="M10 16l-4-4 4-4M6 12h10"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7"/><circle cx="12" cy="12" r="6.8"/>',
    grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.8"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.8"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.8"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.8"/>',
    star: '<path d="M12 2.5c.9 5.6 3.9 8.6 9.5 9.5-5.6.9-8.6 3.9-9.5 9.5-.9-5.6-3.9-8.6-9.5-9.5 5.6-.9 8.6-3.9 9.5-9.5z" fill="currentColor" stroke="none"/>',
    bolt: '<path d="M13 2.5L5 13.5h6l-1 8 8-11h-6z"/>',
    leaf: '<path d="M5 19c0-9 5-14 15-15-1 10-6 15-15 15z"/><path d="M5 19l7-7"/>',
    gauge: '<path d="M4.5 17a8.5 8.5 0 1 1 15 0"/><path d="M12 13l4-4"/><circle cx="12" cy="13" r="1.3" fill="currentColor"/>',
    chip: '<rect x="6" y="6" width="12" height="12" rx="2.5"/><path d="M9.5 2.5v3.5M14.5 2.5v3.5M9.5 18v3.5M14.5 18v3.5M2.5 9.5H6M2.5 14.5H6M18 9.5h3.5M18 14.5h3.5"/>',
    cpu: '<rect x="6" y="6" width="12" height="12" rx="2.5"/><rect x="9.5" y="9.5" width="5" height="5" rx="1"/><path d="M9.5 2.5v3.5M14.5 2.5v3.5M9.5 18v3.5M14.5 18v3.5M2.5 9.5H6M2.5 14.5H6M18 9.5h3.5M18 14.5h3.5"/>',
    memory: '<rect x="3" y="7" width="18" height="10" rx="2"/><path d="M7 7v10M11 7v10M15 7v10M5 20v-3M19 20v-3"/>',
    disk: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    thermo: '<path d="M10 14.5V5a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0z"/><path d="M12 9v7"/>',
    fan: '<circle cx="12" cy="12" r="1.8"/><path d="M12 10.2c0-4 1-6.7 3.5-6.7 3 0 2.5 4.5-3.5 6.7zM13.8 12c4 0 6.7 1 6.7 3.5 0 3-4.5 2.5-6.7-3.5zM12 13.8c0 4-1 6.7-3.5 6.7-3 0-2.5-4.5 3.5-6.7zM10.2 12c-4 0-6.7-1-6.7-3.5 0-3 4.5-2.5 6.7 3.5z"/>',
    download: '<path d="M12 4v11M7 10.5l5 5 5-5"/><path d="M4.5 19.5h15"/>',
    upload: '<path d="M12 20V9M7 13.5l5-5 5 5"/><path d="M4.5 4.5h15"/>',
    refresh: '<path d="M20 11a8 8 0 0 0-14.5-4.5L4 8"/><path d="M4 3.5V8h4.5"/><path d="M4 13a8 8 0 0 0 14.5 4.5L20 16"/><path d="M20 20.5V16h-4.5"/>',
    shield: '<path d="M12 3l7.5 3v6c0 4.5-3.2 7.8-7.5 9-4.3-1.2-7.5-4.5-7.5-9V6z"/><path d="M9 12l2.2 2.2L15.5 10"/>',
    wrench: '<path d="M14.5 4.5a4.5 4.5 0 0 0-5.3 5.9L3.8 15.8a1.8 1.8 0 0 0 2.6 2.6l5.4-5.4a4.5 4.5 0 0 0 5.9-5.3l-2.6 2.6-2.4-.4-.4-2.4z"/>',
    play: '<path d="M7.5 4.5v15l12-7.5z" fill="currentColor"/>',
    pause: '<rect x="6" y="4.5" width="4" height="15" rx="1.2" fill="currentColor" stroke="none"/><rect x="14" y="4.5" width="4" height="15" rx="1.2" fill="currentColor" stroke="none"/>',
    stop: '<rect x="5.5" y="5.5" width="13" height="13" rx="2.5" fill="currentColor" stroke="none"/>',
    trash: '<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    minus: '<path d="M5 12h14"/>',
    close: '<path d="M6 6l12 12M18 6L6 18"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    up: '<path d="M12 20V5M6 11l6-6 6 6"/>',
    down: '<path d="M12 4v15M6 13l6 6 6-6"/>',
    chevronR: '<path d="M9 5l7 7-7 7"/>',
    chevronL: '<path d="M15 5l-7 7 7 7"/>',
    chevronD: '<path d="M5 9l7 7 7-7"/>',
    folder: '<path d="M3.5 7a2 2 0 0 1 2-2h4l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
    home: '<path d="M4 11l8-7 8 7v8.5a1.5 1.5 0 0 1-1.5 1.5H15v-6h-6v6H5.5A1.5 1.5 0 0 1 4 19.5z"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/>',
    display: '<rect x="3" y="4.5" width="18" height="12" rx="2"/><path d="M8.5 20h7M12 16.5V20"/>',
    palette: '<path d="M12 3.5a8.5 8.5 0 1 0 0 17c1.5 0 2-1.2 1.5-2.2-.6-1.1 0-2.3 1.4-2.3h2a4 4 0 0 0 3.6-4C20.5 7 16.7 3.5 12 3.5z"/><circle cx="7.8" cy="11" r="1.2" fill="currentColor"/><circle cx="10.5" cy="7.5" r="1.2" fill="currentColor"/><circle cx="15" cy="7.8" r="1.2" fill="currentColor"/>',
    dock: '<rect x="3" y="14.5" width="18" height="6" rx="3"/><path d="M7 17.5h.01M12 17.5h.01M17 17.5h.01" stroke-width="2.6"/><rect x="8" y="3.5" width="8" height="3.5" rx="1.75"/>',
    island: '<rect x="6" y="3.5" width="12" height="5" rx="2.5"/><rect x="3" y="11" width="18" height="9.5" rx="2.5"/>',
    apps: '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/><rect x="3.5" y="13.5" width="7" height="7" rx="2"/><path d="M17 13.5v7M13.5 17h7"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    stopwatch: '<circle cx="12" cy="13.5" r="7.5"/><path d="M12 13.5V9.5M9.5 2.8h5M12 2.8V6M18.2 6.6l1.4 1.4"/>',
    hourglass: '<path d="M6 3.5h12M6 20.5h12M7.5 3.5c0 4.6 3 6 4.5 8.5 1.5-2.5 4.5-3.900 4.5-8.5M7.500 20.5c0-4.600 3-6 4.500-8.500 1.500 2.500 4.500 3.900 4.500 8.500"/>',
    undo: '<path d="M8.5 5L4 9.500l4.500 4.500"/><path d="M4 9.500h10a5.500 5.500 0 0 1 0 11H9"/>',
    redo: '<path d="M15.500 5L20 9.500l-4.500 4.500"/><path d="M20 9.500H10a5.500 5.500 0 0 0 0 11h5"/>',
    globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c-2.8 3-2.8 14 0 17M12 3.5c2.8 3 2.8 14 0 17"/>',
    info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5"/><circle cx="12" cy="7.8" r="1" fill="currentColor"/>',
    bag: '<path d="M5.5 8h13l-1 12h-11z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/>',
    sparkle: '<path d="M12 3c.6 4.6 3.4 7.4 8 8-4.6.6-7.4 3.4-8 8-.6-4.6-3.4-7.4-8-8 4.6-.6 7.4-3.4 8-8z"/><path d="M19 3.5v3M17.5 5h3"/>',
    send: '<path d="M4 12l16-8-6 16-2.5-6.5z"/><path d="M11.5 13.5L20 4"/>',
    mic: '<rect x="9" y="3.5" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"/>',
    terminal: '<rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M7 9.5l3 2.5-3 2.5M12.5 15h4.5"/>',
    calendar: '<rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
    eye: '<path d="M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
    activity: '<path d="M3 12h4l2.5-6 5 12 2.5-6h4"/>',
    gamepad: '<path d="M7 8h10a4 4 0 0 1 4 4l.5 4a2.5 2.5 0 0 1-4.4 1.8L15.5 16h-7l-1.6 1.8A2.5 2.5 0 0 1 2.5 16L3 12a4 4 0 0 1 4-4z"/><path d="M7.5 11v3M6 12.5h3"/><circle cx="15.5" cy="11.5" r=".9" fill="currentColor"/><circle cx="17.5" cy="13.5" r=".9" fill="currentColor"/>',
    battery: '<rect x="3" y="7.5" width="16" height="9" rx="2"/><path d="M21 10.5v3"/>',
    link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7L11.5 6.8"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.5-1.5"/>',
    keyboard: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6 10h.01M9 10h.01M12 10h.01M15 10h.01M18 10h.01M7 14h10"/>',
    box: '<path d="M3.5 7.5L12 3l8.5 4.5v9L12 21l-8.5-4.5z"/><path d="M3.5 7.5L12 12l8.5-4.5M12 12v9"/>',
    sliders: '<path d="M4 7h16M4 12h16M4 17h16"/><rect x="7" y="4.8" width="3.4" height="4.4" fill="currentColor"/><rect x="14" y="9.8" width="3.4" height="4.4" fill="currentColor"/><rect x="9" y="14.8" width="3.4" height="4.4" fill="currentColor"/>',
    pegs: '<circle cx="6" cy="6" r="1.7" fill="currentColor" stroke="none"/><circle cx="12" cy="6" r="1.7" fill="currentColor" stroke="none"/><circle cx="18" cy="6" r="1.7" fill="currentColor" stroke="none"/><circle cx="6" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="18" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="6" cy="18" r="1.7" fill="currentColor" stroke="none"/><circle cx="12" cy="18" r="1.7" fill="currentColor" stroke="none"/><circle cx="18" cy="18" r="1.7" fill="currentColor" stroke="none"/>',
    ruler: '<rect x="2.5" y="8" width="19" height="8"/><path d="M6.5 8v3M10.2 8v4.5M13.8 8v3M17.5 8v4.5"/>',
    note: '<path d="M4 4h16v11l-5 5H4z"/><path d="M20 15h-5v5M8 9h8M8 13h4"/>',
    tray: '<rect x="3.5" y="4.5" width="17" height="15"/><path d="M12 4.5v15M3.5 12h17"/>',
    text: '<path d="M4 19L9.5 5h1L16 19M6 14.5h8"/><path d="M17 19v-8M21 19v-5.5a2.5 2.5 0 0 0-4 0"/>',
    pin: '<path d="M9 3.5h6l-1 6 3 3.5H7l3-3.5z"/><path d="M12 13v7.5"/>',
    rocket: '<path d="M12 3c3 2.5 4.5 6 4 10.5H8C7.5 9 9 5.5 12 3z"/><circle cx="12" cy="9" r="1.6"/><path d="M8 13.5l-2.5 3.5H9M16 13.5l2.5 3.5H15M10.5 17.5l1.5 3.5 1.5-3.5"/>',
  };
  StarX.icon = function (name, cls = 'ico') {
    const body = P[name] || P.star;
    return `<span class="${cls}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${body}</svg></span>`;
  };
  StarX.iconNames = Object.keys(P);

  /* ---------------- helpers ---------------- */
  StarX.esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  StarX.$ = (sel, root = document) => root.querySelector(sel);
  StarX.$$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  StarX.h = function (html) { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
  StarX.bytes = function (n) {
    if (n == null || isNaN(n)) return '–';
    const u = ['B', 'KB', 'MB', 'GB', 'TB']; let i = 0;
    while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return (n >= 10 || i === 0 ? Math.round(n) : n.toFixed(1)) + ' ' + u[i];
  };
  StarX.duration = function (sec) {
    sec = Math.max(0, Math.round(sec || 0));
    const d = Math.floor(sec / 86400), h = Math.floor(sec % 86400 / 3600), m = Math.floor(sec % 3600 / 60);
    if (d) return `${d}d ${h}h`; if (h) return `${h}h ${m}m`; if (m) return `${m}m`; return `${sec}s`;
  };
  StarX.time = function (date = new Date(), withSeconds = false) {
    const h24 = !(StarX.settings.clock && StarX.settings.clock.h24 === false);
    let h = date.getHours(); const m = String(date.getMinutes()).padStart(2, '0'); const s = String(date.getSeconds()).padStart(2, '0');
    let suffix = '';
    if (!h24) { suffix = h >= 12 ? ' PM' : ' AM'; h = h % 12 || 12; }
    return `${h24 ? String(h).padStart(2, '0') : h}:${m}${withSeconds ? ':' + s : ''}${suffix}`;
  };
  StarX.date = function (date = new Date()) {
    return date.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' });
  };
  /** "4 minutes ago", for a time in seconds. */
  StarX.ago = function (when) {
    const s = Math.max(0, Date.now() / 1000 - (when || 0));
    const say = (n, word) => `${n} ${word}${n === 1 ? '' : 's'} ago`;
    if (s < 60) return 'Just now';
    if (s < 3600) return say(Math.floor(s / 60), 'minute');
    if (s < 86400) return say(Math.floor(s / 3600), 'hour');
    if (s < 172800) return 'Yesterday';
    return say(Math.floor(s / 86400), 'day');
  };
  /** Four bars for a Wi-Fi signal in percent. */
  StarX.bars = function (signal) {
    const n = signal == null ? 0 : signal > 75 ? 4 : signal > 50 ? 3 : signal > 25 ? 2 : 1;
    return `<span class="bars">${[1, 2, 3, 4].map(i => `<i class="${i <= n ? 'on' : ''}"></i>`).join('')}</span>`;
  };
  /** The words of a text as search sees them: "Wi-Fi", "WiFi" and "wifi" are the same. */
  const words = t => String(t || '').toLowerCase().replace(/[-'\u2019]/g, '').split(/[\s,.:;!?()/]+/).filter(Boolean);
  /** How well a thing fits what somebody typed. Every typed word has to begin a word of its name, or one of the words about it.
      0: its name begins like this, 1: in the name, 2: somewhere inside of the name, 3: only in the words about it, 9: not at all. */
  StarX.fits = function (typed, name, about) {
    const want = words(typed), here = words(name), in_ = list => want.every(w => list.some(x => x.startsWith(w)));
    if (!want.length) return 9;
    if (here.join(' ').startsWith(want.join(' '))) return 0;
    return in_(here) ? 1 : here.join('').includes(want.join('')) ? 2 : in_(here.concat(words(about))) ? 3 : 9;
  };
  /** How Spark is doing (the answer of spark.status), in the same words everywhere:
      id    ready, loading (its model comes), busy (it gets ready), file (the release misses a file), none (no model yet),
            asleep (somebody stopped it), broken, or never (this system has no engine for it)
      lamp  the colour of its light;  word: a few words;  text: what that means, or what to do */
  StarX.sparkNow = function (st = {}) {
    const say = String(st.message || ''), pct = Math.round(st.progress || 0), is = (id, lamp, word, text = '') => ({ id, lamp, word, text, pct });
    if (st.engine === 'ok') return is('ready', 'good', 'Ready to talk');
    if (st.state === 'downloading') return is('loading', 'accent', `Downloading, ${pct}%`, /internet is gone/.test(say) ? say + '.' : 'The tape at the top tells you when it is done.');
    if (st.state === 'converting') return is('busy', 'accent', 'Getting ready', 'Its model is made ready for the Jetson. This takes some minutes.');
    if (st.state === 'needs-tokenizer') return is('file', 'warn', 'One file is missing', say);
    if (st.state === 'needs-conversion') return is('file', 'warn', 'This model does not fit yet', say);
    if (st.state === 'error') return is('broken', 'bad', 'Something went wrong', say);
    if (st.state === 'stopped') return is('asleep', 'warn', 'Asleep', 'Spark was stopped, so it leaves the memory to others.');
    if (st.state === 'unsupported') return is('never', '', 'Not on this system', 'Spark comes with the JStarx card image.');
    if (st.state === 'none' && !st.model) return is('none', 'warn', 'No model yet', 'It is one file of about 1.2 GB. Once it is here, Spark works without internet.');
    return is('busy', 'accent', 'Waking up', 'Give it a minute.');   // (also right after a start, when nobody has said anything yet)
  };
  /** Why there is no answer: `away` is what came with "spark-done" when the engine is not there. */
  StarX.sparkAway = function (away) {
    const now = StarX.sparkNow(Object.assign({}, away, { engine: 'offline' }));
    return Object.assign(now, { why: now.id === 'file' ? now.text : `${now.word}. ${now.text}` });
  };
  /** Spark's text as HTML: paragraphs, lists, headings, **bold**, `code` and blocks of code. Everything else stays plain text. */
  StarX.rich = function (text) {
    const inline = s => StarX.esc(s).replace(/`([^`\n]+)`/g, (m, c) => `<code>${c.replace(/\*/g, '&#42;')}</code>`).replace(/\*\*([^*\n]+?)\*\*/g, '<b>$1</b>');
    const out = []; let list = null, para = [];
    const flush = () => {
      if (para.length) out.push(`<p>${para.map(inline).join('<br>')}</p>`);
      if (list) out.push(`<${list.tag}${list.start > 1 ? ` start="${list.start}"` : ''}>${list.items.map(i => `<li>${inline(i)}</li>`).join('')}</${list.tag}>`);
      para = []; list = null;
    };
    String(text == null ? '' : text).split('```').forEach((part, i) => {
      if (i % 2) {
        flush(); const cut = part.indexOf('\n'), code = cut >= 0 && /^[\w+#.-]*\s*$/.test(part.slice(0, cut)) ? part.slice(cut + 1) : part;
        out.push(`<div class="code"><button type="button" data-copy>Copy</button><pre>${StarX.esc(code.replace(/\s+$/, ''))}</pre></div>`); return;
      }
      for (const line of part.split('\n')) {
        const dot = line.match(/^\s*[-*•]\s+(.*)$/), num = line.match(/^\s*(\d+)[.)]\s+(.*)$/), head = line.match(/^\s*#{1,6}\s+(.*)$/);
        if (dot || num) { const tag = dot ? 'ul' : 'ol'; if (para.length || (list && list.tag !== tag)) flush(); list = list || { tag, start: num ? +num[1] : 1, items: [] }; list.items.push(dot ? dot[1] : num[2]); }
        else if (!line.trim()) flush();
        else if (head) { flush(); out.push(`<h3>${inline(head[1])}</h3>`); }
        else if (list && /^\s{2,}\S/.test(line)) list.items[list.items.length - 1] += ' ' + line.trim();
        else { if (list) flush(); para.push(line.trim()); }
      }
    });
    flush(); return out.join('');
  };
  /** Put text on the clipboard. */
  StarX.copy = text => StarX.call('clipboard.copy', { text }).then(() => StarX.toast('Copied'), e => StarX.toast(e.message));
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-copy]'); if (b) StarX.copy(b.dataset.copy || b.parentElement.querySelector('pre').textContent); });

  StarX.toast = function (text, ms = 2600) {
    let host = document.querySelector('.toast-host');
    if (!host) { host = document.createElement('div'); host.className = 'toast-host'; document.body.appendChild(host); }
    const t = document.createElement('div'); t.className = 'toast'; t.textContent = text; host.appendChild(t);
    StarX.spring(t, { y: 24 }, { y: 0 }, { stiffness: 420 });
    setTimeout(() => t.remove(), ms + Math.min(4000, text.length * 25));
  };
  /** Run fn now, and whenever the clock on the wall shows another minute. It looks every five seconds, because the clock of a
      Jetson can jump: it has no battery and is wrong until the internet is there, and you can pick another time zone. */
  StarX.everyMinute = function (fn) {
    const wall = () => { const d = new Date(); return `${d.toDateString()} ${d.getHours()}:${d.getMinutes()}`; };
    const look = () => { const now = wall(); if (now !== shown) { shown = now; fn(); } wait(); };
    const wait = () => setTimeout(look, Math.min(5000, 60050 - Date.now() % 60000));
    let shown = wall();
    fn(); wait();
  };
  /** App icon URL for an app record from the registry. */
  StarX.appIcon = app => (app && app.icon) ? app.icon : (StarX.ctx.web + '/icons/jstarx-mark.svg');

  /* Full repaint. The first frames of a new surface can be lost before the window is on
     screen, so we repaint everything after load, after resizes and when a panel is shown. */
  StarX.repaint = function () {
    const r = document.documentElement;
    r.style.opacity = '0.999';
    requestAnimationFrame(() => requestAnimationFrame(() => { r.style.opacity = ''; }));
  };
  /** Comes true when the letters are there. Every weight is asked for as soon as a page starts: else the first title that is
      drawn waits for its letters, and with an SD card that is long enough to see a page without names. */
  StarX.fonts = Promise.race([
    Promise.all([500, 600, 700, 800].map(w => document.fonts.load(`${w} 16px "Barlow Semi Condensed"`))).catch(() => { }),
    new Promise(done => setTimeout(done, 2500)),
  ]);
  window.addEventListener('load', () => {
    [250, 900, 2200].forEach(t => setTimeout(StarX.repaint, t));
    // the window shows the app's picture until this page has drawn itself (app.py)
    if (StarX.ctx.role === 'app') StarX.fonts.then(() => requestAnimationFrame(() => requestAnimationFrame(() => StarX.send('app.drawn'))));
  });
  let resizeT = null;
  window.addEventListener('resize', () => { clearTimeout(resizeT); resizeT = setTimeout(StarX.repaint, 60); });

  window.StarX = StarX;
  if (StarX.ctx.settings) StarX.applySettings(StarX.ctx.settings);
  document.addEventListener('contextmenu', e => { if (!e.target.closest('input,textarea,[data-allow-menu]')) e.preventDefault(); });
})();
