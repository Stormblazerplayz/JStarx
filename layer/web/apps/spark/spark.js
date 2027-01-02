/* Spark's window: talks are kept in a binder, and the model runs on this Jetson. */
(function () {
  'use strict';
  const S = window.StarX, $ = S.$, esc = S.esc;
  const ICON = S.ctx.web + '/icons/spark.svg';
  const SLIPS = [['Why does a motor hum but not turn?', 'Robots'], ['Write a Python program that guesses my number', 'Code'], ['How can a computer learn something?', 'AI'], ['Tell me something strange about space', 'Just because']];
  let talks = [], cur = blank(), live = null, engine = {};   // live: the answer that is being written { req, talk, text, stopped, old }

  function blank() { return { id: 't' + Date.now(), time: Date.now() / 1000, messages: [] }; }
  const title = t => { const q = (t.messages.find(m => m.role === 'user') || {}).content || 'New talk'; return q.replace(/\s+/g, ' ').slice(0, 90); };
  const ready = () => engine.engine === 'ok', now = () => S.sparkNow(engine), down = () => { const t = $('#talk'); t.scrollTop = t.scrollHeight; };
  const near = () => { const t = $('#talk'); return t.scrollHeight - t.scrollTop - t.clientHeight < 90; };

  /* ---------------------------------------------------------------- the tabs and the sheet */
  function nav() {
    $('#nav').innerHTML = talks.map(t => `<button data-talk="${esc(t.id)}" class="${t.id === cur.id ? 'on' : ''}"><b class="clip">${esc(title(t))}</b><span>${live && live.talk.id === t.id ? 'Spark is writing' : S.ago(t.time)}</span></button>`).join('') || '<p class="muted" style="margin:.2rem 1.2rem 0 0;line-height:1.4">Your talks with Spark are kept here.</p>';
  }
  const note = m => `<div class="ask">${esc(m.content)}</div>`;
  const small = (what, icon, text) => `<button class="btn small" data-${what}>${S.icon(icon)}${text}</button>`;
  const WAKE = { asleep: 'Wake it up', broken: 'Start it again' };   // what the button that starts Spark's engine is called
  /** One answer. cut: 'long' (it may not get longer) or 'broke' (the engine went away); then Spark can go on with it. */
  const reply = (m, last) => `<div class="reply ${m.error ? 'wrong' : ''}"><img src="${ICON}" alt=""><div class="rich">${S.rich(m.content)}</div>${m.cut === 'broke' ? '<p class="muted">Spark stopped in the middle of this.</p>' : ''}<div class="acts">${m.error
    ? `${m.wake ? small('start', 'play', WAKE[m.wake]) : ''}${small('again', 'refresh', 'Try again')}${small('set', 'settings', 'Spark in Settings')}`
    : `${last && m.cut ? small('on', 'play', 'Go on') : ''}<button class="btn small" data-copy="${esc(m.content)}">Copy</button>${last ? small('again', 'refresh', 'Answer again') : ''}`}</div></div>`;
  /** What is in the way of an answer, and the button for it. */
  function need() {
    const n = now(), big = (what, icon, text) => `<br><button class="btn primary" data-${what}>${S.icon(icon)}${text}</button>`;
    if (n.id === 'ready' || engine.engine === undefined) return '';
    const [title, button] = { loading: ['Spark is getting its model.', ''], busy: [n.word + '.', ''], file: ['Spark cannot answer yet.', big('get', 'refresh', 'Look again')], none: ['Spark needs its model first.', big('get', 'download', 'Download the model')],
      asleep: ['Spark is asleep.', big('start', 'play', WAKE.asleep)], broken: ['Something went wrong.', big('start', 'play', WAKE.broken)], never: ['Spark cannot answer here.', ''] }[n.id];
    return `<div class="none need"><b>${title}</b> ${esc(n.text)}${button}</div>`;
  }
  function hello() {
    return `<div class="hello"><img src="${ICON}" alt=""><div><h1>What do you want to know?</h1><p>Spark thinks on this Jetson. Nothing you ask leaves the room. It can be wrong, so check what matters.</p></div></div>${need()}
      <div class="line">${SLIPS.map(([q, what]) => `<button class="slip" data-ask="${esc(q)}">${esc(q)}<small>${what}</small></button>`).join('')}</div>`;
  }
  function sheet() {
    const list = cur.messages;
    $('#page').innerHTML = !list.length ? hello() : `<div class="title"><h1>${esc(title(cur))}</h1><button class="btn small" data-drop>${S.icon('trash')}Throw away</button></div>` +
      list.map((m, i) => m.role === 'user' ? note(m) : reply(m, i === list.length - 1 && !live)).join('') + (live && live.talk === cur ? `<div class="reply" id="live"><img src="${ICON}" alt=""><div class="rich ${live.text ? '' : 'old'}">${S.rich(live.text || live.old && live.old.content)}<span class="cursor"></span></div></div>` : '');
    const mine = live && live.talk === cur; $('#send').textContent = mine ? 'Stop' : 'Ask'; $('#send').classList.toggle('primary', !mine);
  }
  const draw = () => { nav(); sheet(); };
  function open(t) { cur = t; draw(); down(); $('#q').focus(); }
  const keep = t => { t.time = Date.now() / 1000; if (!talks.includes(t)) talks.unshift(t); talks.sort((a, b) => b.time - a.time); S.call('spark.keep', { talk: { id: t.id, time: t.time, messages: t.messages.filter(m => !m.error) } }).catch(e => S.toast(e.message)); };

  /* ---------------------------------------------------------------- asking and answering */
  function ask(text) {
    text = text.trim(); if (!text) return;
    if (live) { S.toast('Spark is still writing an answer'); return; }
    cur.messages = cur.messages.filter(m => !m.error); cur.messages.push({ role: 'user', content: text }); keep(cur);
    $('#q').value = ''; size(); answer();
  }
  /** before: the answer that is there already. Spark goes on with it, or writes a new one (again); that only takes its place
      when its first word comes. */
  async function answer(before, again) {
    const mine = live = { req: null, talk: cur, text: before && !again ? before.content : '', old: before || null, again };
    const ask = cur.messages.filter(m => !m.error).map(m => ({ role: m.role, content: m.content })); if (before && !again) ask.push({ role: 'assistant', content: before.content });
    draw(); down(); const el = $('#live'); if (el && !before) S.spring(el, { y: 14 }, { y: 0 }, { stiffness: 420, keep: false });
    try { const r = await S.call('spark.chat', { messages: ask }); mine.req = mine.req || r.req; if (mine.stopped) S.send('spark.stop', { req: mine.req }); } catch (e) { if (live === mine) finish({ error: e.message }); }
  }
  /** d: how it ended, see m_spark_chat in starx/api.py */
  function finish(d) {
    const { talk, text, stopped, old, again } = live, new_ = text.trim() && (again || !old || text !== old.content), away = d.away && S.sparkAway(d.away), why = away ? away.why : d.error; live = null;
    if (new_) talk.messages.push(Object.assign({ role: 'assistant', content: again || !old ? text.trim() : text.trimEnd() }, d.more ? { cut: 'long' } : d.broke ? { cut: 'broke' } : {}));
    else if (old) { talk.messages.push(old); if (!stopped) S.toast(why || 'Spark has nothing to add', 5000); }   // the answer that was there stays
    else if (stopped) { const q = talk.messages.pop(); if (talk === cur && !$('#q').value) { $('#q').value = q.content; size(); } }   // nothing was said: the question goes back into the box
    else talk.messages.push({ role: 'assistant', content: why || 'Spark had no answer to that. Ask it in another way.', error: true, wake: away && WAKE[away.id] ? away.id : '' });
    if (talk.messages.length) keep(talk); else { talks = talks.filter(t => t !== talk); S.call('spark.keep', { talk: { id: talk.id, messages: [] } }).catch(() => {}); }
    const end = near(); draw(); if (end) down(); if (why) status();
  }
  const mine = d => { if (!live) return false; if (!live.req) live.req = d.req; return d.req === live.req; };   // the first word can be faster than the reply to our call
  S.on('spark-token', d => {
    if (!mine(d) || live.stopped) return; live.text += d.text;
    const box = $('#live .rich'); if (live.talk !== cur || !box) return;
    const end = near(); box.classList.remove('old'); box.innerHTML = S.rich(live.text) + '<span class="cursor"></span>'; if (end) down();
  });
  S.on('spark-done', d => { if (mine(d)) finish(d); });
  function stop() { if (!live) return; live.stopped = true; if (live.req) S.send('spark.stop', { req: live.req }); finish({}); }

  /* ---------------------------------------------------------------- is the model there? */
  async function status() {
    const was = JSON.stringify(now());
    try { engine = await S.call('spark.status'); } catch (e) { engine = { engine: 'offline', state: 'error', message: e.message }; }
    const n = now(), more = n.id === 'loading' ? `<div class="meter"><i style="width:${n.pct}%"></i></div>` : n.id === 'file' || n.id === 'broken' ? `<p class="muted">${esc(n.text)}</p><button class="btn small" data-set>Spark in Settings</button>` : '';
    $('#engine').innerHTML = `<span class="chip ${n.lamp}">${n.word}</span>${more}`;
    if (!cur.messages.length && was !== JSON.stringify(n)) sheet();
  }
  let timer = 0;
  const watch = async () => { clearTimeout(timer); if (document.hidden) return; await status(); timer = setTimeout(watch, ready() ? 20000 : 4000); };
  document.addEventListener('visibilitychange', watch);

  /* ---------------------------------------------------------------- typing and buttons */
  const size = () => { const q = $('#q'); q.style.height = ''; if (q.value) q.style.height = Math.min(q.scrollHeight + 4, 12 * parseFloat(getComputedStyle(document.documentElement).fontSize)) + 'px'; };
  $('#q').addEventListener('input', size);
  $('#q').addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask($('#q').value); }
    if (e.key === 'ArrowUp' && !$('#q').value) { const last = cur.messages.filter(m => m.role === 'user').pop(); if (last) { e.preventDefault(); $('#q').value = last.content; size(); } }
  });
  $('#f').addEventListener('submit', e => { e.preventDefault(); if (live && live.talk === cur) stop(); else ask($('#q').value); });
  document.body.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
    if (b.id === 'new') open(blank());
    else if (d.talk) open(talks.find(t => t.id === d.talk) || cur);
    else if (d.ask) ask(d.ask);
    else if ('again' in d || 'on' in d) {
      if (live) { S.toast('Spark is still writing an answer'); return; }
      let old = null; while (cur.messages.length && cur.messages[cur.messages.length - 1].role !== 'user') { const m = cur.messages.pop(); old = old || (m.error ? null : m); }
      answer(old, 'again' in d);
    }
    else if ('set' in d) S.call('apps.launch', { id: 'settings', page: 'spark' }).catch(err => S.toast(err.message));
    else if ('get' in d) { b.disabled = true; try { await S.call('spark.download'); S.toast('Downloading. The tape at the top tells you when it is done.', 4000); } catch (err) { S.toast(err.message, 5000); } b.disabled = false; watch(); }
    else if ('start' in d) { b.disabled = true; try { const r = await S.call('spark.service', { action: 'restart' }); S.toast(r && r.ok === false ? 'Spark could not be started' : 'Spark is waking up. Give it a minute.', 4000); } catch (err) { S.toast(err.message, 5000); } b.disabled = false; watch(); }
    else if ('drop' in d) {
      if (!d.asked) { const html = b.innerHTML; d.asked = '1'; b.classList.add('danger'); b.textContent = 'Sure? Press again'; setTimeout(() => { if (b.isConnected) { b.innerHTML = html; b.classList.remove('danger'); delete d.asked; } }, 4000); return; }
      if (live && live.talk === cur) { const l = live; live = null; if (l.req) S.send('spark.stop', { req: l.req }); }
      const gone = cur; talks = talks.filter(t => t !== gone); S.call('spark.keep', { talk: { id: gone.id, messages: [] } }).catch(err => S.toast(err.message)); open(blank());
    }
  });

  /* ---------------------------------------------------------------- start, or go on with the talk from the quick card */
  async function load(id) {
    const fresh = await S.call('spark.talks').catch(() => []);
    talks = fresh.map(t => talks.find(x => x.id === t.id) || t);
    const t = id && talks.find(x => x.id === id); if (!t) { draw(); return; }
    open(t); if (!live && t.messages.length && t.messages[t.messages.length - 1].role === 'user') answer();
  }
  S.on('open-page', load);
  $('#new').innerHTML = S.icon('plus') + 'New talk';
  draw(); load(S.ctx.page).then(() => { down(); $('#q').focus(); }); watch();
  S.everyMinute(nav);
})();
