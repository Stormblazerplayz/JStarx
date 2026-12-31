/* The dynamic island: clock + status, morphs for notifications, volume and live activities. */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$;
  const island = $('#island');
  const SMALL = { w: 620, h: 52 }, BIG = { w: 620, h: 150 };
  let net = {}, power = {}, idle = false;
  let mode = 'compact', modeTimer = null;
  const queue = [];

  $('#logo').src = S.ctx.web + '/icons/jstarx-mark.svg';

  /* ---------- geometry helpers ---------- */
  function setSize(w, h) {
    island.style.width = w + 'px'; island.style.height = h + 'px';
    island.style.borderRadius = Math.min(h / 2, 30) + 'px';
  }
  function surface(big, w, h) {
    const s = w ? { w: Math.min(BIG.w, w + 20), h: Math.min(BIG.h, h + 18) } : (big ? BIG : SMALL);
    // exclusive 0: the island floats over full-screen apps instead of pushing them down
    S.send('shell.size', { surface: 'island', w: s.w, h: s.h, exclusive: 0 });
    watchShape(900);
  }
  /* The surface is see-through around the pill: tell the shell the pill's exact shape (it follows
     every frame of the bouncy morphs), so apps show around it and clicks next to it reach them. */
  let lastShape = '', shapeUntil = 0, shapeLoop = false;
  function reportShape() {
    const r = island.getBoundingClientRect();
    const scale = island.offsetWidth ? r.width / island.offsetWidth : 1;
    const rad = (parseFloat(getComputedStyle(island).borderTopLeftRadius) || 0) * scale;
    const sh = { surface: 'island', x: Math.floor(r.left), y: Math.floor(r.top), w: Math.ceil(r.width), h: Math.ceil(r.height), r: Math.round(rad * 10) / 10 };
    const key = [sh.x, sh.y, sh.w, sh.h, sh.r].join(',');
    if (key !== lastShape) { lastShape = key; S.send('shell.shape', sh); }
  }
  function watchShape(ms) {
    shapeUntil = Math.max(shapeUntil, performance.now() + (ms || 600));
    if (shapeLoop) return;
    shapeLoop = true;
    const tick = () => { reportShape(); if (performance.now() < shapeUntil) requestAnimationFrame(tick); else { shapeLoop = false; reportShape(); } };
    requestAnimationFrame(tick);
  }
  /* What is behind the island: the wallpaper on the desktop, or the app's curved title bar when an
     app is full screen (the same bar + bay JStarx apps draw), so the island blends into either. */
  let geo = null, overApp = false, bayW = 0;
  function bayBackground() {
    const W = innerWidth, cx = W / 2, B = 40, D = 57, ro = 12, rb = 20;
    const hw = compactWidth() / 2 + 16;
    const p = `M0 0H${W}V${B}H${cx + hw + ro}A${ro} ${ro} 0 0 0 ${cx + hw} ${B + ro}V${D - rb}A${rb} ${rb} 0 0 1 ${cx + hw - rb} ${D}` +
      `H${cx - hw + rb}A${rb} ${rb} 0 0 1 ${cx - hw} ${D - rb}V${B + ro}A${ro} ${ro} 0 0 0 ${cx - hw - ro} ${B}H0Z`;
    // the thin glass edge: along the bottom of the bar and around the bay (as apps and Firefox draw it)
    const e = `M0 ${B + 0.5}H${cx - hw - ro}A${ro} ${ro} 0 0 1 ${cx - hw} ${B + ro}V${D - rb}A${rb} ${rb} 0 0 0 ${cx - hw + rb} ${D - 0.5}` +
      `H${cx + hw - rb}A${rb} ${rb} 0 0 0 ${cx + hw} ${D - rb}V${B + ro}A${ro} ${ro} 0 0 1 ${cx + hw + ro} ${B + 0.5}H${W}`;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${innerHeight}"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="58" gradientUnits="userSpaceOnUse">` +
      `<stop offset="0" stop-color="#2E0D5C"/><stop offset="1" stop-color="#1A053D"/></linearGradient></defs>` +
      `<rect width="100%" height="100%" fill="#150530"/><path d="${p}" fill="url(#g)"/><path d="${e}" fill="none" stroke="rgba(255,255,255,0.14)"/></svg>`;
    document.body.style.backgroundImage = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
    document.body.style.backgroundSize = 'auto'; document.body.style.backgroundPosition = '0 0';
  }
  function alignGlass() {
    if (overApp) { bayBackground(); }
    else {
      const scr = S.ctx.screen || { width: innerWidth };
      S.wallBehind(geo ? geo.x : (scr.width - innerWidth) / 2, geo ? geo.y : 0);
    }
    watchShape(300);
  }
  function input() { watchShape(300); }
  S.on('windows', wins => { const o = (wins || []).length > 0; if (o !== overApp) { overApp = o; alignGlass(); S.repaint(); } });
  S.on('geometry', g => { geo = g; alignGlass(); S.repaint(); });
  window.addEventListener('resize', () => watchShape(600));
  ['transitionrun', 'transitionend', 'mouseenter', 'mouseleave', 'mousedown', 'mouseup'].forEach(ev => island.addEventListener(ev, () => watchShape(700)));
  new MutationObserver(() => watchShape(700)).observe(island, { childList: true, subtree: true, characterData: true, attributes: true });

  /* ---------- compact content ---------- */
  function compactWidth() {
    // offsetWidth ignores transforms: the entrance animation shrinks the island while this runs
    const act = $('#act').textContent.trim() ? $('#act').offsetWidth + 10 : 0;
    const icons = $('#icons').offsetWidth;
    return 10 + 20 + 10 + $('#time').offsetWidth + 14 + act + icons + 16;
  }
  let drawn = { icons: null, act: null };
  function draw(id, html) {  // redraw only what changed: less work on a slow board
    if (drawn[id] !== html) { drawn[id] = html; $('#' + id).innerHTML = html; }
  }
  function renderCompact() {
    const sec = S.settings.island && S.settings.island.seconds;
    $('#time').textContent = S.time(new Date(), sec);
    const icons = [];
    const st = Shell.status;
    if (st.cast && st.cast.state === 'casting') icons.push(S.icon('display'));
    if (power.profile === 'saver') icons.push(S.icon('leaf'));
    else if (power.profile === 'low') icons.push(S.icon('leaf'));
    else if (power.profile === 'performance' || power.profile === 'extreme') icons.push(S.icon('bolt'));
    if (S.settings.island && S.settings.island.dnd) icons.push(S.icon('bellOff'));
    const wired = (net.devices || []).some(d => d.type === 'ethernet' && String(d.state).startsWith('connected'));
    if (wired) icons.push(S.icon('ethernet'));
    else if (net.ssid) icons.push(S.icon('wifi'));
    else icons.push(S.icon('wifiOff'));
    draw('icons', icons.join(''));

    // live activities: AI training progress, casting search
    let act = '';
    const ai = st.ai || {};
    const running = (ai.jobs || []).filter(j => j.state === 'running');
    if (running.length && (!S.settings.island || S.settings.island.ai_activity)) {
      const j = running[0]; const p = Math.max(0, Math.min(100, j.progress || 0));
      const c = 2 * Math.PI * 7;
      act = `<svg class="prog" viewBox="0 0 18 18"><circle cx="9" cy="9" r="7" fill="none" stroke="rgba(255,255,255,.18)" stroke-width="3"/>
        <circle cx="9" cy="9" r="7" fill="none" stroke="#FF9F43" stroke-width="3" stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - p / 100)}"/></svg>
        ${S.esc(j.kind === 'serve' ? (j.name || 'AI') : `${(j.name || 'Training').slice(0, 14)} ${Math.round(p)}%`)}${ai.temp ? ` · ${Math.round(ai.temp)}°` : ''}`;
    } else if (st.cast && st.cast.state === 'searching') {
      act = `${S.icon('display')} Finding a display…`;
    } else if (st.cast && st.cast.state === 'casting') {
      act = `${S.icon('display')} ${S.esc((st.cast.device || 'TV').slice(0, 16))}`;
    } else if (st.update && st.update.state === 'downloading') {
      act = `${S.icon('download')} Updating…`;
    }
    draw('act', act);
    $('#logo').classList.toggle('busy', running.length > 0);
    if (mode === 'compact') { setSize(compactWidth(), 38); }
  }

  /* ---------- modes ---------- */
  function show(which, ms) {
    clearTimeout(modeTimer);
    mode = which;
    ['compact', 'note', 'osd', 'peek'].forEach(m => $('#' + m).classList.toggle('on', m === which));
    $('#compact').classList.toggle('off', which !== 'compact');
    if (which === 'compact') {
      setSize(compactWidth(), 38);
      setTimeout(() => surface(false), 600);
      if (queue.length) setTimeout(() => showNote(queue.shift()), 700);
      return;
    }
    if (ms) modeTimer = setTimeout(() => show('compact'), ms);
  }

  function showNote(n) {
    if (mode === 'note') { queue.push(n); return; }
    surface(true, 500, 92);
    const ic = n.icon && S.iconNames.includes(n.icon) ? n.icon : (n.icon === 'jstarx' ? 'star' : 'bell');
    $('#note').innerHTML = `<div class="nicon">${S.icon(ic)}</div><div class="grow"><div class="napp">${S.esc(n.app)}</div>
      <div class="nsum">${S.esc(n.summary)}</div><div class="nbody">${S.esc(n.body)}</div></div>`;
    $('#note')._id = n.id;
    setTimeout(() => { setSize(500, 92); show('note', 5200); }, 30);
  }

  async function showOsd(kind) {
    surface(false);
    let level = 0, icon = 'volume';
    if (kind === 'volume') {
      try { const a = await S.call('audio.get'); level = a.muted ? 0 : a.volume; icon = a.muted || !level ? 'mute' : 'volume'; } catch (e) { }
    } else { icon = 'sun'; try { level = (await S.call('display.get')).backlight.level; } catch (e) { level = 100; } }
    $('#osd').innerHTML = `${S.icon(icon)}<div class="meter"><i style="width:${level}%"></i></div><span class="pct">${level}%</span>`;
    setSize(320, 44);
    show('osd', 1600);
  }

  /* ---------- hover: the island opens by itself, and closes when the pointer leaves ---------- */
  let peekTimer = null, peekTab = 'today';
  const PEEK = { w: 460, h: 108 };
  async function peekBody() {
    if (peekTab === 'memory') {
      let m = {}; try { m = await S.call('memory.info'); } catch (e) { }
      const ram = m.ram || {}, gb = n => ((n || 0) / 1073741824).toFixed(1);
      const pr = ram.total ? Math.round(100 * ram.used / ram.total) : 0;
      const ps = m.swap_total ? Math.round(100 * m.swap_used / m.swap_total) : 0;
      return `<div class="pmem"><div class="pml"><span>${S.icon('memory')}<b>${gb(ram.used)}</b> of ${gb(ram.total)} GB RAM</span><span class="faint">${gb(m.usable)} GB usable</span></div>
          <div class="meter"><i style="width:${pr}%"></i></div>
          <div class="pml"><span>${S.icon('disk')}<b>${gb(m.swap_used)}</b> of ${gb(m.swap_total)} GB swap</span><span class="faint">idle apps</span></div>
          <div class="meter swap"><i style="width:${ps}%"></i></div></div>`;
    }
    const st = Shell.status || {};
    const now = new Date();
    const wired = (net.devices || []).some(d => d.type === 'ethernet' && String(d.state).startsWith('connected'));
    const ai = (st.ai && st.ai.jobs || []).filter(j => j.state === 'running');
    const prof = { low: 'Low power', saver: 'Power saver', balanced: 'Balanced', performance: 'Performance', extreme: 'Extreme' }[power.profile] || 'Balanced';
    return `<div><div class="pbig">${S.esc(S.time(now))}</div>
        <div class="pdate">${S.esc(now.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' }))}</div></div>
      <div class="prow"><span>${S.icon(wired ? 'ethernet' : (net.ssid ? 'wifi' : 'wifiOff'))}${S.esc(wired ? 'Ethernet' : (net.ssid || 'Not connected'))}</span>
        <span>${S.icon('bolt')}${S.esc(prof)}</span>
        <span>${S.icon('chip')}${ai.length ? `${ai.length} AI job${ai.length > 1 ? 's' : ''} running` : 'AI ready'}</span></div>`;
  }
  async function renderPeek() {
    const body = await peekBody();
    const tabs = ['today', 'memory'].map(t => `<button data-tab="${t}" class="${t === peekTab ? 'on' : ''}">${t === 'today' ? 'Today' : 'Memory'}</button>`).join('');
    $('#peek').innerHTML = `<div class="ptabs">${tabs}</div><div class="pbody">${body}</div>`;
    $('#peek').querySelectorAll('[data-tab]').forEach(b => b.addEventListener('click', e => {
      e.stopPropagation();  // a tab click must not open Control Center
      peekTab = b.dataset.tab;
      renderPeek();
    }));
  }
  async function showPeek() {
    if (mode !== 'compact') return;
    await renderPeek();
    surface(true, PEEK.w, PEEK.h);  // the surface hugs the open card, so little of the app is covered
    setTimeout(() => { setSize(PEEK.w, PEEK.h); show('peek'); }, 30);
  }
  setInterval(() => { if (mode === 'peek' && peekTab === 'memory') renderPeek(); }, 3000);
  island.addEventListener('mouseenter', () => {
    clearTimeout(peekTimer);
    if (mode === 'compact') peekTimer = setTimeout(showPeek, 260);
  });
  island.addEventListener('mouseleave', () => {
    clearTimeout(peekTimer);
    if (mode === 'peek') peekTimer = setTimeout(() => { if (mode === 'peek') show('compact'); }, 320);
  });

  island.addEventListener('click', () => {
    clearTimeout(peekTimer);
    if (mode === 'note') {
      S.send('notifications.dismiss', { id: $('#note')._id });
      show('compact'); return;
    }
    const r = island.getBoundingClientRect();
    const scr = S.ctx.screen || { width: innerWidth };
    const ox = (scr.width - innerWidth) / 2;
    S.send('shell.open', { panel: 'control', data: { from: { left: r.left + ox, top: r.top, width: r.width, height: r.height } } });
  });

  /* ---------- data ---------- */
  async function refreshNet() {
    if (idle) return;
    try { net = await S.call('net.status'); } catch (e) { }
    renderCompact();
  }
  async function refreshPower() {
    try { power = await S.call('power.get'); } catch (e) { }
    renderCompact();
  }

  let hintTimer = null;
  S.on('hint', d => {
    clearTimeout(hintTimer);
    if (mode === 'note' || mode === 'osd') return;
    if (!d.text) { hintTimer = setTimeout(() => { if (mode === 'hint') show('compact'); }, 250); return; }
    $('#osd').innerHTML = `${S.icon('apps')}<b style="white-space:nowrap">${S.esc(d.text)}</b>`;
    mode = 'hint';
    ['compact', 'note'].forEach(m => $('#' + m).classList.remove('on'));
    $('#compact').classList.add('off'); $('#osd').classList.add('on');
    setSize(Math.max(150, 60 + d.text.length * 9), 38);
    hintTimer = setTimeout(() => { if (mode === 'hint') show('compact'); }, 2500);
  });
  S.on('notification', n => { if (!S.settings.island || S.settings.island.notifications !== false) showNote(n); });
  S.on('osd', d => showOsd(d.kind));
  S.on('status', st => { if (st.power) power = Object.assign({}, power, st.power); renderCompact(); });
  S.on('settings', renderCompact);
  S.on('idle', v => { idle = v; if (!v) refreshNet(); });
  S.on('overlay-state', st => { island.style.opacity = st.panel === 'control' ? '0' : '1'; });

  S.on('dim', d => document.body.classList.toggle('dimmed', !!d.on));

  (async function init() {
    try { Object.assign(Shell.status, (await S.call('shell.state')).status || {}); } catch (e) { }
    renderCompact();
    S.spring(island, { y: -60, scale: .6, opacity: 0 }, { y: 0, scale: 1, opacity: 1 }, { damping: .5, delay: 150 })
      .then(() => { island.style.transform = ''; input(); alignGlass(); });
    const sec = S.settings.island && S.settings.island.seconds;
    if (sec) setInterval(() => { if (!idle && mode === 'compact') $('#time').textContent = S.time(new Date(), true); }, 1000);
    S.everyMinute(() => { if (mode === 'compact') renderCompact(); });
    refreshNet(); setInterval(refreshNet, 30000);
    refreshPower();
    S.send('shell.ready');
  })();
})();
