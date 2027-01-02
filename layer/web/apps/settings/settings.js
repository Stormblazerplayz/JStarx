/* JStarx Settings: index tabs on the left, one page on the right, and beside it a drawing of what the page is about.
   Everything is saved the moment you change it. The list of pages is in common/pages.js. */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$, $$ = S.$$, esc = S.esc, P = window.Pictures;
  const main = $('#main');
  let page = 'wifi', seq = 0, timer = 0, last = null;

  /* ================================================================ talking to JStarx */
  const get = path => path.split('.').reduce((o, k) => (o == null ? o : o[k]), S.settings);
  /** Do something, and say `done` when it worked. What went wrong is shown in plain words: some answers only tell it in their state. */
  const call = async (method, args, done) => {
    try {
      const r = await S.call(method, args);
      if (r === false || (r && (r.ok === false || r.state === 'error' || r.state === 'offline'))) throw new Error(r.message);
      if (done) S.toast(done); return r == null ? true : r;
    } catch (e) { S.toast(say(e.message), 5000); return null; }
  };
  /** Look something up; without an answer the page shows what it can. */
  const ask = (method, args) => S.call(method, args).catch(() => null);
  const change = async (path, value) => { const s = await call('settings.set', { path, value }); if (s) S.applySettings(s); else sync(); return !!s; };
  /** Error texts come from programs: start with a capital, end with a dot. */
  const say = text => { const t = String(text || 'That did not work').trim(); return t[0].toUpperCase() + t.slice(1) + (/[.!?]$/.test(t) ? '' : '.'); };

  /* ================================================================ parts of a page */
  const set = (name, about, control, cls) => `<div class="set ${cls || ''}"><div><b>${name}</b>${about ? `<span class="muted">${about}</span>` : ''}</div><div class="ctl">${control || ''}</div></div>`;
  /** A switch. id "=dock.swing" is a setting; anything else is in SWITCH below. */
  const toggle = (id, name, on, off) => `<button class="toggle" role="switch" aria-checked="${!!(id[0] === '=' ? get(id.slice(1)) : on)}" data-switch="${id}" aria-label="${esc(name)}"${off ? ' disabled' : ''}></button>`;
  const setting = (path, name, about) => set(name, about, toggle('=' + path, name));
  const WORDS = {   // how a slider says its value
    'dock.size': v => v + ' px', 'launchpad.columns': v => v, 'appearance.bounce': v => v < .05 ? 'Stiff' : v < .4 ? 'A little' : v < .8 ? 'Normal' : 'A lot',
    'power.screen_off_min': v => +v ? v + ' min' : 'Never', 'power.dim_min': v => +v ? v + ' min' : 'Never', 'cast.fps': v => v + ' a second',
    // (the answer needs a part of it; three letters a token and 5.5 a word: the same guess as fit_talk in starx/api.py)
    'spark.threads': v => v + (+v === 1 ? ' core' : ' cores'), 'spark.ctx': v => `${Math.round((v - Math.min(512, v / 3)) * 3 / 5.5 / 50) * 50} words`, volume: v => v + '%',
  };
  const slide = (path, name, about, min, max, step, value, off) => {
    const v = value == null ? get(path) : value;
    return set(name, about, `<input type="range" class="slider" data-range="${path}" min="${min}" max="${max}" step="${step}" value="${v}" aria-label="${esc(name)}"${off ? ' disabled' : ''}><span class="val">${WORDS[path](v)}</span>`);
  };
  const seg = (path, opts) => `<div class="seg">${opts.map(([v, t]) => `<button data-path="${path}" data-v="${v}" class="${String(get(path)) === String(v) ? 'on' : ''}">${t}</button>`).join('')}</div>`;
  const button = (id, icon, text, cls, more) => `<button class="btn ${cls || ''}" data-do="${id}" ${more || ''}>${icon ? S.icon(icon) : ''}${text}</button>`;
  /** For things you cannot take back: the button asks once more. */
  const sure = (id, icon, text, more) => button(id, icon, text, '', `data-sure="Sure? Press again" ${more || ''}`);
  const facts = list => `<dl class="facts">${list.filter(f => f[1] != null && f[1] !== '').map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>`;
  const section = (title, body, extra) => `<section>${title ? (extra ? `<div class="headrow"><h2>${title}</h2>${extra}</div>` : `<h2>${title}</h2>`) : ''}${body}</section>`;
  const meter = (name, used, total, cls) => `<div class="use"><b class="clip">${name}</b><div class="meter ${cls || ''}"><i style="width:${total ? Math.min(100, 100 * used / total) : 0}%"></i></div><span class="num">${S.bytes(used)}</span></div>`;

  /* ================================================================ the pages
     load: get what the page needs. main, side: its two halves. after: paint. live: keep numbers fresh, every `every` ms.
     watch: look for news; the page is drawn again only when something is different. */
  const PAGES = {
    /* ---------------------------------------------------------------- Wi-Fi */
    wifi: {
      load: async () => (await ask('net.status')) || { devices: [] },
      main(d) {
        const plugs = d.devices.filter(x => x.type === 'ethernet'), cable = plugs.find(x => x.state.startsWith('connected')) || plugs[0], wifi = d.devices.some(x => x.type === 'wifi');
        const state = d.ssid ? `Connected to ${esc(d.ssid)}` : d.wifi_on === false ? 'Off' : wifi ? 'Not connected' : 'JStarx found no Wi-Fi in this computer. A network cable works too.';
        return section('', set('Wi-Fi', state, wifi || d.wifi_on === false ? toggle('wifi', 'Wi-Fi', d.wifi_on !== false) : '') +
          (cable ? set('Network cable', cable.state.startsWith('connected') ? 'Plugged in and working' : 'Nothing plugged in', `<span class="chip ${cable.state.startsWith('connected') ? 'good' : ''}">${cable.state.startsWith('connected') ? 'On' : 'Off'}</span>`) : '')) +
          (wifi && d.wifi_on !== false ? section('Networks around you', `<div id="nets">${near || '<p class="muted">Looking for networks</p>'}</div>`, button('rescan', 'refresh', 'Look again', 'small')) : '');
      },
      side(d) {
        const cable = !d.ssid && d.online;
        return P.link({ signal: d.ssid ? (d.signal == null ? 60 : d.signal) : null, cable }) +
          facts([['Network', d.ssid ? esc(d.ssid) : cable ? 'Cable' : 'None'], ['Signal', d.ssid && d.signal != null ? d.signal + '%' : null], ['Address', d.address && `<span class="mono">${esc(d.address)}</span>`]]) +
          (d.address ? '<p class="muted">Other computers in your network find this Jetson at this address.</p>' : '');
      },
      after: () => networks(false),
      // the connection can change without this page: from the Controls card, or when the router comes back
      live: async () => {
        const n = await ask('net.status'), was = last; if (!n || !was || page !== 'wifi') return;
        const about = x => [x.ssid, x.wifi_on, x.address].concat(x.devices.map(v => v.type + (v.state.startsWith('connected') ? 1 : 0))).join();
        if (about(n) !== about(was)) { if (!typing()) draw('wifi', n, true); return; }
        last = n; $('.side', main).innerHTML = PAGES.wifi.side(n); ticks++; if (ticks % 3 === 0) networks(false, true);
      }, every: 5000,
    },

    /* ---------------------------------------------------------------- Desk */
    desk: {
      main() {
        const pens = [['yellow', '#ffc52e', 'Yellow'], ['blue', '#2f6fd6', 'Blue'], ['red', '#d6402b', 'Red'], ['green', '#41c26b', 'Green']];
        const on = (path, v) => get(path) === v ? 'on' : '';
        return section('Mat', `<div class="mats">${S.art.mats.map(m => `<button data-path="appearance.mat" data-v="${m.id}" class="${on('appearance.mat', m.id)}"><canvas width="480" height="270"></canvas>${m.name}</button>`).join('')}</div>`) +
          section('', setting('appearance.things', 'Things on the mat', 'The tools and parts in the corner, or the drawing of a robot.')) +
          section('Paper', `<div class="samples">${[['white', 'White'], ['night', 'Night']].map(([v, t]) => `<button data-path="appearance.paper" data-v="${v}" class="${on('appearance.paper', v)}">${P.sheet(v === 'night')}${t}</button>`).join('')}</div>`) +
          section('Marker', `<div class="samples">${pens.map(([v, c, t]) => `<button data-path="appearance.marker" data-v="${v}" class="${on('appearance.marker', v)}">${P.marker(c)}${t}</button>`).join('')}</div>`) +
          section('Text and movement', set('Text size', 'In the apps, on the desk and in the cards. The rail has its own size.', seg('appearance.text_size', [[.9, 'Small'], [1, 'Normal'], [1.08, 'Large'], [1.15, 'Largest']])) +
            set('Movement', 'Less movement is easier for the Jetson.', seg('appearance.motion', [['full', 'Full'], ['reduced', 'Less'], ['off', 'None']])) +
            slide('appearance.bounce', 'Bounce', 'How much things spring and swing.', 0, 1, .05));
      },
      side: () => `${P.desk()}<div class="row">${P.hook()}<p class="muted">Your mat, paper and marker together. The screwdriver shows the bounce you picked.</p></div>`,
      after() {
        S.art.ready().then(() => $$('.mats canvas', main).forEach(c => S.art.paintMat(c, c.parentElement.dataset.v, { unit: 17 })));
        P.deskPaint(main);
      },
      sync(path) { P.deskPaint(main); if (path === 'appearance.bounce' || path === 'appearance.motion') S.swing($('.hang', main)); },
    },

    /* ---------------------------------------------------------------- Rail and island */
    rail: {
      load: async () => ({ apps: (await ask('apps.list')) || [] }),
      main(d) {
        const pins = get('dock.pinned');
        return section('The rail', slide('dock.size', 'Size of the tools', 'Measured on a full HD screen.', 36, 80, 2) + setting('dock.swing', 'Swing on their hooks', 'Tools swing when you use them.') +
            setting('dock.autohide', 'Hide the rail', 'It comes back when you push the pointer against the left edge.')) +
          section('Tools on the rail', `<p class="muted">To change the order, drag them on the rail itself.</p><div class="things" style="margin-top:.6rem">${d.apps.map(a => `<div><img src="${esc(S.appIcon(a))}" alt=""><div class="grow"><b>${esc(a.name)}</b><span class="muted">${esc(a.description || a.category)}</span></div><button class="toggle" role="switch" aria-checked="${pins.includes(a.id)}" data-pin="${esc(a.id)}" aria-label="${esc(a.name)}"></button></div>`).join('')}</div>`) +
          section('The island', setting('island.seconds', 'Show the seconds') + setting('island.ai_activity', 'Show AI jobs', 'How far they are, and how hot the Jetson gets.') +
            setting('island.notifications', 'Show messages', 'They slide out of the tape at the top.') + setting('island.dnd', 'Quiet', 'Nothing pops up until you turn this off.')) +
          section('Every tool and the trays', slide('launchpad.columns', 'Tools in one row', 'On the board with every tool.', 4, 10, 1) + set('Look at the board', 'You can also start typing on the desk.', button('board', 'pegs', 'Open')) +
            set('Put the trays back', 'The trays on your desk become like on the first day. Your apps stay.', sure('trays', 'tray', 'Put back')));
      },
      side: () => P.rail() + '<p class="muted">The rail and the island as they look now.</p>',
      after(d) { P.railLive(main, d.apps); P.railMat(main); },
      live() { if (last) P.railLive(main, last.apps); }, every: 1000,
      sync(path, d) { P.railLive(main, d.apps); P.railMat(main); $$('[data-pin]', main).forEach(b => b.setAttribute('aria-checked', get('dock.pinned').includes(b.dataset.pin))); },
    },

    /* ---------------------------------------------------------------- Screen */
    screen: {
      load: async () => { const [d, sys] = await Promise.all([ask('display.get'), ask('system.get')]); return { outputs: [], can: {}, ...d, sys: sys || {} }; },
      main(d) {
        const can = d.can || {}, cast = d.cast_status || {}, outs = d.outputs || [];
        const state = { casting: `On: ${esc(cast.device || 'your TV')}`, searching: 'Looking for a TV', 'none-found': 'No TV found yet', 'screen-connected': 'Waiting, because a screen is plugged in', off: 'Off' }[cast.state] || 'Waiting';
        return outs.map(o => section(outs.length > 1 || o.description ? esc(o.description || o.name) : '', set('Picture size', 'If the screen stays dark, wait: the old size comes back by itself.',
            `<select class="field" data-mode="${esc(o.name)}" aria-label="Picture size">${(o.modes || []).map(m => `<option value="${m}"${o.mode && o.mode.split('@')[0] === m ? ' selected' : ''}>${m.replace('x', ' x ')}</option>`).join('')}</select>`) +
            (can.scale ? set('Size of everything', 'Bigger is easier to read from far away.', `<select class="field" data-scale="${esc(o.name)}" aria-label="Size of everything">${[1, 1.25, 1.5, 2].map(x => `<option value="${x}"${x === o.scale ? ' selected' : ''}>${x * 100}%</option>`).join('')}</select>`) : ''))).join('') +
          section('When nobody is there', (can.dim ? slide('power.dim_min', 'The desk rests after', 'The clock slows down and nothing moves.', 0, 60, 1) : '') + slide('power.screen_off_min', 'The screen turns off after', 'Move the mouse to turn it on again.', 0, 120, 1)) +
          (d.sys.boot_screen == null ? '' : section('When the Jetson starts', set('Boot screen', 'A tape measure rolls out. If nobody clicks anything on the desk after it, JStarx thinks that the screen stayed black, and leaves it out.',
            toggle('boot_screen', 'Boot screen', d.sys.boot_screen)))) +
          section('On a TV, over Wi-Fi', d.casting ? set('Choose a TV', 'Miracast and Chromecast both work.', button('cast', 'display', 'Choose', 'primary')) +
            setting('cast.auto', 'Find a TV by itself', 'When the Jetson starts without a screen, JStarx shows itself on a TV in your network.') + set('Now', state) +
            set('The TV to use first', 'Leave it empty for the first one found.', `<input class="field" id="cast-device" data-save="cast.device" value="${esc(get('cast.device'))}" placeholder="Living room">`) +
            set('Picture on the TV', 'Sharper is more work for the Jetson.', seg('cast.resolution', [['854x480', 'Basic'], ['1280x720', 'Sharp'], ['1920x1080', 'Sharpest']])) + slide('cast.fps', 'Pictures', 'More is smoother.', 5, 30, 1)
            : '<p class="muted">This version of JStarx can only show its picture over a cable.</p>');
      },
      side(d) {
        const o = (d.outputs || [])[0], scr = S.ctx.screen || { width: screen.width, height: screen.height }, m = o && o.mode ? o.mode.split('@') : [scr.width + 'x' + scr.height];
        const [w, h] = m[0].split('x').map(Number);
        return P.screen(w, h) + facts([['Plug', o && esc(o.name)], ['Pictures', +m[1] ? m[1] + ' a second' : null]]);
      },
    },

    /* ---------------------------------------------------------------- Sound */
    sound: {
      load: async () => (await ask('audio.get')) || {},
      main: d => d.available ? section('', slide('volume', 'Volume', '', 0, 100, 1, d.volume) + set('Mute', 'No sound at all.', toggle('mute', 'Mute', d.muted)))
        : `<div class="none"><b>No speaker found.</b><br>Plug in a screen with sound, a USB speaker or headphones, then look again.<br>${button('again', 'refresh', 'Look again')}</div>`,
      side: () => P.speaker(),
      after(d) { P.speakerLive(main, d.available ? d.volume : 0, d.muted); },
    },

    /* ---------------------------------------------------------------- Speed and heat */
    power: {
      load: async () => { const [p, st] = await Promise.all([ask('power.get'), ask('system.stats')]); return { p: p || {}, st: st || {} }; },
      main({ p }) {
        const now = p.profile || 'balanced', off = p.service === false;
        const modes = [['low', 'Low power', 'One core, at less than half its speed. Uses the least power.'], ['saver', 'Power saver', 'Two cores, a bit over half speed. Cool and quiet.'],
          ['balanced', 'Balanced', 'All cores, as fast as the work needs. Good for most things.'], ['performance', 'Fast', 'All cores at full speed. For games and for training AI.'],
          ['extreme', 'Full power', 'Everything at full speed, with the fan at its fastest. Needs a strong power supply.']];
        return (off ? '<div class="none" style="margin-bottom:1.6rem"><b>The JStarx helper is not running,</b> so the speed cannot be changed now. Restart the Jetson, or open Repair.</div>' : '') +
          section('', `<div class="picks">${modes.map(([v, t, s]) => `<button class="pick ${v === now ? 'on' : ''}" data-do="speed" data-v="${v}"${off ? ' disabled' : ''}><i></i><span><b>${t}</b><span class="muted">${s}</span></span></button>`).join('')}</div>`) +
          section('', (p.has_fan ? set('Fan', now === 'extreme' ? 'Full power always runs the fan at its fastest.' : 'Automatic gets faster when the Jetson gets warm.', `<div class="seg">${[['auto', 'Automatic'], ['max', 'Fastest']].map(([v, t]) => `<button data-do="fan" data-v="${v}" class="${(p.fan === 'max') === (v === 'max') ? 'on' : ''}">${t}</button>`).join('')}</div>`) : '') +
            set('AI day and night', 'The Jetson never sleeps, and AI jobs start again after a power cut.', toggle('ai', 'AI day and night', p.ai_247, off)));
      },
      side: ({ st }) => P.heat((st.cores || []).length) + '<div id="temps"></div>',
      after({ st }) { heat(st); },
      live: async () => { const st = await ask('system.stats'); if (st && page === 'power') heat(st); }, every: 2000,
    },

    /* ---------------------------------------------------------------- Memory */
    memory: {
      load: async () => { const [m, s] = await Promise.all([ask('memory.info'), ask('memory.saver')]); return { m: m || {}, on: !s || s.on !== false, off: !s, can: !s || s.can !== false }; },
      // (can: the kernel can be asked to move resting apps. The one of the Jetson Nano board is too old for that.)
      main: d => section('', (d.can ? set('Keep half of it free', 'Apps you are not using are moved out of the way, so the Jetson stays quick.', toggle('saver', 'Keep half of the memory free', d.on, d.off)) : '') +
          set('Make room now', d.can ? 'Moves everything that is resting out of the memory.' : 'Lets go of copies of files that Linux keeps in the memory. Good before you start something big.', button('free', 'bolt', 'Make room', '', d.off ? 'disabled' : ''))) +
        section('Where it is', '<div id="where"></div>') + section('What uses the most', '<div id="users"></div>'),
      side: () => P.memory() + '<p class="muted">Each block is one eighth of the memory in this Jetson.</p>',
      after(d) { memory(d.m); },
      live: async () => { const m = await ask('memory.info'); if (m && page === 'memory') memory(m); }, every: 4000,
    },

    /* ---------------------------------------------------------------- Storage */
    storage: {
      load: async () => { const [st, sp] = await Promise.all([ask('system.stats'), ask('spark.status')]); return { disk: (st && st.disk) || {}, spark: (sp && sp.size) || 0 }; },
      main: d => section('', set('Clean up', 'Throws away old versions of JStarx and leftover downloads. Your own files stay.', button('clean', 'trash', 'Clean up'))) +
        section('Your biggest folders', `<div id="folders"><p class="muted">Counting</p></div>`),
      side: d => P.card(d.disk),
      async after(d) {
        const list = (await ask('storage.folders')) || [], box = $('#folders', main); if (!box) return;
        if (d.spark) list.push({ name: 'Model of Spark', bytes: d.spark });
        const top = Math.max(1, ...list.map(f => f.bytes));
        box.innerHTML = list.sort((a, b) => b.bytes - a.bytes).map(f => meter(esc(f.name), f.bytes, top)).join('') || '<p class="muted">Your folders are empty. Drawings, downloads and everything you make will be counted here.</p>';
      },
    },

    /* ---------------------------------------------------------------- Spark */
    spark: {
      load: async () => (await ask('spark.status')) || {},
      main(d) {
        const n = S.sparkNow(d), busy = n.id === 'loading' || d.state === 'converting', ready = n.id === 'ready', cores = navigator.hardwareConcurrency || 4;
        if (n.id === 'never') return section('The model', `<p>${esc(n.text)}</p>`);
        const about = { ready: 'Spark has its model and answers without the internet.', loading: 'Downloading the model. ' + n.text, none: 'The model is what Spark thinks with. ' + n.text, file: say(n.text) }[n.id] || `${n.word}. ${n.text ? say(n.text) : ''}`;
        const help = { file: button('spark-look', 'refresh', 'Look again', 'primary'), asleep: button('spark-restart', 'play', 'Wake it up', 'primary'), broken: d.model ? button('spark-restart', 'restart', 'Start it again', 'primary') : '' }[n.id] || '';
        return section('The model', `<p>${esc(about)}</p>${help ? `<div style="margin-top:.9rem">${help}</div>` : ''}
            ${n.id === 'loading' ? `<div class="meter" style="margin-top:.8rem"><i style="width:${n.pct}%"></i></div>` : ''}
            <div style="margin-top:1.1rem">${set('Download it', 'From this page on GitHub.', `<input class="field" id="model-url" value="${esc(get('spark.model_url'))}" aria-label="Page with the model">${button('model-get', 'download', d.model ? 'Download again' : 'Download', d.model ? '' : 'primary', busy ? 'disabled' : '')}`, 'tall')}
            ${set('Use a file', 'A .gguf or .pt file on this Jetson or on a USB stick.', `<input class="field grow" id="model-path" style="width:auto" placeholder="/run/media/storm/USB/model.gguf" aria-label="Path of the file">${button('model-file', '', 'Use it', '', busy ? 'disabled' : '')}`, 'tall')}</div>`) +
          section('Thinking', set('Quicker answers', 'Uses a smaller copy of the model: about twice as fast, a little less smart.', toggle('fast', 'Quicker answers', get('spark.fast'))) +
            slide('spark.threads', 'Cores for Spark', 'Fewer leaves more for your other apps.', 1, Math.max(2, Math.min(16, cores)), 1) + slide('spark.ctx', 'How much it remembers', 'Of the talk you are having. More needs more memory.', 512, 8192, 512) +
            set('Start Spark again', 'Needed after you change the cores or how much it remembers.', button('spark-restart', 'restart', 'Start again', '', d.model ? '' : 'disabled') + button('spark-stop', 'stop', 'Stop', '', ready ? '' : 'disabled'))) +
          section('How Spark talks', `<p class="muted">Tell Spark who it is. It reads this before every answer.</p><textarea class="field" id="persona" rows="4" maxlength="2000" style="margin:.8rem 0" aria-label="How Spark talks">${esc(get('spark.personality'))}</textarea>${button('persona', 'check', 'Save')}`);
      },
      side(d) {
        const n = S.sparkNow(d);
        return `<img src="${S.ctx.web}/icons/spark.svg" alt="" style="width:11rem;margin-bottom:1.2rem"><span class="chip ${n.lamp}">${n.word}</span>` +
          facts([['Model', d.model && esc(d.model)], ['Size', d.size ? S.bytes(d.size) : null]]) + `<div class="row wrap">${n.id === 'never' ? '' : button('open', 'sparkle', 'Talk to Spark', '', 'data-app="spark"')}${button('open', 'chip', 'AI Center', '', 'data-app="ai"')}</div>`;
      },
      watch: true, every: 2500,
    },

    /* ---------------------------------------------------------------- Updates */
    updates: {
      load: async () => { const [up, sys] = await Promise.all([ask('update.status'), ask('update.system_status')]); return { up: up || {}, sys: sys || {} }; },
      main({ up, sys }) {
        const cur = up.current || {}, whole = up.with_system, hasSys = sys.state !== 'unsupported';
        const upText = { checking: 'Looking on GitHub', downloading: `Downloading${up.progress != null ? `, ${up.progress}%` : ''}`, updated: `Updated to ${esc(up.version || 'the newest version')}`, 'rolled-back': 'The last update had a problem, so JStarx went back.', error: esc(say(up.message)), offline: esc(say(up.message)), 'up-to-date': 'You have the newest version.', available: `Version ${esc(up.available)} is ready.` }[up.state] || (up.checked ? 'You have the newest version.' : 'JStarx has not looked yet.');
        const sysText = { checking: 'Looking on GitHub', available: `Version ${esc(sys.version || '')} is ready${sys.size ? `, ${S.bytes(sys.size)} to download` : ''}.`, downloading: `Downloading${sys.progress != null ? `, ${sys.progress}%` : ''}`, installing: esc(sys.message || 'Installing') + '. This can take an hour. You can keep using the Jetson.',
          ready: 'Installed. Restart to finish.', 'up-to-date': 'You have the newest version.', 'rolled-back': esc(say(sys.message)), error: esc(say(sys.message)), offline: esc(say(sys.message)) }[sys.state] || 'JStarx has not looked yet.';
        const sysBusy = sys.state === 'downloading' || sys.state === 'installing';
        const sysRow = (name, about) => set(name, `${sysText} ${about}`, button('sys-look', 'refresh', 'Look now', '', sysBusy ? 'disabled' : '') +
          (sys.state === 'available' ? button('sys-get', 'download', 'Install it', 'primary') : sys.state === 'ready' ? button('restart', 'restart', 'Restart', 'primary') : '')) +
          (sys.state === 'downloading' && sys.progress != null ? `<div class="meter" style="margin:.2rem 0 1rem"><i style="width:${sys.progress}%"></i></div>` : '');
        return section('', whole ? sysRow('JStarx and its system', 'If a new version does not start, the old one comes back.')
            : set('JStarx', `${upText}${up.checked ? ` Last looked ${S.ago(up.checked).toLowerCase()}.` : ''}`, button('up-look', 'refresh', 'Look now') + (up.state === 'available' ? button('up-get', 'download', 'Install it', 'primary') : '')) +
              (hasSys ? sysRow('The system under it', 'Kernel, drivers and programs. If a new one does not start, the old one comes back.') : '') +
              set('Go back one version', 'For when something broke. Your files and settings stay.', sure('up-undo', 'restart', 'Go back'))) +
          section('By itself', set('Update by itself', 'JStarx looks on GitHub every six hours and installs what is new.', toggle('auto', 'Update by itself', get('updates.auto'))) +
            (whole ? '' : set('Get updates from', 'Keep this on main, unless you are testing something.', `<input class="field" id="branch" value="${esc(get('updates.branch'))}" aria-label="Branch">${button('branch', '', 'Save')}`))) +
          section(`New in version ${esc(cur.version || '')}`, `<ul class="plain">${(cur.notes || []).map(n => `<li>${esc(n)}</li>`).join('') || '<li>Small fixes.</li>'}</ul>`) +
          (!whole && (up.history || []).length ? section('Before', `<div class="things">${up.history.slice(-6).reverse().map(h => `<div>${S.icon(h.ok ? 'check' : 'close')}<div class="grow"><b>${esc(h.version)}</b><span class="muted">${esc([S.ago(h.time), h.note].filter(Boolean).join(', '))}</span></div></div>`).join('')}</div>`) : '');
      },
      side({ up, sys }) {
        const cur = up.current || {}, news = sys.state === 'available' || sys.state === 'ready' ? sys.version : up.state === 'available' && !up.with_system ? up.available : null;
        return P.parcel(news || cur.version || '', !!news) + facts([['You have', esc(cur.version || '')], ['Its name', esc(cur.codename || '')], ['Ready to use', news && esc(news)]]);
      },
      watch: true, every: 2500,
    },

    /* ---------------------------------------------------------------- Repair */
    repair: {
      load: async () => (await ask('repair.status')) || {},
      main: d => section('', set('Quick check', 'Looks at every file of JStarx and at your settings. Takes a few seconds.', button('repair', 'shield', 'Check now', 'primary', 'data-v="quick"')) +
          (d.system ? set('Deep check', 'Also looks at every file of the system and downloads broken ones again. Takes a long time.', button('repair', 'wrench', 'Check deeply', '', 'data-v="deep"')) : '')) +
        section('Start over', set('Settings', 'Mat, rail, island and all the other choices.', sure('forget', 'restart', 'Reset settings')) +
          (d.with_system ? '' : set('JStarx', 'The desk and its apps become like they were on the card. Your files stay.', sure('repair', 'restart', 'Reset JStarx', 'data-v="factory"')))) +
        section('What JStarx does by itself', `<ul class="plain">${['Every time it starts, it checks its own files and replaces broken ones.', d.system && 'If there is no second copy on the card, it gets a new one from GitHub.',
          d.with_system ? 'If the desk of a new version keeps stopping, the version before comes back.' : 'If the desk stops three times in a row, it undoes the last update.',
          d.system && 'If a new version does not start, the last one that worked comes back.', d.system && 'If everything hangs, a watchdog restarts the Jetson.'].filter(Boolean).map(t => `<li>${t}</li>`).join('')}</ul>`),
      side(d) {
        const undone = d.undone ? ['The newest version did not work here, so the one before it is back'] : [];
        const good = undone.concat(d.fixed || [], d.settings_fixes || []).map(text => ({ ok: true, text })), bad = (d.problems || []).map(text => ({ ok: false, text }));
        const lines = bad.concat(good).slice(0, 9);
        return P.clipboard(d.time ? `Checked ${S.ago(d.time).toLowerCase()}` : 'Not checked yet', lines.length ? lines : ['The files of JStarx', 'Its services', 'Your settings'].map(text => ({ ok: d.time ? true : null, text }))) +
          (bad.length ? '<p>Press Check now to repair this. If it comes back, try the deep check.</p>' : '');
      },
      watch: true, every: 4000,
    },

    /* ---------------------------------------------------------------- You */
    you: {
      load: async () => { const [sys, z] = await Promise.all([ask('system.get'), ask('system.zones')]); return { sys: sys || {}, now: (z && z.now) || 'UTC', zones: (z && z.zones) || {} }; },
      main(d) {
        const [area, city] = zoneParts(d.now), areas = Object.keys(d.zones);
        return section('', set('Your name', 'JStarx says hello with it.', `<input class="field" id="uname" maxlength="24" value="${esc(get('user.name'))}" aria-label="Your name">${button('name', '', 'Save')}`) +
            set('Name of this computer', d.sys.hostname === d.sys.hostname_now ? 'How it is called in your network.' : `Counts from the next start. Until then it is still called ${esc(d.sys.hostname_now || '')}.`, `<input class="field mono" id="host" maxlength="40" value="${esc(d.sys.hostname || '')}" aria-label="Name of this computer">${button('host', '', 'Save')}`)) +
          section('Password', `<p class="muted">For logging in, and to allow changes to the system.</p><div class="row wrap" style="margin-top:.8rem"><input class="field" type="password" id="pw-old" placeholder="Now" autocomplete="current-password" aria-label="Password now" style="width:13rem">
            <input class="field" type="password" id="pw-new" placeholder="New, 4 letters or more" autocomplete="new-password" aria-label="New password" style="width:15rem">${button('password', 'lock', 'Change it')}</div>`) +
          section('Getting in', (d.sys.autologin == null ? '' : set('Start without a password', 'The desk appears right after the Jetson starts.', toggle('autologin', 'Start without a password', d.sys.autologin))) +
            set('Log in from another computer', `With SSH: <span class="mono">ssh ${esc(d.sys.user || '')}@${esc(d.sys.hostname_now || '')}.local</span>`, toggle('ssh', 'Log in from another computer', d.sys.ssh))) +
          section('Clock', setting('clock.h24', '24 hours', `Now it says ${S.time()}.`) +
            (areas.length ? set('Where you are', 'Sets the clock to your time.', `<select class="field" id="tz-area" style="width:9rem" aria-label="Part of the world">${area ? '' : '<option value="">Choose</option>'}${areas.map(a => `<option${a === area ? ' selected' : ''}>${a}</option>`).join('')}</select><select class="field" id="tz-city" aria-label="City"${area ? '' : ' disabled'}>${cities(d, area, city)}</select>`) : '')) +
          section('', '<p class="muted">JStarx sends nothing about you to anyone. By itself it only gets its updates and, once, the model of Spark (about 1.2 GB) from GitHub.</p>');
      },
      side: d => P.badge(get('user.name'), d.sys.user || 'you', d.sys.hostname || 'jstarx'),
    },

    /* ---------------------------------------------------------------- About */
    about: {
      load: async () => { const [i, st, plug, up] = await Promise.all([ask('system.info'), ask('system.stats'), ask('system.plugged'), ask('update.status')]); return { i: i || {}, st: st || {}, plug, cur: (up && up.current) || {} }; },
      main: ({ i, st, cur }) => `<section><div class="row" style="gap:1.6rem"><img src="${S.ctx.web}/icons/jstarx.svg" alt="" style="width:6.5rem"><div><h2 style="font-size:1.9rem">JStarx ${esc(cur.version || '')}</h2><p class="muted">${esc(cur.codename || '')}</p><p>Made by Storm, coded by Claude.</p></div></div></section>` +
        section('This computer', facts([['Model', esc(i.model)], ['Processor', i.cpu && `${esc(i.cpu)}, ${i.cores} ${i.cores === 1 ? 'core' : 'cores'}`], ['Memory', i.memory && S.bytes(i.memory)], ['Card', i.disk && S.bytes(i.disk)], ['Name', esc(i.hostname)], ['On for', `<span id="uptime">${S.duration(st.uptime)}</span>`]])) +
        section('What runs on it', facts([['System', esc(i.os)], ['Kernel', `<span class="mono">${esc(i.kernel)}</span>`], ['Kind', `<span class="mono">${esc(i.arch)}</span>`], ['Letters', 'Barlow and JetBrains Mono, free to use (SIL Open Font License)']])),
      side: ({ i, st }) => S.art.board(i.board, (st.cores || []).length) + '<p class="muted">Your board, right now: the yellow bars are the cores at work, the blue chips are the memory in use.</p>',
      after({ st, plug }) { S.art.boardLive($('.board', main), st, plug); },
      live: async () => { const st = await ask('system.stats'), b = $('.board', main); if (st && b) { S.art.boardLive(b, st); $('#uptime').textContent = S.duration(st.uptime); } }, every: 3000,
    },
  };

  /* ================================================================ parts that are filled in later */
  let near = '', joining = false, ticks = 0;   // near: the networks as they were drawn last
  const typing = () => joining || !!$('.net input:not([hidden])', main);
  /** quiet: only when it does not get in the way of somebody who is choosing with the keyboard */
  async function networks(rescan, quiet) {
    if (!$('#nets', main)) return;
    let html;
    try {
      let list = await S.call('net.wifi_list', { rescan });
      if (!list.length && !rescan) list = await S.call('net.wifi_list', { rescan: true });  // nothing known yet: really look
      html = nets(list);
    } catch (e) { html = `<div class="none"><b>JStarx could not look for networks.</b> ${esc(say(e.message))}</div>`; }
    const box = $('#nets', main); if (!box || typing() || (quiet && box.contains(document.activeElement))) return;
    if (html !== near || !$('.net', box)) box.innerHTML = html;
    near = html;
  }
  function nets(list) {
    return list.map(n => `<div class="net" data-ssid="${esc(n.ssid)}">${S.bars(n.signal)}<div class="grow"><b class="clip">${esc(n.ssid)}</b><span class="muted small">${n.secure ? 'Needs a password' : 'Open to everyone'}</span></div>${n.active ? '<span class="chip good">Connected</span>'
      : `${n.secure ? '<input class="field" type="password" placeholder="Password" aria-label="Password" hidden>' : ''}<button class="btn small" data-do="join">Connect</button>`}</div>`).join('') ||
      '<div class="none">No networks found. Move closer to the router, or use a network cable for now.</div>';
  }
  async function join(row) {
    const pw = $('input', row), b = $('button', row);
    if (pw && pw.hidden) { pw.hidden = false; pw.focus(); return; }
    b.disabled = true; b.textContent = 'Connecting'; joining = true;
    const r = await S.call('net.wifi_connect', { ssid: row.dataset.ssid, password: pw && pw.value ? pw.value : null }).catch(e => ({ ok: false, message: e.message }));
    joining = false;
    if (r.ok) { S.toast('Connected to ' + row.dataset.ssid); if (pw) pw.hidden = true; near = ''; if (page === 'wifi') show('wifi', true); return; }
    b.disabled = false; b.textContent = 'Connect'; if (pw) pw.select();
    S.toast(/secret|password|802-1x|psk/i.test(r.message || '') ? 'That password did not work. Try again.' : 'Could not connect. ' + say(String(r.message || '').slice(0, 120)));
  }
  function heat(st) {
    P.heatLive(main, st);
    const box = $('#temps', main), names = { 'CPU-therm': 'Processor', 'GPU-therm': 'Graphics', 'AO-therm': 'Always-on part', 'PLL-therm': 'Clock part', 'thermal-fan-est': 'For the fan' };
    if (box) box.innerHTML = facts((st.temps || []).map(t => [esc(names[t.name] || t.name), `${Math.round(t.c)} °C`]));
  }
  function memory(m) {
    const ram = m.ram || {}, z = m.zram || {}, sf = m.swapfile || {};
    P.memoryLive(main, ram.used || 0, ram.total || 0);
    const squeezed = z.ram_cost ? `, squeezed to ${S.bytes(z.ram_cost)}` : '';
    $('#where', main).innerHTML = meter('Memory', ram.used || 0, ram.total, ram.used > ram.total * .9 ? 'bad' : '') + (z.total ? meter('Squeezed', z.used || 0, z.total) : '') + (sf.total ? meter('On the card', sf.used || 0, sf.total) : '') +
      `<p class="muted" style="margin-top:.5rem">${z.total || sf.total ? `When the memory gets full, what is resting is squeezed first${squeezed}, and then moved to the card. Together there is room for ${S.bytes(m.usable)}.` : 'There is no place to move resting apps to on this computer.'}</p>`;
    const apps = m.apps || [], top = Math.max(1, ...apps.map(a => a.ram + a.swap));
    $('#users', main).innerHTML = apps.map(a => meter(esc(a.name), a.ram + a.swap, top)).join('') || '<p class="muted">Nothing yet.</p>';
  }
  const zoneParts = z => { const i = z.indexOf('/'); return i < 0 || z.startsWith('Etc/') ? ['', ''] : [z.slice(0, i), z.slice(i + 1)]; };
  const cities = (d, area, city) => { const list = d.zones[area] || []; return (list.includes(city) ? '' : '<option value="">Choose a city</option>') + list.map(c => `<option value="${esc(c)}"${c === city ? ' selected' : ''}>${esc(c.replace(/_/g, ' ').replace(/\//g, ', '))}</option>`).join(''); };

  /* ================================================================ switches, buttons and fields */
  const SWITCH = {
    wifi: on => call('net.wifi_radio', { on }).then(r => { setTimeout(() => page === 'wifi' && show('wifi', true), on ? 2500 : 300); return r; }),
    mute: on => call('audio.set', { muted: on }).then(r => { if (r) P.speakerLive(main, r.volume, r.muted); return r; }),
    ai: on => call('power.ai247', { on }, on ? 'AI jobs now run day and night' : 'AI jobs now follow your speed setting'),
    saver: on => call('memory.saver', { on }),
    auto: on => call('update.config', { auto: on }).then(r => { S.call('settings.get').then(S.applySettings); return r; }),
    autologin: on => call('system.set', { key: 'autologin', value: on }, on ? 'From the next start, no password is needed' : 'From the next start, JStarx asks for your password'),
    ssh: on => call('system.set', { key: 'ssh', value: on }),
    boot_screen: on => call('system.set', { key: 'boot_screen', value: on }, on ? 'The boot screen comes at the next start' : 'The next start shows no boot screen'),
    fast: async on => { if (!await change('spark.fast', on)) return null; if (last && last.model) call('spark.service', { action: 'restart' }, 'Spark starts again with the other copy'); return true; },
  };
  const val = id => $('#' + id, main).value.trim();
  const DO = {
    rescan: async () => { $('#nets', main).innerHTML = '<p class="muted">Looking for networks</p>'; await networks(true); },
    join: b => join(b.closest('.net')),
    board: () => call('shell.open', { panel: 'launchpad' }),
    trays: () => call('home.reset', {}, 'The trays are back'),
    cast: () => call('display.cast'),
    again: () => show(page),
    speed: async b => { if (await call('power.set', { profile: b.dataset.v })) await show('power', true); },
    fan: async b => { if (await call('power.fan', { mode: b.dataset.v })) await show('power', true); },
    free: async () => { const r = await call('memory.free'); if (r) { S.toast(r.freed > 1 << 20 ? `${S.bytes(r.freed)} more is free` : 'There was nothing left to clear'); await show('memory', true); } },
    clean: async () => { const r = await call('storage.clean'); if (r) { S.toast(r.freed > 1 << 20 ? `${S.bytes(r.freed)} more is free` : 'It was already clean'); await show('storage', true); } },
    'model-get': async () => { const url = val('model-url'); if (!await change('spark.model_url', url)) return; await call('spark.download', { url }, 'Downloading. The tape at the top tells you when Spark is ready.'); await show('spark', true); },
    'spark-look': async () => { await call('spark.download', {}, 'Found it. Spark gets ready now.'); await show('spark', true); },
    'model-file': async () => { if (!val('model-path')) { S.toast('Type where the file is first'); $('#model-path', main).focus(); return; } const r = await call('spark.import', { path: val('model-path') }); if (r) { const n = S.sparkNow(r); S.toast(n.id === 'file' || n.id === 'none' ? say(r.message) : 'Spark got its model', 5000); } await show('spark', true); },
    'spark-restart': async () => { await call('spark.service', { action: 'restart' }, 'Spark starts again'); await show('spark', true); },
    'spark-stop': async () => { await call('spark.service', { action: 'stop' }, 'Spark is resting'); await show('spark', true); },
    persona: async () => { if (await change('spark.personality', val('persona'))) S.toast('Saved'); },
    open: b => call('apps.launch', { id: b.dataset.app }),
    'up-look': async () => { await call('update.check'); await show('updates', true); },
    'up-get': async () => { await call('update.apply', {}, 'Installed'); await show('updates', true); },
    'up-undo': async () => { await call('update.rollback', {}, 'The version before is back'); await show('updates', true); },
    'sys-look': async () => { await call('update.system_check'); await show('updates', true); },
    'sys-get': async () => { await call('update.system_apply', {}, 'Installing. You can keep using the Jetson.'); await show('updates', true); },
    restart: () => call('session.action', { action: 'reboot' }, 'Restarting. The JStarx apps save your things first.'),
    branch: async () => { if (await call('update.config', { branch: val('branch') || 'main' }, 'Saved')) S.applySettings(await S.call('settings.get')); },
    repair: async b => { const r = await call('repair.run', { mode: b.dataset.v }); if (r) { S.toast((r.problems || []).length ? 'Something could not be repaired' : (r.fixed || []).length ? `Repaired: ${r.fixed.length}` : 'Everything is fine'); await show('repair', true); } },
    forget: async () => { const s = await call('settings.reset'); if (s) { S.applySettings(s); S.toast('Your settings are like new'); await show('repair', true); } },
    name: async () => { if (await change('user.name', val('uname') || 'Friend')) { S.toast('Hello ' + get('user.name')); $('.badge-name', main).textContent = get('user.name'); } },
    host: async () => { const r = await call('system.set', { key: 'hostname', value: val('host') }); if (r) { S.toast(`From the next start, this computer is called ${r.hostname}`); await show('you', true); } },
    password: async () => {
      const a = $('#pw-old', main), b = $('#pw-new', main);
      if (b.value.length < 4) { S.toast('The new password needs 4 letters or more'); b.focus(); return; }
      const r = await call('system.password', { old: a.value, new: b.value });
      if (r && r.changed) { a.value = b.value = ''; S.toast('Your password is changed'); }
    },
  };

  /** A button that is working says so, and cannot be pressed twice. */
  async function press(b) {
    if (b.dataset.sure && !b.dataset.asked) {
      const was = b.innerHTML; b.dataset.asked = '1'; b.classList.add('danger'); b.textContent = b.dataset.sure;
      setTimeout(() => { if (b.isConnected && !b.disabled) { b.innerHTML = was; b.classList.remove('danger'); delete b.dataset.asked; } }, 4000);
      return;
    }
    const plain = b.classList.contains('btn') && b.dataset.do !== 'join', was = b.innerHTML;
    const wait = plain ? setTimeout(() => { b.innerHTML = `<span class="spin">${S.icon('refresh')}</span>Working`; }, 250) : 0;
    if (plain) b.disabled = true;
    try { await DO[b.dataset.do](b); } finally {
      clearTimeout(wait);
      if (plain && b.isConnected) { b.disabled = false; b.innerHTML = was; b.classList.remove('danger'); delete b.dataset.asked; }
    }
  }
  main.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b || b.disabled) return;
    if (b.dataset.do) { press(b); return; }
    if (b.dataset.path) { const v = b.dataset.v; change(b.dataset.path, typeof get(b.dataset.path) === 'number' ? +v : v); return; }
    if (b.dataset.pin) {
      const pins = get('dock.pinned').slice(), i = pins.indexOf(b.dataset.pin);
      if (i >= 0) pins.splice(i, 1); else pins.push(b.dataset.pin);
      change('dock.pinned', pins); return;
    }
    if (b.dataset.switch) {
      const id = b.dataset.switch, on = b.getAttribute('aria-checked') !== 'true';
      b.setAttribute('aria-checked', on);
      const ok = id[0] === '=' ? await change(id.slice(1), on) : await SWITCH[id](on);
      if (!ok && b.isConnected) b.setAttribute('aria-checked', !on);
    }
  });
  main.addEventListener('keydown', e => {
    if (e.key !== 'Enter' || e.target.tagName !== 'INPUT') return;
    const near = e.target.closest('.net, .ctl, .row'), b = near && $('[data-do]', near); if (b && !b.disabled) press(b);
  });
  main.addEventListener('input', e => {
    const t = e.target;
    if (t.dataset.range) { t.nextElementSibling.textContent = WORDS[t.dataset.range](t.value); if (t.dataset.range === 'volume') P.speakerLive(main, +t.value, false); }
    else t.dataset.typed = '1';
  });
  main.addEventListener('change', async e => {
    const t = e.target;
    if (t.dataset.range === 'volume') { await call('audio.set', { volume: +t.value, muted: false }); const m = $('[data-switch="mute"]', main); if (m) m.setAttribute('aria-checked', false); }
    else if (t.dataset.range) change(t.dataset.range, +t.value);
    else if (t.dataset.save) change(t.dataset.save, t.value.trim());
    else if (t.dataset.mode) pictureSize(t);
    else if (t.dataset.scale) { if (await call('display.set', { name: t.dataset.scale, scale: +t.value })) show('screen', true); }
    else if (t.id === 'tz-area') { const c = $('#tz-city', main); c.innerHTML = cities(last, t.value, ''); c.disabled = !t.value; }
    else if (t.id === 'tz-city' && t.value) { const r = await call('system.set', { key: 'timezone', value: `${$('#tz-area', main).value}/${t.value}` }); if (r) { S.toast('The clock follows ' + t.value.split('/').pop().replace(/_/g, ' ')); await show('you', true); } }
  });

  /** A new picture size may not work on this screen: without an answer, the old one comes back. */
  async function pictureSize(select) {
    const name = select.dataset.mode, old = [...select.options].find(o => o.defaultSelected), mode = select.value;
    if (!old || old.value === mode) return;
    if (!await call('display.set', { name, mode })) { select.value = old.value; return; }
    let left = 15;
    const card = S.h(`<div class="over"><div class="card" role="dialog" aria-label="Keep this size?"><span class="tape">Picture size</span><h2>Can you read this?</h2><p class="muted" style="margin:.5rem 0 1.3rem">The old size comes back in <b class="num">${left}</b> seconds.</p><div class="row"><button class="btn primary" data-k="1">Keep ${esc(mode.replace('x', ' x '))}</button><button class="btn" data-k="">Go back</button></div></div></div>`);
    const end = async keep => { clearInterval(tick); card.remove(); if (!keep) await call('display.set', { name, mode: old.value }); show('screen', true); };
    const tick = setInterval(() => { left--; $('.num', card).textContent = left; if (left <= 0) end(false); }, 1000);
    card.addEventListener('click', e => { const b = e.target.closest('button'); if (b) end(!!b.dataset.k); });
    card.addEventListener('keydown', e => { if (e.key === 'Escape') end(false); });
    document.body.appendChild(card); $('.btn', card).focus();
  }

  /* ================================================================ showing a page */
  /** Somebody changed a setting (here, on the rail, or another window): switches and drawings follow. */
  function sync() {
    $$('[data-switch^="="]', main).forEach(b => b.setAttribute('aria-checked', !!get(b.dataset.switch.slice(1))));
    $$('[data-path]', main).forEach(b => b.classList.toggle('on', String(get(b.dataset.path)) === b.dataset.v));
    $$('[data-range]', main).forEach(r => { if (r.dataset.range === 'volume' || r.matches(':active')) return; r.value = get(r.dataset.range); S.fillSlider(r); r.nextElementSibling.textContent = WORDS[r.dataset.range](r.value); });
  }
  let before = '';
  S.on('settings', s => {
    const now = JSON.stringify(s), old = before ? JSON.parse(before) : s; if (now === before) return;
    before = now; sync();
    const a = s.appearance, b = old.appearance, path = a.bounce !== b.bounce ? 'appearance.bounce' : a.motion !== b.motion ? 'appearance.motion' : '';
    if (PAGES[page].sync && last !== null) PAGES[page].sync(path, last);
  });

  /** One setting that somebody looked for: marked, and where one can see it. */
  let wanted = '';
  function point(go) {
    const el = wanted && $$('.set b, .pick b, h2', main).find(x => x.textContent === wanted); if (!el) return;
    el.classList.add('hit'); if (go) el.scrollIntoView({ block: 'center' });
  }
  /** "rail", or "rail/Quiet" for one setting of it */
  function visit(where) {
    const at = String(where || '').indexOf('/'), id = at < 0 ? where : where.slice(0, at); if (!PAGES[id]) return false;
    wanted = at < 0 ? '' : where.slice(at + 1);
    if (id !== page || last === null) show(id); else { $$('.hit', main).forEach(x => x.classList.remove('hit')); point(true); tabs(); }
    return true;
  }
  async function show(id, keep) {
    const info = S.pages.find(p => p.id === id), p = PAGES[id], my = ++seq;
    clearInterval(timer);
    if (!keep) { page = id; last = null; tabs(); main.innerHTML = `<article class="page"><h1>${info.name}</h1></article>`; main.scrollTop = 0; S.send('window.title', { title: info.name }); }
    const d = p.load ? await p.load() : {};
    if (my !== seq) return;
    draw(id, d, keep);
    const tick = p.watch ? async () => {  // look for news
      const n = await p.load(); if (my !== seq || !n) return;
      if (JSON.stringify(n) !== JSON.stringify(last) && !main.contains(document.querySelector('.field:focus'))) draw(id, n, true);
    } : p.live;
    if (tick) timer = setInterval(() => { if (!document.hidden) tick(); }, p.every || 2000);
  }
  function draw(id, d, keep) {
    const p = PAGES[id], at = main.scrollTop, typed = {};
    if (keep) $$('.field[data-typed][id]', main).forEach(f => { typed[f.id] = f.value; });
    last = d;
    main.innerHTML = `<article class="page"><h1>${S.pages.find(x => x.id === id).name}</h1><div>${p.main(d)}</div><aside class="side">${p.side(d)}</aside></article>`;
    Object.keys(typed).forEach(k => { const f = $('#' + k, main); if (f) { f.value = typed[k]; f.dataset.typed = '1'; } });
    S.fillSliders(main); main.scrollTop = keep ? at : 0; point(!keep);
    if (p.after) p.after(d);
  }

  /* ================================================================ the index, and finding a page */
  function tabs() {
    const q = $('#search').value.trim(), list = q ? S.findPages(q) : S.pages.map(p => ({ page: p, set: '' }));
    $('#nav').innerHTML = list.map(({ page: p, set }) => `<button data-page="${p.id}" data-where="${esc(p.id + (set ? '/' + set : ''))}" class="${p.id === page ? 'on' : ''}"${p.id === page ? ' aria-current="page"' : ''}>${S.icon(p.icon)}<span>${p.name}${set ? `<small>${esc(set)}</small>` : ''}</span></button>`).join('') || '<p class="muted" style="padding-right:1.2rem">Nothing found. Try another word.</p>';
  }
  $('#nav').addEventListener('click', e => { const b = e.target.closest('[data-page]'); if (b && (b.dataset.page !== page || b.dataset.where !== page)) visit(b.dataset.where); });
  $('#nav').addEventListener('keydown', e => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault(); const to = e.target[e.key === 'ArrowDown' ? 'nextElementSibling' : 'previousElementSibling'];
    if (to && to.dataset.page) { visit(to.dataset.where); $(`[data-page="${page}"]`).focus(); }
  });
  $('#search').addEventListener('input', tabs);
  $('#search').addEventListener('keydown', e => {
    if (e.key === 'Enter') { const b = $('#nav [data-page]'); if (b) visit(b.dataset.where); }
    if (e.key === 'Escape') { e.target.value = ''; tabs(); }
  });

  S.on('open-page', visit);
  S.on('screen', () => { if (page === 'screen' && !$('.over')) show('screen', true); });  // another size, or another monitor
  before = JSON.stringify(S.settings);
  if (!visit(S.ctx.page)) show('wifi');
})();
