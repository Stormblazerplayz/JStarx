/* The island: a strip of label tape with the time and what is going on. More tape rolls out for messages,
   the volume, and for a closer look when the pointer rests on it. A click opens the controls. */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$;
  const island = $('#island');
  const TOP = 7, TAPE = 38, MIN = 236;
  let net = {}, power = {}, idle = false;
  let mode = 'compact', modeTimer = null;
  let card = null;  // the card that is open now: the tape stays small beside it
  let queue = [], note = null;  // messages that wait for their turn, and the one that is out

  $('#logo').src = S.ctx.web + '/icons/jstarx-mark.svg';

  /* ---------- the piece of tape that is rolled out ---------- */
  let now = { w: MIN, h: TAPE }, goal = { w: MIN, h: TAPE }, speed = { w: 0, h: 0 }, loop = 0, guard = 0, last = '';
  function send(rest) {
    const w = Math.round(now.w / 2) * 2, h = Math.round(now.h);
    const key = `${w},${h},${rest}`;
    if (key === last) return; last = key;
    S.send('shell.shape', { rects: [{ x: Math.round((innerWidth - w) / 2), y: TOP, w, h }], rest });
  }
  function arrive() {
    cancelAnimationFrame(loop); clearTimeout(guard); loop = 0;
    now = { w: goal.w, h: goal.h }; speed = { w: 0, h: 0 };
    send(mode === 'compact');
  }
  function roll(w, h) {
    w = Math.min(innerWidth, Math.max(w, mode === 'compact' ? MIN : 0)); h = Math.min(innerHeight - TOP, h);
    island.style.width = w + 'px'; island.style.height = h + 'px';
    goal = { w, h };
    if (w === now.w && h === now.h) { arrive(); return; }
    if ((document.documentElement.dataset.motion || 'full') === 'off') { arrive(); return; }
    clearTimeout(guard); guard = setTimeout(arrive, 900);  // a busy Jetson can drop frames: it always arrives
    if (loop) return;
    let before = performance.now();
    const bounce = document.documentElement.dataset.motion === 'reduced' ? 0 : parseFloat(document.documentElement.dataset.bounce || '.6');
    const pull = 420, brake = 2 * Math.sqrt(pull) * (1 - .55 * bounce);
    const tick = t => {
      let dt = Math.min(.05, (t - before) / 1000); before = t;
      for (let left = dt; left > 0; left -= .008) {
        const d = Math.min(.008, left);
        ['w', 'h'].forEach(k => { speed[k] += (pull * (goal[k] - now[k]) - brake * speed[k]) * d; now[k] += speed[k] * d; });
      }
      now.w = Math.max(40, Math.min(innerWidth, now.w)); now.h = Math.max(20, Math.min(innerHeight - TOP, now.h));
      if (Math.abs(goal.w - now.w) < .6 && Math.abs(goal.h - now.h) < .6 && Math.abs(speed.w) < 12 && Math.abs(speed.h) < 12) { arrive(); return; }
      send(false);
      loop = requestAnimationFrame(tick);
    };
    loop = requestAnimationFrame(tick);
  }
  /** How big a mode wants to be when nothing holds it back. */
  function measure(id, width) {
    const el = $('#' + id);
    island.style.width = width ? width + 'px' : 'max-content'; island.style.height = 'auto';
    const r = { w: Math.ceil(el.offsetWidth / 2) * 2, h: el.scrollHeight };
    return r;
  }

  /* ---------- every day ---------- */
  const drawn = {};
  function draw(id, html) {  // only what changed: less work on a slow board
    if (drawn[id] !== html) { drawn[id] = html; $('#' + id).innerHTML = html; }
  }
  function activity() {
    const st = Shell.status, ai = st.ai || {}, job = (ai.jobs || []).find(j => j.state === 'running');
    if (job && (!S.settings.island || S.settings.island.ai_activity !== false)) {
      const name = S.esc((job.name || 'AI').slice(0, 16));
      if (job.kind === 'serve') return `${S.icon('chip')}${name}`;
      const p = Math.max(0, Math.min(100, Math.round(job.progress || 0)));
      return `${name}<span class="bar"><i style="width:${p}%"></i></span>${p}%`;
    }
    const sys = st.sysupdate || {}, up = st.update || {};
    if (sys.state === 'downloading') return `${S.icon('download')}Update ${sys.progress != null ? sys.progress + '%' : ''}`;
    if (sys.state === 'installing') return `${S.icon('download')}Installing`;
    if (sys.state === 'ready') return `${S.icon('restart')}Restart to update`;
    if (up.state === 'downloading') return `${S.icon('download')}Updating`;
    if (st.spark && st.spark.state === 'downloading') return `${S.icon('download')}Spark ${st.spark.progress || 0}%`;
    if (st.cast && st.cast.state === 'searching') return `${S.icon('display')}Looking for a screen`;
    if (st.cast && st.cast.state === 'casting') return `${S.icon('display')}${S.esc((st.cast.device || 'TV').slice(0, 16))}`;
    return '';
  }
  function compact() {
    const set = S.settings.island || {}, d = new Date();
    $('#time').textContent = S.time(d, set.seconds);
    draw('act', activity());
    draw('date', $('#act').innerHTML ? '' : S.esc(d.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })));
    const icons = [], n = Shell.network(net);
    if (power.profile === 'saver' || power.profile === 'low') icons.push(S.icon('leaf'));
    else if (power.profile === 'performance' || power.profile === 'extreme') icons.push(S.icon('bolt'));
    if (set.dnd) icons.push(S.icon('bellOff'));
    icons.push(n.signal != null && n.icon === 'wifi' ? Shell.bars(n.signal) : S.icon(n.icon));
    draw('icons', icons.join(''));
    if (mode === 'compact') { const r = measure('compact'); roll(r.w, TAPE); }
  }

  /* ---------- the timer of Star Clock runs along here ---------- */
  let timer = { state: 'off' }, ends = 0, ticking = null;
  const timeLeft = () => timer.state === 'running' ? Math.max(0, (ends - performance.now()) / 1000) : timer.left || 0;
  function clockText(s) {
    s = Math.ceil(s - .05); const two = n => String(n).padStart(2, '0');
    return s >= 3600 ? `${Math.floor(s / 3600)}:${two(Math.floor(s % 3600 / 60))}:${two(s % 60)}` : `${Math.floor(s / 60)}:${two(s % 60)}`;
  }
  function tick() {
    clearTimeout(ticking);
    const el = $('#tick'), on = timer.state === 'running' || timer.state === 'paused', left = timeLeft();
    const text = on ? clockText(left) : '', wider = text.length !== (el._text || '').length;
    if (text !== el._text) { el._text = text; el.innerHTML = on ? S.icon(timer.state === 'paused' ? 'pause' : 'clock') + text : ''; }
    el.classList.toggle('held', timer.state === 'paused');
    if (wider) compact();
    if (timer.state === 'running' && left > 0) ticking = setTimeout(tick, idle ? 5000 : (left - .05) % 1 * 1000 + 25);
  }
  S.on('timer', t => { timer = t || { state: 'off' }; ends = performance.now() + (timer.left || 0) * 1000; tick(); });

  /* ---------- rolling out more tape ---------- */
  function show(which, width, ms) {
    clearTimeout(modeTimer);
    mode = which;
    ['compact', 'note', 'osd', 'peek'].forEach(m => $('#' + m).classList.toggle('on', m === which));
    if (which === 'compact') {
      compact();
      note = null;
      if (queue.length && !card) modeTimer = setTimeout(() => { if (queue.length && !card) message(queue.shift()); }, 500);
      return;
    }
    const r = measure(which, width);
    roll(width, which === 'osd' ? TAPE : r.h);
    if (ms) modeTimer = setTimeout(() => show('compact'), ms);
  }

  function picture(n) {
    if (S.iconNames.includes(n.icon)) return S.icon(n.icon);
    const src = !n.icon || n.icon === 'jstarx' ? S.ctx.web + '/icons/jstarx-mark.svg' : /^(file:\/\/|\/)/.test(n.icon) ? String(n.icon).replace(/^\//, 'file:///') : '';
    return src ? `<img src="${S.esc(src)}" alt="">` : S.icon('bell');
  }
  /** A new message. Over an open card only an urgent one rolls out: the others wait, and Controls lists them at once. */
  function message(n) {
    const urgent = n.urgency >= 2;
    queue = queue.filter(q => q.id !== n.id);  // (an app may send its message again with other words)
    if (card && !urgent) { if (card !== 'control') queue.push(n); return; }
    if (mode === 'note' && note.n.id !== n.id) { if (urgent) queue.unshift(n); else queue.push(n); return; }
    const acts = (n.actions || []).filter(a => a.key !== 'default' && a.label).slice(0, 3);
    $('#note').innerHTML = `<span class="pic">${picture(n)}</span><div class="grow"><div class="who">${S.esc(n.app)}</div>
      <div class="sum">${S.esc(n.summary)}</div>${n.body ? `<div class="txt">${S.esc(n.body)}</div>` : ''}
      ${acts.length ? `<div class="acts">${acts.map(a => `<button data-act="${S.esc(a.key)}">${S.esc(a.label)}</button>`).join('')}</div>` : ''}</div>`;
    show('note', 500, urgent ? 0 : acts.length ? 15000 : 5500);   // an urgent one waits for a click
    note = { n, urgent, since: performance.now() };
  }
  /** A card opens: the message must not lie on top of it. When it is urgent or nobody could read it yet, it comes back after the card. */
  function makeRoom() {
    if (card !== 'control' && (note.urgent || performance.now() - note.since < 3000)) queue.unshift(note.n);
    show('compact');
  }
  /** It stays for as long as the pointer is on it. (A minute at most: the mouse may just lie there.) */
  function holdNote(ms) { if (note.urgent) return; clearTimeout(modeTimer); modeTimer = setTimeout(() => show('compact'), ms); }

  async function osd(kind) {
    let level = 0, icon = 'volume';
    try {
      if (kind === 'brightness') { icon = 'sun'; level = (await S.call('display.get')).backlight.level; }
      else { const a = await S.call('audio.get'); level = a.muted ? 0 : a.volume; icon = level ? 'volume' : 'mute'; }
    } catch (e) { return; }
    $('#osd').innerHTML = `${S.icon(icon)}<span class="bar"><i style="width:${Math.min(100, level)}%"></i></span><span class="pct">${level}%</span>`;
    if (mode !== 'note') show('osd', 320, 1700);
  }

  let peekTimer = null, tab = 'today';
  async function peekHtml() {
    const tabs = [['today', 'Today'], ['memory', 'Memory']].map(([id, name]) => `<button data-tab="${id}" class="${id === tab ? 'on' : ''}">${name}</button>`).join('');
    const head = `<div class="tabs">${tabs}<span>Click for the controls</span></div>`;
    if (tab === 'memory') {
      let m = {}; try { m = await S.call('memory.info'); } catch (e) { }
      const ram = m.ram || {}, gb = n => ((n || 0) / 1073741824).toFixed(1), pct = (a, b) => b ? Math.round(100 * a / b) : 0;
      return `${head}<div class="mem"><div><b>Memory</b><span>${gb(ram.used)} of ${gb(ram.total)} GB</span></div><span class="bar"><i style="width:${pct(ram.used, ram.total)}%"></i></span>
        <div><b>Resting apps</b><span>${gb(m.swap_used)} of ${gb(m.swap_total)} GB</span></div><span class="bar"><i style="width:${pct(m.swap_used, m.swap_total)}%"></i></span></div>`;
    }
    const d = new Date(), n = Shell.network(net), jobs = ((Shell.status.ai || {}).jobs || []).filter(j => j.state === 'running').length;
    const prof = { low: 'Low power', saver: 'Power saver', balanced: 'Balanced', performance: 'Fast', extreme: 'Full power' }[power.profile] || 'Balanced';
    return `${head}<div class="today"><div><div class="big">${S.esc(S.time(d))}</div><div class="when">${S.esc(S.date(d))}</div></div>
      <div class="list"><span>${S.icon(n.icon)}${S.esc(n.text.slice(0, 22))}</span><span>${S.icon('bolt')}${prof}</span>
      ${timer.state === 'running' || timer.state === 'paused' ? `<span>${S.icon('clock')}${S.esc((timer.label || 'Timer').slice(0, 22))}</span>` : ''}
      <span>${S.icon('chip')}${jobs ? `${jobs} AI job${jobs > 1 ? 's' : ''} running` : 'No AI jobs running'}</span></div></div>`;
  }
  async function peek(again) {
    const html = await peekHtml();
    if (again ? mode !== 'peek' : mode !== 'compact' || card) return;
    $('#peek').innerHTML = html;
    show('peek', 470);
  }
  setInterval(() => { if (mode === 'peek' && tab === 'memory') peek(true); }, 3000);

  S.on('mouse-came', () => { clearTimeout(peekTimer); if (mode === 'note') holdNote(60000); else if (mode === 'compact' && !card) peekTimer = setTimeout(peek, 280); });
  S.on('mouse-left', () => { clearTimeout(peekTimer); if (mode === 'note') holdNote(2500); else if (mode === 'peek') peekTimer = setTimeout(() => { if (mode === 'peek') show('compact'); }, 300); });
  document.body.addEventListener('click', e => {
    clearTimeout(peekTimer);
    const t = e.target.closest('[data-tab]'), act = e.target.closest('[data-act]');
    if (t) { tab = t.dataset.tab; peek(true); return; }
    if (mode === 'note') {
      const id = note.n.id;
      if (act) S.call('notifications.action', { id, key: act.dataset.act }).catch(err => S.send('notifications.dismiss', { id }));
      else S.send('notifications.dismiss', { id });
      show('compact'); return;
    }
    const clock = e.target.closest('#tick'); show('compact');
    if (clock) { Shell.launch('clock', null, 'timer'); return; }
    S.send('shell.open', { panel: 'control', data: { from: 'island' } });
  });

  /* ---------- events ---------- */
  S.on('net', n => { net = n; compact(); });
  S.on('status', st => { if (st.power) power = Object.assign({}, power, st.power); compact(); });
  S.on('notification', n => { if (!S.settings.island || S.settings.island.notifications !== false) message(n); });
  S.on('notification-closed', id => { queue = queue.filter(n => n.id !== id); if (mode === 'note' && note.n.id === id) show('compact'); });
  S.on('osd', d => osd(d.kind));
  S.on('overlay-state', st => {
    card = st.panel;
    if (!card) { if (mode === 'compact' && queue.length) show('compact'); return; }
    clearTimeout(peekTimer);
    if (mode === 'note') makeRoom(); else if (mode === 'peek') show('compact');
  });
  S.on('idle', v => { idle = v; if (!v) { compact(); tick(); } });
  let seconds = null;
  function everySecond() {
    clearInterval(seconds); seconds = null;
    if (S.settings.island && S.settings.island.seconds) seconds = setInterval(() => { if (!idle && mode === 'compact') $('#time').textContent = S.time(new Date(), true); }, 1000);
  }
  S.on('settings', () => { everySecond(); compact(); });
  const again = () => { last = ''; compact(); };  // the shell wants to know its shape once more
  S.on('rail', again); window.addEventListener('resize', again);

  (async function init() {
    const st = await Shell.loadState();
    net = st.net || {};
    try { power = await S.call('power.get'); } catch (e) { }
    try { timer = await S.call('timer.get'); ends = performance.now() + timer.left * 1000; } catch (e) { }
    if (document.fonts && document.fonts.ready) await Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 1200))]);
    everySecond();
    now = { w: 60, h: TAPE }; tick();
    S.everyMinute(() => { if (!idle) compact(); });
    S.send('shell.ready');
  })();
})();
