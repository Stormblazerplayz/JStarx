/* The drawings beside the settings. They show real numbers: each has a function that draws it and, where the
   numbers move, one that only updates it. Same style as the icons: flat colours and ink lines. */
(function () {
  'use strict';
  const S = window.StarX, P = window.Pictures = {};
  const INK = 'stroke="var(--line)" stroke-width="3" stroke-linejoin="round"';
  const svg = (w, h, label, inside) => `<svg class="pic" viewBox="0 0 ${w} ${h}" role="img" aria-label="${S.esc(label)}">${inside}</svg>`;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  /* ------------------------------------------------------------------ the desk, small (mat and things come from art.js) */
  P.desk = () => `<div class="mini"><canvas width="960" height="540"></canvas><svg viewBox="0 0 480 270" aria-label="Your desk">
    <rect width="20" height="270" fill="var(--peg)"/><path d="M20 0V270" stroke="var(--line)" stroke-width="1.5"/>
    <rect x="3" y="3" width="14" height="14" fill="var(--ink)"/>${[0, 1, 2, 3, 4].map(i => `<rect x="3" y="${24 + i * 17}" width="14" height="14" fill="${i === 1 ? 'var(--mark)' : 'var(--paper)'}" stroke="var(--line)"/>`).join('')}
    ${[236, 252].map(y => `<rect x="3" y="${y}" width="14" height="14" fill="var(--folder)" stroke="var(--line)"/>`).join('')}
    <g stroke="var(--line)" stroke-width="1.5"><rect x="39" y="23" width="164" height="121" fill="var(--paper)"/>${[[219, 23], [294, 23], [219, 93], [294, 93]].map(([x, y]) => `<rect x="${x}" y="${y}" width="64" height="54" fill="var(--peg)"/>`).join('')}
    <rect x="377" y="23" width="95" height="37" fill="#2c3538"/><rect x="377" y="74" width="95" height="54" fill="#ffc52e"/><rect x="39" y="248" width="164" height="15" fill="var(--paper)"/><rect x="219" y="248" width="143" height="15" fill="var(--paper)"/><rect x="377" y="248" width="95" height="15" fill="var(--paper)"/></g>
    <rect x="64" y="42" width="114" height="62" rx="3" fill="#1c2428"/><rect x="92" y="56" width="58" height="34" fill="#1d6b56"/><path d="M50 122H192M50 133H150" stroke="var(--text)" stroke-width="3" opacity=".55"/>
    ${[[223, 29], [298, 29], [223, 99], [298, 99]].map(([x, y]) => [0, 1, 2].map(i => `<rect x="${x + i * 20}" y="${y}" width="16" height="20" fill="${i < 2 ? 'var(--paper)' : 'var(--peg-dark)'}"/>`).join('')).join('')}
    <text x="424" y="51" text-anchor="middle" font-size="26" font-weight="700" fill="#fbfbf7" class="mini-time">12 45</text><path d="M388 88H452M388 99H440M388 110H446" stroke="#14181a" stroke-width="2.5"/>
    <rect x="221" y="2" width="59" height="10" fill="#14181a"/></svg></div>`;
  P.deskPaint = function (box) {
    const canvas = box.querySelector('.mini canvas'), a = S.settings.appearance; if (!canvas) return;
    S.art.ready().then(() => S.art.paintMat(canvas, a.mat, { unit: 20, left: 40, things: a.things, floor: 60, tall: 190, markX: 724, markY: 470 }));
    const t = box.querySelector('.mini-time'); t.textContent = S.time().replace(/ .*/, '').replace(':', ' ');
  };

  /* paper and markers, to choose from */
  P.sheet = (night) => `<svg viewBox="0 0 150 96"><rect x="10" y="8" width="132" height="84" fill="rgba(20,24,26,.25)"/><rect x="4" y="3" width="132" height="84" fill="${night ? '#262d30' : '#fbfbf7'}" stroke="${night ? '#090c0d' : '#14181a'}" stroke-width="3"/>
    <text x="18" y="54" font-size="38" font-weight="700" fill="${night ? '#f4f5ef' : '#14181a'}">Aa</text><path d="M72 30H122M72 44H112M18 70H122" stroke="${night ? '#aab3b1' : '#596163'}" stroke-width="5"/></svg>`;
  P.marker = colour => `<svg viewBox="0 0 178 74"><path d="M10 53C28 43 44 61 62 51S100 46 112 50" fill="none" stroke="${colour}" stroke-width="15" stroke-linecap="round"/>
    <g transform="translate(112 46) rotate(-32)"><path d="M0 0l9-6v12z" fill="${colour}" stroke="#14181a" stroke-width="2.5" stroke-linejoin="round"/><rect x="9" y="-9" width="11" height="18" fill="#2c3538" stroke="#14181a" stroke-width="2.5"/><rect x="20" y="-11" width="46" height="22" fill="${colour}" stroke="#14181a" stroke-width="2.5"/></g></svg>`;
  P.hook = () => `<svg viewBox="0 0 90 110" width="90"><path d="M45 0v22" stroke="var(--muted)" stroke-width="5"/><g class="hang"><path d="M45 18a7 7 0 1 1-.1 0z" fill="none" ${INK}/><path d="M37 32h16l4 34H33z" fill="var(--yellow)" ${INK}/><path d="M41 66h8v34l-4 7-4-7z" fill="var(--steel)" ${INK}/><path d="M42 40v18M48 40v18" stroke="var(--line)" stroke-width="2.5"/></g></svg>`;

  /* ------------------------------------------------------------------ the screen, with its measures like in a plan */
  P.screen = function (w, h) {
    const k = Math.min(330 / w, 200 / h), sw = Math.round(w * k), sh = Math.round(h * k), x = 60 + (330 - sw) / 2, y = 46;
    const size = `<g stroke="var(--muted)" stroke-width="2" fill="none"><path d="M${x} 24H${x + sw}M${x} 15v18M${x + sw} 15v18M${x - 24} ${y}V${y + sh}M${x - 33} ${y}h18M${x - 33} ${y + sh}h18"/></g>`;
    return svg(430, y + sh + 92, `${w} by ${h} pixels`, `${size}<rect x="${x + sw / 2 - 36}" y="10" width="72" height="28" fill="var(--paper)"/><text x="${x + sw / 2}" y="31" text-anchor="middle">${w}</text>
      <g transform="translate(${x - 24} ${y + sh / 2}) rotate(-90)"><rect x="-34" y="-14" width="68" height="28" fill="var(--paper)"/><text y="7" text-anchor="middle">${h}</text></g>
      <path d="M${x + sw / 2 - 20} ${y + sh + 8}h40v34h-40z" fill="var(--steel)" ${INK}/><path d="M${x + sw / 2 - 66} ${y + sh + 42}h132v15h-132z" fill="var(--steel)" ${INK}/>
      <rect x="${x - 9}" y="${y - 9}" width="${sw + 18}" height="${sh + 18}" fill="#2c3538" ${INK}/><rect x="${x}" y="${y}" width="${sw}" height="${sh}" fill="#1d5850"/>
      <g><rect x="${x}" y="${y}" width="${sw * .043}" height="${sh}" fill="var(--peg)"/><rect x="${x + sw * .46}" y="${y + 2}" width="${sw * .12}" height="${sh * .035}" fill="#14181a"/><rect x="${x + sw * .08}" y="${y + sh * .09}" width="${sw * .34}" height="${sh * .45}" fill="#fbfbf7"/><rect x="${x + sw * .46}" y="${y + sh * .09}" width="${sw * .13}" height="${sh * .2}" fill="var(--peg)"/><rect x="${x + sw * .61}" y="${y + sh * .09}" width="${sw * .13}" height="${sh * .2}" fill="var(--peg)"/><rect x="${x + sw * .79}" y="${y + sh * .09}" width="${sw * .18}" height="${sh * .13}" fill="#2c3538"/><rect x="${x + sw * .79}" y="${y + sh * .27}" width="${sw * .18}" height="${sh * .19}" fill="#ffc52e"/></g>`);
  };

  /* ------------------------------------------------------------------ a speaker: louder is more rings */
  P.speaker = () => svg(430, 330, 'A speaker', `<rect x="34" y="14" width="190" height="300" fill="rgba(20,24,26,.2)"/><rect x="26" y="6" width="190" height="300" fill="var(--peg)" ${INK}/><path d="M26 30H216M26 282H216" stroke="var(--peg-dark)" stroke-width="3"/>
    <circle cx="121" cy="86" r="34" fill="#2c3538" ${INK}/><circle cx="121" cy="86" r="13" fill="var(--steel)" ${INK}/><circle cx="121" cy="204" r="66" fill="#2c3538" ${INK}/><circle class="cone" cx="121" cy="204" r="44" fill="#48545a" ${INK}/><circle cx="121" cy="204" r="18" fill="var(--steel)" ${INK}/>
    ${[[46, 26], [196, 26], [46, 286], [196, 286]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="5" fill="var(--steel)" stroke="var(--line)" stroke-width="2"/>`).join('')}
    <g class="waves" fill="none" stroke="var(--text)" stroke-width="7" stroke-linecap="round">${[0, 1, 2, 3].map(i => `<path d="M${250 + i * 42} ${168 - i * 26}Q${282 + i * 50} 204 ${250 + i * 42} ${240 + i * 26}"/>`).join('')}</g>`);
  P.speakerLive = function (root, volume, muted) {
    const v = muted ? 0 : volume;
    root.querySelectorAll('.waves path').forEach((p, i) => { p.style.opacity = v > i * 25 ? 1 : .12; });
    root.querySelector('.cone').setAttribute('r', 40 + v * .14);
  };

  /* ------------------------------------------------------------------ a thermometer, and the cores of the processor */
  const T0 = 20, T1 = 100, HY = t => 262 - clamp((t - T0) / (T1 - T0), 0, 1) * 226;
  P.heat = function (cores) {
    const n = Math.max(1, Math.min(8, cores || 4)), gap = 244 / n, w = Math.min(42, gap - 12);
    return svg(430, 340, 'Heat and how busy the processor is', `
      <path d="M36 32a20 20 0 0 1 40 0V250a36 36 0 1 1-40 0z" fill="var(--field)" ${INK}/><path class="hot" d="M48 262V262H64V290H48z" fill="var(--red)"/><circle cx="56" cy="280" r="25" fill="var(--red)"/>
      <g stroke="var(--text)" stroke-width="2.5">${[20, 30, 40, 50, 60, 70, 80, 90, 100].map(t => `<path d="M84 ${HY(t)}h${t % 20 ? 9 : 16}"/>`).join('')}</g>${[20, 40, 60, 80, 100].map(t => `<text x="106" y="${HY(t) + 6}" class="lab">${t}</text>`).join('')}
      <text x="56" y="336" text-anchor="middle" class="temp"></text>
      <g transform="translate(176 0)"><path d="M0 262H250" stroke="var(--text)" stroke-width="3"/>${[0, 25, 50, 75, 100].map(v => `<path d="M0 ${262 - v * 2.26}H250" stroke="var(--paper-3)" stroke-width="2"/>`).join('')}
      ${Array.from({ length: n }, (_, i) => `<g transform="translate(${i * gap + (gap - w) / 2} 0)"><rect y="36" width="${w}" height="226" fill="var(--field)" ${INK}/><rect class="core" x="1.5" y="260" width="${w - 3}" height="0" fill="var(--blue)"/><text x="${w / 2}" y="286" text-anchor="middle" class="lab">${i + 1}</text></g>`).join('')}
      <text x="122" y="314" text-anchor="middle" class="busy"></text></g>`);
  };
  P.heatLive = function (root, st) {
    const t = st.temp, y = HY(t == null ? T0 : t), hot = root.querySelector('.hot');
    hot.setAttribute('d', `M48 ${y}H64V290H48z`); hot.style.fill = '';
    root.querySelector('.temp').textContent = t == null ? 'No sensor' : Math.round(t) + ' °C';
    (st.cores || []).forEach((v, i) => { const r = root.querySelectorAll('.core')[i]; if (!r) return; const h = clamp(v, 0, 100) * 2.23; r.setAttribute('y', 260.5 - h); r.setAttribute('height', h); r.style.fill = v > 92 ? 'var(--red)' : v > 70 ? 'var(--yellow)' : ''; });
    root.querySelector('.busy').textContent = `Processor ${Math.round(st.cpu || 0)}%`;
  };

  /* ------------------------------------------------------------------ a memory stick: eight chips that fill up */
  P.memory = () => svg(430, 176, 'Memory in use', `<path d="M14 18H430V130H238V120H226V130H14z" fill="rgba(20,24,26,.2)"/><path d="M4 8H420V122H232V112H218V122H4z" fill="#1d6b56" ${INK}/><path d="M16 114H206M244 114H410" stroke="#e0b23a" stroke-width="13" stroke-dasharray="8 5"/>
    ${Array.from({ length: 8 }, (_, i) => `<g transform="translate(${18 + i * 50} 24)"><rect width="38" height="66" fill="#14181a"/><rect class="chip-fill" x="0" y="66" width="38" height="0" fill="var(--yellow)"/><rect width="38" height="66" fill="none" ${INK}/></g>`).join('')}<text x="4" y="164" class="use"></text><text x="420" y="164" text-anchor="end" class="free"></text>`);
  P.memoryLive = function (root, used, total) {
    const part = total ? used / total * 8 : 0;
    root.querySelectorAll('.chip-fill').forEach((r, i) => { const f = clamp(part - i, 0, 1) * 66; r.setAttribute('y', 66 - f); r.setAttribute('height', f); });
    root.querySelector('.use').textContent = `${S.bytes(used)} in use`; root.querySelector('.free').textContent = `${S.bytes(Math.max(0, total - used))} free`;
  };

  /* ------------------------------------------------------------------ the SD card, filled to where it is full */
  P.card = function (d) {
    const part = d.total ? clamp(d.used / d.total, 0, 1) : 0, top = 96, high = 250, y = top + high * (1 - part), full = part > .95 ? 'var(--red)' : part > .85 ? 'var(--yellow)' : 'var(--blue)';
    const shape = 'M18 8H196L252 62V366a12 12 0 0 1-12 12H18a12 12 0 0 1-12-12V20a12 12 0 0 1 12-12z', text = (at, s, on, anchor) => `<text x="${anchor ? 232 : 26}" y="${at}"${anchor ? ' text-anchor="end"' : ''} style="fill:${on}">${s}</text>`;
    const inUse = y < top + high - 34 ? text(y + 27, `${S.bytes(d.used)} used`, full === 'var(--yellow)' ? '#14181a' : '#fff') : '';
    return svg(430, 392, `${S.bytes(d.free)} free of ${S.bytes(d.total)}`, `<path d="${shape}" transform="translate(9 9)" fill="rgba(20,24,26,.2)"/><path d="${shape}" fill="#2c3538" ${INK}/>
      <g fill="#e0b23a" stroke="var(--line)" stroke-width="2">${[0, 1, 2, 3, 4, 5, 6].map(i => `<rect x="${26 + i * 24}" y="20" width="15" height="42" rx="2"/>`).join('')}</g>
      <rect x="16" y="${top}" width="226" height="${high}" fill="var(--field)" ${INK}/><rect x="17.5" y="${y}" width="223" height="${top + high - y - 1.5}" fill="${full}"/><path d="M17 ${y}H241" stroke="var(--line)" stroke-width="2"/>
      ${part < .86 ? text(top + 30, `${S.bytes(d.free)} free`, 'var(--text)') : ''}${inUse}
      <g stroke="var(--muted)" stroke-width="2">${Array.from({ length: 11 }, (_, i) => `<path d="M262 ${top + high - i * 25}h${i % 5 ? 10 : 20}"/>`).join('')}</g>${[0, 50, 100].map(v => `<text x="290" y="${top + high - v * 2.5 + 6}" class="lab">${v}%</text>`).join('')}`);
  };

  /* ------------------------------------------------------------------ how far the router reaches: 4 arcs, the strong ones first */
  P.link = function (o) {
    const bars = o.cable ? 0 : o.signal == null ? 0 : o.signal > 75 ? 4 : o.signal > 50 ? 3 : o.signal > 25 ? 2 : 1, on = o.cable || bars > 0;
    const arc = i => { const r = 30 + i * 34, x = 300, y = 92, a = .62; return `M${(x - r * Math.cos(a)).toFixed(1)} ${(y - r * Math.sin(a)).toFixed(1)}A${r} ${r} 0 0 0 ${(x - r * Math.cos(a)).toFixed(1)} ${(y + r * Math.sin(a)).toFixed(1)}`; };
    return svg(430, 232, on ? 'Connected' : 'Not connected', `
      <rect x="14" y="196" width="410" height="12" fill="rgba(20,24,26,.14)"/>
      <g ${INK}><path d="M30 152V58" stroke-width="7"/><path d="M30 152V58" stroke="var(--steel)" stroke-width="3"/><circle cx="30" cy="54" r="7" fill="var(--steel)"/>
      <rect x="14" y="166" width="140" height="18" fill="#1d6b56"/><path d="M28 184v12M140 184v12" stroke-width="6"/><rect x="40" y="110" width="88" height="56" fill="#3a444a"/></g>
      <path d="${[0, 1, 2, 3, 4, 5, 6].map(i => `M${50 + i * 11.4} 114V160`).join('')}" stroke="#9aa2a5" stroke-width="3.5"/>
      <g ${INK}><path d="M330 150L320 74M402 150L412 74" stroke-width="8"/><rect x="306" y="148" width="118" height="48" fill="var(--paper)"/></g>
      ${[0, 1, 2].map(i => `<circle cx="${326 + i * 20}" cy="172" r="5.5" fill="${on ? 'var(--green)' : 'var(--paper-3)'}" stroke="var(--line)" stroke-width="2"/>`).join('')}
      ${o.cable ? `<path d="M154 176C210 176 214 216 250 200S284 176 306 176" fill="none" stroke="var(--line)" stroke-width="11"/><path d="M154 176C210 176 214 216 250 200S284 176 306 176" fill="none" stroke="var(--blue)" stroke-width="6"/>`
        : `<g fill="none" stroke="var(--text)" stroke-width="9" stroke-linecap="round">${[0, 1, 2, 3].map(i => `<path d="${arc(i)}"${i < bars ? '' : ' stroke="var(--paper-3)"'}/>`).join('')}</g>`}`);
  };

  /* ------------------------------------------------------------------ the parcel an update comes in: open when there is something new */
  P.parcel = function (version, open) {
    const star = (x, y, r, col) => `<path d="M${x} ${y - r}Q${x + r * .13} ${y - r * .13} ${x + r} ${y}Q${x + r * .13} ${y + r * .13} ${x} ${y + r}Q${x - r * .13} ${y + r * .13} ${x - r} ${y}Q${x - r * .13} ${y - r * .13} ${x} ${y - r}z" fill="${col}"/>`;
    const lid = open ? `<path d="M54 92L14 40H176L216 92z" fill="var(--folder)" ${INK}/><path d="M376 92L416 40H254L216 92z" fill="var(--folder)" ${INK}/><path d="M54 92H376V120H54z" fill="#7d5a2e" ${INK}/>${star(215, 74, 30, 'var(--mark)')}`
      : `<path d="M54 92L88 52H342L376 92z" fill="var(--folder)" ${INK}/><path d="M196 52H234L240 92H190z" fill="var(--peg)" ${INK}/>`;
    return svg(430, 306, open ? 'A new version is ready' : 'The newest version', `<rect x="64" y="102" width="322" height="200" fill="rgba(20,24,26,.2)"/>${lid}<rect x="54" y="92" width="322" height="200" fill="var(--folder)" ${INK}/>${open ? '' : '<path d="M190 92H240V148H190z" fill="var(--peg)" stroke="var(--line)" stroke-width="3"/>'}
      <rect x="84" y="168" width="198" height="100" fill="#fbfbf7" ${INK}/>${star(122, 218, 24, '#14181a')}<text x="158" y="212" style="fill:#14181a">JStarx</text><text x="158" y="244" style="fill:#14181a;font-size:28px;font-weight:700">${S.esc(version)}</text>
      <g fill="none" stroke="var(--text)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><path d="M322 262v-34M312 238l10-10 10 10M350 262v-34M340 238l10-10 10 10M308 272h56"/></g>`);
  };

  /* ------------------------------------------------------------------ the list on the repair clipboard */
  P.clipboard = (title, lines) => `<div class="clipb"><i></i><div><h3>${S.esc(title)}</h3><ul>${lines.map(l => `<li class="${l.ok === false ? 'no' : ''}">${l.ok == null ? '<i class="box"></i>' : S.icon(l.ok ? 'check' : 'close')}<span>${S.esc(l.text)}</span></li>`).join('')}</ul></div></div>`;

  /* ------------------------------------------------------------------ the rail as it looks with these settings */
  P.rail = () => '<div class="minirail"><canvas></canvas><div class="peg"></div><div class="strip"></div></div>';
  P.railMat = function (root) {
    const c = root.querySelector('.minirail canvas'), box = c.parentElement, rem = S.rem || 16; c.width = box.clientWidth; c.height = box.clientHeight;
    S.art.ready().then(() => S.art.paintMat(c, S.settings.appearance.mat, { unit: Math.round(rem * 2.5), left: S.settings.dock.autohide ? 14 : S.settings.dock.size + 20, things: false, markX: 1e4 }));
  };
  P.railLive = function (root, apps) {
    const d = S.settings.dock, size = d.size, step = size + 10, peg = root.querySelector('.peg'), pins = d.pinned.map(id => apps.find(a => a.id === id)).filter(Boolean);
    peg.style.width = size + 20 + 'px'; peg.style.backgroundSize = '20px 20px'; peg.parentElement.classList.toggle('away', d.autohide);
    const at = i => `left:9px;top:${9 + i * step}px;width:${size}px;height:${size}px`;
    peg.innerHTML = `<i style="${at(0)}"><img src="${S.ctx.web}/icons/jstarx.svg" alt="" style="width:78%"></i>` + pins.map((a, i) => `<img src="${S.esc(S.appIcon(a))}" alt="" style="${at(i + 1)}">`).join('');
    const i = S.settings.island;
    root.querySelector('.strip').innerHTML = `<img src="${S.ctx.web}/icons/jstarx-mark.svg" alt=""><b class="num">${S.time(new Date(), i.seconds)}</b><span class="day">${new Date().toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })}</span>${i.dnd ? S.icon('bellOff') : ''}`;
  };

  /* ------------------------------------------------------------------ your badge */
  P.badge = (name, user, host) => `<div class="badge"><i></i><div class="badge-top"><img src="${S.ctx.web}/icons/jstarx.svg" alt=""><span>JStarx</span></div><b class="badge-name">${S.esc(name)}</b><span class="mono badge-at">${S.esc(user)}@${S.esc(host)}</span></div>`;
})();
