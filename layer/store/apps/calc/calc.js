/* Star Calc: the keys, the display and the strip. The working out happens in sums.js. */
(function () {
  'use strict';
  const S = window.StarX, { $, esc } = S, { work, write, Oops } = window.Sums;
  const KEYS = ['C:stop', 'back:side', '(:side', '):side', '%:side', '7', '8', '9', '÷:side', '√:side', '4', '5', '6', '×:side', '^:side', '1', '2', '3', '−:side', 'π:side', '0', '.', 'Answer:word', '+:side', '=:is'];
  const SAY = { C: 'Clear', back: 'One step back', '^': 'To the power of', '√': 'Root', '÷': 'Divided by', '×': 'Times', '−': 'Minus', '+': 'Plus', '=': 'Work it out', Answer: 'The last answer' };
  let text = '', done = false, oops = '', strip = [];

  const value = () => { try { return { v: work(text) }; } catch (e) { if (!(e instanceof Oops)) throw e; return { why: e.message }; } };
  const last = () => strip.length ? write(strip[strip.length - 1].v, true) : '';
  const show = t => t.replace(/([+−×÷])/g, (s, k, at) => at && /[\d)%π.]/.test(t[at - 1]) ? ` ${k} ` : k);   // room around the signs, but −5 stays together

  function draw() {
    const out = $('#out'), now = text ? value() : { v: 0 };
    $('#sum bdi').innerHTML = esc(show(text)) + (done ? ' =' : '<i class="cursor"></i>');
    out.className = oops ? 'oops' : done || !text ? '' : 'soon';
    const t = oops || (now.v != null ? write(now.v) : ''); if (oops || now.v != null || !text) out.textContent = t;   // while a sum is half typed, the last answer stays
    if (!oops) out.style.fontSize = t.length > 13 ? 3.2 * 13 / t.length + 'rem' : ''; else out.style.fontSize = '';
  }
  function lines() {
    $('#lines').innerHTML = strip.map((l, i) => `<li><button data-line="${i}" title="Use this number"><span>${esc(show(l.sum))}</span><b>${esc(write(l.v))}</b></button></li>`).join('');
    $('#lines').scrollTop = 1e6; $('#tear').disabled = !strip.length;
    $('#hint').textContent = strip.length ? 'Click a line to use its answer again.' : 'What you work out is printed here.';
  }
  const keep = () => S.call('appdata.set', { key: 'strip', value: strip }).catch(e => S.toast(e.message));

  function add(what) {
    if (done && !'+−×÷^%'.includes(what)) text = '';                 // a new sum, or go on with the answer
    else if (done) text = last();
    done = false; oops = '';
    if (text.length + what.length <= 120) text += what; draw();
  }
  function press(k) {
    if (k === 'C') { text = ''; done = false; oops = ''; draw(); return; }
    if (k === 'back') { if (oops || done) { oops = ''; done = false; } else text = /\)$/.test(text) && text.endsWith(last()) && last().startsWith('(') ? text.slice(0, -last().length) : text.slice(0, -1); draw(); return; }
    if (k === 'Answer') { if (last()) add(last()); return; }
    if (k !== '=') { add(k); return; }
    if (!text || done) return;
    const r = value(); if (r.why) { oops = r.why; draw(); return; }
    text += ')'.repeat(Math.max(0, text.split('(').length - text.split(')').length));
    strip.push({ sum: text, v: r.v }); strip = strip.slice(-200); done = true; draw(); lines(); keep();
    const line = $('#lines').lastElementChild; if (line) S.spring($('.roll'), { y: Math.min(70, line.offsetHeight) }, { y: 0 }, { stiffness: 260, damping: 1, keep: false });
  }

  $('#keys').innerHTML = KEYS.map(k => { const [name, cls] = k.split(':'); return `<button data-k="${name}" class="${cls || ''}" ${SAY[name] ? `title="${SAY[name]}"` : ''}>${name === 'back' ? S.icon('chevronL') : name === '^' ? '<span>x<sup>y</sup></span>' : name}</button>`; }).join('');
  $('#keys').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { b.blur(); press(b.dataset.k); } });
  $('#lines').addEventListener('click', e => { const b = e.target.closest('[data-line]'); if (b) { b.blur(); add(write(strip[b.dataset.line].v, true)); } });
  $('#out').addEventListener('click', () => { const r = value(); $('#out').blur(); if (text && r.v != null) S.copy(write(r.v, true).replace(/[()]/g, '').replace('−', '-')); });
  $('#tear').addEventListener('click', async () => {
    strip = []; keep(); $('#tear').disabled = true; $('#tear').blur();
    await S.spring($('.roll'), { y: 0, rotate: 0 }, { y: -innerHeight, rotate: 9 }, { stiffness: 90, damping: 1, keep: false }); lines();
    S.spring($('.roll'), { y: 60 }, { y: 0 }, { stiffness: 260, damping: 1, keep: false });
  });
  const TYPED = { Enter: '=', '=': '=', Escape: 'C', Delete: 'C', Backspace: 'back', '*': '×', x: '×', X: '×', '/': '÷', ':': '÷', '-': '−', ',': '.', p: 'π', r: '√', a: 'Answer' };
  document.addEventListener('keydown', e => {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    const k = TYPED[e.key] || e.key, b = S.$$('#keys button').find(b => b.dataset.k === k); if (!b) return;
    e.preventDefault(); b.classList.add('down'); setTimeout(() => b.classList.remove('down'), 110); press(k);
  });

  (async function () {
    S.art.under($('#mat'));
    const old = await S.call('appdata.get', { key: 'strip' }).catch(() => null); if (Array.isArray(old)) strip = old.filter(l => l && typeof l.sum === 'string' && Number.isFinite(l.v));
    lines(); draw(); document.body.dataset.ready = '1';
  })();
})();
