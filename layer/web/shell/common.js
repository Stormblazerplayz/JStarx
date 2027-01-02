/* Shared by the shell pages: the list of apps, starting them, tiles and menus. */
(function () {
  'use strict';
  const S = window.StarX;
  const Shell = {
    apps: [], byId: {}, windows: [], status: {},

    async loadApps() {
      try { this.apps = await S.call('apps.list'); } catch (e) { this.apps = []; }
      this.byId = Object.fromEntries(this.apps.map(a => [a.id, a]));
      S.emit('apps', this.apps);
      return this.apps;
    },
    /** What the shell knows right now (open windows, updates, AI jobs, messages). */
    async loadState() {
      let st = {};
      try { st = await S.call('shell.state'); } catch (e) { }
      Object.assign(this.status, st.status || {});
      this.windows = st.windows || [];
      return st;
    },
    running(appId) {
      const a = this.byId[appId];
      return !!a && this.windows.some(w => w.app_id === a.app_id);
    },
    /** Start an app or show its window. `page` opens a JStarx app at one place, like Settings at "wifi". */
    async launch(id, el, page) {
      if (el) S.swing(el.querySelector('.icon') || el);
      try { await S.call('apps.launch', page ? { id, page } : { id }); return true; }
      catch (e) { S.toast(e.message); return false; }
    },
    tile(app, opts = {}) {
      if (!app) return '';
      return `<button class="app" data-app="${S.esc(app.id)}" title="${S.esc(app.description || app.name)}">
        <span class="icon"><img src="${S.esc(S.appIcon(app))}" alt=""></span>
        <span class="tag">${S.esc(app.name)}</span>
        ${opts.cut ? `<span class="cut" data-cut="${S.esc(app.id)}" title="Take out">${S.icon('close')}</span>` : ''}
      </button>`;
    },
    bars: signal => S.bars(signal),
    /** A short label for the connection: {icon, text, online, signal}. */
    network(net) {
      const wired = (net.devices || []).some(d => d.type === 'ethernet' && String(d.state).startsWith('connected'));
      if (wired) return { icon: 'ethernet', text: 'Cable', online: true };
      if (net.ssid) return { icon: 'wifi', text: net.ssid, online: true, signal: net.signal };
      return { icon: 'wifiOff', text: net.wifi_on === false ? 'Wi-Fi is off' : 'Not connected', online: false };
    },
    /** Wait until the page is painted, before its window shows more of it: else a slow Jetson would show a black box first.
        In the middle there and back again: then the window has got everything that was painted until now. */
    async painted() {
      const frame = () => new Promise(done => { const late = setTimeout(done, 120); requestAnimationFrame(() => { clearTimeout(late); done(); }); });
      await frame(); await S.call('shell.ping').catch(() => 0); await frame();
    },
    menuHtml(items) {
      return items.map((it, i) => it === '-' ? '<hr>' : `<button data-i="${i}">${it.icon ? S.icon(it.icon) : ''}<span>${S.esc(it.label)}</span></button>`).join('');
    },
    menu(x, y, items) {
      document.querySelectorAll('.menu').forEach(m => m.remove());
      // no hint about the tool under the mouse while the menu is open: it would lie on top of the menu
      const hints = document.elementsFromPoint(x, y).filter(el => el.title).map(el => [el, el.title]);
      hints.forEach(([el]) => el.removeAttribute('title')); S.send('shell.hush');
      items = items.filter(Boolean);
      const m = S.h(`<div class="menu">${this.menuHtml(items)}</div>`);
      document.body.appendChild(m);
      const r = m.getBoundingClientRect();
      m.style.left = Math.max(8, Math.min(x, innerWidth - r.width - 14)) + 'px';
      m.style.top = Math.max(8, Math.min(y, innerHeight - r.height - 14)) + 'px';
      const close = () => { m.remove(); hints.forEach(([el, text]) => { el.title = text; }); document.removeEventListener('pointerdown', outside, true); document.removeEventListener('keydown', esc, true); };
      const outside = e => { if (!m.contains(e.target)) close(); };
      const esc = e => { if (e.key === 'Escape') { e.stopPropagation(); close(); } };
      setTimeout(() => { document.addEventListener('pointerdown', outside, true); document.addEventListener('keydown', esc, true); }, 0);
      m.addEventListener('click', e => {
        const b = e.target.closest('button[data-i]'); if (!b) return;
        close(); const it = items[+b.dataset.i]; if (it.action) it.action();
      });
      return m;
    },
  };
  // Real clicks with the mouse on a button: proof that somebody can see this desktop (see os-22/boot-screen.sh).
  // detail is 0 when a key pressed the button, and keys can be pressed on a black screen too.
  document.addEventListener('click', e => { if (e.isTrusted && e.detail && e.target.closest('button')) S.call('shell.seen').catch(() => 0); }, true);

  S.on('windows', w => { Shell.windows = w || []; });
  S.on('apps-changed', () => Shell.loadApps());
  S.on('status', st => { Object.assign(Shell.status, st); });
  window.Shell = Shell;
})();
