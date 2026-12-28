/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Shared helpers: theme, icons, toast, dialogs, unlocking, approvals and the clipboard. */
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
    /* A dialog with fields. submit(form) returns a problem to show, or nothing when done. */
    form({ title, body, action, danger, submit }) {
      return new Promise((resolve) => {
        const d = document.createElement('dialog'); d.className = 'ds-dialog';
        d.innerHTML = `<form><h2 class="ds-h2">${ui.esc(title)}</h2><div class="dialog-body">${body}</div>
          <p class="ds-error" role="alert" hidden></p>
          <div class="ds-dialog__actions"><button class="ds-btn ds-btn--outline" value="no" type="button">${ui.esc(t('cancel'))}</button>
          <button class="ds-btn ${danger ? 'ds-btn--danger' : 'ds-btn--primary'}" value="yes" type="submit">${ui.esc(action)}</button></div></form>`;
        document.body.appendChild(d);
        const form = d.querySelector('form'), error = d.querySelector('.ds-error'), yes = d.querySelector('[value=yes]');
        const done = (v) => { d.close(); d.remove(); resolve(v); };
        d.querySelector('[value=no]').onclick = () => done(false);
        d.addEventListener('cancel', (e) => { e.preventDefault(); done(false); });
        form.onsubmit = async (e) => {
          e.preventDefault();
          yes.disabled = true;
          const problem = await submit(form).catch(err => err.message);
          yes.disabled = false;
          if (!problem) return done(true);
          error.textContent = problem; error.hidden = false;
        };
        d.showModal();
      });
    },
    prefs: { allow_minutes: 0, clipboard_seconds: 30, hide_seconds: 45, remind_days: 14, backups: 20 },
    amount(n, unit) { return new Intl.NumberFormat(i18n.code, { style: 'unit', unit, unitDisplay: 'long' }).format(n); },
    allowOptions(chosen) {
      const label = { 0: t('only_once'), 15: ui.amount(15, 'minute'), 60: ui.amount(1, 'hour'), 720: t('until_lock') };
      return [0, 15, 60, 720].map(n => `<option value="${n}"${n === chosen ? ' selected' : ''}>${ui.esc(label[n])}</option>`).join('');
    },
    async download(path, name) {
      const res = await fetch(path);
      if (!res.ok) throw new Error(await ui.reason(res));
      const link = document.createElement('a');
      link.href = URL.createObjectURL(await res.blob());
      link.download = name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    },
    async send(method, path, body) {
      const res = await fetch(path, { method, headers: { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
      if (!res.ok) throw new Error(await ui.reason(res));
      return res.json();
    },
    /* The server answers in English; the rules people meet most have translations. */
    async reason(res) {
      const { detail } = await res.json().catch(() => ({}));
      if (typeof detail !== 'string') return res.statusText || String(res.status);
      if (detail.startsWith('section names')) return t('err_section');
      if (detail.startsWith('key names')) return t('err_key');
      if (detail.startsWith('wrong password')) return t('wrong_password');
      return detail;
    },
    base64(file) {
      return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(',')[1] || '');
        reader.onerror = () => reject(reader.error);
        reader.readAsDataURL(file);
      });
    },
    date(iso, options) { return new Intl.DateTimeFormat(i18n.code, options || { dateStyle: 'medium' }).format(new Date(iso)); },

    /* Without the clipboard API (plain http on another host, or not allowed) the old
       command still copies. True when the clipboard can also be cleared later. */
    async copy(text) {
      if (navigator.clipboard) { try { await navigator.clipboard.writeText(text); return true; } catch (e) {} }
      const area = document.createElement('textarea');
      area.value = text; area.className = 'offscreen';
      (document.querySelector('dialog[open]') || document.body).append(area);
      area.select();
      const ok = document.execCommand('copy');
      area.remove();
      if (!ok) throw new Error('clipboard');
      return false;
    },
    /* Browsers only let the front window change the clipboard, so a missed
       moment is caught up when the window comes back. */
    async copySecret(text, ref) {
      const clearable = await ui.copy(text);
      clearTimeout(clearing);
      due = false;
      const seconds = ui.prefs.clipboard_seconds;
      if (!clearable || !seconds) return ui.toast(t('ref_copied', { ref }));
      ui.toast(t('value_copied', { time: ui.amount(seconds, 'second') }));
      clearing = setTimeout(() => { due = true; clearClipboard(); }, seconds * 1000);
    },
  };

  let clearing = null, due = false;
  function clearClipboard() {
    if (due) navigator.clipboard.writeText('').then(() => { due = false; }, () => {});
  }
  window.addEventListener('focus', clearClipboard);
  document.addEventListener('copy', () => { clearTimeout(clearing); due = false; });

  /* A locked vault or an ended session: ask for the password once, then repeat the request. */
  const plainFetch = window.fetch.bind(window);
  let unlocking = null;
  function unlock() {
    unlocking ??= ui.form({
      title: t('unlock_title'), action: t('unlock'),
      body: `<label class="ds-field"><span class="ds-label">${ui.esc(t('password'))}</span>
        <input class="ds-input" name="password" type="password" autocomplete="current-password" required autofocus></label>`,
      async submit(form) {
        const res = await plainFetch('/api/unlock', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password: form.password.value }) });
        if (!res.ok) { form.password.select(); return ui.reason(res); }
      },
    }).finally(() => { unlocking = null; });
    return unlocking;
  }
  window.fetch = async (url, options) => {
    const res = await plainFetch(url, options);
    if (res.status !== 401 && res.status !== 423) return res;
    return (await unlock()) ? plainFetch(url, options) : res;
  };

  /* Questions from tools that want to read a section marked "ask me first". */
  const asked = new Set();
  function ask(question) {
    asked.add(question.id);
    const d = document.createElement('dialog'); d.className = 'ds-dialog'; d.dataset.question = question.id;
    d.innerHTML = `<h2 class="ds-h2">${ui.esc(t('ask_title', question))}</h2><div class="dialog-body"><p>${ui.esc(t('ask_body'))}</p>
      <label class="ds-field"><span class="ds-label">${ui.esc(t('allow_for'))}</span><select class="ds-select" name="minutes">${ui.allowOptions(ui.prefs.allow_minutes)}</select></label></div>
      <div class="ds-dialog__actions"><button class="ds-btn ds-btn--outline" value="deny" type="button">${ui.esc(t('deny'))}</button>
      <button class="ds-btn ds-btn--primary" value="allow" type="button">${ui.esc(t('allow'))}</button></div>`;
    document.body.appendChild(d);
    const answer = async (value) => {
      const minutes = Number(d.querySelector('select').value);
      d.close(); d.remove();
      await plainFetch(`/api/approvals/${question.id}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ allow: value === 'allow', minutes }) }).catch(() => {});
    };
    d.querySelectorAll('button').forEach(b => { b.onclick = () => answer(b.value); });
    d.addEventListener('cancel', (e) => { e.preventDefault(); answer('deny'); });
    d.showModal(); d.querySelector('[value=deny]').focus();
  }
  let title = '';
  async function watchQuestions() {
    try {
      const res = await plainFetch('/api/approvals');
      const open = res.ok ? await res.json() : [];
      document.querySelectorAll('dialog[data-question]').forEach(d => { if (!open.some(q => q.id === d.dataset.question)) { d.close(); d.remove(); } });
      open.filter(q => !asked.has(q.id)).forEach(ask);
      document.title = (open.length ? `(${open.length}) ` : '') + title;
    } catch (e) {}
    setTimeout(watchQuestions, 2000);
  }

  i18n.ready.then(() => {
    document.querySelectorAll('[data-icon]').forEach(n => { n.insertAdjacentHTML('afterbegin', ui.icon(n.dataset.icon)); });
    if (!['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname)) document.querySelectorAll('[data-i18n=local_only]').forEach(n => { n.textContent = location.host; });
    const btn = document.getElementById('themeBtn');
    if (btn) {
      const dark = () => root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
      const paint = () => { btn.innerHTML = ui.icon(dark() ? 'sun' : 'moon') + `<span>${ui.esc(t(dark() ? 'theme_light' : 'theme_dark'))}</span>`; };
      btn.onclick = () => { root.dataset.theme = dark() ? 'light' : 'dark'; try { localStorage.setItem('theme', root.dataset.theme); } catch (e) {} paint(); };
      paint();
    }
    title = document.title;
    ui.status = plainFetch('/api/status').then(r => r.json()).then(async status => {
      const lock = document.getElementById('lockBtn');
      if (status.protected && lock) {
        lock.hidden = false;
        lock.onclick = async () => { await plainFetch('/api/lock', { method: 'POST' }); location.reload(); };
      }
      if (!status.locked && status.session) {
        const meta = await plainFetch('/api/meta');
        if (meta.ok) ui.prefs = (await meta.json()).prefs;
      }
      if (status.protected) watchQuestions();
      return status;
    });
  });
})();
