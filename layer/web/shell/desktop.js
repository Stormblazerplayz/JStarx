/* The desk: a cutting mat with my Jetson, trays of tools, a clock, a to-do note, Spark, and strips of lights. */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$;
  let home = { items: [] }, info = {}, net = {}, stats = null, spark = {}, audio = null;
  let arranging = false, idle = false, geo = {}, noteOut = false;

  /* ------------------------------------------------------------------ where everything lies, in squares of the mat */
  function layout() {
    const rail = S.ctx.rail || { zone: 82, fit: 1 }, W = innerWidth, H = innerHeight;
    const u = Math.max(8, Math.round(40 * rail.fit)), x0 = Math.round(rail.zone + u * .8), y0 = Math.round(u * .8);
    const cols = (W - x0) / u, rows = (H - y0) / u, half = n => Math.floor(n * 2) / 2;
    const big = cols >= 43, gap = big ? 1.5 : 1.1, between = big ? 1 : .8;
    let tray = big ? Math.min(7.5, 6.5 + Math.max(0, cols - 46) * .15) : 5.8, right = big ? 9.5 : 8, margin = .8;
    const trays = tray * 2 + between, top = 1.5, floor = half(rows - 2.2);
    let jetson = half(cols - 1 - gap - trays - gap - right - margin), showRight = true;
    if (jetson < 11) { showRight = false; jetson = half(cols - 1 - gap - trays - margin); }
    const showJetson = jetson >= 11 && floor - top > 9;
    jetson = Math.min(18, jetson);
    const tx = showJetson ? 1 + jetson + gap : 1;
    if (!showJetson) { right = Math.min(9.5, cols - tx - trays - gap - margin); showRight = right >= 7; }

    const put = (el, x, y, w, h) => { el.style.left = Math.round(x0 + x * u) + 'px'; el.style.top = Math.round(y0 + y * u) + 'px'; el.style.width = Math.round(w * u) + 'px'; el.style.height = h == null ? '' : Math.round(h * u) + 'px'; };
    document.documentElement.style.setProperty('--u', u + 'px');
    $('#jetson').hidden = !showJetson;
    if (showRight) noteOut = false; else right = 8.5;  // no room for the clock, the note and Spark: the note hides behind its tab
    $('#right').hidden = !showRight && !noteOut; $('#right').classList.toggle('small', !showRight); $('#tab').hidden = showRight || noteOut;
    $('#tab').style.top = Math.round(y0 + (top + .6) * u) + 'px';
    put($('#jetson'), 1, top, jetson);
    const box = $('#trays'), pad = Math.round(u * .9), shadow = 9;
    put(box, tx, top, trays, floor - top - .3);
    box.style.top = (y0 + top * u - pad) + 'px'; box.style.paddingTop = pad + 'px'; box.style.height = ((floor - top - .2) * u + pad) + 'px';
    box.style.width = (trays * u + shadow) + 'px'; box.style.paddingRight = shadow + 'px';
    box.style.gridTemplateColumns = `repeat(2, ${Math.round(tray * u)}px)`; box.style.columnGap = Math.round(between * u) + 'px';
    box.style.gridAutoRows = Math.round(5.5 * u) + 'px'; box.style.rowGap = Math.round(1.5 * u) + 'px';
    box.style.setProperty('--pic', Math.round(u * 1.2) + 'px');
    const rx = cols - margin - right;
    put($('#right'), rx, top, right, floor - top - .6); $('#right').style.gap = Math.round(u * 1.1) + 'px';
    $('#spark').hidden = floor - top < 12.5;
    // the strips
    const sh = 1.5, rest = cols - 1 - margin, conn = big ? 9.5 : 8.6, find = Math.min(showJetson ? jetson : 12, rest - conn - 1 > 24 ? 17 : 11.5);
    put($('#find'), 1, floor, find, sh);
    put($('#conn'), cols - margin - conn, floor, conn, sh);
    const lx = 1 + find + (big ? gap : .7), lw = cols - margin - conn - (big ? gap : .7) - lx;
    $('#lights').hidden = lw < 9;
    put($('#lights'), lx, floor, Math.min(lw, 17), sh);
    geo = { u, zone: rail.zone, floorPx: y0 + floor * u, markX: x0 + (tx + trays) * u, W, H };
    fit();
  }
  /** After the cards have their size: trays may need to scroll, and the tools get the free corner. */
  function fit() {
    const box = $('#trays');
    box.classList.remove('more');
    box.classList.toggle('more', box.scrollHeight > box.clientHeight + 2);
    const j = $('#jetson'), under = j.hidden ? geo.H : j.offsetTop + j.offsetHeight;
    geo.tall = geo.floorPx - geo.u * .6 - under - 24;
    mat();
  }

  let painted = '';
  async function mat() {
    const a = S.settings.appearance || {}, k = window.devicePixelRatio || 1;
    const o = { w: Math.round(geo.W * k), h: Math.round(geo.H * k), unit: geo.u * k, left: geo.zone * k, things: a.things !== false,
      floor: (geo.H - geo.floorPx + geo.u * .2) * k, tall: geo.tall * k, markX: geo.markX * k, markY: (geo.floorPx - geo.u * 1.3) * k };
    const key = a.mat + JSON.stringify(o);
    if (key === painted) return; painted = key;
    await S.art.ready();
    if (painted === key) S.art.paintMat($('#mat'), a.mat, o);
  }

  /* ------------------------------------------------------------------ my Jetson */
  function drawBoard(cores) {
    $('#board').innerHTML = S.art.board(info.board || 'robot', cores);
    S.art.boardLive($('.board'), stats, plugged);
  }
  let plugged = null;
  const LEVELS = { cpu: [[35, 'Relaxed'], [80, 'Working'], [1e9, 'Busy']], heat: [[60, 'Cool'], [75, 'Warm'], [1e9, 'Hot']] };
  const say = (kind, v) => LEVELS[kind].find(l => v < l[0])[1];
  const set = (id, t) => { const el = $(id); if (el.textContent !== t) el.textContent = t; };
  function gauges() {
    if (!stats) return;
    const m = stats.memory || {}, d = stats.disk || {}, gb = n => (n / 1073741824).toFixed(1);
    set('#v-cpu', Math.round(stats.cpu) + '%'); set('#s-cpu', say('cpu', stats.cpu));
    set('#v-mem', gb(m.used || 0) + ' GB'); set('#s-mem', `of ${gb(m.total || 0)} GB`);
    set('#v-heat', stats.temp == null ? '–' : Math.round(stats.temp) + ' °C'); set('#s-heat', stats.temp == null ? 'No sensor' : say('heat', stats.temp));
    set('#v-disk', S.bytes(d.free)); set('#s-disk', 'free');
    S.art.boardLive($('.board'), stats, plugged);
    lights();
  }
  function pluggedText() {
    if (!plugged) return;
    const names = plugged.usb.map(d => (d.name.length > 24 && d.kind) || d.name), list = names.slice(0, 3);
    if (names.length > 3) list.push(`${names.length - 3} more`);
    if (plugged.ethernet === 'cable') list.push('a network cable');
    set('#plugged', list.length ? 'Plugged in: ' + list.join(', ') : 'Nothing is plugged into the USB ports');
  }
  async function look() {
    if (idle) return;
    try { [stats, plugged] = await Promise.all([S.call('system.stats'), S.call('system.plugged')]); } catch (e) { return; }
    gauges(); pluggedText();
  }
  /** Look often while the desk can be seen, and rarely when windows cover it. */
  let looking = 0;
  function keepLooking() {
    clearTimeout(looking);
    looking = setTimeout(() => look().finally(keepLooking), Shell.windows.length ? 30000 : 5000);
  }
  S.$$('#gauges button').forEach(b => {
    const light = on => { const p = $('#' + b.dataset.part); if (p) p.classList.toggle('lit', on); };
    b.addEventListener('mouseenter', () => light(true)); b.addEventListener('mouseleave', () => light(false));
  });
  $('#board').addEventListener('click', () => go('settings/about'));

  /* ------------------------------------------------------------------ trays */
  const save = () => S.send('home.set', { layout: home });
  const trays = () => home.items.filter(i => i.type === 'folder');
  const trayOf = id => trays().find(t => t.id === id);
  function slot(app, i, tray) {
    if (!app) return arranging && i >= 0 ? `<button class="slot empty" data-plus="${S.esc(tray)}" aria-label="Add a tool">${S.icon('plus')}</button>` : '<div class="slot empty"></div>';
    return `<div class="slot"><button class="tool" data-app="${S.esc(app.id)}" title="${S.esc(app.description || '')}"><span class="icon"><img src="${S.esc(S.appIcon(app))}" alt=""></span><span class="name">${S.esc(app.name)}</span></button>
      ${arranging ? `<button class="cut" data-cut="${S.esc(app.id)}" aria-label="Take out">${S.icon('close')}</button>` : ''}</div>`;
  }
  function trayHtml(t, fixed) {
    const list = t.apps.map(id => Shell.byId[id]).filter(Boolean), places = Math.max(6, Math.ceil((list.length + (arranging ? 1 : 0)) / 3) * 3);
    let html = list.map(a => slot(a, 0, t.id)).join('');
    for (let i = list.length; i < places; i++) html += slot(null, fixed ? -1 : i, t.id);
    const name = arranging && !fixed ? `<input value="${S.esc(t.name)}" data-name="${S.esc(t.id)}" maxlength="24" aria-label="Name of the tray"><button data-del="${S.esc(t.id)}" aria-label="Throw the tray away">${S.icon('trash')}</button>` : S.esc(t.name);
    return `<div class="tray" data-tray="${S.esc(t.id)}"><span class="tape">${name}</span><div class="slots">${html}</div></div>`;
  }
  function renderTrays() {
    const loose = home.items.filter(i => i.type === 'app').map(i => i.id);
    $('#trays').innerHTML = trays().map(t => trayHtml(t)).join('') + (loose.length ? trayHtml({ id: '', name: 'Loose tools', apps: loose }, true) : '');
    fit();
  }
  function take(appId, trayId) {  // out of a tray (or from the loose tools)
    if (trayId) { const t = trayOf(trayId); if (t) t.apps = t.apps.filter(a => a !== appId); }
    else home.items = home.items.filter(i => !(i.type === 'app' && i.id === appId));
  }
  function newTray() {
    const t = { type: 'folder', id: 'f' + Date.now().toString(36), name: 'New tray', apps: [] };
    home.items.push(t); save(); arrange(true);
    const input = $(`[data-name="${t.id}"]`); if (input) { input.scrollIntoView({ block: 'nearest' }); input.focus(); input.select(); }
  }
  function arrange(on) {
    arranging = on; closePicker();
    const old = $('#arrange'); if (old) old.remove();
    if (on) {
      const bar = S.h(`<div id="arrange"><span>Drag tools to where you want them</span><button class="btn small" id="a-new">New tray</button><button class="btn small primary" id="a-done">Done</button></div>`);
      document.body.appendChild(bar);
      const b = $('#trays').getBoundingClientRect();
      bar.style.left = Math.round(b.left) + 'px'; bar.style.top = Math.round(geo.floorPx - bar.offsetHeight - geo.u * .5) + 'px';
      $('#a-new').onclick = newTray; $('#a-done').onclick = () => arrange(false);
    }
    renderTrays();
  }
  let picker = null;
  function closePicker() { if (picker) { picker.remove(); picker = null; } }
  function pick(trayId, el) {
    closePicker();
    const t = trayOf(trayId), have = new Set(t.apps), rest = Shell.apps.filter(a => !have.has(a.id));
    picker = S.h(`<div id="picker" class="card"><span class="tape">Put in ${S.esc(t.name)}</span><div class="list scroll">${rest.map(a =>
      `<div class="slot"><button class="tool" data-put="${S.esc(a.id)}"><span class="icon"><img src="${S.esc(S.appIcon(a))}" alt=""></span><span class="name">${S.esc(a.name)}</span></button></div>`).join('') || '<p class="muted">Every tool is already in this tray.</p>'}</div></div>`);
    document.body.appendChild(picker);
    const r = el.getBoundingClientRect(), p = picker.getBoundingClientRect();
    picker.style.left = Math.max(12, Math.min(innerWidth - p.width - 20, r.left + r.width / 2 - p.width / 2)) + 'px';
    picker.style.top = Math.max(40, Math.min(innerHeight - p.height - 20, r.bottom + 30)) + 'px';
    picker.addEventListener('click', e => {
      const b = e.target.closest('[data-put]'); if (!b) return;
      t.apps.push(b.dataset.put); save(); closePicker(); renderTrays();
    });
  }
  document.addEventListener('pointerdown', e => { if (picker && !picker.contains(e.target)) closePicker(); }, true);

  $('#trays').addEventListener('click', e => {
    if (drag && drag.moved) return;
    const tray = e.target.closest('.tray'), id = tray && tray.dataset.tray;
    const cut = e.target.closest('[data-cut]'), plus = e.target.closest('[data-plus]'), del = e.target.closest('[data-del]'), tool = e.target.closest('[data-app]');
    if (cut) { take(cut.dataset.cut, id); save(); renderTrays(); }
    else if (plus) pick(plus.dataset.plus, plus);
    else if (del) { home.items = home.items.filter(i => i !== trayOf(del.dataset.del)); save(); renderTrays(); }
    else if (tool && !arranging) Shell.launch(tool.dataset.app, tool);
  });
  $('#trays').addEventListener('change', e => {
    const t = e.target.dataset.name && trayOf(e.target.dataset.name); if (!t) return;
    t.name = e.target.value.trim().slice(0, 24) || 'Tray'; save();
  });
  $('#trays').addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.dataset.name) e.target.blur(); });

  /* drag a tool to another place or another tray; a long press starts arranging */
  let drag = null;
  $('#trays').addEventListener('pointerdown', e => {
    const tool = e.target.closest('.tool'); drag = null;
    if (!tool || e.button !== 0 || e.target.closest('.cut')) return;
    const r = tool.getBoundingClientRect();
    drag = { tool, id: tool.dataset.app, from: tool.closest('.tray').dataset.tray, x: e.clientX, y: e.clientY, dx: e.clientX - r.left, dy: e.clientY - r.top, moved: false };
    drag.hold = setTimeout(() => { if (drag && !drag.moved && !arranging) { drag = { moved: true }; arrange(true); } }, 700);
  });
  document.addEventListener('pointermove', e => {
    if (!drag || !drag.tool || !e.buttons) return;
    if (!drag.moved) {
      if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 9) return;
      drag.moved = true; clearTimeout(drag.hold);
      const r = drag.tool.getBoundingClientRect(), g = drag.ghost = drag.tool.cloneNode(true), box = S.h('<div class="slot ghost"></div>');
      box.style.width = r.width + 'px'; box.style.height = r.height + 'px'; box.style.setProperty('--pic', $('#trays').style.getPropertyValue('--pic'));
      box.appendChild(g); document.body.appendChild(box); drag.ghost = box; drag.tool.classList.add('moving');
    }
    drag.ghost.style.left = (e.clientX - drag.dx) + 'px'; drag.ghost.style.top = (e.clientY - drag.dy) + 'px';
    const over = document.elementFromPoint(e.clientX, e.clientY), tray = over && over.closest('.tray');
    S.$$('.tray').forEach(t => t.classList.toggle('over', t === tray && !!t.dataset.tray));
  });
  document.addEventListener('pointerup', e => {
    if (!drag) return;
    clearTimeout(drag.hold);
    if (drag.ghost) {
      const d = drag, over = document.elementFromPoint(e.clientX, e.clientY), tray = over && over.closest('.tray'), to = tray && trayOf(tray.dataset.tray);
      d.ghost.remove();
      if (to) {
        const tool = over.closest('.slot') && over.closest('.slot').querySelector('[data-app]'), before = tool && tool.dataset.app;
        if (before !== d.id) {
          const same = d.from === to.id, a = to.apps.indexOf(d.id), b = to.apps.indexOf(before);
          take(d.id, d.from);
          const list = to.apps.filter(x => x !== d.id); let at = before ? list.indexOf(before) : list.length;
          if (same && before && a < b) at++;  // dragged forwards: it lands behind the tool it was dropped on
          list.splice(at, 0, d.id); to.apps = list; save();
        }
      }
      renderTrays();
    }
    setTimeout(() => { drag = null; }, 0);  // the click that follows belongs to the drag
  });

  /* ------------------------------------------------------------------ clock and to-do note */
  function tick() {
    const d = new Date(), h24 = !(S.settings.clock && S.settings.clock.h24 === false), h = d.getHours();
    $('#hh').innerHTML = `${h24 ? '' : `<small>${h < 12 ? 'AM' : 'PM'}</small>`}${h24 ? String(h).padStart(2, '0') : h % 12 || 12}`;
    set('#mm', String(d.getMinutes()).padStart(2, '0')); set('#day', S.date(d));
  }
  let todo = [];
  const saveTodo = () => S.send('appdata.set', { key: 'todo', value: todo });
  function renderTodo() {
    lines = todo.slice(); later = false;
    $('#items').innerHTML = todo.map((t, i) => `<li class="${t.done ? 'done' : ''}" data-i="${i}"><button aria-label="Done">${t.done ? S.icon('check') : ''}</button><input value="${S.esc(t.text)}" maxlength="80" aria-label="To do"></li>`).join('');
    $('#clear').hidden = !todo.some(t => t.done);
  }
  let lines = [];   // the to-do of every line that is drawn now: a line that was emptied a moment ago moves the numbers
  $('#items').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const t = lines[+b.closest('li').dataset.i]; if (!todo.includes(t)) return; t.done = !t.done; saveTodo(); renderTodo(); });
  // Typing often ends with the mouse button going down on something else: an emptied line stays until that click has arrived.
  let pressed = false, later = false;
  document.addEventListener('pointerdown', e => { pressed = true; if (noteOut && !e.target.closest('#todo')) showNote(false); }, true);
  document.addEventListener('pointerup', () => { pressed = false; setTimeout(() => { if (later) renderTodo(); }, 0); }, true);
  $('#items').addEventListener('change', e => {
    const t = lines[+e.target.closest('li').dataset.i], v = e.target.value.trim();
    if (v) { t.text = e.target.value = v; saveTodo(); return; }
    todo = todo.filter(x => x !== t); saveTodo();
    if (pressed) later = true; else setTimeout(renderTodo, 0);
  });
  function showNote(on) { noteOut = on; layout(); if (on) S.spring($('#right'), { x: 70 }, { x: 0 }, { stiffness: 380, keep: false }); }
  $('#tab').addEventListener('click', () => showNote(true));
  $('#items').addEventListener('keydown', e => { if (e.key === 'Enter') e.target.blur(); });
  $('#add').addEventListener('submit', e => { e.preventDefault(); const v = $('#new').value.trim(); if (!v) return; todo.push({ text: v, done: false }); $('#new').value = ''; saveTodo(); renderTodo(); $('#items').scrollTop = 1e6; });
  $('#clear').addEventListener('click', () => { todo = todo.filter(t => !t.done); saveTodo(); renderTodo(); });

  /* ------------------------------------------------------------------ Spark */
  function sparkSays() {
    const name = (S.settings.user && S.settings.user.name) || '', now = S.sparkNow(spark), settings = () => go('settings/spark');
    const talk = () => S.send('shell.open', { panel: 'spark' });
    const [big, more, click] = {
      ready: [`Hi${name ? ' ' + name : ''}!`, 'What are we building today?', talk],
      loading: ['I am downloading my brain', `<span class="meter" style="display:block"><i style="width:${now.pct}%"></i></span>`, settings],
      busy: ['I am waking up', spark.state === 'converting' ? 'This takes some minutes.' : 'Give me a minute.', talk],
      file: [now.word, 'Click to see what to do', settings],
      none: ['I need my brain first', 'Click to get the Spark 1 model', settings],
      asleep: ['I am asleep', 'Click to wake me up', wake],
      broken: ['Something is wrong', 'Click to see what', settings],
      never: ['I am not here yet', 'I come with the JStarx card image', settings],
    }[now.id];
    $('#spark-says').textContent = big; if ($('#spark-more').innerHTML !== more) $('#spark-more').innerHTML = more;
    $('#spark').onclick = click;
  }
  async function wake() {
    spark = Object.assign({}, spark, { state: 'starting' }); sparkSays(); lights();
    try { const r = await S.call('spark.service', { action: 'restart' }); if (r && r.ok === false) throw new Error('Spark could not be started'); } catch (e) { S.toast(e.message); }
    askSpark();
  }
  async function askSpark() { if (idle) return; try { spark = await S.call('spark.status'); } catch (e) { spark = {}; } sparkSays(); lights(); }

  /* ------------------------------------------------------------------ the strips */
  function go(where) { const [app, page] = where.split('/'); Shell.launch(app, null, page); }
  function lights() {
    const st = Shell.status, up = st.update || {}, sys = st.sysupdate || {}, rep = st.repair || {}, ai = st.ai || {}, d = (stats && stats.disk) || {};
    const busy = s => s === 'downloading' || s === 'installing' || s === 'checking', now = S.sparkNow(spark), off = sys.state === 'offline' || up.state === 'offline', jobs = (ai.jobs || []).filter(j => j.state === 'running').length, left = d.total ? d.free / d.total : 1;
    const rows = [
      ['settings/updates', 'Updates', ...(sys.state === 'ready' ? ['warn', 'Restart to finish the update'] : sys.state === 'available' || up.state === 'available' ? ['warn', 'An update is ready'] :
        busy(sys.state) || busy(up.state) ? ['accent', sys.message || 'Updating'] : sys.state === 'error' || up.state === 'error' ? ['bad', sys.state === 'error' ? sys.message || 'The last update did not work' : up.message || 'The last update did not work'] :
        off ? ['', 'No internet right now, JStarx looks again later'] : up.state || sys.state ? ['good', 'JStarx is up to date'] : ['', 'Not checked yet'])],
      ['spark', 'Spark', now.id === 'none' ? '' : now.lamp, now.word],
      ['ai', 'AI', ...(jobs ? ['good', `${jobs} job${jobs > 1 ? 's' : ''} running`] : ['', 'No jobs running'])],
      ['settings/repair', 'Repair', ...(rep.problems && rep.problems.length ? ['bad', `${rep.problems.length} problem${rep.problems.length > 1 ? 's' : ''} left`] : rep.time ? ['good', rep.fixed && rep.fixed.length ? `Fixed ${rep.fixed.length} problem${rep.fixed.length > 1 ? 's' : ''}` : 'No problems found'] : ['', 'Not checked yet'])],
      ['settings/storage', 'Storage', ...(left < .05 ? ['bad', `Almost full: ${S.bytes(d.free)} left`] : left < .15 ? ['warn', `${S.bytes(d.free)} left`] : ['good', d.total ? `${S.bytes(d.free)} free` : 'Storage'])],
    ];
    const html = rows.map(([to, name, lamp, more]) => `<button data-go="${to}"><span class="chip ${lamp}">${name}</span><span class="flag">${S.esc(String(more).slice(0, 80))}</span></button>`).join('');
    const box = $('#lights'); if (box._html !== html) { box._html = html; box.innerHTML = html; }
  }
  function connections() {
    const n = Shell.network(net), vol = audio && audio.available ? (audio.muted ? 'Muted' : audio.volume + '%') : null;
    $('#conn').innerHTML = `<button data-go="settings/wifi" class="grow">${n.signal != null ? Shell.bars(n.signal) : S.icon(n.icon)}<span class="clip ssid">${S.esc(n.text)}</span></button>
      ${vol ? `<button data-panel="control" class="num">${S.icon(audio.muted || !audio.volume ? 'mute' : 'volume')}${vol}</button>` : ''}
      <button data-panel="power" aria-label="Power">${S.icon('power')}</button>`;
  }
  async function askAudio() { try { audio = await S.call('audio.get'); } catch (e) { audio = null; } connections(); }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-go]'), p = e.target.closest('[data-panel]');
    if (b) go(b.dataset.go); else if (p) S.send('shell.open', { panel: p.dataset.panel, data: { from: 'desk' } });
  });
  $('#find-go').addEventListener('click', () => S.send('shell.open', { panel: 'launchpad' }));

  /* ------------------------------------------------------------------ right-click and keys */
  document.addEventListener('contextmenu', e => {
    if (e.target.closest('input')) return;
    const tool = e.target.closest('#trays [data-app]'), tray = e.target.closest('.tray'), id = tray && tray.dataset.tray;
    if (tool) {
      const app = tool.dataset.app, pinned = (S.settings.dock && S.settings.dock.pinned) || [], on = pinned.includes(app);
      Shell.menu(e.clientX, e.clientY, [
        { label: 'Open', icon: 'apps', action: () => Shell.launch(app) },
        { label: on ? 'Take off the rail' : 'Keep on the rail', icon: on ? 'minus' : 'pin', action: () => S.call('settings.set', { path: 'dock.pinned', value: on ? pinned.filter(x => x !== app) : pinned.concat(app) }).catch(err => S.toast(err.message)) },
        { label: 'Take out of this tray', icon: 'close', action: () => { take(app, id); save(); renderTrays(); } },
      ]);
      return;
    }
    Shell.menu(e.clientX, e.clientY, [
      arranging ? { label: 'Done arranging', icon: 'check', action: () => arrange(false) } : { label: 'Arrange the trays', icon: 'tray', action: () => arrange(true) },
      { label: 'New tray', icon: 'plus', action: newTray },
      '-',
      { label: 'Every tool', icon: 'pegs', action: () => S.send('shell.open', { panel: 'launchpad' }) },
      { label: 'Change the mat', icon: 'ruler', action: () => go('settings/desk') },
      { label: 'Settings', icon: 'settings', action: () => go('settings/wifi') },
    ]);
  });
  let typed = '', lastKey = 0;  // all letters until the board of tools has the keyboard: the Jetson needs a moment to open it
  let superKey = false;  // (WebKitGTK never sets metaKey for it)
  const isSuper = e => /^(Super|Meta|OS)/.test(e.key) || /^(Meta|OS)/.test(e.code);
  document.addEventListener('keyup', e => { if (isSuper(e)) superKey = false; });
  document.addEventListener('keydown', e => {
    if (isSuper(e)) { superKey = true; return; }
    if (e.target.closest('input')) return;
    if (e.key === 'Escape') { if (picker) closePicker(); else if (arranging) arrange(false); else if (noteOut) showNote(false); return; }
    if (e.key.length !== 1 || e.ctrlKey || e.altKey || e.metaKey || superKey) return;
    if (Date.now() - lastKey > 4000) typed = '';
    if (!typed && e.key === ' ') return;
    typed += e.key; lastKey = Date.now();
    S.send('shell.open', { panel: 'launchpad', data: { q: typed } });
  });
  window.addEventListener('blur', () => { typed = ''; superKey = false; });

  /* ------------------------------------------------------------------ events */
  S.on('apps', renderTrays);
  S.on('settings', () => { tick(); sparkSays(); layout(); });
  S.on('rail', r => { S.ctx.rail = r; layout(); });
  S.on('net', n => { net = n; connections(); });
  S.on('audio', a => { audio = a; connections(); });
  S.on('osd', askAudio);
  S.on('status', st => { lights(); if (st.spark) askSpark(); });
  S.on('windows', w => { if (!w.length) look(); keepLooking(); });
  S.on('idle', v => { idle = v; if (!v) { tick(); look(); askSpark(); } });
  window.addEventListener('resize', layout);

  (async function init() {
    $('#spark img').src = S.ctx.web + '/icons/spark.svg'; $('#find-ico').innerHTML = S.icon('search'); $('#plus').innerHTML = S.icon('plus');
    tick(); layout(); connections(); lights(); sparkSays();
    document.body.classList.remove('blank');
    const [, state, , sys, note] = await Promise.all([Shell.loadApps(), Shell.loadState(), S.call('home.get').then(h => { home = h; }).catch(() => { }),
      S.call('system.info').catch(() => ({})), S.call('appdata.get', { key: 'todo' }).catch(() => null)]);
    info = sys || {}; net = state.net || {};
    todo = Array.isArray(note) ? note : ['Connect to Wi-Fi', 'Pick a mat you like', 'Say hi to Spark'].map(text => ({ text, done: false }));
    drawBoard(info.cores); renderTodo(); connections(); layout(); renderTrays();
    S.everyMinute(() => { if (!idle) tick(); });
    look(); keepLooking(); askAudio(); askSpark();
    setInterval(askSpark, 60000);
    S.send('shell.ready');
  })();
})();
