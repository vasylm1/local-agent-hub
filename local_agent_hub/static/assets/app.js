/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Shared helpers: theme, icons, toast, dialogs, the password question, approvals and the clipboard. */
(function () {
  const root = document.documentElement;
  try { const t = localStorage.getItem('theme'); if (t) root.dataset.theme = t; } catch (e) {}
  try { if (localStorage.getItem('skills') === 'off') root.dataset.skills = 'off'; } catch (e) {}  // the answer of last time, until the server says it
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
    /* A dialog with fields. submit(form) returns a problem to show, or nothing when done.
       ready(form, done) can add buttons that end it with an answer of their own. */
    form({ title, body, action, danger, submit, ready }) {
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
        if (ready) ready(form, done);
        d.showModal();
      });
    },
    /* The recovery key, shown once and ready to print. */
    showRecovery(code) {
      return new Promise((resolve) => {
        const d = document.createElement('dialog'); d.className = 'ds-dialog paper';
        d.innerHTML = `<h2 class="ds-h2">${ui.esc(t('app_name'))}: ${ui.esc(t('rec_title'))}</h2>
          <div class="dialog-body"><p class="on-screen">${ui.esc(t('rec_once'))}</p><code class="once recovery">${ui.esc(code)}</code>
          <p>${ui.esc(t('rec_steps', { url: location.origin }))}</p><p>${ui.esc(t('rec_made', { date: ui.date(new Date()) }))}</p>
          <div class="btn-row wrap on-screen"><button class="ds-btn ds-btn--primary" value="print" type="button">${ui.icon('printer', 'ico--16')}<span>${ui.esc(t('print'))}</span></button>
          <button class="ds-btn ds-btn--outline" value="copy" type="button">${ui.icon('copy', 'ico--16')}<span>${ui.esc(t('copy'))}</span></button></div>
          <label class="ds-check on-screen"><input name="kept" type="checkbox"><span>${ui.esc(t('rec_kept'))}</span></label></div>
          <div class="ds-dialog__actions on-screen"><button class="ds-btn ds-btn--outline" value="close" type="button" disabled>${ui.esc(t('done'))}</button></div>`;
        document.body.appendChild(d);
        const press = (value) => d.querySelector(`[value=${value}]`);
        press('print').onclick = () => print();
        press('copy').onclick = () => ui.copySecret(code, t('rec_title')).catch(() => ui.toast(t('copy_failed'), 'err'));
        d.querySelector('[name=kept]').onchange = (e) => { press('close').disabled = !e.target.checked; };
        press('close').onclick = () => { d.close(); d.remove(); resolve(); };
        d.addEventListener('cancel', (e) => e.preventDefault());  // it cannot be shown again
        d.showModal(); press('print').focus();
      });
    },
    passwordField: (label) => `<label class="ds-field"><span class="ds-label">${ui.esc(t(label))}</span><input class="ds-input" name="password" type="password" autocomplete="current-password" required autofocus></label>${ui.showPassword()}`,
    setPrefs(prefs) {
      ui.prefs = prefs;
      if (prefs.skills) delete root.dataset.skills; else root.dataset.skills = 'off';
      try { if (prefs.skills) localStorage.removeItem('skills'); else localStorage.setItem('skills', 'off'); } catch (e) {}
    },
    localDay(iso) { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d); },
    daysLeft(iso) { return Math.round((ui.localDay(iso) - new Date().setHours(0, 0, 0, 0)) / 86400000); },
    expiryText(iso) { return t(ui.daysLeft(iso) < 0 ? 'expired' : 'valid_until', { date: ui.date(ui.localDay(iso)) }); },
    prefs: { allow_minutes: 0, clipboard_seconds: 30, hide_seconds: 45, remind_days: 14, backups: 20, skills: true },
    amount(n, unit) { return new Intl.NumberFormat(i18n.code, { style: 'unit', unit, unitDisplay: 'long' }).format(n); },
    allowOptions(chosen) {
      const label = { 0: t('only_once'), 15: ui.amount(15, 'minute'), 60: ui.amount(1, 'hour'), 720: t('until_lock') };
      return [0, 15, 60, 720].map(n => `<option value="${n}"${n === chosen ? ' selected' : ''}>${ui.esc(label[n])}</option>`).join('');
    },
    showPassword: () => `<label class="ds-check"><input name="show" type="checkbox"><span>${ui.esc(t('show_password'))}</span></label>`,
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

  const askPassword = (recovery) => ui.form({
    title: t('unlock_title'), action: t('unlock'),
    body: ui.passwordField('password') + (recovery ? `<button class="ds-btn ds-btn--ghost ds-btn--sm" value="forgot" type="button">${ui.esc(t('forgot'))}</button>` : ''),
    async submit(form) {
      try { await server.quietly('POST', '/api/unlock', { password: form.password.value }); } catch (e) { form.password.select(); throw e; }
    },
    ready(form, done) { if (recovery) form.querySelector('[value=forgot]').onclick = () => done('forgot'); },
  });
  async function askRecovery() {
    let next = '';
    const field = (label, name, kind) => `<label class="ds-field"><span class="ds-label">${ui.esc(t(label))}</span><input class="ds-input${name === 'recovery' ? ' mono' : ''}" name="${name}" ${kind} required></label>`;
    const ok = await ui.form({
      title: t('forgot'), action: t('rec_use'),
      body: `<p>${ui.esc(t('rec_use_body'))}</p>${field('rec_title', 'recovery', 'autocomplete="off" autocapitalize="characters" spellcheck="false" autofocus')}
        ${field('new_password', 'password', 'type="password" autocomplete="new-password"')}${field('repeat_password', 'again', 'type="password" autocomplete="new-password"')}${ui.showPassword()}`,
      async submit(form) {
        if (form.password.value.length < 10) return t('pw_short');
        if (form.password.value !== form.again.value) return t('pw_mismatch');
        next = (await server.quietly('POST', '/api/recover', { recovery: form.recovery.value, password: form.password.value })).recovery;
      },
    });
    if (ok) await ui.showRecovery(next);
    return ok;
  }
  server.whenLocked(async () => {
    const { recovery } = await server.quietly('GET', '/api/status').catch(() => ({}));
    for (;;) {
      const answer = await askPassword(recovery);
      if (answer !== 'forgot') return answer;
      if (await askRecovery()) return true;
    }
  });

  const showTyped = (form, on) => form.querySelectorAll('[autocomplete$="password"]').forEach(i => { i.type = on ? 'text' : 'password'; });
  document.addEventListener('change', (e) => { if (e.target.name === 'show') showTyped(e.target.form, e.target.checked); });
  document.addEventListener('reset', (e) => showTyped(e.target, false));

  /* Questions from tools that want to use a section marked "ask me first". */
  const WANTS = { read: 'ask_title', section: 'ask_section', write: 'ask_write' };
  const asked = new Set();
  function ask(question) {
    asked.add(question.id);
    const d = document.createElement('dialog'); d.className = 'ds-dialog'; d.dataset.question = question.id;
    d.innerHTML = `<h2 class="ds-h2">${ui.esc(t(WANTS[question.action], question))}</h2><div class="dialog-body"><p>${ui.esc(t('ask_body'))}</p>
      <label class="ds-field"><span class="ds-label">${ui.esc(t('ask_remember', { section: question.ref.split('.')[0] }))}</span><select class="ds-select" name="minutes">${ui.allowOptions(ui.prefs.allow_minutes)}</select></label></div>
      <div class="ds-dialog__actions"><button class="ds-btn ds-btn--outline" value="deny" type="button">${ui.esc(t('deny'))}</button>
      <button class="ds-btn ds-btn--primary" value="allow" type="button">${ui.esc(t('allow'))}</button></div>`;
    document.body.appendChild(d);
    const answer = async (value) => {
      const minutes = Number(d.querySelector('select').value);
      d.close(); d.remove();
      await server.quietly('POST', `/api/approvals/${question.id}`, { allow: value === 'allow', minutes }).catch(() => {});
    };
    d.querySelectorAll('button').forEach(b => { b.onclick = () => answer(b.value); });
    d.addEventListener('cancel', (e) => { e.preventDefault(); answer('deny'); });
    d.showModal(); d.querySelector('[value=deny]').focus();
  }
  let title = '';
  async function watchQuestions() {
    try {
      const open = await server.quietly('GET', '/api/approvals').catch(e => { if (![401, 423].includes(e.status)) throw e; return []; });  // any other trouble: keep the open questions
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
    ui.status = server.quietly('GET', '/api/status').then(async status => {
      const lock = document.getElementById('lockBtn');
      if (status.protected && lock) {
        lock.hidden = false;
        lock.onclick = async () => {
          try { await server.quietly('POST', '/api/lock'); location.reload(); } catch (e) { ui.toast(t('not_locked', { error: e.message }), 'err'); }
        };
      }
      if (!status.locked && status.session) {
        ui.setPrefs((await server.quietly('GET', '/api/meta')).prefs);
      }
      if (status.protected) watchQuestions();
      return status;
    });
  });
})();
