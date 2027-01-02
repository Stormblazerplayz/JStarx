/* Star Store: packs on a pegboard wall, and a sheet about the one you picked.
   The list comes from store/catalog.json of the layer; "Look for new apps" asks GitHub for a newer one. */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$, esc = S.esc;
  let data = { apps: [], categories: [] }, shelf = 'all', picked = null, online = null;
  const busy = {};   // app id -> { text, pct } while it is being installed or removed
  const wrong = {};  // app id -> why the last try did not work. It stays on the sheet until the next try

  const app = id => data.apps.find(a => a.id === id);
  const shelves = () => [['all', 'All apps', 'pegs', a => a.works], ...data.categories.map(c => [c, c, { Everyday: 'home', Drawing: 'palette', 'Code and AI': 'chip', Fun: 'gamepad' }[c] || 'box', a => a.works && a.category === c]),
    ['mine', 'On this Jetson', 'check', a => a.installed]];

  /* ---------------------------------------------------------------- the wall */
  function shown() {
    const q = $('#search').value.trim().toLowerCase(), fits = shelves().find(s => s[0] === shelf)[3];
    if (q) return data.apps.filter(a => a.works && S.fits(q, a.name, [a.description, a.about, a.category].concat(a.points || []).join(' ')) < 9);
    return data.apps.filter(fits);
  }
  function nav() {
    const searching = $('#search').value.trim() !== '';
    $('#nav').innerHTML = shelves().map(([id, name, icon, fits], i, all) => `${i === all.length - 1 ? '<hr>' : ''}<button data-shelf="${esc(id)}" class="${!searching && id === shelf ? 'on' : ''}">${S.icon(icon)}${esc(name)}<span class="count num">${data.apps.filter(fits).length}</span></button>`).join('');
  }
  const action = (a, big) => {
    const cls = big ? '' : ' small';
    if (busy[a.id]) return `<button class="btn${cls}" disabled><span class="spin">${S.icon('refresh')}</span>Working</button>`;
    if (!a.installed) return `<button class="btn primary${cls}" data-get="${esc(a.id)}">${big ? S.icon(wrong[a.id] ? 'refresh' : 'download') : ''}${big && wrong[a.id] ? 'Try again' : 'Get it'}</button>`;
    return a.update ? `<button class="btn primary${cls}" data-get="${esc(a.id)}">Update</button>` : `<button class="btn${big ? ' primary' : cls}" data-open="${esc(a.id)}">Open</button>`;
  };
  const pack = a => `<article class="pack ${a.id === picked ? 'on' : ''}" data-id="${esc(a.id)}" data-cat="${esc(a.category)}"><i class="slot"></i><i class="hook"></i>${a.installed ? `<span class="have">${S.icon('check')}Yours</span>` : ''}
      <button class="face" data-pick="${esc(a.id)}" aria-label="About ${esc(a.name)}"><span class="bubble"><img src="${esc(a.icon_url)}" alt=""></span><b>${esc(a.name)}</b><span class="what">${esc(a.description)}</span></button>
      <div class="foot"><span class="num">${esc(a.size || '')}</span>${action(a)}</div></article>`;
  function wall() {
    const list = shown(), q = $('#search').value.trim(), later = data.apps.filter(a => !a.works);
    const empty = q ? `Nothing on the wall is called "${esc(q)}".` : shelf === 'mine' ? 'You have not installed anything yet. Everything that came with JStarx is on the board with every tool.' : 'This shelf is empty.';
    $('#wall').innerHTML = `<div class="rows">${list.map(pack).join('') || `<div class="paper-note">${empty}</div>`}${!q && shelf === 'all' ? Object.keys(LACKS).map(k => [k, later.filter(a => a.lacks === k).map(a => a.name)]).filter(x => x[1].length)
      .map(([k, names]) => `<div class="paper-note">${esc(LACKS[k](names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1] : names[0]))}</div>`).join('') : ''}</div>`;
  }
  /** Why an app is not on the wall, see lacks() in starx/store.py. (Nobody has to know about the "other" ones.) */
  const LACKS = { newer: n => `There is more: update JStarx to get ${n}.`, image: n => `Only with the JStarx card image: ${n}.`, system: n => `The system on this board is too old for ${n}.` };

  /* ---------------------------------------------------------------- the sheet about one app */
  /** A cardboard box: the app peeks out of it, and stands beside it once it is yours. */
  function unbox(a) {
    const INK = 'stroke="var(--line)" stroke-width="3" stroke-linejoin="round"', out = a.installed;
    return `<svg class="unbox" viewBox="${out ? '-36 0 372 230' : '0 0 340 230'}" role="img" aria-label="${esc(a.name)}">
      <rect x="${out ? 21 : 86}" y="128" width="${out ? 177 : 188}" height="96" fill="rgba(20,24,26,.18)"/>
      ${out ? `<g transform="translate(-62 0) scale(.96 1)">` : '<g>'}
        <path d="M78 104H262V134H78z" fill="#7d5a2e" ${INK}/>
        ${out ? '' : `<g class="inside"><image href="${esc(a.icon_url)}" x="112" y="6" width="116" height="116"/></g>`}
        <path d="M78 104L40 66H146L170 104z" fill="var(--folder)" ${INK} ${out ? '' : 'opacity="0"'}/>
        <path d="M78 104L34 128L56 150L78 138zM262 104L306 128L284 150L262 138z" fill="var(--folder)" ${INK}/>
        <path d="M78 104H262V218H78z" fill="var(--folder)" ${INK}/><path d="M152 104H188V146H152z" fill="var(--peg)" ${INK}/>
        <path d="M108 190h56M108 202h38" stroke="var(--peg-dark)" stroke-width="5"/><path d="M226 200v-28M217 181l9-9 9 9M248 200v-28M239 181l9-9 9 9" fill="none" stroke="var(--peg-dark)" stroke-width="4"/>
      </g>${out ? `<g class="inside"><rect x="196" y="206" width="124" height="14" fill="rgba(20,24,26,.18)"/><image href="${esc(a.icon_url)}" x="190" y="76" width="136" height="136"/></g>` : ''}</svg>`;
  }
  function sheet() {
    const a = app(picked), box = $('#sheet'); if (!a) { box.innerHTML = ''; return; }
    const b = busy[a.id], rail = (S.settings.dock.pinned || []).includes(a.id);
    box.innerHTML = `<button class="btn small icon shutit" data-shut aria-label="Close">${S.icon('close')}</button>${unbox(a)}<h1>${esc(a.name)}</h1><p class="about">${esc(a.about || a.description)}</p>
      <ul class="plain">${(a.points || []).map(p => `<li>${esc(p)}</li>`).join('')}</ul>
      <dl class="facts"><dt>Shelf</dt><dd>${esc(a.category)}</dd><dt>Size</dt><dd>${esc(a.size || 'Unknown')}</dd>${a.version ? `<dt>Version</dt><dd>${esc(a.version)}</dd>` : ''}<dt>Made by</dt><dd>${a.type === 'web' ? 'JStarx' : 'Others, from the NixOS collection'}</dd><dt>Internet</dt><dd>${a.type === 'web' ? 'Not needed' : a.unfree ? 'Needed to download and to use it' : 'Only needed to download it'}</dd></dl>
      ${b ? `<div class="work"><div class="meter ${b.pct == null ? 'busy' : ''}"><i style="${b.pct == null ? '' : `width:${b.pct}%`}"></i></div><span class="muted">${esc(b.text)}</span></div>` : wrong[a.id] ? `<div class="wrong"><i>${S.icon('close')}</i><p><b>That did not work</b>${esc(wrong[a.id])}</p></div>` : ''}
      <div class="row wrap">${action(a, true)}${a.installed && a.update && !b ? `<button class="btn" data-open="${esc(a.id)}">Open</button>` : ''}${a.installed && !b ? `<button class="btn" data-remove="${esc(a.id)}">${S.icon('trash')}Remove</button>` : ''}</div>
      ${a.installed ? `<div class="set"><div><b>On the rail</b><span class="muted">Hang it on the left of the screen.</span></div><div class="ctl"><button class="toggle" role="switch" aria-checked="${rail}" data-rail="${esc(a.id)}" aria-label="On the rail"></button></div></div>` : ''}`;
  }
  const draw = () => { nav(); wall(); sheet(); };
  function pick(id, open) {
    if (!app(id)) return;
    picked = id; S.$$('.pack').forEach(p => p.classList.toggle('on', p.dataset.id === id));
    $('#sheet').classList.toggle('open', !!open); sheet(); $('#sheet').scrollTop = 0;
    const pic = $('.unbox .inside'); if (pic) S.spring(pic, { y: 26 }, { y: 0 }, { stiffness: 260, keep: false });
  }

  /* ---------------------------------------------------------------- getting and removing */
  async function load(look) {
    const b = $('#look'); b.disabled = true; b.innerHTML = `<span class="spin">${S.icon('refresh')}</span>Looking`;
    try {
      const got = await S.call('store.catalog', { refresh: !!look }), was = JSON.stringify(data);
      if (got.online != null) online = got.online;
      delete got.online; data = got;
      if (!app(picked)) picked = app(data.featured) ? data.featured : (data.apps[0] || {}).id;
      if (JSON.stringify(data) !== was) draw();
    } catch (e) { S.toast(e.message); }
    $('#note').textContent = online === false ? 'No internet now. Apps made by JStarx can still be installed.' : '';
    b.disabled = false; b.innerHTML = `${S.icon('refresh')}Look for new apps`;
  }
  const mark = () => { const at = $('#wall').scrollTop; nav(); wall(); sheet(); $('#wall').scrollTop = at; };
  const failed = (id, e) => { delete busy[id]; wrong[id] = e.message[0].toUpperCase() + e.message.slice(1); };
  /** The reason is on the sheet. In a small window the sheet is away most of the time, and it can be about another app. */
  const tell = (id, e) => { if (picked !== id || !$('#sheet').getClientRects().length) S.toast(`${app(id).name}: ${e.message}`, 5000); };
  async function get(id) {
    if (busy[id]) return;
    const a = app(id), was = a.installed; picked = id; busy[id] = { text: 'Opening the box', pct: null }; delete wrong[id]; mark();
    try {
      await S.call('store.install', { id });
      delete busy[id]; await load(false); mark();
      S.swing($(`.pack[data-id="${id}"]`), 1);
      S.toast(was ? `${a.name} is up to date` : `${a.name} is yours. It hangs on the board with every tool.`, 3600);
    } catch (e) { failed(id, e); mark(); tell(id, e); }
  }
  async function remove(b) {
    const id = b.dataset.remove, a = app(id);
    if (!b.dataset.asked) {
      const html = b.innerHTML; b.dataset.asked = '1'; b.classList.add('danger'); b.textContent = 'Sure? Press again';
      setTimeout(() => { if (b.isConnected && b.dataset.asked) { b.innerHTML = html; b.classList.remove('danger'); delete b.dataset.asked; } }, 4000); return;
    }
    busy[id] = { text: 'Putting it back in the box', pct: null }; delete wrong[id]; mark();
    try {
      const r = await S.call('store.uninstall', { id }), pins = S.settings.dock.pinned || [];
      if (pins.includes(id)) S.applySettings(await S.call('settings.set', { path: 'dock.pinned', value: pins.filter(p => p !== id) }));
      S.toast(r && r.clean ? `${a.name} is gone. Settings, Storage, Clean up gives its space back.` : `${a.name} is gone. What you made with it is kept.`, 4200);
    } catch (e) { failed(id, e); tell(id, e); }
    delete busy[id]; await load(false); mark();
  }

  document.body.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) { if (!e.target.closest('.sheet')) $('#sheet').classList.remove('open'); return; }
    const d = b.dataset;
    if (d.shelf) { shelf = d.shelf; $('#search').value = ''; nav(); wall(); $('#wall').scrollTop = 0; } else if (d.pick) pick(d.pick, true);
    else if (d.get) get(d.get); else if (d.remove) remove(b);
    else if (d.open) S.call('apps.launch', { id: d.open }).catch(err => S.toast(err.message));
    else if ('shut' in d) $('#sheet').classList.remove('open');
    else if (d.rail) {
      const pins = (S.settings.dock.pinned || []).slice(), i = pins.indexOf(d.rail); if (i < 0) pins.push(d.rail); else pins.splice(i, 1);
      try { S.applySettings(await S.call('settings.set', { path: 'dock.pinned', value: pins })); } catch (err) { S.toast(err.message); } sheet();
    } else if (b.id === 'look') { await load(true); S.toast(online ? 'This is everything there is right now' : 'Could not reach GitHub'); }
  });
  $('#search').addEventListener('input', () => { nav(); wall(); });
  $('#search').addEventListener('keydown', e => {
    if (e.key === 'Enter') { const a = shown()[0]; if (a) pick(a.id, true); }
    if (e.key === 'Escape') { e.target.value = ''; nav(); wall(); }
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') $('#sheet').classList.remove('open'); });
  $('#nav').addEventListener('keydown', e => {
    const all = S.$$('#nav button'), to = all[all.indexOf(e.target) + ({ ArrowDown: 1, ArrowUp: -1 }[e.key] || 0)];
    if (to && to !== e.target) { e.preventDefault(); const id = to.dataset.shelf; to.click(); S.$$('#nav button').find(b => b.dataset.shelf === id).focus(); }
  });

  S.on('store-progress', d => { if (!busy[d.id]) return; busy[d.id] = { text: d.text, pct: d.pct }; if (picked === d.id) sheet(); });
  S.on('open-page', id => { if (app(id)) { shelf = 'all'; $('#search').value = ''; draw(); pick(id, true); } });

  picked = S.ctx.page || null;
  load(false).then(() => { if (S.ctx.page && app(S.ctx.page)) { $('#sheet').classList.add('open'); } const p = $('.pack.on'); if (p) p.scrollIntoView({ block: 'nearest' }); return load(true); });
})();
