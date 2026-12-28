/* SPDX-License-Identifier: AGPL-3.0-or-later */
const $ = (id) => document.getElementById(id);
const { esc, icon, toast } = ui;
const WHO = { browser: 'who_browser', 'local program': 'who_program', someone: 'who_someone' };
const LOG_ROWS = 100;
let isProtected = false;

function problem(id, text) { $(id).textContent = text; $(id).hidden = !text; }

async function showPassword() {
  const res = await fetch('/api/status');
  const status = await res.json();
  isProtected = status.protected;
  $('pwState').textContent = isProtected ? t('pw_on') : `${t('pw_off')} ${t('pw_scripts')}`;
  $('pwBtn').textContent = t(isProtected ? 'pw_change' : 'pw_set');
  $('currentRow').hidden = $('pwOff').hidden = !isProtected;
  $('pwForm').current.required = isProtected;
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
    await ui.send('POST', '/api/protection', { password: form.password.value, current: form.current.value });
    const first = !isProtected;
    form.reset();
    toast(t('saved'));
    if (first) return location.reload();  // the lock button and the questions start with the page
    await showAll();
  } catch (err) { problem('pwErr', err.message); } finally { $('pwBtn').disabled = false; }
};
$('pwOff').onclick = async () => {
  const ok = await ui.form({
    title: t('pw_remove'), action: t('pw_remove'), danger: true,
    body: `<p>${esc(t('pw_remove_body'))}</p><label class="ds-field"><span class="ds-label">${esc(t('current_password'))}</span><input class="ds-input" name="password" type="password" autocomplete="current-password" required autofocus></label>`,
    submit: async (form) => { await ui.send('DELETE', '/api/protection', { password: form.password.value }); },
  });
  if (ok) location.reload();
};

async function showTokens() {
  $('tokIntro').textContent = t(isProtected ? 'tokens_intro' : 'tokens_need');
  $('tokArea').hidden = !isProtected;
  if (!isProtected) return;
  const [tokens, sections] = await Promise.all([ui.send('GET', '/api/tokens'), ui.send('GET', '/api/sections')]);
  $('tokList').replaceChildren(...tokens.map((token) => {
    const row = document.createElement('div');
    row.className = 'token';
    row.innerHTML = `<div><b>${esc(token.name)}</b><span class="muted">${esc(token.sections.includes('*') ? t('token_all') : token.sections.join(', '))}</span></div>
      <button class="ds-btn ds-btn--ghost ds-btn--sm" type="button" aria-label="${esc(`${t('delete')} ${token.name}`)}">${icon('trash', 'ico--16')}<span>${esc(t('delete'))}</span></button>`;
    row.querySelector('button').onclick = async () => {
      if (!(await ui.confirm({ title: t('delete_title', { ref: token.name }), action: t('delete'), danger: true }))) return;
      try { await ui.send('DELETE', '/api/tokens/' + token.id); } catch (err) { toast(t('not_deleted', { error: err.message }), 'err'); }
      $('tokNew').hidden = true;
      showAll();
    };
    return row;
  }));
  if (!tokens.length) $('tokList').innerHTML = `<p class="muted">${esc(t('token_none'))}</p>`;
  const pick = (value, label) => `<label class="ds-check"><input type="checkbox" name="section" value="${esc(value)}"><span>${esc(label)}</span></label>`;
  $('tokSections').innerHTML = pick('*', t('token_all')) + Object.keys(sections).sort((a, b) => a.localeCompare(b)).map(s => pick(s, s)).join('');
  const all = $('tokSections').querySelector('[value="*"]');
  all.onchange = () => $('tokSections').querySelectorAll('input').forEach(i => { if (i !== all) i.disabled = all.checked; });
}
$('tokForm').onsubmit = async (e) => {
  e.preventDefault();
  const form = e.target;
  const sections = [...form.querySelectorAll('[name=section]:checked:not(:disabled)')].map(i => i.value);
  problem('tokErr', sections.length ? '' : t('token_pick'));
  if (!sections.length) return;
  try {
    const { token } = await ui.send('POST', '/api/tokens', { name: form.elements.name.value, sections });
    form.reset();
    $('tokNew').innerHTML = `<span class="ds-alert__mark">${icon('check')}</span><div><div class="ds-alert__title">${esc(t('token_once'))}</div><code class="once">${esc(token)}</code>
      <button class="ds-btn ds-btn--outline ds-btn--sm" type="button">${icon('copy', 'ico--16')}<span>${esc(t('copy'))}</span></button></div>`;
    $('tokNew').querySelector('button').onclick = () => ui.copySecret(token, form.elements.name.value || t('token_name'));
    $('tokNew').hidden = false;
    await showAll();
  } catch (err) { problem('tokErr', err.message); }
};

async function showPrefs() {
  const { prefs } = await ui.send('GET', '/api/meta');
  ui.prefs = prefs;
  const time = (n) => n ? (n < 120 ? ui.amount(n, 'second') : ui.amount(n / 60, 'minute')) : t('never');
  const choices = { clipboard_seconds: [[15, 30, 60, 120, 0], time], hide_seconds: [[15, 45, 120, 300], time],
    remind_days: [[7, 14, 30, 60], (n) => ui.amount(n, 'day')], backups: [[0, 5, 20, 50, 100], String] };
  const form = $('prefForm');
  form.allow_minutes.innerHTML = ui.allowOptions(prefs.allow_minutes);
  for (const [name, [values, label]] of Object.entries(choices)) {
    if (!values.includes(prefs[name])) values.unshift(prefs[name]);  // set through SECRETS_BACKUPS
    form[name].replaceChildren(...values.map(v => new Option(label(v), v, false, v === prefs[name])));
  }
}
$('prefForm').onchange = async (e) => {
  try { await ui.send('PUT', '/api/meta/prefs', { [e.target.name]: Number(e.target.value) }); toast(t('saved')); } catch (err) { toast(t('not_saved', { error: err.message }), 'err'); }
  showAll();
};

async function showBackups() {
  const list = await ui.send('GET', '/api/backups');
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
      try { await ui.send('POST', `/api/backups/${b.id}/restore`); toast(t('ev_restored')); } catch (err) { toast(t('not_saved', { error: err.message }), 'err'); }
      showAll();
    };
    return row;
  }));
  if (!list.length) $('bakList').innerHTML = `<p class="muted">${esc(t('backups_none'))}</p>`;
}
$('bakGet').onclick = async () => {
  if (!isProtected && !(await ui.confirm({ title: t('backup_download'), body: t('backup_plain'), action: t('backup_download') }))) return;
  const day = new Date().toLocaleDateString('sv').replaceAll('-', '');
  try { await ui.download('/api/backup', `secrets-${day}.${isProtected ? 'enc' : 'md'}`); showLog(); } catch (err) { toast(t('read_failed', { error: err.message }), 'err'); }
};

async function showLog() {
  const entries = (await ui.send('GET', '/api/log')).slice(0, LOG_ROWS);
  const when = { dateStyle: 'medium', timeStyle: 'medium' };
  $('log').innerHTML = entries.length ? `<div class="ds-table-wrap" tabindex="0" role="region" aria-labelledby="logHead"><table class="ds-table"><tbody>${entries.map(e => `<tr>
    <td class="muted nowrap">${esc(ui.date(e.at, when))}</td><td>${esc(WHO[e.who] ? t(WHO[e.who]) : e.who)}</td><td>${esc(t('ev_' + e.what.replaceAll(' ', '_')))}</td><td class="mono">${esc(e.ref)}</td></tr>`).join('')}</tbody></table></div>`
    : `<p class="muted">${esc(t('log_empty'))}</p>`;
}

async function showAll() {
  try {
    await showPassword();
    await showTokens();
    await showPrefs();
    await showBackups();
    await showLog();
    await showPassword();  // the list of readable copies needs the session the steps above may have opened
  } catch (err) { $('log').innerHTML = `<p class="ds-error" role="alert">${esc(t('load_failed'))}: ${esc(err.message)}</p>`; }
}
i18n.ready.then(showAll);
