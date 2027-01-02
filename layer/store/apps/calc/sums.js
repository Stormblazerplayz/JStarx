/* Works out what is typed on the keys of Star Calc. It reads the sum itself (no program code is ever run):
   + − × ÷ with the usual order, ^ for powers, √, %, π, brackets, and 2π or 3(4+1) without a × sign. */
(function (root) {
  'use strict';
  const MORE = 'Something is missing at the end';
  class Oops extends Error { }

  function split(text) {
    const out = []; let i = 0; text = text.replace(/,/g, '').replace(/[*·x]/g, '×').replace(/[/:]/g, '÷').replace(/[-–—]/g, '−').replace(/\s+/g, '');
    while (i < text.length) {
      const n = /^(\d+\.?\d*|\.\d+)(e[+−]?\d+)?/.exec(text.slice(i));
      if (n) { out.push({ n: parseFloat(n[0].replace('−', '-')) }); i += n[0].length; continue; }
      if (!'+−×÷^%()√π'.includes(text[i])) throw new Oops(`I do not know "${text[i]}"`);
      out.push({ s: text[i] }); i++;
    }
    return out;
  }

  /** The value of a sum. Throws an Oops with plain words when it cannot be worked out. */
  function work(text) {
    const list = split(text); let at = 0;
    const sign = () => at < list.length ? list[at].s : undefined, take = s => sign() === s && (at++, true);
    const ok = v => { if (Number.isNaN(v)) throw new Oops('That has no answer'); if (!Number.isFinite(v)) throw new Oops('That number is too big for me'); return v; };
    // every step gives { v: value, pc: it was written with a % sign }
    function sum() {
      let a = product();
      for (; ;) {
        const plus = take('+'); if (!plus && !take('−')) return a;
        const b = product(), v = b.pc ? a.v * b.v : b.v;            // 200 + 10% is 220, like on a shop's till
        a = { v: ok(plus ? a.v + v : a.v - v) };
      }
    }
    function product() {
      let a = signed();
      for (; ;) {
        if (take('×')) { const b = signed(); a = { v: ok(a.v * b.v) }; } else if (take('÷')) { const b = signed(); if (b.v === 0) throw new Oops("You can't divide by zero"); a = { v: ok(a.v / b.v) }; }
        else if (at < list.length && (list[at].n != null || '(√π'.includes(sign()))) { const b = power(); a = { v: ok(a.v * b.v) }; }   // 2π, 3(4+1)
        else return a;
      }
    }
    function signed() { if (take('−')) { const b = signed(); return { v: -b.v, pc: b.pc }; } if (take('+')) return signed(); return power(); }
    function power() {
      const a = ended();
      if (!take('^')) return a;
      const b = signed(), v = Math.pow(a.v, b.v); if (a.v === 0 && b.v < 0) throw new Oops("You can't divide by zero"); return { v: ok(v) };   // 2^3^2 is 2^9
    }
    function ended() { let a = one(); while (take('%')) a = { v: a.v / 100, pc: true }; return a; }
    function one() {
      if (at >= list.length) throw new Oops(MORE);
      const t = list[at];
      if (t.n != null) { at++; return { v: ok(t.n) }; }
      if (take('π')) return { v: Math.PI };
      if (take('√')) { const a = take('−') ? { v: -1 } : one(); if (a.v < 0) throw new Oops('A number below zero has no root'); return { v: Math.sqrt(a.v) }; }
      if (take('(')) { const a = sum(); if (at < list.length && !take(')')) throw new Oops('A bracket is in the wrong place'); return { v: a.v }; }   // a bracket left open at the end is fine
      throw new Oops(t.s === ')' ? 'There is nothing between the brackets' : `There is a number missing before ${t.s}`);
    }
    if (!list.length) throw new Oops(MORE);
    const a = sum(); if (at < list.length) throw new Oops('There is one bracket too many');
    return a.v;
  }

  /** A number the way people write it: 1,234.5 or 1.5 × 10^21. Twelve digits hide the tiny rounding of a computer. */
  function write(v, plain) {
    if (v === 0) return '0';
    const whole15 = Number.isInteger(v) && Math.abs(v) < 1e15, short = whole15 ? v : Number(v.toPrecision(12)), size = Math.abs(short); let text;
    if (size >= 1e15 || size < 1e-9) { const [m, e] = short.toExponential().split('e'); text = plain ? `(${m}×10^${Number(e)})` : `${m}\u2009×\u200910^${Number(e)}`; return text.replace(/-/g, '−'); }
    const [whole, rest] = size.toFixed(Math.max(0, Math.min(20, 11 - Math.floor(Math.log10(size))))).split('.'), tail = (rest || '').replace(/0+$/, '');
    text = (plain ? whole : whole.replace(/\B(?=(\d{3})+$)/g, ',')) + (tail ? '.' + tail : '');
    return (short < 0 ? (plain ? `(−${text})` : '−' + text) : text);
  }
  root.Sums = { work, write, Oops };
})(typeof window === 'undefined' ? globalThis : window);
