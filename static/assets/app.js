/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Shared helpers: theme, icons, toast, confirm dialog. */
(function () {
  const root = document.documentElement;
  try { const t = localStorage.getItem('theme'); if (t) root.dataset.theme = t; } catch (e) {}
  window.ui = {
    icon(name, cls) {
      return `<svg class="ico ${cls || ''}" aria-hidden="true"><use href="/assets/sprite.svg#i-${name}"></use></svg>`;
    },
    esc(s) { return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); },
    toast(msg, kind) {
      let el = document.getElementById('toast');
      if (!el) { el = document.createElement('div'); el.id = 'toast'; el.className = 'toast'; el.setAttribute('role', 'status'); document.body.appendChild(el); }
      el.textContent = msg; el.className = 'toast show' + (kind === 'err' ? ' err' : '');
      clearTimeout(el._t); el._t = setTimeout(() => el.classList.remove('show'), 2400);
    },
    confirm({ title, body, action, danger }) {
      return new Promise((resolve) => {
        const d = document.createElement('dialog'); d.className = 'ds-dialog';
        d.innerHTML = `<h2 class="ds-h2" style="margin:0 0 8px">${ui.esc(title)}</h2><p style="margin:0;color:var(--muted-foreground);white-space:pre-line">${ui.esc(body || '')}</p>
          <div class="ds-dialog__actions"><button class="ds-btn ds-btn--outline" value="no" type="button">${ui.esc(t('cancel'))}</button>
          <button class="ds-btn ${danger ? 'ds-btn--danger' : 'ds-btn--primary'}" value="yes" type="button">${ui.esc(action || t('confirm'))}</button></div>`;
        document.body.appendChild(d);
        const done = (v) => { d.close(); d.remove(); resolve(v); };
        d.querySelector('[value=no]').onclick = () => done(false);
        d.querySelector('[value=yes]').onclick = () => done(true);
        d.addEventListener('cancel', (e) => { e.preventDefault(); done(false); });
        d.showModal(); d.querySelector('[value=no]').focus();
      });
    },
  };
  i18n.ready.then(() => {
    document.querySelectorAll('[data-icon]').forEach(n => { n.insertAdjacentHTML('afterbegin', ui.icon(n.dataset.icon)); });
    const btn = document.getElementById('themeBtn');
    if (btn) {
      const dark = () => root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
      const paint = () => { btn.innerHTML = ui.icon(dark() ? 'sun' : 'moon') + `<span>${ui.esc(t(dark() ? 'theme_light' : 'theme_dark'))}</span>`; };
      btn.onclick = () => { root.dataset.theme = dark() ? 'light' : 'dark'; try { localStorage.setItem('theme', root.dataset.theme); } catch (e) {} paint(); };
      paint();
    }
  });
})();
