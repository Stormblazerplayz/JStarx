/* The tool rail: the tools you pinned, the ones that are open, and the boards (start, every tool, controls). */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$;
  const rail = $('#rail'), fly = $('#fly');
  let size = S.ctx.rail || { w: 82, zone: 82, fit: 1 };
  let overlay = null, menuFor = null, away = false, hovering = false, drag = null;
  let nameTimer = null, hideTimer = null;
  const launching = new Set();

  /* ---------------- what hangs on the rail ---------------- */
  const pinnedIds = () => ((S.settings.dock && S.settings.dock.pinned) || []).filter(id => Shell.byId[id]);
  function openIds() {
    const pinned = new Set(pinnedIds().map(id => Shell.byId[id].app_id)), out = [];
    Shell.windows.forEach(w => {
      if (pinned.has(w.app_id)) return;
      const a = Shell.apps.find(x => x.app_id === w.app_id);
      const id = a ? a.id : 'win:' + w.app_id;
      if (!out.includes(id)) out.push(id);
    });
    return out;
  }
  function info(id) {
    if (id.startsWith('win:')) {
      const aid = id.slice(4), w = Shell.windows.find(x => x.app_id === aid) || {};
      return { id, name: w.title || aid, app_id: aid, icon: S.ctx.web + '/icons/box.svg' };
    }
    return Shell.byId[id];
  }
  const SYS = {
    start: { name: 'Start' },
    launchpad: { name: 'Every tool', icon: 'pegs' },
    control: { name: 'Controls', icon: 'sliders' },
  };

  let drawn = '';
  function render() {
    const pinned = pinnedIds(), open = openIds();
    const tool = id => { const a = info(id); return a ? `<button class="tool" data-id="${S.esc(id)}" aria-label="${S.esc(a.name)}"><img src="${S.esc(S.appIcon(a))}" alt=""></button>` : ''; };
    const sys = id => `<button class="tool sys" data-sys="${id}" aria-label="${SYS[id].name}">${S.icon(SYS[id].icon)}</button>`;
    const html = `<button class="tool start" data-sys="start" aria-label="Start"><img src="${S.ctx.web}/icons/jstarx.svg" alt=""></button><span class="gapline"></span>` +
      pinned.map(tool).join('') + (open.length ? '<span class="gapline"></span>' + open.map(tool).join('') : '') +
      `<span class="push"></span>${sys('launchpad')}${sys('control')}`;
    if (html !== drawn) { drawn = html; rail.innerHTML = html; fit(pinned.length + open.length + 3); }
    marks();
  }
  function marks() {
    S.$$('.tool[data-id]', rail).forEach(el => {
      const a = info(el.dataset.id);
      el.classList.toggle('running', !!a && Shell.windows.some(w => w.app_id === a.app_id));
      el.classList.toggle('busy', launching.has(el.dataset.id));
    });
    S.$$('.tool[data-sys]', rail).forEach(el => el.classList.toggle('on', overlay === el.dataset.sys));
  }
  /** Tiles are as big as the setting says, or smaller when there are many. */
  function fit(count) {
    const H = innerHeight, gap = Math.round(11 * size.fit);
    const want = Math.round(size.w * .7), room = Math.floor((H - gap * 6) / count) - gap;
    const t = Math.max(30, Math.min(want, room));
    const st = document.documentElement.style;
    st.setProperty('--w', size.w + 'px'); st.setProperty('--gap', gap + 'px'); st.setProperty('--t', t + 'px');
    rail.classList.toggle('many', room < 30);
  }

  /* ---------------- the window's shape: the rail, plus whatever is beside it ---------------- */
  function shape() {
    const rects = [{ x: 0, y: 0, w: away ? 5 : size.w, h: innerHeight }];
    if (fly.firstElementChild && !away) {
      const r = fly.firstElementChild.getBoundingClientRect();
      rects.push({ x: Math.floor(r.left), y: Math.floor(r.top), w: Math.ceil(r.width), h: Math.ceil(r.height) });
    }
    S.send('shell.shape', { rects });
  }
  async function besides(html, el) {
    fly.innerHTML = html; const it = fly.firstElementChild;
    const t = el.getBoundingClientRect(), f = fly.firstElementChild.getBoundingClientRect();
    fly.style.top = Math.max(6, Math.min(innerHeight - f.height - 6, t.top + t.height / 2 - Math.min(f.height, t.height) / 2)) + 'px';
    if (it.classList.contains('menu')) { await Shell.painted(); if (fly.firstElementChild !== it) return; }  // (a name is black anyway)
    shape();
  }
  function clear() {
    clearTimeout(nameTimer);
    if (!fly.firstElementChild) return;
    menuFor = null; fly.innerHTML = ''; shape();
  }

  /* ---------------- names and menus ---------------- */
  rail.addEventListener('mouseover', e => {
    const el = e.target.closest('.tool'); if (!el || menuFor || drag) return;
    clearTimeout(nameTimer);
    nameTimer = setTimeout(() => {
      const a = el.dataset.sys ? SYS[el.dataset.sys] : info(el.dataset.id);
      if (a && el.isConnected) besides(`<span class="tape">${S.esc(a.name.slice(0, 32))}</span>`, el);
    }, fly.firstElementChild ? 0 : 140);
  });
  rail.addEventListener('mouseout', e => { if (!menuFor && !(e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest('.tool'))) clear(); });

  function setPinned(list) { S.call('settings.set', { path: 'dock.pinned', value: list }).then(S.applySettings).catch(err => console.error(err)); }
  rail.addEventListener('contextmenu', e => {
    const el = e.target.closest('.tool[data-id]'); if (!el) return;
    e.preventDefault();
    const id = el.dataset.id, a = info(id), pinned = pinnedIds(), at = pinned.indexOf(id);
    const open = Shell.windows.some(w => w.app_id === a.app_id);
    const items = [
      { label: open ? 'Show' : 'Open', icon: 'apps', action: () => use(el) },
      id.startsWith('win:') ? null : at >= 0 ? { label: 'Take off the rail', icon: 'minus', action: () => setPinned(pinned.filter(x => x !== id)) }
        : { label: 'Keep on the rail', icon: 'pin', action: () => setPinned(pinned.concat(id)) },
      at > 0 ? { label: 'Move up', icon: 'up', action: () => setPinned(swap(pinned, at, at - 1)) } : null,
      at >= 0 && at < pinned.length - 1 ? { label: 'Move down', icon: 'down', action: () => setPinned(swap(pinned, at, at + 1)) } : null,
      open ? { label: 'Quit', icon: 'close', action: () => S.send('windows.close', { app_id: a.app_id }) } : null,
    ].filter(Boolean);
    clearTimeout(nameTimer); menuFor = id;  // no name any more, here comes the menu
    besides(`<div class="menu"><span class="tape">${S.esc(a.name.slice(0, 32))}</span>${Shell.menuHtml(items)}</div>`, el);
    fly.onclick = ev => { const b = ev.target.closest('button[data-i]'); if (!b) return; const it = items[+b.dataset.i]; clear(); it.action(); };
  });
  const swap = (list, i, j) => { const l = list.slice();[l[i], l[j]] = [l[j], l[i]]; return l; };
  document.addEventListener('pointerdown', e => { if (menuFor && !fly.contains(e.target)) clear(); });
  S.on('mouse-left', () => { hovering = false; if (!menuFor) clear(); else setTimeout(() => { if (!hovering) { clear(); hideSoon(); } }, 1500); hideSoon(); });
  S.on('mouse-came', () => { hovering = true; clearTimeout(hideTimer); if (away) setAway(false); });

  /* ---------------- click, and drag to reorder ---------------- */
  function use(el) {
    if (el.dataset.sys) { S.send('shell.open', { panel: el.dataset.sys, data: { from: 'rail' } }); return; }
    const id = el.dataset.id;
    if (id.startsWith('win:')) { S.send('windows.focus', { app_id: id.slice(4) }); S.send('shell.close'); return; }
    Shell.launch(id).then(ok => { if (!ok) { launching.delete(id); marks(); } });
  }
  rail.addEventListener('click', e => {
    const el = e.target.closest('.tool'); if (!el) return;
    if (drag && drag.moved) { drag = null; return; }
    clear(); use(el);
  });
  rail.addEventListener('pointerdown', e => {
    const el = e.target.closest('.tool[data-id]');
    if (e.button !== 0 || !el || pinnedIds().indexOf(el.dataset.id) < 0) { drag = null; return; }
    drag = { el, id: el.dataset.id, y: e.clientY, moved: false };
  });
  document.addEventListener('pointermove', e => {
    if (!drag || !e.buttons) return;
    if (!drag.moved && Math.abs(e.clientY - drag.y) < 9) return;
    if (!drag.moved) { drag.moved = true; drag.el.classList.add('moving'); clear(); }
    const over = S.$$('.tool[data-id]', rail).find(t => { const r = t.getBoundingClientRect(); return e.clientY >= r.top && e.clientY <= r.bottom; });
    if (!over || over === drag.el || pinnedIds().indexOf(over.dataset.id) < 0) return;
    const r = over.getBoundingClientRect(), later = drag.el.compareDocumentPosition(over) & Node.DOCUMENT_POSITION_FOLLOWING;
    if (later ? e.clientY > r.top + r.height / 2 : e.clientY < r.top + r.height / 2) rail.insertBefore(drag.el, later ? over.nextSibling : over);
  });
  document.addEventListener('pointerup', () => {
    if (!drag || !drag.moved) return;
    drag.el.classList.remove('moving');
    const pinned = pinnedIds(), order = S.$$('.tool[data-id]', rail).map(t => t.dataset.id).filter(id => pinned.includes(id));
    drawn = ''; setPinned(order); hideSoon();
    setTimeout(() => { drag = null; }, 0);  // the click that follows is the end of the drag
  });

  /* ---------------- hiding by itself ---------------- */
  function setAway(on) {
    if (on === away) return;
    away = on; clear();
    rail.classList.toggle('away', away); shape();
    if (!away) S.spring(rail, { x: -size.w }, { x: 0 }, { damping: 1, stiffness: 700 }).then(() => { rail.style.transform = ''; });
  }
  function hideSoon() {
    clearTimeout(hideTimer);
    if (S.settings.dock && S.settings.dock.autohide && !overlay) hideTimer = setTimeout(() => { if (!hovering && !menuFor && !(drag && drag.moved)) setAway(true); }, 700);
  }

  /* ---------------- events ---------------- */
  S.on('apps', render);
  S.on('windows', render);
  S.on('settings', () => { render(); if (!(S.settings.dock && S.settings.dock.autohide)) setAway(false); else hideSoon(); });
  S.on('rail', r => { size = r; drawn = ''; render(); clear(); shape(); });
  S.on('overlay-state', st => { overlay = st.panel; clear(); if (overlay) setAway(false); else hideSoon(); marks(); });
  S.on('launching', id => { launching.add(id); marks(); });
  S.on('launched', id => { launching.delete(id); marks(); });
  window.addEventListener('resize', () => { drawn = ''; render(); shape(); });

  (async function init() {
    await Promise.all([Shell.loadApps(), Shell.loadState()]);
    render(); shape(); hideSoon();
    document.body.classList.remove('blank');
    S.send('shell.ready');
  })();
})();
