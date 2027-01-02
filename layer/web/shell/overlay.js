/* The overlay: every tool on the pegboard, start, controls, Spark, power and welcome. One of them at a time. */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$;
  let current = null, timer = null, closing = false, turn = 0, opened = 0;  // opened: the shell counts the cards, and this is the last one

  /* ================================================================ showing and hiding a card
     The page is painted once; opening a card only makes the window's shape grow. That is the cheapest
     animation there is: the Jetson paints every pixel one time. */
  let shown = null, wipe = 0, wipeEnd = 0, moving = false;
  function rectsOf(panel) {
    if (panel === 'launchpad') return null;  // the whole window
    const r = $('#' + panel).getBoundingClientRect(), card = { x: Math.floor(r.left), y: Math.floor(r.top), w: Math.ceil(r.width), h: Math.ceil(r.height) };
    if (panel === 'start') return [card, { x: card.x + card.w, y: 0, w: 7, h: card.h }];
    const list = [card, { x: card.x + 8, y: card.y + 8, w: card.w, h: card.h }], tape = $('#' + panel + ' > .tape');
    if (tape) { const t = tape.getBoundingClientRect(); list.push({ x: Math.ceil(t.left), y: Math.floor(t.top), w: Math.floor(t.width), h: Math.ceil(t.height) }); }
    return list;
  }
  const send = rects => { shown = rects; S.send('shell.shape', { rects }); };
  function grow(panel, out) {
    cancelAnimationFrame(wipe); clearTimeout(wipeEnd); moving = true;
    const all = rectsOf(panel) || [{ x: 0, y: 0, w: innerWidth, h: innerHeight }], sideways = panel === 'start';
    const from = Math.min(...all.map(r => sideways ? r.x : r.y)), to = Math.max(...all.map(r => sideways ? r.x + r.w : r.y + r.h));
    const fast = (document.documentElement.dataset.motion || 'full') !== 'full', ms = fast ? 0 : out ? 90 : 170;
    return new Promise(done => {
      const end = () => { cancelAnimationFrame(wipe); clearTimeout(wipeEnd); moving = false; if (!out) place(panel); send(out ? [] : rectsOf(panel)); done(); };
      if (!ms) { end(); return; }
      const start = performance.now();
      wipeEnd = setTimeout(end, ms + 250);
      const step = t => {
        let p = Math.min(1, (t - start) / ms); if (p >= 1) { end(); return; }
        p = out ? 1 - p : 1 - (1 - p) * (1 - p);
        const edge = Math.round(from + (to - from) * p);
        send(all.map(r => sideways ? { x: r.x, y: r.y, w: Math.min(r.w, edge - r.x), h: r.h } : { x: r.x, y: r.y, w: r.w, h: Math.min(r.h, edge - r.y) }).filter(r => r.w > 0 && r.h > 0));
        wipe = requestAnimationFrame(step);
      };
      wipe = requestAnimationFrame(step);
    });
  }
  /** The card changed its size: the window follows. */
  let settle = 0;
  const sizes = new ResizeObserver(() => {
    clearTimeout(settle);
    settle = setTimeout(() => {
      if (!current || current === 'launchpad' || closing || moving) return;  // the card is measured again when it has come in
      place(current); const r = rectsOf(current); if (JSON.stringify(r) !== JSON.stringify(shown)) send(r);
    }, 30);
  });
  S.$$('.panel').forEach(p => sizes.observe(p));

  /** Cards open next to what was clicked. */
  let from = null, rail = S.ctx.rail || { w: 82, zone: 82 };
  S.on('rail', r => { rail = r; });
  function place(panel) {
    const el = $('#' + panel), W = innerWidth, H = innerHeight, rem = S.rem || 16;
    if (!el.classList.contains('card')) return;
    el.style.maxHeight = (H - 84) + 'px';
    const w = el.offsetWidth, h = el.offsetHeight;
    let x = (W - w - rail.w + rail.zone) / 2, y = 78;  // under the island, also when that is in the middle of the whole screen
    if (panel === 'control' && from === 'rail') { x = 1.3 * rem; y = H - h - 1.6 * rem; }
    else if (panel === 'control' && from === 'desk') { x = W - w - 2 * rem; y = H - h - 7.5 * rem; }
    else if (panel === 'power' || panel === 'welcome') y = (H - h) / 2;
    el.style.left = Math.round(Math.max(8, x)) + 'px'; el.style.top = Math.round(Math.max(34, y)) + 'px';
  }

  const OPEN = { launchpad: openBoard, start: openStart, control: openControl, spark: openSpark, power: openPower, welcome: openWelcome };
  async function open(panel, data) {
    data = data && typeof data === 'object' ? data : {};
    clearInterval(timer); stopSpark();
    if (current && current !== panel) { cancelAnimationFrame(wipe); clearTimeout(wipeEnd); send([]); $('#' + current).classList.remove('on'); }
    const mine = ++turn;
    current = panel; closing = false; from = data.from || null; moving = true;
    if (!Shell.apps.length) await Shell.loadApps();
    $('#' + panel).classList.add('on');
    try { await OPEN[panel](data); } catch (e) { console.error(e); }  // better a card with something missing than no card
    if (mine !== turn) return;
    place(panel);
    S.repaint();
    await Shell.painted();
    if (mine !== turn) return;
    place(panel);
    await grow(panel);
  }
  async function close() {
    if (closing) return;
    const which = opened;
    if (!current) { S.send('shell.close', { turn: which }); return; }  // never leave an empty overlay on the screen
    closing = true; clearInterval(timer); stopSpark();
    const panel = current, mine = ++turn;
    await grow(panel, true);
    if (mine !== turn) return;  // it was opened again in the meantime
    $('#' + panel).classList.remove('on');
    current = null; closing = false;
    S.send('shell.close', { turn: which });
  }
  S.on('overlay-open', d => {
    opened = d.turn;
    if (d.panel === 'launchpad' && current === 'launchpad' && !closing && d.data && d.data.q) moreTyped(d.data.q); else open(d.panel, d.data);
  });
  S.on('overlay-close-request', close);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); close(); } });
  document.addEventListener('mousedown', e => { if (!e.target.closest('.panel')) close(); });
  const launch = (id, el, page) => Shell.launch(id, el, page);  // the shell closes the overlay when an app starts
  /* there is no room for floating messages: they are shown in the card, and beside the search field of the board */
  S.toast = text => {
    const host = current === 'launchpad' ? $('.lp-top') : current && $('#' + current); if (!host) return;
    let m = $('.msg', host); if (!m) { m = S.h('<div class="msg" role="status"></div>'); host.appendChild(m); }
    m.textContent = text; clearTimeout(m._t); m._t = setTimeout(() => m.remove(), 6000);
  };

  /* ================================================================ finding things */
  const ACTIONS = [{ name: 'Turn off', icon: 'power', words: 'shut down stop power' }, { name: 'Restart', icon: 'restart', words: 'reboot power' }, { name: 'Log out', icon: 'logout', words: 'power' }];
  function find(q) {
    const best = list => list.filter(x => x.s < 9).sort((a, b) => a.s - b.s || a.name.localeCompare(b.name));
    return {
      apps: best(Shell.apps.map(a => ({ app: a, name: a.name, s: S.fits(q, a.name, `${a.description || ''} ${a.category}`) }))),
      pages: S.findPages(q).slice(0, 4).map(x => ({ page: x.page, at: x.page.id + (x.set ? '/' + x.set : ''), name: x.set || x.page.name, about: 'In Settings: ' + (x.set ? x.page.name : x.page.about[0].toLowerCase() + x.page.about.slice(1)) })),
      acts: best(ACTIONS.map(a => ({ act: a, name: a.name, s: S.fits(q, a.name, a.words) }))).slice(0, 2),
    };
  }
  function use(el) {
    if (el.dataset.app) launch(el.dataset.app, el, el.dataset.page);
    else if (el.dataset.page) launch('settings', null, el.dataset.page);
    else if (el.dataset.open) open(el.dataset.open);
    else if (el.dataset.ask != null) open('spark', { q: el.dataset.ask });
  }

  /* ================================================================ every tool */
  const AREAS = ['AI', 'Internet', 'System', 'Games'];
  let sel = 0, missing = [];
  /** Like a real tool board: an outline is painted where a tool will hang. These are the JStarx apps you can still get. */
  async function outlines() {
    try { missing = (await S.call('store.catalog')).apps.filter(a => a.type === 'web' && !a.installed && a.icon_url); } catch (e) { missing = []; }
  }
  let given = '';
  /** The keyboard: at once, because somebody may be typing already, and again when the window has it for sure. */
  function typeIn(input) {
    const now = () => { if (document.activeElement !== input) { input.focus(); input.setSelectionRange(99, 99); } };
    now(); setTimeout(now, 40);
  }
  function openBoard(data) {
    given = $('#lp-q').value = data.q || ''; sel = 0;
    typeIn($('#lp-q')); drawBoard();
    outlines().then(() => { if (current === 'launchpad') drawBoard(); });
  }
  /** Letters that went to the desk while this was opening. They come before the ones that were typed here. */
  function moreTyped(q) {
    const input = $('#lp-q'), here = input.value.startsWith(given) ? input.value.slice(given.length) : '';
    given = q; input.value = q + here; sel = 0; drawBoard();
  }
  function drawBoard() {
    const q = $('#lp-q').value.trim(), cols = (S.settings.launchpad && S.settings.launchpad.columns) || 7, rem = S.rem || 16;
    const room = innerWidth - 2 * 4.2 * rem - 14, body = $('#lp-body');
    // a cell is as wide as the number of columns asks for, but a name always fits
    const cell = Math.max(7.4 * rem, Math.floor(room / cols - 1.1 * rem));
    body.style.setProperty('--cell', cell + 'px'); body.style.setProperty('--pic', Math.round(Math.min(7 * rem, Math.max(4.4 * rem, cell * .5))) + 'px');
    if (!q) {
      const areas = {}; Shell.apps.forEach(a => (areas[a.category] = areas[a.category] || []).push(a));
      const rank = n => AREAS.includes(n) ? AREAS.indexOf(n) : 99, names = Object.keys(areas).sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
      const area = (name, tiles) => `<section class="lp-group"><span class="tape">${S.esc(name)}</span><div class="lp-tiles">${tiles}</div></section>`;
      body.innerHTML = names.map(n => area(n, areas[n].sort((a, b) => a.name.localeCompare(b.name)).map(a => Shell.tile(a)).join(''))).join('') +
        (missing.length ? area('Not on your board yet', missing.map(a => `<button class="app outline" data-app="store" data-page="${S.esc(a.id)}" title="${S.esc(a.description || a.name)}"><span class="icon" style="-webkit-mask-image:url('${S.esc(a.icon_url)}')"></span><span class="tag">${S.esc(a.name)}</span></button>`).join('')) : '');
    } else {
      const r = find(q), wide = (attr, pic, name, more) => `<button class="lp-wide" ${attr}>${pic}<span><b class="clip">${S.esc(name)}</b><span class="muted">${S.esc(more)}</span></span></button>`;
      body.innerHTML = (r.apps.length ? `<section class="lp-group"><span class="tape">Tools</span><div class="lp-tiles">${r.apps.map(x => Shell.tile(x.app)).join('')}</div></section><span class="lp-break"></span>` : '') +
        r.pages.map(x => wide(`data-page="${S.esc(x.at)}"`, S.icon(x.page.icon), x.name, x.about)).join('') +
        r.acts.map(x => wide('data-open="power"', S.icon(x.act.icon), x.act.name, 'Opens the power box')).join('') +
        wide(`data-ask="${S.esc(q)}"`, `<img src="${S.ctx.web}/icons/spark.svg" alt="">`, q, 'Ask Spark');
      sel = Math.max(0, Math.min(sel, hits().length - 1)); mark();
    }
  }
  const hits = () => S.$$('#lp-body .app, #lp-body .lp-wide');
  function mark() { hits().forEach((el, i) => { el.classList.toggle('sel', i === sel); if (i === sel) el.scrollIntoView({ block: 'nearest' }); }); }
  /** The next tool in a direction: sideways in reading order, up and down by where it is on the board. */
  function move(key) {
    const list = hits(), now = list[sel]; if (!now) return;
    if (key === 'ArrowRight' || key === 'ArrowLeft') sel = Math.max(0, Math.min(list.length - 1, sel + (key === 'ArrowRight' ? 1 : -1)));
    else {
      const a = now.getBoundingClientRect(), down = key === 'ArrowDown'; let best = -1, cost = 1e9;
      list.forEach((el, i) => { const b = el.getBoundingClientRect(), dy = down ? b.top - a.top : a.top - b.top; if (dy < 10) return; const c = dy * 3 + Math.abs(b.left - a.left); if (c < cost) { cost = c; best = i; } });
      if (best >= 0) sel = best;
    }
    mark();
  }
  $('#lp-q').addEventListener('input', () => { sel = 0; drawBoard(); });
  $('#lp-q').addEventListener('keydown', e => {
    const q = $('#lp-q').value;
    if (e.key === 'Enter') { const el = hits()[sel]; if (el) use(el); }
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp' || ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && (!q || sel > 0))) { e.preventDefault(); move(e.key); }
  });
  $('#lp-body').addEventListener('click', e => { const el = e.target.closest('.app, .lp-wide'); if (el) use(el); else close(); });
  $('.lp-top').addEventListener('click', e => { if (!e.target.closest('input, button')) close(); });
  $('#lp-store').addEventListener('click', () => launch('store'));

  /* ================================================================ start */
  const line = (attr, pic, name, more) => `<button class="line" ${attr}>${pic}<span class="grow"><b class="clip">${S.esc(name)}</b><span class="muted clip" style="display:block">${S.esc(more)}</span></span></button>`;
  const appPic = a => `<img src="${S.esc(S.appIcon(a))}" alt="">`;
  let recent = [];
  function openStart() {
    const el = $('#start'), name = (S.settings.user && S.settings.user.name) || 'there', h = new Date().getHours();
    el.innerHTML = `<div class="hi"><span class="face">${S.esc(name[0].toUpperCase())}</span><div class="grow"><b class="clip">${h < 5 ? 'Good night' : h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening'}, ${S.esc(name)}</b><span class="muted">${S.esc(S.date())}</span></div></div>
      <input id="start-q" class="field" placeholder="Find an app or a setting" autocomplete="off" aria-label="Find an app or a setting"><div id="start-body" class="scroll"></div>
      <div class="foot"><button class="btn grow" data-open="launchpad">${S.icon('pegs')}Every tool</button><button class="btn" data-app="settings">${S.icon('settings')}Settings</button><button class="btn icon" data-open="power" aria-label="Power">${S.icon('power')}</button></div>`;
    sel = 0; drawStart();
    S.call('apps.recent').then(r => { recent = r; if (current === 'start' && !$('#start-q').value) drawStart(); }, () => { });
    const q = $('#start-q');
    q.addEventListener('input', () => { sel = 0; drawStart(); });
    q.addEventListener('keydown', e => {
      const list = S.$$('#start-body .line');
      if (e.key === 'Enter') { const r = list[sel]; if (r) use(r); }
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, Math.min(list.length - 1, sel + (e.key === 'ArrowDown' ? 1 : -1))); list.forEach((l, i) => { l.classList.toggle('sel', i === sel); if (i === sel) l.scrollIntoView({ block: 'nearest' }); }); }
    });
    typeIn(q);
  }
  function drawStart() {
    const q = $('#start-q').value.trim(), body = $('#start-body');
    if (q) {
      const r = find(q), all = r.apps.map(x => line(`data-app="${S.esc(x.app.id)}"`, appPic(x.app), x.name, x.app.description || x.app.category))
        .concat(r.pages.map(x => line(`data-page="${S.esc(x.at)}"`, S.icon(x.page.icon), x.name, x.about)), r.acts.map(x => line('data-open="power"', S.icon(x.act.icon), x.name, 'Opens the power box')),
          [line(`data-ask="${S.esc(q)}"`, `<img src="${S.ctx.web}/icons/spark.svg" alt="">`, q, 'Ask Spark')]);
      body.innerHTML = '<h2>Found</h2>' + all.join('');
      const first = $('.line', body); if (first) first.classList.add('sel');
      return;
    }
    const last = recent.map(r => ({ app: Shell.byId[r.id], time: r.time })).filter(r => r.app).slice(0, 5), st = Shell.status, sys = st.sysupdate || {}, up = st.update || {}, sp = st.spark || {}, tips = [];
    if (sys.state === 'ready') tips.push(line('data-open="power"', S.icon('restart'), 'Restart to finish the update', `Version ${sys.version || 'new'} is waiting`));
    else if (sys.state === 'available' || up.state === 'available') tips.push(line('data-page="updates"', S.icon('download'), 'An update is ready', 'See what is new'));
    const now = S.sparkNow(sp);
    if (now.id === 'none') tips.push(line('data-page="spark"', S.icon('sparkle'), 'Give Spark its model', 'It answers questions without internet'));
    else if (now.id === 'file') tips.push(line('data-page="spark"', S.icon('sparkle'), 'Spark cannot answer yet', 'See what it needs'));
    const have = new Set(Shell.apps.map(a => a.id));
    if (!['notes', 'paint', 'calc', 'clock'].every(x => have.has(x))) tips.push(line('data-app="store"', S.icon('bag'), 'Get more tools', 'Notes, Paint and more in the Star Store'));
    const rep = st.repair || {};
    if ((rep.problems || []).length) tips.push(line('data-page="repair"', S.icon('shield'), 'JStarx found a problem', 'Open Repair to fix it'));
    const never = Shell.apps.filter(a => !last.some(l => l.app.id === a.id) && a.category === 'Games').slice(0, 2);
    if (tips.length < 3) never.forEach(a => tips.push(line(`data-app="${S.esc(a.id)}"`, appPic(a), 'Try ' + a.name, a.description)));
    body.innerHTML = (last.length ? '<h2>Pick up where you left off</h2>' + last.map(l => line(`data-app="${S.esc(l.app.id)}"`, appPic(l.app), l.app.name, S.ago(l.time))).join('') : '') +
      (tips.length ? '<h2>Worth a look</h2>' + tips.slice(0, 4).join('') : '');
  }
  $('#start').addEventListener('click', e => { const el = e.target.closest('[data-app], [data-page], [data-open], [data-ask]'); if (el) use(el); });

  /* ================================================================ controls */
  const SPEEDS = ['low', 'saver', 'balanced', 'performance', 'extreme'], SPEED_NAMES = ['Low power', 'Power saver', 'Balanced', 'Fast', 'Full power'];
  async function openControl() {
    const mine = turn, el = $('#control'), ask = (m, key) => S.call(m).catch(() => ({}));
    const [net, power, audio, disp] = await Promise.all([ask('net.status'), ask('power.get'), ask('audio.get'), ask('display.get')]);
    if (mine !== turn || current !== 'control') return;  // closed in the meantime
    const n = Shell.network(net), quiet = !!(S.settings.island && S.settings.island.dnd), cast = Shell.status.cast || {}, hasWifi = net.wifi_on != null;
    const toggle = (id, on) => `<button class="toggle" role="switch" aria-checked="${!!on}" data-t="${id}" aria-label="${id}"></button>`;
    const cells = [
      `<div><div class="grow" data-page="wifi"><b>Wi-Fi</b><span class="muted small clip" style="display:block">${S.esc(net.ssid || (net.wifi_on === false ? 'Off' : n.icon === 'ethernet' ? 'Using the cable' : 'Not connected'))}</span></div>${net.signal != null ? Shell.bars(net.signal) : ''}${hasWifi ? toggle('wifi', net.wifi_on) : ''}</div>`,
      `<div><div class="grow"><b>Quiet</b><span class="muted small">${quiet ? 'No messages pop up' : 'Messages pop up'}</span></div>${toggle('quiet', quiet)}</div>`,
      `<div><div class="grow" data-page="power"><b>AI day and night</b><span class="muted small">${power.ai_247 ? 'Jobs keep running' : 'Off'}</span></div>${toggle('ai', power.ai_247)}</div>`,
      disp.casting ? `<div><div class="grow"><b>Show on a TV</b><span class="muted small clip" style="display:block">${cast.state === 'casting' ? S.esc(cast.device || 'On') : 'Over Wi-Fi'}</span></div><button class="btn small" data-t="cast">Choose</button></div>` :
        `<div><div class="grow" data-page="screen"><b>Screen</b><span class="muted small">${S.ctx.screen ? `${S.ctx.screen.width} x ${S.ctx.screen.height}` : ''}</span></div></div>`,
    ];
    const speed = Math.max(0, SPEEDS.indexOf(power.profile || 'balanced'));
    el.innerHTML = `<span class="tape">Controls</span><div class="switches">${cells.join('')}</div>
      <div class="knob"><b>Speed</b><b id="speed-v">${SPEED_NAMES[speed]}</b><input type="range" class="slider" id="speed" min="0" max="4" value="${speed}" aria-label="Speed" ${power.service === false ? 'disabled' : ''}></div>
      ${audio.available ? `<div class="knob"><b>Volume</b><b id="vol-v" class="num">${audio.muted ? 'Muted' : audio.volume + '%'}</b><input type="range" class="slider" id="vol" min="0" max="100" value="${audio.muted ? 0 : audio.volume}" aria-label="Volume"></div>` : ''}
      <div class="three" id="live"></div>
      <div class="head"><h2>Messages</h2><button class="textbtn" id="wipe" hidden>Clear all</button></div><div id="msgs" class="scroll"></div>
      <div class="row" style="margin-top:1rem"><button class="btn grow" data-page="wifi">${S.icon('settings')}Settings</button><button class="btn icon" data-open="power" aria-label="Power">${S.icon('power')}</button></div>`;
    S.fillSliders(el);
    $('#speed').addEventListener('input', e => { $('#speed-v').textContent = SPEED_NAMES[e.target.value]; });
    $('#speed').addEventListener('change', e => S.call('power.set', { profile: SPEEDS[e.target.value] }).catch(err => S.toast(err.message)));
    if ($('#vol')) {
      let wait = 0;
      $('#vol').addEventListener('input', e => { $('#vol-v').textContent = e.target.value + '%'; clearTimeout(wait); wait = setTimeout(() => S.send('audio.set', { volume: +e.target.value, muted: false }), 120); });
    }
    $('#wipe').addEventListener('click', () => { S.call('notifications.clear').then(messages); });
    live(); messages(); clearInterval(timer); timer = setInterval(live, 4000);
  }
  async function live() {
    let st; try { st = await S.call('system.stats'); } catch (e) { return; }
    const box = $('#live'); if (!box) return;
    const m = st.memory || {}, mem = m.total ? Math.round(100 * m.used / m.total) : 0, t = st.temp, lamp = (v, a, b) => v < a ? 'good' : v < b ? 'warn' : 'bad';
    const one = (name, v, text, cls) => `<div><div class="top"><span class="muted">${name}</span><b>${text}</b></div><div class="meter ${cls}"><i style="width:${Math.min(100, v)}%"></i></div></div>`;
    box.innerHTML = one('Processor', st.cpu, Math.round(st.cpu) + '%', lamp(st.cpu, 70, 92)) + one('Memory', mem, mem + '%', lamp(mem, 75, 92)) + one('Heat', t || 0, t == null ? '–' : Math.round(t) + ' °C', lamp(t || 0, 60, 75));
  }
  async function messages() {
    let list = []; try { list = await S.call('notifications.list'); } catch (e) { }
    const box = $('#msgs'); if (!box) return;
    $('#wipe').hidden = !list.length;
    box.innerHTML = list.slice(-12).reverse().map(n => `<div class="note" data-id="${n.id}">${S.icon(S.iconNames.includes(n.icon) ? n.icon : 'bell')}<div class="grow"><b>${S.esc(n.summary)}</b>${n.body ? `<div>${S.esc(n.body)}</div>` : ''}<div class="muted small">${S.esc(n.app)}, ${S.esc(S.ago(n.time).toLowerCase())}</div>
      ${(n.own ? n.actions || [] : []).filter(a => a.key !== 'later').map(a => `<button class="btn small" data-do="${S.esc(a.key)}">${S.esc(a.label)}</button>`).join('')}</div><button class="x" aria-label="Remove">${S.icon('close')}</button></div>`).join('') || '<p class="muted">Nothing new.</p>';
  }
  $('#control').addEventListener('click', async e => {
    const t = e.target.closest('[data-t]'), note = e.target.closest('.note'), go = e.target.closest('[data-page], [data-open]');
    if (note) {
      const act = e.target.closest('[data-do]'), id = +note.dataset.id;
      if (act) { S.call('notifications.action', { id, key: act.dataset.do }).catch(err => S.toast(err.message)); }
      else if (e.target.closest('.x')) S.call('notifications.dismiss', { id }).then(messages);
      return;
    }
    if (!t) { if (go) use(go); return; }
    const on = t.getAttribute('aria-checked') !== 'true';
    try {
      if (t.dataset.t === 'cast') { await S.call('display.cast'); close(); return; }
      t.setAttribute('aria-checked', on);
      if (t.dataset.t === 'wifi') await S.call('net.wifi_radio', { on });
      if (t.dataset.t === 'quiet') S.applySettings(await S.call('settings.set', { path: 'island.dnd', value: on }));
      if (t.dataset.t === 'ai') await S.call('power.ai247', { on });
    } catch (err) { t.setAttribute('aria-checked', !on); S.toast(err.message); return; }
    clearInterval(timer); await openControl();
  });
  S.on('notification', () => { if (current === 'control') messages(); });
  S.on('notification-silent', () => { if (current === 'control') messages(); });

  /* ================================================================ Spark */
  let req = null, answer = '', talk = [], waits = false;   // waits: asked, and the number of the answer is not here yet
  function stopSpark() { if (req) S.send('spark.stop', { req }); req = null; waits = false; }
  const KEEP = '<button type="button" class="btn small" data-keep>Keep talking in Spark</button>', AGAIN = '<button type="button" class="btn small" data-again>Ask again</button>';
  const acts = html => { const box = $('#spark .acts'); box.hidden = !html; box.innerHTML = html; };
  function openSpark(data) {
    talk = [];
    $('#spark').innerHTML = `<span class="tape">Spark</span><form><img src="${S.ctx.web}/icons/spark.svg" alt=""><input class="field" id="ask" placeholder="Ask me anything" autocomplete="off" maxlength="600" aria-label="Ask Spark"><button class="btn primary">Ask</button></form>
      <div id="answer" class="scroll rich" hidden></div><div class="acts" hidden></div>`;
    $('#spark form').addEventListener('submit', e => { e.preventDefault(); ask($('#ask').value.trim()); });
    $('#spark .acts').addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
      if ('keep' in d) keepTalking(); else if ('on' in d) write(talk.pop().content); else if ('again' in d) write(''); else if ('wake' in d) wake(b); else use(b);
    });
    typeIn($('#ask'));
    if (data.q) { $('#ask').value = data.q; ask(data.q); }
  }
  /** The talk goes on in Spark's own window; it asks again when the answer was not there yet. */
  async function keepTalking() {
    const id = 'q' + Date.now(), messages = (req || waits) && answer ? talk.concat({ role: 'assistant', content: answer, cut: 'long' }) : talk;
    try { await S.call('spark.keep', { talk: { id, time: Date.now() / 1000, messages } }); await S.call('apps.launch', { id: 'spark', page: id }); close(); } catch (e) { S.toast(e.message); }
  }
  async function wake(b) {
    b.disabled = true;
    try {
      const r = await S.call('spark.service', { action: 'restart' }); if (r && r.ok === false) throw new Error('Spark could not be started');
      S.toast('Spark is waking up. Ask again in a minute.'); acts(AGAIN);
    } catch (e) { b.disabled = false; S.toast(e.message); }
  }
  function ask(q) {
    if (!q) return;
    if (talk.length && talk[talk.length - 1].role === 'user') talk.pop();  // the question before had no answer
    talk.push({ role: 'user', content: q }); $('#ask').select(); write('');
  }
  /** start: what is there already of this answer, Spark goes on with it */
  async function write(start) {
    stopSpark(); answer = start; waits = true;
    const box = $('#answer'), mine = turn; box.hidden = false; acts(KEEP);
    box.innerHTML = S.rich(start) + '<span class="cursor"></span>'; box.scrollTop = 1e9;
    try {
      const r = (await S.call('spark.chat', { messages: start ? talk.concat({ role: 'assistant', content: start }) : talk })).req;
      if (mine === turn && waits) req = r; else S.send('spark.stop', { req: r });
    } catch (e) { waits = false; box.textContent = e.message; acts(AGAIN); }
  }
  const ours = d => { if (waits && !req) req = d.req; return !!req && d.req === req; };
  S.on('spark-token', d => {
    if (!ours(d)) return;
    answer += d.text; const box = $('#answer');
    box.innerHTML = S.rich(answer) + '<span class="cursor"></span>'; box.scrollTop = 1e9;
  });
  S.on('spark-done', d => {
    if (!ours(d)) return;
    req = null; waits = false; const box = $('#answer'); if (!box) return;
    const away = d.away && S.sparkAway(d.away), cut = d.more ? 'long' : d.broke ? 'broke' : '';
    if (answer) {
      talk.push(Object.assign({ role: 'assistant', content: answer.trim() }, cut ? { cut } : {}));
      box.innerHTML = S.rich(answer) + (d.broke ? '<p class="muted">Spark stopped in the middle of this.</p>' : '');
      acts((cut ? '<button type="button" class="btn small" data-on>Go on</button>' : '') + KEEP);
    } else if (away || d.error) {
      box.innerHTML = `<b>Spark cannot answer yet.</b> ${S.esc(away ? away.why : d.error)}`;
      const start = away && { asleep: 'Wake it up', broken: 'Start it again' }[away.id];
      acts((start ? `<button type="button" class="btn small" data-wake>${start}</button>` : AGAIN) + '<button type="button" class="btn small" data-page="spark">Spark in Settings</button>');
    } else { box.textContent = 'I have no answer to that. Ask it in another way.'; acts(KEEP); }
  });

  /* ================================================================ power */
  function openPower() {
    $('#power').innerHTML = `<span class="tape">Power</span><button id="off" data-a="poweroff"><i>${S.icon('power')}</i>Turn off</button>
      <div class="rest"><button class="btn" data-a="reboot">${S.icon('restart')}Restart</button><button class="btn" data-a="logout">${S.icon('logout')}Log out</button>
      <p class="muted grow">Wait until the screen has been black for ten seconds before you pull out the plug.</p><button class="btn" data-a="">${S.icon('close')}Stay on</button></div>`;
  }
  $('#power').addEventListener('click', e => {
    const b = e.target.closest('[data-a]'); if (!b) return;
    if (!b.dataset.a) { close(); return; }
    const word = { poweroff: 'Turning off', reboot: 'Restarting', logout: 'Logging out' }[b.dataset.a], all = on => S.$$('#power button').forEach(x => { x.disabled = !on; });
    all(false);
    S.call('session.action', { action: b.dataset.a }).then(() => { $('#power p').textContent = `${word}. The JStarx apps save your things first.`; }, err => { all(true); S.toast(err.message); });
  });

  /* ================================================================ welcome, the first time */
  let step = 0;
  const STEPS = [stepHello, stepWifi, stepMat, stepSpark, stepMap];
  function openWelcome() { step = 0; return drawStep(); }
  async function drawStep() {
    const el = $('#welcome'), last = step === STEPS.length - 1;
    el.innerHTML = `<span class="tape">Setting up your desk</span><div class="stage"></div><div class="foot"><div class="ruler" aria-label="Step ${step + 1} of ${STEPS.length}">${STEPS.map((_, i) => `<i class="${i <= step ? 'on' : ''}"></i>`).join('')}</div>
      ${step ? '<button class="btn" data-w="back">Back</button>' : ''}<button class="btn primary" data-w="next">${last ? 'Start building' : 'Next'}</button></div>`;
    await STEPS[step]($('.stage', el));
  }
  $('#welcome').addEventListener('click', async e => {
    const b = e.target.closest('[data-w]'); if (!b) return;
    if (b.dataset.w === 'next' && step === STEPS.length - 1) { await S.call('settings.set', { path: 'welcome_done', value: true }).catch(() => { }); close(); return; }
    step += b.dataset.w === 'next' ? 1 : -1; await drawStep();
  });
  function stepHello(box) {
    const name = (S.settings.user && S.settings.user.name) || '';
    box.innerHTML = `<div class="hello"><img src="${S.ctx.web}/icons/jstarx.svg" alt=""><div><h1>Hi${name ? ' ' + S.esc(name) : ''}, this is your desk</h1><p>Your tools hang on the left, your apps are in trays, and your Jetson lies in front of you.</p><p style="margin-top:.8rem">Four quick things and you can start.</p></div></div>`;
  }
  async function stepWifi(box) {
    box.innerHTML = '<h1>Connect to Wi-Fi</h1><p>Updates and new apps come over the internet. With a network cable you can skip this.</p><div class="nets scroll"><p class="muted" style="margin-top:.7rem">Looking for networks</p></div>';
    networks($('.nets', box));
  }
  async function networks(box) {
    let list = [], why = 'No networks found. Move closer to the router, or use a network cable for now.';
    try { list = await S.call('net.wifi_list', { rescan: true }); } catch (e) { why = e.message + '.'; }
    if (!box.isConnected) return;
    box.innerHTML = list.slice(0, 20).map(n => `<div class="net" data-ssid="${S.esc(n.ssid)}">${Shell.bars(n.signal)}<b class="grow clip">${S.esc(n.ssid)}</b>${n.active ? '<span class="chip good">Connected</span>' : `${n.secure ? '<input class="field" type="password" placeholder="Password" hidden>' : ''}<button class="btn small">Connect</button>`}</div>`).join('') ||
      `<p style="margin-top:.7rem">${S.esc(why)}</p>`;
    box.onclick = e => { const b = e.target.closest('.net button'); if (b) join(b.closest('.net'), box); };
    box.onkeydown = e => { if (e.key === 'Enter') join(e.target.closest('.net'), box); };
  }
  async function join(row, box) {
    const pw = $('input', row), b = $('button', row);
    if (pw && pw.hidden) { pw.hidden = false; pw.focus(); return; }
    b.disabled = true; b.textContent = 'Connecting';
    const r = await S.call('net.wifi_connect', { ssid: row.dataset.ssid, password: pw ? pw.value : null }).catch(e => ({ ok: false, message: e.message }));
    if (r.ok) { networks(box); return; }
    b.disabled = false; b.textContent = 'Connect'; S.toast(/secret|password|802-1x|psk/i.test(r.message || '') ? 'That password did not work. Try again.' : 'Could not connect. ' + String(r.message || '').slice(0, 120));
  }
  async function stepMat(box) {
    const now = S.settings.appearance.mat;
    box.innerHTML = `<h1>Pick a mat for your desk</h1><div class="mats">${S.art.mats.map(m => `<button data-mat="${m.id}" class="${m.id === now ? 'on' : ''}"><canvas width="384" height="216"></canvas>${m.name}</button>`).join('')}</div>`;
    await S.art.ready();
    S.$$('[data-mat]', box).forEach(b => {
      S.art.paintMat($('canvas', b), b.dataset.mat, { unit: 14 });
      b.addEventListener('click', async () => {
        S.$$('[data-mat]', box).forEach(x => x.classList.toggle('on', x === b));
        try { S.applySettings(await S.call('settings.set', { path: 'appearance.mat', value: b.dataset.mat })); } catch (e) { S.toast(e.message); }
      });
    });
  }
  async function stepSpark(box) {
    let st = {}; try { st = await S.call('spark.status'); } catch (e) { }
    const n = S.sparkNow(st), has = n.id === 'ready' || (!!st.model && n.id !== 'file');
    box.innerHTML = `<div class="hello"><img src="${S.ctx.web}/icons/spark.svg" alt=""><div><h1>This is Spark</h1><p>Spark answers questions right on your Jetson, without the internet. It needs its model first: a download of about 1.2 GB.</p>
      <p style="margin-top:1.1rem">${n.id === 'none' ? `<button class="btn primary" id="w-spark">${S.icon('download')}Download the model</button>` : `<span class="chip ${has ? 'good' : n.lamp}">${has ? 'Spark has its model' : n.word}</span>`}</p>${['file', 'broken', 'never'].includes(n.id) ? `<p class="muted">${S.esc(n.text)}</p>` : ''}</div></div>`;
    const b = $('#w-spark', box);
    if (b) b.addEventListener('click', async () => { b.disabled = true; try { await S.call('spark.download'); b.outerHTML = '<span class="chip accent">Downloading. The tape at the top tells you when it is done.</span>'; } catch (e) { b.disabled = false; S.toast(e.message); } });
  }
  function stepMap(box) {
    const t = (x, y, s, end) => `<text x="${x}" y="${y}"${end ? ' text-anchor="end"' : ''}>${s}</text>`, l = (x1, y1, x2, y2) => `<path d="M${x1} ${y1}L${x2} ${y2}" stroke="var(--text)" stroke-width="2"/><circle cx="${x2}" cy="${y2}" r="4" fill="var(--text)"/>`;
    box.innerHTML = `<h1>Where everything is</h1><svg class="map" viewBox="0 0 800 300" role="img" aria-label="The desk, with names">
      <rect x="220" y="20" width="360" height="222" fill="#1d5850" stroke="var(--line)" stroke-width="3"/><rect x="220" y="20" width="24" height="222" fill="var(--peg)" stroke="var(--line)" stroke-width="3"/>
      ${[0, 1, 2, 3].map(i => `<rect x="225" y="${30 + i * 20}" width="14" height="14" fill="${i ? '#fbfbf7' : '#14181a'}" stroke="var(--line)" stroke-width="1.5"/>`).join('')}<rect x="225" y="202" width="14" height="14" fill="var(--folder)" stroke="var(--line)" stroke-width="1.5"/><rect x="225" y="221" width="14" height="14" fill="var(--folder)" stroke="var(--line)" stroke-width="1.5"/>
      <rect x="378" y="21" width="62" height="11" fill="#14181a"/><rect x="258" y="50" width="120" height="96" fill="#fbfbf7" stroke="#14181a" stroke-width="2"/><rect x="274" y="62" width="88" height="48" rx="4" fill="#1c2428"/><rect x="300" y="72" width="36" height="28" fill="#1d6b56"/>
      ${[[394, 50], [450, 50], [394, 102], [450, 102]].map(([x, y]) => `<rect x="${x}" y="${y}" width="48" height="42" fill="var(--peg)" stroke="#14181a" stroke-width="2"/>${[0, 1, 2].map(i => `<rect x="${x + 4 + i * 14}" y="${y + 6}" width="12" height="15" fill="#fbfbf7"/>`).join('')}`).join('')}
      <rect x="512" y="50" width="56" height="26" fill="#2c3538" stroke="#14181a" stroke-width="2"/><rect x="512" y="90" width="56" height="44" fill="#ffc52e" stroke="#14181a" stroke-width="2"/><rect x="258" y="214" width="120" height="16" fill="#fbfbf7" stroke="#14181a" stroke-width="2"/><rect x="394" y="214" width="104" height="16" fill="#fbfbf7" stroke="#14181a" stroke-width="2"/><rect x="512" y="214" width="56" height="16" fill="#fbfbf7" stroke="#14181a" stroke-width="2"/>
      ${t(190, 42, 'Start', 1)}${l(198, 37, 232, 37)}${t(190, 92, 'Your tools', 1)}${l(198, 87, 232, 77)}${t(190, 206, 'Every tool', 1)}${l(198, 201, 232, 208)}${t(190, 240, 'Controls', 1)}${l(198, 235, 232, 229)}
      ${t(610, 32, 'The island: time and news')}${l(602, 26, 436, 26)}${t(610, 92, 'Trays with your apps')}${l(602, 86, 488, 72)}${t(610, 150, 'Your to-do note')}${l(602, 144, 556, 118)}${t(610, 226, 'Wi-Fi, sound and power')}${l(602, 221, 556, 221)}
      <path d="M318 214V262" stroke="var(--text)" stroke-width="2"/><circle cx="318" cy="222" r="4" fill="var(--text)"/><text x="318" y="282" text-anchor="middle">Find things, or just start typing</text></svg>`;
  }

  /* ================================================================ events */
  S.on('apps', () => { if (current === 'launchpad') outlines().then(drawBoard); });
  S.on('settings', () => { if (current && !closing) setTimeout(() => place(current), 60); });
  window.addEventListener('resize', () => { if (current) { place(current); if (current === 'launchpad') drawBoard(); } });
  (async function init() {
    $('#lp-ico').outerHTML = S.icon('search'); $('#lp-store').innerHTML = S.icon('bag') + 'Get more tools';
    await Promise.all([Shell.loadApps(), Shell.loadState()]);
    S.send('shell.ready');
  })();
})();
