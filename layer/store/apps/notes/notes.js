/* Star Notes: sheets that save by themselves. A note is { id, title, body, time, colour, pin }; body is plain text, one
   line per row, and a row that starts with "[ ] " or "[x] " is a box to tick. */
(function () {
  'use strict';
  const S = window.StarX, { $, $$, esc } = S, body = $('#body'), COLOURS = ['white', 'yellow', 'blue', 'green'];
  let notes = [], cur = null, dirty = false, timer = null, gone = null;

  /* ------------------------------------------------------------------ keeping */
  async function save() {
    clearTimeout(timer); timer = null; if (!dirty) return; dirty = false;
    try { await S.call('appdata.set', { key: 'notes', value: notes }); } catch (e) { dirty = true; S.toast(e.message); }
  }
  const changed = () => { dirty = true; if (!timer) timer = setTimeout(save, 400); };
  S.on('closing', save); window.addEventListener('blur', save); document.addEventListener('visibilitychange', () => { if (document.hidden) save(); });

  /* ------------------------------------------------------------------ the rows of the sheet */
  function row(text) {
    const m = /^\[( |x)\] ?(.*)$/i.exec(text), d = document.createElement('div');
    if (m) { d.className = m[1] === ' ' ? 'tick' : 'tick done'; text = m[2]; }
    if (text) d.textContent = text; else d.innerHTML = '<br>'; return d;
  }
  const words = d => d.textContent.replace(/\u00a0/g, ' ').replace(/[\n\u200b]/g, '');
  const read = () => Array.from(body.children).map(d => (d.classList.contains('tick') ? d.classList.contains('done') ? '[x] ' : '[ ] ' : '') + words(d)).join('\n');
  function fill(text) { body.textContent = ''; String(text || '').split('\n').forEach(l => body.append(row(l))); blank(); }
  const blank = () => body.classList.toggle('empty', body.children.length === 1 && !words(body.firstChild) && !body.firstChild.className);
  /** Where the cursor is: which row, and after how many letters. */
  function caret() {
    const s = getSelection(); if (!s.rangeCount || !body.contains(s.focusNode)) return null;
    let d = s.focusNode; if (d === body) return { row: Math.min(body.children.length - 1, s.focusOffset), at: 0 };
    while (d.parentNode !== body) d = d.parentNode;
    const r = document.createRange(); r.setStart(d, 0); try { r.setEnd(s.focusNode, s.focusOffset); } catch (e) { return null; }
    return { row: Array.from(body.childNodes).indexOf(d), at: r.toString().length };
  }
  function put(c) {
    const d = body.children[Math.max(0, Math.min(body.children.length - 1, c.row))], s = getSelection(); if (!d) return;
    const t = d.firstChild && d.firstChild.nodeType === 3 ? d.firstChild : null; if (t) s.collapse(t, Math.min(c.at, t.length)); else s.collapse(d, 0);
  }
  /** The browser edits freely, and this brings it back to one div with plain text per row. */
  function tidy() {
    const c = caret(); let moved = false;
    for (const n of Array.from(body.childNodes)) if (n.nodeName !== 'DIV') { const d = document.createElement('div'); body.insertBefore(d, n); d.append(n); moved = true; }
    for (const d of Array.from(body.children)) {
      if (Array.from(d.childNodes).some(n => n.nodeType !== 3 && n.nodeName !== 'BR') || d.childNodes.length > 1 || (!d.firstChild)) { const t = words(d); if (t) d.textContent = t; else d.innerHTML = '<br>'; moved = true; }
      if (d.getAttribute('style')) d.removeAttribute('style');
      const m = /^(\[ ?\]|- \[ ?\]) /.exec(words(d)); if (m && !d.classList.contains('tick')) { d.className = 'tick'; const t = words(d).slice(m[0].length); if (t) d.textContent = t; else d.innerHTML = '<br>'; if (c) c.at = Math.max(0, c.at - m[0].length); moved = true; }
    }
    if (!body.firstChild) { body.append(row('')); moved = true; if (c) c.row = c.at = 0; }
    if (moved && c) put(c); blank();
  }
  /** The rows the selection touches. */
  function picked() {
    const s = getSelection(); if (!s.rangeCount || !body.contains(s.anchorNode)) return [];
    const r = s.getRangeAt(0); return Array.from(body.children).filter(d => r.intersectsNode(d));
  }
  /* undo is our own, because ticking and boxes are not typing: a step is a pause, or something else than typing on */
  let past = [], future = [], state = { text: '', c: null }, when = 0, last = '';
  const begin = () => { past = []; future = []; state = { text: read(), c: null }; when = 0; last = ''; };
  function edited(kind) {
    const text = read(); cur.body = text; cur.time = Date.now(); changed(); pile();
    if (text !== state.text) { if ((kind || '') !== last || Date.now() - when > 900) { past.push(state); if (past.length > 400) past.shift(); } future = []; when = Date.now(); last = kind || '-'; }
    state = { text, c: caret() };
  }
  function travel(from, to) {
    const s = from.pop(); if (!s) return; to.push(state); state = s; fill(s.text); body.focus(); put(s.c || { row: 0, at: 0 }); const d = body.children[(s.c || { row: 0 }).row]; if (d) d.scrollIntoView({ block: 'nearest' });
    last = ''; cur.body = s.text; cur.time = Date.now(); changed(); pile();
  }
  body.addEventListener('input', e => { tidy(); if (e.inputType === 'insertParagraph') { const c = caret(); if (c) for (const d of [body.children[c.row], body.children[c.row - 1]]) if (d && !words(d)) d.classList.remove('done'); } edited(e.inputType === 'insertText' ? 'typing' : e.inputType === 'deleteContentBackward' ? 'rubbing' : ''); });   // a new box is not ticked yet
  body.addEventListener('beforeinput', e => { if (/^history/.test(e.inputType) || /^format/.test(e.inputType)) e.preventDefault(); });
  body.addEventListener('keydown', e => {
    const k = e.ctrlKey && !e.altKey ? e.key.toLowerCase() : ''; if (k === 'z' || k === 'y') { e.preventDefault(); if (k === 'z' && !e.shiftKey) travel(past, future); else travel(future, past); return; }
    if (k === 'b' || k === 'i' || k === 'u') { e.preventDefault(); return; }
    const c = caret(), d = c && body.children[c.row], flat = getSelection().isCollapsed; if (!d) return;
    if (e.key === 'Enter' && e.ctrlKey) { e.preventDefault(); const l = picked().filter(x => x.classList.contains('tick')); l.forEach(x => x.classList.toggle('done')); if (l.length) edited(); return; }
    if (!flat || !d.classList.contains('tick')) return;
    if ((e.key === 'Enter' && !words(d)) || (e.key === 'Backspace' && c.at === 0)) { e.preventDefault(); d.className = ''; blank(); edited(); }   // an empty box goes away first
  });
  body.addEventListener('paste', e => {
    e.preventDefault(); const text = (e.clipboardData || { getData: () => '' }).getData('text/plain').replace(/\r\n?/g, '\n').replace(/\t/g, '  ').slice(0, 200000); if (!text) return;
    const lines = text.split('\n');
    if (lines.length < 3) lines.forEach((l, i) => { if (i) document.execCommand('insertParagraph'); if (l) document.execCommand('insertText', false, l); });
    else {                                                        // a long text goes in at once
      if (!getSelection().isCollapsed) document.execCommand('delete'); tidy();
      const c = caret() || { row: body.children.length - 1, at: 0 }, d = body.children[c.row], t = words(d), end = t.slice(c.at), news = lines.slice(1).map(row); d.textContent = ''; if (t.slice(0, c.at) + lines[0]) d.textContent = t.slice(0, c.at) + lines[0]; else d.innerHTML = '<br>';
      const last = news[news.length - 1], at = words(last).length; if (end) last.textContent = words(last) + end; d.after(...news); put({ row: c.row + news.length, at });
    }
    tidy(); edited(); const now = caret(), to = now && body.children[now.row]; if (to) to.scrollIntoView({ block: 'nearest' });
  });
  body.addEventListener('drop', e => e.preventDefault());
  body.addEventListener('pointerdown', e => {
    const d = e.target.closest('#body > .tick'); if (!d || e.clientX - d.getBoundingClientRect().left > parseFloat(getComputedStyle(d).paddingLeft)) return;
    e.preventDefault(); d.classList.toggle('done'); edited();
  });
  body.addEventListener('mousedown', e => { const d = e.target.closest('#body > .tick'); if (d && e.clientX - d.getBoundingClientRect().left <= parseFloat(getComputedStyle(d).paddingLeft)) e.preventDefault(); });
  function boxes() {
    let l = picked(); if (!l.length) { body.focus(); put({ row: body.children.length - 1, at: 1e6 }); l = picked(); }
    const all = l.every(d => d.classList.contains('tick')), c = caret(); l.forEach(d => { d.className = all ? '' : d.className || 'tick'; }); body.focus(); if (c && getSelection().isCollapsed) put(c); blank(); edited();
  }

  /* ------------------------------------------------------------------ the pile */
  const plain = n => n.body.replace(/^\[( |x)\] ?/gim, '').split('\n').map(l => l.trim()).filter(Boolean);
  const name = n => n.title.trim() || (plain(n)[0] || '').slice(0, 60) || 'Empty sheet';
  function found(text, q) { const i = text.toLowerCase().indexOf(q); return i < 0 ? esc(text) : esc(text.slice(0, i)) + '<mark>' + esc(text.slice(i, i + q.length)) + '</mark>' + esc(text.slice(i + q.length)); }
  let shown = '';
  function pile() {
    const q = $('#q').value.trim().toLowerCase();
    const list = notes.filter(n => !q || (n.title + '\n' + n.body).toLowerCase().includes(q)).sort((a, b) => (b.pin ? 1 : 0) - (a.pin ? 1 : 0) || b.time - a.time);
    const html = list.map(n => {
      const t = name(n), rows = plain(n).filter((l, i) => n.title.trim() || i); let line = rows[0] || ''; const todo = (n.body.match(/^\[ \]/gm) || []).length, all = (n.body.match(/^\[( |x)\]/gim) || []).length;
      if (q) { const hit = rows.find(l => l.toLowerCase().includes(q)); if (hit) { const i = hit.toLowerCase().indexOf(q); line = (i > 18 ? '…' : '') + hit.slice(Math.max(0, i - 18), i + 60); } }
      return `<button data-id="${n.id}" data-colour="${n.colour}" class="${cur && n.id === cur.id ? 'on' : ''}"><b class="clip">${q ? found(t, q) : esc(t)}</b>${line ? `<span class="line clip">${q ? found(line, q) : esc(line)}</span>` : ''}<span class="when">${all ? (todo ? `${todo} of ${all} to do` : 'All done') : esc(S.ago(n.time / 1000))}</span>${n.pin ? S.icon('pin') : ''}</button>`;
    }).join('') || `<p class="muted" style="padding-right:1.2rem">${q ? `No note has the word “${esc($('#q').value.trim())}”.` : 'The pile is empty.'}</p>`;
    if (html !== shown) { shown = html; const y = $('#slips').scrollTop; $('#slips').innerHTML = html; $('#slips').scrollTop = y; }
  }
  function tools() {
    $('#tools').innerHTML = `<button id="t-box" title="Boxes to tick (Ctrl and Enter ticks one)" aria-label="Boxes to tick">${S.icon('check')}</button><button id="t-pin" class="${cur && cur.pin ? 'on' : ''}" title="${cur && cur.pin ? 'Take the pin out' : 'Pin it on top'}" aria-label="Pin">${S.icon('pin')}</button>
      <div class="inks">${COLOURS.map(c => `<button data-paper="${c}" data-colour="${c}" class="${cur && cur.colour === c ? 'on' : ''}" title="${c[0].toUpperCase() + c.slice(1)} paper" aria-label="${c} paper"></button>`).join('')}</div><button id="t-bin" title="Throw it away" aria-label="Throw it away">${S.icon('trash')}</button>`;
  }
  function open(n, write) {
    cur = n || null; $('#sheet').hidden = !cur; $('#none').hidden = !!cur;
    if (cur) { $('#sheet').dataset.colour = cur.colour; $('#title').value = cur.title; fill(cur.body); begin(); $('#scroll').scrollTop = 0; if (write) $('#title').focus(); }
    tools(); pile();
  }
  function fresh() {
    $('#q').value = ''; let n = notes.find(x => !x.title && !x.body);       // an empty sheet is used again
    if (!n) { n = { id: Date.now(), title: '', body: '', time: Date.now(), colour: cur ? cur.colour : 'white', pin: false }; notes.push(n); } else n.time = Date.now();
    changed(); open(n, true); S.spring($('#sheet'), { y: 60 }, { y: 0 }, { stiffness: 380, keep: false });
  }
  /** The next one in the pile takes its place, and for a while it can come back. */
  async function bin() {
    const n = cur, next = $$('#slips button').map(b => +b.dataset.id), at = next.indexOf(n.id), to = next[at + 1] || next[at - 1];
    notes = notes.filter(x => x !== n); changed(); cur = null; $('#t-bin').disabled = true;
    await S.spring($('#sheet'), { y: 0, rotate: 0 }, { y: innerHeight, rotate: 7 }, { stiffness: 110, damping: 1, keep: false });
    open(notes.find(x => x.id === to) || notes[0]); if (!n.title && !n.body) return;
    clearTimeout(gone); $('#gone').hidden = false; $('#gone').innerHTML = `“${esc(name(n).slice(0, 40))}” is thrown away. <button class="textbtn">Bring it back</button>`;
    $('#gone button').onclick = () => { notes.push(n); changed(); $('#gone').hidden = true; open(n); }; gone = setTimeout(() => { $('#gone').hidden = true; }, 12000);
  }

  /* ------------------------------------------------------------------ clicks and keys */
  $('#new').innerHTML = $('[data-new]').innerHTML = S.icon('plus') + 'New sheet';
  document.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.id) open(notes.find(n => String(n.id) === b.dataset.id)); else if (b.id === 'new' || 'new' in b.dataset) fresh(); else if (!cur) return;
    else if (b.dataset.paper) { cur.colour = b.dataset.paper; $('#sheet').dataset.colour = cur.colour; changed(); tools(); pile(); } else if (b.id === 't-pin') { cur.pin = !cur.pin; changed(); tools(); pile(); } else if (b.id === 't-box') boxes(); else if (b.id === 't-bin') bin();
  });
  $('#tools').addEventListener('mousedown', e => e.preventDefault());   // the cursor stays in the sheet
  $('#q').addEventListener('input', pile);
  $('#q').addEventListener('keydown', e => { if (e.key === 'Enter') { const b = $('#slips button'); if (b) b.click(); } else if (e.key === 'Escape') { $('#q').value = ''; pile(); } });
  $('#title').addEventListener('input', () => { cur.title = $('#title').value; cur.time = Date.now(); changed(); pile(); });
  $('#title').addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === 'ArrowDown') { e.preventDefault(); body.focus(); put({ row: 0, at: 0 }); } });
  $('#scroll').addEventListener('mousedown', e => { if (e.target.id === 'body' && e.offsetY > body.lastChild.offsetTop + body.lastChild.offsetHeight) { e.preventDefault(); body.focus(); put({ row: body.children.length - 1, at: 1e6 }); } });
  document.addEventListener('keydown', e => { if (e.ctrlKey && e.key.toLowerCase() === 'n') { e.preventDefault(); fresh(); } else if (e.ctrlKey && e.key.toLowerCase() === 'f') { e.preventDefault(); $('#q').focus(); $('#q').select(); } });

  (async function () {
    try { document.execCommand('defaultParagraphSeparator', false, 'div'); } catch (e) { }
    S.art.under($('#mat'));
    const old = await S.call('appdata.get', { key: 'notes' }).catch(() => null);
    notes = (Array.isArray(old) ? old : [{ id: 1, title: 'Try it out', body: 'Everything you write is kept right away.\n\n[x] Open Star Notes\n[ ] Tick this box\n[ ] Press the + button for a new sheet\n[ ] Give a sheet another colour', time: Date.now(), colour: 'yellow' }])
      .filter(n => n && n.id).map(n => ({ id: n.id, title: String(n.title || ''), body: String(n.body || ''), time: +n.time || Date.now(), colour: COLOURS.includes(n.colour) ? n.colour : 'white', pin: !!n.pin }));
    open(notes.slice().sort((a, b) => b.time - a.time)[0]); setInterval(() => { if (!document.hidden) pile(); }, 60000); document.body.dataset.ready = '1';
  })();
})();
