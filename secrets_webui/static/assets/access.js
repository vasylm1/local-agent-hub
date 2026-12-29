/* SPDX-License-Identifier: AGPL-3.0-or-later */
const $ = (id) => document.getElementById(id);
const { esc, icon, toast } = ui;
const WHO = { browser: 'who_browser', 'local program': 'who_program', someone: 'who_someone', 'this app': 'who_app' };
const LOG_ROWS = 100;
let isProtected = false;

function problem(id, text) { $(id).textContent = text; $(id).hidden = !text; }

async function showPassword() {
  const status = await server.get('/api/status');
  isProtected = status.protected;
  $('pwState').textContent = isProtected ? t('pw_on') : `${t('pw_off')} ${t('pw_scripts')}`;
  $('pwBtn').textContent = t(isProtected ? 'pw_change' : 'pw_set');
  $('currentRow').hidden = $('pwOff').hidden = !isProtected;
  $('pwForm').current.required = isProtected;
  $('recFirst').hidden = isProtected;
  $('recCard').hidden = !isProtected;
  $('recState').textContent = t(status.recovery ? 'rec_on' : 'rec_off');
  $('recBtn').lastElementChild.textContent = t(status.recovery ? 'rec_new' : 'rec_make');
  $('copies').hidden = !status.plain_copies.length;
  $('copies').innerHTML = `<span class="ds-alert__mark">!</span><div class="ds-alert__body">${esc(t('plain_copies', { list: status.plain_copies.join(', ') }))}</div>`;
}

$('pwForm').onsubmit = async (e) => {
  e.preventDefault();
  const form = e.target;
  problem('pwErr', '');
  if (form.password.value.length < 10) return problem('pwErr', t('pw_short'));
  if (form.password.value !== form.again.value) return problem('pwErr', t('pw_mismatch'));
  $('pwBtn').disabled = true;
  try {
    await server.post('/api/protection', { password: form.password.value, current: form.current.value });
    const first = !isProtected, password = form.password.value, wanted = first && form.recovery.checked;
    form.reset();
    toast(t('saved'));
    if (wanted) await ui.showRecovery((await server.post('/api/recovery', { password })).recovery);
    if (first) return location.reload();  // the lock button and the questions start with the page
    await showAll();
  } catch (err) {
    await showPassword().catch(() => {});  // the password may be set although the recovery key failed
    problem('pwErr', err.message);
  } finally { $('pwBtn').disabled = false; }
};
$('recBtn').onclick = async () => {
  let code = '';
  await ui.form({
    title: t('rec_make'), action: t('rec_make'),
    body: `<p>${esc(t('rec_replaces'))}</p>${ui.passwordField('current_password')}`,
    submit: async (form) => { code = (await server.post('/api/recovery', { password: form.password.value })).recovery; },
  });
  if (code) await ui.showRecovery(code);
  showAll();
};
$('pwOff').onclick = async () => {
  const ok = await ui.form({
    title: t('pw_remove'), action: t('pw_remove'), danger: true,
    body: `<p>${esc(t('pw_remove_body'))}</p>${ui.passwordField('current_password')}`,
    submit: async (form) => { await server.remove('/api/protection', null, { password: form.password.value }); },
  });
  if (ok) location.reload();
};

async function showPrefs() {
  const { prefs } = await server.get('/api/meta');
  ui.setPrefs(prefs);
  const time = (n) => n ? (n < 120 ? ui.amount(n, 'second') : ui.amount(n / 60, 'minute')) : t('never');
  const choices = { clipboard_seconds: [[15, 30, 60, 120, 0], time], hide_seconds: [[15, 45, 120, 300], time],
    remind_days: [[7, 14, 30, 60], (n) => ui.amount(n, 'day')], backups: [[0, 5, 20, 50, 100], String] };
  const form = $('prefForm');
  form.skills.checked = prefs.skills;
  form.skills.disabled = false;  // a click before this would be lost
  form.allow_minutes.innerHTML = ui.allowOptions(prefs.allow_minutes);
  for (const [name, [values, label]] of Object.entries(choices)) {
    if (!values.includes(prefs[name])) values.unshift(prefs[name]);  // set through SECRETS_BACKUPS
    form[name].replaceChildren(...values.map(v => new Option(label(v), v, false, v === prefs[name])));
  }
}
$('prefForm').onchange = async (e) => {
  const choice = e.target.type === 'checkbox' ? e.target.checked : Number(e.target.value);
  try { await server.put('/api/meta/prefs', { [e.target.name]: choice }); toast(t('saved')); } catch (err) { toast(t('not_saved', { error: err.message }), 'err'); }
  showAll();
};

async function showBackups() {
  const list = await server.get('/api/backups');
  $('bakList').replaceChildren(...list.map((b) => {
    const date = ui.date(b.at, { dateStyle: 'medium', timeStyle: 'short' });
    const names = b.differs.slice(0, 4).join(', ') + (b.differs.length > 4 ? ` +${b.differs.length - 4}` : '');
    const row = document.createElement('div');
    row.className = 'token';
    row.innerHTML = `<div><b>${esc(date)}</b><span class="muted">${esc(t('keys', { n: b.keys }))}. ${esc(names ? t('backup_differs', { list: names }) : t('backup_same'))}</span></div>
      <button class="ds-btn ds-btn--ghost ds-btn--sm" type="button" aria-label="${esc(`${t('restore')} ${date}`)}">${icon('refresh', 'ico--16')}<span>${esc(t('restore'))}</span></button>`;
    row.querySelector('button').disabled = !names;
    row.querySelector('button').onclick = async () => {
      if (!(await ui.confirm({ title: t('restore_title', { date }), body: t('restore_body'), action: t('restore') }))) return;
      try { await server.post(`/api/backups/${b.id}/restore`); toast(t('ev_restored')); } catch (err) { toast(t('not_saved', { error: err.message }), 'err'); }
      showAll();
    };
    return row;
  }));
  if (!list.length) $('bakList').innerHTML = `<p class="muted">${esc(t('backups_none'))}</p>`;
}
$('bakGet').onclick = async () => {
  if (!isProtected && !(await ui.confirm({ title: t('backup_download'), body: t('backup_plain'), action: t('backup_download') }))) return;
  const day = new Date().toLocaleDateString('sv').replaceAll('-', '');
  try { await server.download('/api/backup', null, `secrets-${day}.${isProtected ? 'enc' : 'md'}`); showLog(); } catch (err) { toast(t('read_failed', { error: err.message }), 'err'); }
};

async function showLog() {
  const entries = (await server.get('/api/log')).slice(0, LOG_ROWS);
  const when = { dateStyle: 'medium', timeStyle: 'medium' };
  $('log').innerHTML = entries.length ? `<div class="ds-table-wrap" tabindex="0" role="region" aria-labelledby="logHead"><table class="ds-table"><tbody>${entries.map(e => `<tr>
    <td class="muted nowrap">${esc(ui.date(e.at, when))}</td><td>${esc(WHO[e.who] ? t(WHO[e.who]) : e.who)}</td><td>${esc(t('ev_' + e.what.replaceAll(' ', '_')))}</td><td class="mono">${esc(e.ref)}</td></tr>`).join('')}</tbody></table></div>`
    : `<p class="muted">${esc(t('log_empty'))}</p>`;
}

async function showAll() {
  try {
    await showPassword();
    await showPrefs();
    await showBackups();
    await showLog();
    await showPassword();  // the list of readable copies needs the session the steps above may have opened
  } catch (err) { $('log').innerHTML = `<p class="ds-error" role="alert">${esc(t('load_failed'))}: ${esc(err.message)}</p>`; }
}
i18n.ready.then(showAll);
