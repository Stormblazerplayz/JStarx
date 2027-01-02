/* AI Center: the test bench. Jobs are run by the StarAI service, so they go on when this window is closed. */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$, esc = S.esc;
  let st = { jobs: [] }, kits = [], offline = '', address = '', drawn = '';
  const LAMP = { running: 'good', queued: 'accent', waiting: 'accent', paused: 'warn', failed: 'bad', finished: 'good', stopped: '' };
  const WORD = { running: 'Running', queued: 'Starting', waiting: 'Waiting for the night', paused: 'Paused', failed: 'Stopped with an error', finished: 'Done', stopped: 'Stopped' };
  const KIND = { train: ['Training', 'chip'], serve: ['Model', 'sparkle'], script: ['Program', 'terminal'] };
  // what systemd calls the end of a job, in plain words
  const WHY = { 'exit-code': 'The program ended with an error', signal: 'The program was ended by the system', 'core-dump': 'The program crashed', 'oom-kill': 'It needed more memory than there is', timeout: 'It took too long to start', 'start-limit-hit': 'It kept stopping, so it was not started again' };
  const say = e => { const t = String(e.message || e); return t[0].toUpperCase() + t.slice(1); };

  /* ---------------------------------------------------------------- the three instruments */
  const SWEEP = 240, angle = part => -SWEEP / 2 + SWEEP * Math.max(0, Math.min(1, part));
  const at = (part, r) => { const a = (angle(part) - 90) * Math.PI / 180; return [(120 + r * Math.cos(a)).toFixed(1), (122 + r * Math.sin(a)).toFixed(1)]; };
  const arc = (from, to, r, colour) => { const [x1, y1] = at(from, r), [x2, y2] = at(to, r); return `<path d="M${x1} ${y1}A${r} ${r} 0 ${(to - from) * SWEEP > 180 ? 1 : 0} 1 ${x2} ${y2}" fill="none" stroke="${colour}" stroke-width="9"/>`; };
  /** name, numbers on the dial, coloured parts [from, to, colour] (0 to 1) */
  function gauge(el, name, numbers, parts, mark) {
    const ticks = Array.from({ length: 41 }, (_, i) => { const big = i % 4 === 0, [a, b] = at(i / 40, 86), [c, d] = at(i / 40, big ? 74 : 80); return `<path d="M${a} ${b}L${c} ${d}" stroke="#14181a" stroke-width="${big ? 3 : 1.5}"/>`; }).join('');
    const words = numbers.map((n, i) => { const [x, y] = at(i / (numbers.length - 1), 58); return `<text x="${x}" y="${+y + 5}">${n}</text>`; }).join('');
    el.innerHTML = `<svg viewBox="0 0 240 232" role="img" aria-label="${name}"><circle cx="120" cy="122" r="108" fill="#14181a"/><circle cx="120" cy="122" r="100" fill="#fbfbf7" stroke="#9aa6a8" stroke-width="3"/>${parts.map(p => arc(p[0], p[1], 90, p[2])).join('')}${ticks}${words}
      ${mark ? '<path class="mark" d="M112 14h16l-8 17z" fill="#d6402b" stroke="#14181a" stroke-width="2.5"/>' : ''}<g class="needle"><path d="M116.5 138L118.6 46h2.8L123.5 138z" fill="#d6402b" stroke="#14181a" stroke-width="2"/></g><circle cx="120" cy="122" r="10" fill="#14181a"/>
      <rect x="80" y="158" width="80" height="34" fill="#dfe6d6" stroke="#14181a" stroke-width="2.5"/><text class="big" x="120" y="184"></text></svg><b>${name}</b>`;
  }
  function point(el, part, text) { $('.needle', el).style.transform = `rotate(${angle(part == null ? 0 : part)}deg)`; $('.big', el).textContent = text; }
  const heatPart = c => (c - 20) / 80;
  gauge($('#g-heat'), 'Heat', [20, 40, 60, 80, 100], [[heatPart(20), heatPart(60), '#41c26b'], [heatPart(60), heatPart(75), '#ffc52e'], [heatPart(75), 1, '#d6402b']], true);
  gauge($('#g-cpu'), 'Processor', [0, 25, 50, 75, 100], [[0, 1, '#9aa6a8']]);
  let memTop = 0;
  function instruments(s) {
    const temp = s.temp != null ? s.temp : st.temp, m = s.memory || {};
    if (m.total && !memTop) { memTop = Math.max(1, Math.round(m.total / 2 ** 30)); gauge($('#g-mem'), 'Memory', [0, .25, .5, .75, 1].map(p => +(memTop * p).toFixed(1)), [[0, .5, '#41c26b'], [.5, .85, '#ffc52e'], [.85, 1, '#d6402b']]); }
    point($('#g-heat'), temp == null ? 0 : heatPart(temp), temp == null ? '–' : Math.round(temp) + ' °C');
    point($('#g-cpu'), (s.cpu || 0) / 100, s.cpu == null ? '–' : Math.round(s.cpu) + '%');
    if (memTop) point($('#g-mem'), m.used / 2 ** 30 / memTop, (m.used / 2 ** 30).toFixed(1) + ' GB');
  }
  function limit(v) { $('#tl-v').textContent = v + ' °C'; const m = $('#g-heat .mark'); m.style.transformOrigin = '120px 122px'; m.style.transform = `rotate(${angle(heatPart(v))}deg)`; }

  /* ---------------------------------------------------------------- the tickets */
  function story(j) {
    const out = [];
    if (j.state === 'queued') { if (!j.message) out.push('It starts in a moment.'); }
    else if (j.state === 'waiting') out.push('It works from 10 in the evening to 7 in the morning.');
    else if (j.runtime) out.push(`${j.state === 'running' ? 'Running for' : 'Ran for'} ${S.duration(j.runtime)}.`); else out.push('Has not run yet.');
    if (j.restarts) out.push(`Started again ${j.restarts === 1 ? 'once' : j.restarts + ' times'}.`);
    if (j.schedule === 'night' && j.state !== 'waiting') out.push('Only works at night.');
    if (j.message && j.state !== 'waiting') out.push(say(WHY[j.message] || j.message).replace(/[.\s]*$/, '.'));
    if (j.kind === 'serve' && j.state === 'running') out.push(`Programs in your network find it at ${address || 'this Jetson'}:8091.`);
    return esc(out.join(' '));
  }
  const b = (a, icon, text) => `<button class="btn small" data-a="${a}">${S.icon(icon)}${text}</button>`;
  function ticket(j) {
    const [kind, icon] = KIND[j.kind] || KIND.script, pct = Math.round(Math.max(0, Math.min(100, j.progress || 0)));
    return `<article class="job" data-id="${esc(j.id)}" data-kind="${esc(j.kind)}"><div class="stub">${S.icon(icon)}${kind}</div><div class="what">
      <div class="row"><h3 class="grow clip">${esc(j.name)}</h3><span class="chip ${LAMP[j.state] || ''}">${WORD[j.state] || esc(j.state)}</span></div><p class="muted">${story(j)}</p>
      ${j.kind === 'serve' || (!pct && j.kind === 'script') ? '' : `<div class="tape-measure" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><i style="width:${pct}%"></i><span></span><b>${pct}%</b></div>`}
      <div class="row wrap">${j.state === 'running' ? b('pause', 'pause', 'Pause') : ''}${j.state === 'paused' ? b('resume', 'play', 'Go on') : ['stopped', 'failed', 'finished'].includes(j.state) ? b('resume', 'play', 'Run again') : ''}
        ${['running', 'paused', 'queued', 'waiting'].includes(j.state) ? b('stop', 'stop', 'Stop') : ''}${b('log', 'terminal', 'What it says')}<button class="btn small" data-a="delete">${S.icon('trash')}Throw away</button></div></div></article>`;
  }
  function jobs() {
    const list = st.jobs || [], busy = list.filter(j => j.state === 'running').length;
    const html = offline ? '<div class="none"><b>The AI service is not running,</b> so no job can start. Restart the Jetson, or open Settings and choose Repair.</div>'
      : list.slice().reverse().map(ticket).join('') || '<div class="none"><b>The bench is empty.</b><br>Take a kit from Start something new. A job goes on when you close this window, and it comes back after a restart or a power cut.</div>';
    $('#jobs-title').textContent = busy ? `Jobs, ${busy} running` : 'Jobs';
    if (html !== drawn && !$('#jobs [data-asked]')) { drawn = html; $('#jobs').innerHTML = html; }
  }

  /* ---------------------------------------------------------------- keeping it fresh, only while somebody looks */
  async function refresh() {
    const [ai, stats] = await Promise.all([S.call('ai.status').catch(e => ({ offline: e.message })), S.call('system.stats').catch(() => ({}))]);
    offline = ai.offline || ''; st = offline ? { jobs: [] } : ai;
    instruments(stats); jobs();
    const tl = $('#tl'); if (!tl.matches(':active') && ai.thermal_limit && +tl.value !== ai.thermal_limit) { tl.value = ai.thermal_limit; }
    S.fillSlider(tl); limit(+tl.value); tl.disabled = !!offline;
    if (!kits.length && !offline) loadKits();
  }
  async function loadKits() {
    kits = await S.call('ai.templates').catch(() => []);
    $('#kits').innerHTML = kits.map((t, i) => `<button class="kit" data-kit="${i}"><span class="pic">${S.icon(t.icon || 'chip')}</span><span><b>${esc(t.name)}</b><span>${esc(t.description)}</span></span></button>`).join('') || '<p class="muted">The kits appear when the AI service runs.</p>';
  }

  /* ---------------------------------------------------------------- a new job */
  function form(t) {
    const d = t.defaults || {}, has = f => (t.fields || []).includes(f), cores = Math.max(1, Math.min(4, navigator.hardwareConcurrency || 4));
    const pick = (id, list, on) => `<div class="seg" id="${id}">${list.map(([v, n]) => `<button data-v="${v}" class="${v === on ? 'on' : ''}">${n}</button>`).join('')}</div>`;
    const row = (name, about, control, tall) => `<div class="set ${tall ? 'tall' : ''}"><div><b>${name}</b>${about ? `<span class="muted">${about}</span>` : ''}</div><div class="ctl">${control}</div></div>`;
    const over = S.h(`<div class="over"><div class="card form" role="dialog" aria-label="${esc(t.name)}"><span class="tape">${esc(t.name)}</span><div class="scrolls">
      ${row('Name', '', `<input class="field" id="f-name" maxlength="60" value="${esc(d.name || t.name)}">`, true)}
      ${has('script') ? row(t.kind === 'serve' ? 'Model' : 'Program or command', t.kind === 'serve' ? 'Path of a .gguf file. Leave it empty to use the model of Spark.' : 'For example ~/train.py. It runs like in the Terminal.', `<input class="field mono" id="f-cmd" value="${esc(d.command || '')}" placeholder="${t.kind === 'serve' ? 'The model of Spark' : '~/train.py'}">`, true) : ''}
      ${has('steps') ? row('Steps', 'More steps make it smarter and take longer.', `<input type="range" class="slider" id="f-steps" min="500" max="20000" step="500" value="${d.steps || 3000}"><span class="val" id="f-steps-v"></span>`) : ''}
      ${row('When', 'Night is from 10 in the evening to 7 in the morning.', pick('f-when', [['now', 'Now'], ['night', 'At night']], 'now'))}
      ${row('Cores it may use', 'Keep one for yourself, so the desk stays quick.', pick('f-cpu', Array.from({ length: cores }, (_, i) => [String((i + 1) * 100), String(i + 1)]), String(Math.max(1, cores - 1) * 100)))}
      ${row('When it stops', '', pick('f-again', [['on-failure', 'Again after an error'], ...(t.kind === 'train' ? [] : [['always', 'Always again']]), ['never', 'Leave it']], t.kind === 'serve' ? 'always' : 'on-failure'))}
      </div><div class="row" style="margin-top:1.3rem"><button class="btn primary" data-go>${S.icon('play')}Start the job</button><button class="btn" data-no>Cancel</button></div></div></div>`);
    const val = id => { const on = $(`#${id} .on`, over); return on && on.dataset.v; }, steps = $('#f-steps', over), count = () => { if (steps) $('#f-steps-v', over).textContent = (+steps.value).toLocaleString(); };
    const close = () => over.remove();
    over.addEventListener('input', count);
    over.addEventListener('keydown', e => { if (e.key === 'Escape') close(); if (e.key === 'Enter' && e.target.tagName === 'INPUT') $('[data-go]', over).click(); });
    over.addEventListener('click', async e => {
      if (e.target === over || e.target.closest('[data-no]')) return close();
      const s = e.target.closest('.seg button'); if (s) { S.$$('button', s.parentElement).forEach(x => x.classList.toggle('on', x === s)); return; }
      const go = e.target.closest('[data-go]'); if (!go || go.disabled) return;
      const job = { template: t.id, name: $('#f-name', over).value.trim() || t.name, schedule: val('f-when'), cpu_quota: +val('f-cpu'), restart: val('f-again') };
      if (has('script')) { job.command = $('#f-cmd', over).value.trim(); if (!job.command && t.kind !== 'serve') { S.toast('Type which program to run'); $('#f-cmd', over).focus(); return; } }
      if (steps) job.steps = +steps.value;
      go.disabled = true;
      try { await S.call('ai.create', { job }); close(); S.toast(job.schedule === 'night' ? 'It starts tonight' : 'The job is on the bench'); refresh(); } catch (err) { S.toast(say(err), 5000); go.disabled = false; }
    });
    document.body.appendChild(over); S.fillSliders(over); count(); const first = $(has('script') ? '#f-cmd' : '#f-name', over); first.focus(); if (!has('script')) first.select();
    S.spring($('.card', over), { y: 30 }, { y: 0 }, { stiffness: 420, keep: false });
  }

  /* ---------------------------------------------------------------- what a job writes */
  function log(id) {
    const j = (st.jobs || []).find(x => x.id === id) || {};
    const over = S.h(`<div class="over"><div class="card" role="dialog" aria-label="What it says"><span class="tape">${esc(j.name || 'Job')}</span><pre class="log" tabindex="0">Reading</pre><div class="row" style="margin-top:1rem"><button class="btn" data-no>Close</button></div></div></div>`), pre = $('pre', over);
    const load = async () => {
      let text; try { text = (await S.call('ai.log', { id, lines: 300 })).text || 'It has not said anything yet.'; } catch (e) { text = say(e); }
      if (text === pre.textContent) return; const end = pre.scrollTop + pre.clientHeight > pre.scrollHeight - 30; pre.textContent = text; if (end || !pre.scrollTop) pre.scrollTop = pre.scrollHeight;
    };
    const timer = setInterval(load, 3000), close = () => { clearInterval(timer); over.remove(); };
    over.addEventListener('click', e => { if (e.target === over || e.target.closest('[data-no]')) close(); });
    over.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
    document.body.appendChild(over); load(); $('[data-no]', over).focus();
  }

  /* ---------------------------------------------------------------- buttons */
  document.body.addEventListener('click', async e => {
    const k = e.target.closest('[data-kit]'); if (k) { form(kits[+k.dataset.kit]); return; }
    const x = e.target.closest('[data-a]'); if (!x || x.disabled) return;
    const id = x.closest('.job').dataset.id, a = x.dataset.a;
    if (a === 'log') { log(id); return; }
    if (a === 'delete' && !x.dataset.asked) {
      x.dataset.asked = '1'; x.classList.add('danger'); x.textContent = 'Sure? What it saved goes too';
      setTimeout(() => { if (x.isConnected && !x.disabled) { drawn = ''; delete x.dataset.asked; jobs(); } }, 4000); return;
    }
    x.disabled = true;
    try { await S.call('ai.action', { id, action: a }); } catch (err) { S.toast(say(err), 5000); }
    delete x.dataset.asked; drawn = ''; refresh();
  });
  $('#t247').addEventListener('click', async () => {
    const t = $('#t247'), on = t.getAttribute('aria-checked') !== 'true'; t.setAttribute('aria-checked', on);
    try { await S.call('power.ai247', { on }); S.toast(on ? 'Jobs now run day and night' : 'The Jetson may rest again'); } catch (e) { t.setAttribute('aria-checked', !on); S.toast(say(e)); }
  });
  $('#tl').addEventListener('input', e => limit(+e.target.value));
  $('#tl').addEventListener('change', async e => { try { await S.call('ai.action', { id: '*', action: 'thermal', value: +e.target.value }); } catch (err) { S.toast(say(err)); } refresh(); });

  let timer = 0;
  const look = () => { clearInterval(timer); if (document.hidden) return; refresh(); timer = setInterval(refresh, 3000); S.call('power.get').then(p => $('#t247').setAttribute('aria-checked', !!p.ai_247)).catch(() => {}); };
  document.addEventListener('visibilitychange', look);
  S.fillSliders(); look();
  S.call('net.status').then(n => { address = n.address || ''; }).catch(() => {});
})();
