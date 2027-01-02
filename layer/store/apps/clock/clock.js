/* Star Clock: clocks on the wall, a stopwatch and a timer. The timer itself lives in the system (starx/timer.py), so
   the island shows it and tells when it is over, even when this window is closed. */
(function () {
  'use strict';
  const S = window.StarX, { $, $$, esc } = S, page = $('#page');
  const TABS = [['world', 'World', 'globe'], ['stopwatch', 'Stopwatch', 'stopwatch'], ['timer', 'Timer', 'hourglass']];
  const two = n => String(n).padStart(2, '0'), fail = e => S.toast(e.message);
  let tab = '', now = () => performance.now() / 1000;      // seconds since the Jetson started, see uptime below

  /* ------------------------------------------------------------------ the world */
  const RIM = ['#ffc52e', '#d6402b', '#2f6fd6', '#41c26b'];
  // big cities that share their clock with the city the time zone is named after
  const ALSO = { 'America/Los_Angeles': 'San Francisco,Seattle,San Diego,Las Vegas,Portland', 'America/New_York': 'Boston,Washington,Miami,Atlanta,Philadelphia,Orlando', 'America/Chicago': 'Houston,Dallas,Austin,New Orleans', 'America/Denver': 'Salt Lake City', 'America/Toronto': 'Montreal,Ottawa', 'America/Edmonton': 'Calgary', 'America/Sao_Paulo': 'Rio de Janeiro', 'America/Mexico_City': 'Guadalajara',
    'Europe/London': 'Manchester,Liverpool,Edinburgh', 'Europe/Paris': 'Marseille,Lyon', 'Europe/Berlin': 'Munich,Hamburg,Frankfurt,Cologne', 'Europe/Amsterdam': 'Rotterdam,The Hague,Utrecht,Eindhoven', 'Europe/Brussels': 'Antwerp,Ghent', 'Europe/Madrid': 'Barcelona', 'Europe/Rome': 'Milan,Venice,Naples', 'Europe/Zurich': 'Geneva', 'Europe/Warsaw': 'Krakow', 'Europe/Istanbul': 'Ankara',
    'Asia/Shanghai': 'Beijing,Shenzhen,Guangzhou', 'Asia/Tokyo': 'Osaka,Kyoto', 'Asia/Kolkata': 'Delhi,Mumbai,Bangalore', 'Asia/Dubai': 'Abu Dhabi', 'Asia/Seoul': 'Busan', 'Africa/Johannesburg': 'Cape Town', 'Australia/Sydney': 'Canberra', 'Pacific/Auckland': 'Wellington' };
  const FIRST = ['America/New_York', 'America/Los_Angeles', 'Europe/London', 'Europe/Paris', 'Asia/Tokyo', 'Asia/Dubai', 'Australia/Sydney', 'America/Sao_Paulo', 'Africa/Nairobi', 'Asia/Kolkata'];
  let wall = [], places = [], here = '', minute = null;
  const city = zone => zone.split('/').pop().replace(/_/g, ' ');
  const makers = {};
  /** The wall clock in a zone: its hours and minutes, and how many minutes it is ahead of here. */
  function look(zone, d) {
    const f = makers[zone] || (makers[zone] = new Intl.DateTimeFormat('en-US', { timeZone: zone, year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', hour12: false }));
    const p = {}; f.formatToParts(d).forEach(x => { p[x.type] = +x.value; }); const h = p.hour % 24;
    const there = Date.UTC(p.year, p.month - 1, p.day, h, p.minute), mine = Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes());
    return { h, m: p.minute, ahead: Math.round((there - mine) / 60000), day: Math.round((Date.UTC(p.year, p.month - 1, p.day) - Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())) / 864e5) };
  }
  const clockText = (h, m) => { const d = new Date(2024, 0, 1, h, m); return S.time(d); };
  function apart(t) {
    const a = Math.abs(t.ahead), h = Math.floor(a / 60), m = a % 60, say = [h && `${h} hour${h > 1 ? 's' : ''}`, m && `${m} minutes`].filter(Boolean).join(' ');
    return `${say ? `${say} ${t.ahead > 0 ? 'ahead' : 'behind'}` : 'The same time'}${t.day ? t.day > 0 ? ', tomorrow' : ', yesterday' : ''}`;
  }
  function face(i, seconds) {
    const ticks = Array.from({ length: 12 }, (_, k) => `<path d="M60 ${k % 3 ? 15 : 13}V${k % 3 ? 20 : 23}" transform="rotate(${k * 30} 60 60)" stroke-width="${k % 3 ? 2.5 : 4}"/>`).join('');
    return `<svg viewBox="0 0 120 120"><path d="M60 -6v12" stroke="#14181a" stroke-width="5"/><circle cx="60" cy="60" r="56" fill="${RIM[i % 4]}" stroke="#14181a" stroke-width="3"/><circle class="in" cx="60" cy="60" r="47" stroke="#14181a" stroke-width="3"/>
      <g class="ticks">${ticks}</g><path class="hh" d="M60 65V36" stroke-width="6" stroke-linecap="round"/><path class="mm" d="M60 67V23" stroke-width="4" stroke-linecap="round"/>${seconds ? '<path class="ss" d="M60 70V20" stroke="#d6402b" stroke-width="2"/>' : ''}<circle cx="60" cy="60" r="3.500" fill="#d6402b"/></svg>`;
  }
  function world() {
    const all = [{ zone: '', name: 'Here' }].concat(wall);
    page.innerHTML = `<h1>World</h1><div class="wall peg">${all.map((c, i) => `<figure data-i="${i}">${face(i, !i)}<span class="tag">${esc(i ? c.name : here ? city(here) + ' (here)' : 'Here')}</span><div class="plate num"><b></b><span></span></div>${i ? `<button class="off" data-off="${i - 1}" title="Take it off the wall" aria-label="Take ${esc(c.name)} off the wall">${S.icon('close')}</button>` : ''}</figure>`).join('')}
      <button class="free" id="hang">${S.icon('plus')}Hang up a clock</button></div>`;
    turn();
  }
  function turn() {   // every second for the hand of the clock here, the others only when a minute is over
    if (tab !== 'world') return; const d = new Date(), all = [{ zone: '' }].concat(wall), same = minute === d.getMinutes() + '/' + wall.length; minute = d.getMinutes() + '/' + wall.length;
    $$('.wall figure').forEach((f, i) => {
      const s = $('.ss', f); if (s) s.setAttribute('transform', `rotate(${d.getSeconds() * 6} 60 60)`);
      if (same && $('.plate b', f).textContent) return;
      const t = i ? look(all[i].zone, d) : { h: d.getHours(), m: d.getMinutes() }, night = t.h < 7 || t.h >= 19, line = night ? '#fbfbf7' : '#14181a';
      $('.in', f).setAttribute('fill', night ? '#262d30' : '#fbfbf7'); $('.ticks', f).setAttribute('stroke', line);
      $('.hh', f).setAttribute('stroke', line); $('.mm', f).setAttribute('stroke', line);
      $('.hh', f).setAttribute('transform', `rotate(${t.h % 12 * 30 + t.m / 2} 60 60)`); $('.mm', f).setAttribute('transform', `rotate(${t.m * 6} 60 60)`);
      $('.plate b', f).textContent = clockText(t.h, t.m); $('.plate span', f).textContent = i ? apart(t) : S.date(d);
    });
  }
  const keepWall = () => S.call('appdata.set', { key: 'wall', value: wall }).catch(fail);
  function search() {
    const q = $('#q').value.trim().toLowerCase(), d = new Date();
    const hits = (q ? places.filter(c => c.name.toLowerCase().includes(q) || c.land.toLowerCase().includes(q)).sort((a, b) => b.name.toLowerCase().startsWith(q) - a.name.toLowerCase().startsWith(q) || a.name.localeCompare(b.name)) : FIRST.map(z => places.find(c => c.zone === z)).filter(Boolean)).slice(0, 40);
    $('#cities').innerHTML = hits.map((c, i) => { let t; try { t = look(c.zone, d); } catch (e) { return ''; } return `<button data-city="${places.indexOf(c)}" class="${q && !i ? 'on' : ''}"><span>${esc(c.name)}<span class="muted"> ${esc(c.land)}</span></span><span class="num">${clockText(t.h, t.m)}</span></button>`; }).join('') || `<p class="muted" style="padding:.8rem .9rem">No city is called that. Try a bigger city nearby.</p>`;
  }
  function hang(c) { $('#over').hidden = true; if (wall.some(w => w.zone === c.zone && w.name === c.name)) { S.toast(`${c.name} is on the wall already`); return; } wall.push({ zone: c.zone, name: c.name }); keepWall(); world(); S.swing($$('.wall figure').pop()); }

  /* ------------------------------------------------------------------ the stopwatch */
  let watch = { on: false, start: 0, before: 0, laps: [] }, hand = null;
  const ran = () => watch.before + (watch.on ? now() - watch.start : 0);
  const split = s => { const c = Math.floor(s * 100 + 1e-6), h = Math.floor(c / 360000); return [`${h ? h + ':' : ''}${h ? two(Math.floor(c / 6000) % 60) : Math.floor(c / 6000)}:${two(Math.floor(c / 100) % 60)}`, '.' + two(c % 100)]; };
  const keepWatch = () => S.call('appdata.set', { key: 'watch', value: watch }).catch(fail);
  function stopwatch() {
    page.innerHTML = `<h1>Stopwatch</h1><div class="both"><div><div class="lcd" id="ran"><span></span><small></small></div><div class="keysrow"><button class="btn primary" id="go"></button><button class="btn" id="lap"></button></div></div><div id="laps"></div></div>`; drawWatch(); run();
  }
  /** While it runs, tenths are enough: nobody can read hundredths, and every change of the big digits is work. */
  function drawRan() {
    const [a, b] = split(ran()), el = $('#ran'); if (!el) return; const big = el.firstChild, small = el.lastChild, rest = watch.on ? b.slice(0, 2) : b;
    if (big.textContent !== a) big.textContent = a; if (small.textContent !== rest) small.textContent = rest;
  }
  function drawWatch() {
    if (tab !== 'stopwatch') return; drawRan();
    $('#go').innerHTML = watch.on ? S.icon('pause') + 'Stop' : S.icon('play') + (ran() ? 'Go on' : 'Start'); $('#lap').textContent = watch.on ? 'Lap' : 'Back to zero'; $('#lap').disabled = !watch.on && !ran();
    const laps = watch.laps.map((t, i) => t - (i ? watch.laps[i - 1] : 0)), best = laps.length > 1 ? laps.indexOf(Math.min(...laps)) : -1;
    $('#laps').innerHTML = laps.length ? `<table class="laps"><thead><tr><th>Lap</th><th>Took</th><th>In all</th><th></th></tr></thead><tbody>${laps.map((t, i) => `<tr class="${i === best ? 'best' : ''}"><td>${i + 1}</td><td class="t">${split(t).join('')}</td><td class="t">${split(watch.laps[i]).join('')}</td><td>${i === best ? 'The best lap' : ''}</td></tr>`).reverse().join('')}</tbody></table>` : `<p class="muted" style="max-width:20rem">Space starts and stops. Press L when a lap is over.</p>`;
  }
  function run() { clearInterval(hand); hand = null; if (tab === 'stopwatch' && watch.on) hand = setInterval(() => { if (!document.hidden) drawRan(); }, 100); }
  function startStop() { if (watch.on) { watch.before = ran(); watch.on = false; } else { watch.start = now(); watch.on = true; } keepWatch(); drawWatch(); run(); }
  function lap() { if (watch.on) { if (watch.laps.length < 500) watch.laps.push(ran()); } else watch = { on: false, start: 0, before: 0, laps: [] }; keepWatch(); drawWatch(); run(); }

  /* ------------------------------------------------------------------ the timer */
  let T = { state: 'off', left: 0, total: 0, label: '' }, ends = 0, set = 300, label = '', beat = null, again = null;
  const left = () => T.state === 'running' ? Math.max(0, ends - now()) : T.left, busy = () => T.state === 'running' || T.state === 'paused';
  const long = s => { s = Math.ceil(s - .02); return s >= 3600 ? `${Math.floor(s / 3600)}:${two(Math.floor(s % 3600 / 60))}:${two(s % 60)}` : `${Math.floor(s / 60)}:${two(s % 60)}`; };
  function heard(t) { T = t; ends = now() + t.left; }
  const put = (state, secs, total) => S.call('timer.set', { state, left: secs, total, label }).then(t => { heard(t); timer(); }).catch(fail);
  function dial(s) {   // one round is an hour; the red slice is the time that is left
    const a = Math.min(359.99, s / 10), r = 106, x = 150 - Math.sin(a * Math.PI / 180) * r, y = 150 - Math.cos(a * Math.PI / 180) * r;
    return a > 0 ? `M150 150V${150 - r}A${r} ${r} 0 ${a > 180 ? 1 : 0} 0 ${x.toFixed(2)} ${y.toFixed(2)}z` : '';
  }
  function timer() {
    clearTimeout(beat); clearInterval(again); if (tab !== 'timer') return;
    const ticks = Array.from({ length: 60 }, (_, k) => `<path d="M150 ${k % 5 ? 32 : 27}V40" transform="rotate(${-k * 6} 150 150)" stroke-width="${k % 5 ? 2 : 4}"/>`).join(''), nums = Array.from({ length: 12 }, (_, k) => { const a = -k * Math.PI / 6; return `<text x="${150 + Math.sin(a) * 133}" y="${150 - Math.cos(a) * 133 + 7}">${k * 5}</text>`; }).join('');
    const controls = T.state === 'over' ? `<h2>Time is up</h2><p class="muted" style="margin:.4rem 0 1.4rem">${esc(T.label || `The timer of ${long(T.total)} is over.`)}</p><div class="keysrow"><button class="btn primary" data-do="again">${S.icon('restart')}Once more</button><button class="btn" data-do="stop">Done</button></div>`
      : busy() ? `<div id="left"></div><p id="for">${esc(T.label || '')}</p><div class="keysrow"><button class="btn primary" data-do="hold">${T.state === 'running' ? S.icon('pause') + 'Pause' : S.icon('play') + 'Go on'}</button><button class="btn" data-do="more">${S.icon('plus')}One minute</button><button class="btn" data-do="stop">Stop</button></div><p class="muted" style="margin-top:1.8rem">It also runs at the top of the screen. You can close this window.</p>`
        : `<h2>How long?</h2><div class="quick">${[1, 3, 5, 10, 15, 25].map(m => `<button class="btn" data-min="${m}">${m} min</button>`).join('')}</div>
          <div class="spinbox">${[['h', 'hours'], ['m', 'minutes'], ['s', 'seconds']].map(([k, n]) => `<label><input id="in-${k}" inputmode="numeric" maxlength="2" aria-label="${n}">${n}</label>`).join('')}</div>
          <h2>What is it for?</h2><input class="field" id="what" maxlength="60" placeholder="Pizza"><div class="keysrow" style="margin-top:.4rem"><button class="btn primary" data-do="start">${S.icon('play')}Start</button></div>`;
    page.innerHTML = `<h1>Timer</h1><div class="two"><svg id="dial" viewBox="0 0 300 300" class="${busy() ? 'busy' : ''}" role="img" aria-label="Dial of one hour"><rect x="2" y="2" width="296" height="296" fill="var(--yellow)" stroke="#14181a" stroke-width="3"/><circle cx="150" cy="150" r="145" fill="#fbfbf7" stroke="#14181a" stroke-width="3"/>
      <g stroke="#14181a">${ticks}</g><g style="font:600 20px var(--sans);text-anchor:middle;fill:#14181a">${nums}</g><path id="slice" fill="#d6402b" stroke="#14181a" stroke-width="3" stroke-linejoin="round"/><circle cx="150" cy="150" r="15" fill="#14181a"/><path id="knob" d="M150 150V${150 - 62}" stroke="#14181a" stroke-width="9" stroke-linecap="round"/></svg><div>${controls}</div></div>`;
    if (!busy() && T.state !== 'over') { $('#what').value = label; inputs(); } tickTimer();
    if (T.state === 'over') again = setInterval(async () => { const t = await S.call('timer.get').catch(() => T); if (t.state !== 'over') { heard(t); timer(); } }, 1500);   // somebody may press "Once more" on the island
  }
  const inputs = () => { $('#in-h').value = Math.floor(set / 3600); $('#in-m').value = two(Math.floor(set % 3600 / 60)); $('#in-s').value = two(set % 60); };
  function drawDial(s) { $('#slice').setAttribute('d', dial(s)); $('#knob').setAttribute('transform', `rotate(${-Math.min(360, s / 10)} 150 150)`); }
  function tickTimer() {
    clearTimeout(beat); if (tab !== 'timer') return; const s = busy() ? left() : T.state === 'over' ? 0 : set; drawDial(s);
    if (!busy()) return; $('#left').textContent = long(s);
    if (T.state !== 'running') return;
    beat = setTimeout(s > 0 ? tickTimer : async () => { heard(await S.call('timer.get').catch(() => T)); timer(); }, s > 0 ? (s - .02) % 1 * 1000 + 25 : 400);
  }
  const from = e => { const r = $('#dial').getBoundingClientRect(), a = Math.atan2(-(e.clientX - r.left - r.width / 2), -(e.clientY - r.top - r.height / 2)) * 30 / Math.PI; return Math.max(1, Math.round((a + 60) % 60) || 60) * 60; };

  /* ------------------------------------------------------------------ pages, clicks and keys */
  function go(to) {
    tab = TABS.some(t => t[0] === to) ? to : 'world'; minute = null; clearTimeout(beat); clearInterval(again); clearInterval(hand); hand = null;
    $('#tabs').innerHTML = TABS.map(([id, name, icon]) => `<button data-tab="${id}" class="${id === tab ? 'on' : ''}">${S.icon(icon)}${name}</button>`).join('');
    ({ world, stopwatch, timer })[tab](); page.scrollTop = 0; S.call('appdata.set', { key: 'tab', value: tab }).catch(() => {});
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
    if (d.tab) go(d.tab); else if (b.id === 'hang') { $('#over').hidden = false; $('#q').value = ''; search(); $('#q').focus(); } else if (b.id === 'enough') $('#over').hidden = true;
    else if (d.city) hang(places[d.city]); else if (d.off) { const [gone] = wall.splice(+d.off, 1); keepWall(); world(); S.toast(`${gone.name} is off the wall`); }
    else if (b.id === 'go') { b.blur(); startStop(); } else if (b.id === 'lap') { b.blur(); lap(); }
    else if (d.min) { set = d.min * 60; inputs(); drawDial(set); }
    else if (d.do === 'start') begin(); else if (d.do === 'hold') put(T.state === 'running' ? 'paused' : 'running', left(), T.total); else if (d.do === 'more') { label = T.label; put(T.state, left() + 60, T.total + 60); } else if (d.do === 'stop') put('off', 0, 0); else if (d.do === 'again') { label = T.label; put('running', T.total, T.total); }
  });
  function begin() {
    label = $('#what').value.trim(); if (!set) { S.toast('Choose how long first'); return; }
    S.call('appdata.set', { key: 'last', value: { set, label } }).catch(() => {}); put('running', set, set);
  }
  $('#over').addEventListener('pointerdown', e => { if (e.target.id === 'over') $('#over').hidden = true; });
  $('#q').addEventListener('input', search);
  page.addEventListener('input', e => {
    if (!/^in-/.test(e.target.id)) return; const n = k => Math.max(0, parseInt($('#in-' + k).value, 10) || 0);
    set = Math.min(86399, n('h') * 3600 + n('m') * 60 + n('s')); drawDial(set);
  });
  page.addEventListener('focusin', e => { if (/^in-/.test(e.target.id)) e.target.select(); });
  page.addEventListener('focusout', e => { if (/^in-/.test(e.target.id)) setTimeout(() => { if ($('#in-h')) inputs(); }, 0); });   // 90 seconds becomes 1 minute and 30 seconds
  page.addEventListener('pointerdown', e => { const s = e.target.closest('#dial'); if (!s || busy() || T.state === 'over') return; const move = v => { set = from(v); inputs(); drawDial(set); }; move(e); const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); }; window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); });
  document.addEventListener('keydown', e => {
    if (!$('#over').hidden) { if (e.key === 'Escape') $('#over').hidden = true; else if (e.key === 'Enter' && $('#cities .on')) $('#cities .on').click(); return; }
    const typing = /INPUT/.test(e.target.tagName); if (e.ctrlKey || e.altKey || e.metaKey) return;
    if (tab === 'stopwatch' && e.code === 'Space') { e.preventDefault(); if (!e.repeat) startStop(); } else if (tab === 'stopwatch' && e.key.toLowerCase() === 'l' && watch.on && !e.repeat) lap();
    else if (tab === 'timer' && e.key === 'Enter' && typing && $('[data-do="start"]')) begin(); else if (tab === 'timer' && e.code === 'Space' && !typing && !e.target.closest('button') && busy()) { e.preventDefault(); $('[data-do="hold"]').click(); }
  });
  const sync = async () => { const t = await S.call('timer.get').catch(() => null); if (!t) return; const other = t.state !== T.state || Math.abs(t.left - left()) > 1.5; heard(t); if (other && tab === 'timer' && !(t.state === 'off' && $('#what'))) timer(); };
  window.addEventListener('focus', sync); document.addEventListener('visibilitychange', () => { if (!document.hidden) { sync(); minute = null; turn(); tickTimer(); } });
  S.on('open-page', p => go(p)); S.on('settings', () => { if (tab === 'world') { minute = null; turn(); } });

  (async function () {
    const [kept, t, z] = await Promise.all([S.call('appdata.get').catch(() => ({})), S.call('timer.get').catch(() => T), S.call('system.zones').catch(() => ({}))]);
    const p0 = performance.now(), up = t.uptime || p0 / 1000; now = () => up + (performance.now() - p0) / 1000; heard(t); here = z.now && z.now.includes('/') ? z.now : '';
    let lands = null; try { lands = new Intl.DisplayNames(undefined, { type: 'region' }); } catch (e) { }
    for (const [zone, code] of Object.entries(z.countries || {})) { const land = lands ? lands.of(code) : zone.split('/')[0]; for (const name of [city(zone)].concat((ALSO[zone] || '').split(',').filter(Boolean))) places.push({ zone, name, land }); }
    const ok = c => { try { look(c.zone, new Date()); return true; } catch (e) { return false; } };
    wall = (Array.isArray(kept.wall) ? kept.wall : FIRST.slice(0, 6).filter(zn => zn !== here).slice(0, 4).map(zn => ({ zone: zn, name: city(zn) }))).filter(c => c && c.zone && c.name && ok(c));
    if (kept.watch && Array.isArray(kept.watch.laps)) { watch = kept.watch; if (watch.on && watch.start > now()) watch = { on: false, start: 0, before: 0, laps: [] }; }   // the Jetson was off in between
    if (kept.last) { set = Math.min(86399, kept.last.set || 300); label = kept.last.label || ''; }
    go(S.ctx.page || kept.tab); setInterval(() => { if (!document.hidden) turn(); }, 1000); document.body.dataset.ready = '1';
  })();
})();
