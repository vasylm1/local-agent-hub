/* SPDX-License-Identifier: AGPL-3.0-or-later */
const $ = (id) => document.getElementById(id);
const { esc, icon, toast } = ui;
const WHO = { browser: 'who_browser', 'local program': 'who_program', someone: 'who_someone', 'this app': 'who_app' };
const LOG_ROWS = 100;
const COPY_DAYS = 30;  // then the check asks for a new copy
const found = {};  // what the server said last: status, meta, storage
let isProtected = false, events = [];

function problem(id, text) { $(id).textContent = text; $(id).hidden = !text; }

async function showPassword() {
  const status = found.status = await server.get('/api/status');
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

async function showGuard() {
  const { found: here, on, watched, skipped } = await server.get('/api/guard');
  $('guardState').textContent = !here ? t('guard_none') : on ? t('guard_on', { n: watched.length }) : t('guard_off');
  $('guardBtn').hidden = !here;
  $('guardBtn').textContent = t(on ? 'guard_turn_off' : 'guard_turn_on');
  $('guardBtn').className = `ds-btn ds-btn--${on ? 'outline' : 'primary'}`;
  $('guardBtn').onclick = async () => {
    try { await server.put('/api/guard', { on: !on }); toast(t(on ? 'guard_ended' : 'guard_started')); } catch (err) { toast(t('not_saved', { error: err.message }), 'err'); }
    showAll();
  };
  $('guardMore').hidden = !here || !skipped.length;
  $('guardMore').firstElementChild.textContent = t('guard_skipped', { n: skipped.length });
  $('guardSkipped').textContent = skipped.join(', ');
}

async function showPrefs() {
  const { prefs } = found.meta = await server.get('/api/meta');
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

/* ---- the check: [title, state, text] for each line */
const day = (iso) => ui.date(iso, { dateStyle: 'medium', timeStyle: 'short' });
async function showChecks() {
  const { status, meta, storage } = found, tokens = isProtected ? await server.get('/api/tokens') : [];
  const ends = [...Object.entries(meta.expires).flatMap(([s, keys]) => Object.entries(keys).map(([k, iso]) => [iso, `${s}.${k}`])),
    ...tokens.filter(x => x.expires).map(x => [x.expires, t('token_ref', { name: x.name })])]
    .filter(([iso]) => ui.daysLeft(iso) <= ui.prefs.remind_days).sort();
  const names = ends.slice(0, 3).map(([, name]) => name).join(', ') + (ends.length > 3 ? ` +${ends.length - 3}` : '');
  const old = !storage.downloaded || Date.now() - new Date(storage.downloaded) > COPY_DAYS * 86400000;
  const checks = [
    [t('password'), !isProtected ? 'bad' : status.plain_copies.length ? 'warn' : 'ok', t(!isProtected ? 'check_open' : status.plain_copies.length ? 'check_readable' : 'check_closed')],
    [t('rec_title'), status.recovery ? 'ok' : 'warn', t(status.recovery ? 'rec_on' : 'rec_off')],
    [t('check_copy'), old ? 'warn' : 'ok', !storage.downloaded ? t('check_copy_none') : t(old ? 'check_copy_old' : 'check_copy_ok', { date: day(storage.downloaded) })],
    [t('check_ends'), !ends.length ? 'ok' : ui.daysLeft(ends[0][0]) < 0 ? 'bad' : 'warn', ends.length ? t('check_ends_soon', { list: names }) : t('check_ends_ok')],
  ];
  const marks = { ok: 'check', warn: 'alert', bad: 'x' };
  $('checks').innerHTML = checks.map(([title, state, text]) => `<li class="check check--${state}"><span class="ds-alert__mark">${icon(marks[state])}</span>
    <div><b>${esc(title)}</b><span class="muted">${esc(text)}</span></div></li>`).join('');
}

function bytes(n) {
  const [size, unit] = n < 1e6 ? [n / 1e3, 'kilobyte'] : [n / 1e6, 'megabyte'];
  return new Intl.NumberFormat(i18n.code, { style: 'unit', unit, maximumFractionDigits: 1 }).format(size);
}
async function showStorage() {
  const { folder, versions, size, downloaded } = found.storage = await server.get('/api/storage');
  const facts = [['storage_folder', folder], ['storage_versions', versions ? `${versions} (${bytes(size)})` : '0'], ['storage_last', downloaded ? day(downloaded) : t('never')]];
  $('bakInfo').innerHTML = facts.map(([name, value]) => `<dt>${esc(t(name))}</dt><dd${name === 'storage_folder' ? ' class="mono"' : ''}>${esc(value)}</dd>`).join('');
}
async function showBackups() {
  const list = await server.get('/api/backups');
  $('bakList').replaceChildren(...list.map((b) => {
    const date = day(b.at);
    const names = b.differs.slice(0, 4).join(', ') + (b.differs.length > 4 ? ` +${b.differs.length - 4}` : '');
    const row = document.createElement('div');
    row.className = 'token';
    row.innerHTML = `<div><b>${esc(date)}</b><span class="muted">${esc(t('keys', { n: b.keys }))}. ${esc(names ? t('backup_differs', { list: names }) : t('backup_same'))}</span></div>
      <button class="ds-btn ds-btn--ghost ds-btn--sm" type="button" aria-label="${esc(`${t('restore')} ${date}`)}">${icon('refresh', 'ico--16')}<span>${esc(t('restore'))}</span></button>`;
    row.querySelector('button').disabled = !names;
    row.querySelector('button').onclick = async () => {
      const ok = await ui.form({
        title: t('restore_title', { date }), action: t('restore'),
        body: `<label class="ds-field"><span class="ds-label">${esc(t('restore_what'))}</span><select class="ds-select" name="what"><option value="">${esc(t('restore_all'))}</option>${b.holds.map(ref => `<option value="${esc(ref)}">${esc(ref)}</option>`).join('')}</select></label>
          <p>${esc(t('restore_body'))}</p>`,
        async submit(form) {
          const ref = form.what.value, dot = ref.indexOf('.');  // a section has no dot in its name
          if (ref) await server.post(`/api/backups/${b.id}/secret`, { section: ref.slice(0, dot), key: ref.slice(dot + 1) });
          else await server.post(`/api/backups/${b.id}/restore`);
        },
      });
      if (ok) { toast(t('ev_restored')); showAll(); }
    };
    return row;
  }));
  if (!list.length) $('bakList').innerHTML = `<p class="muted">${esc(t('backups_none'))}</p>`;
}
$('bakGet').onclick = async () => {
  if (!isProtected && !(await ui.confirm({ title: t('backup_download'), body: t('backup_plain'), action: t('backup_download') }))) return;
  const today = new Date().toLocaleDateString('sv').replaceAll('-', '');
  try { await server.download('/api/backup', null, `secrets-${today}.${isProtected ? 'enc' : 'md'}`); showAll(); } catch (err) { toast(t('read_failed', { error: err.message }), 'err'); }
};

$('bakUse').onclick = async () => {
  let n = 0;
  const ok = await ui.form({
    title: t('copy_use'), action: t('restore'), danger: true,
    body: `<p>${esc(t('copy_body'))}</p>
      <label class="ds-field"><span class="ds-label">${esc(t('copy_file'))}</span><input class="ds-input" name="file" type="file" accept=".enc,.md" required></label>
      <label class="ds-field"><span class="ds-label">${esc(t('copy_password'))}</span><input class="ds-input" name="password" type="password" autocomplete="off"></label>${ui.showPassword()}`,
    async submit(form) {
      const file = form.file.files[0];
      n = (await server.post('/api/backup/restore', { filename: file.name, data: await ui.base64(file), password: form.password.value })).secrets;
    },
  });
  if (ok) { toast(t('copy_done', { n })); showAll(); }
};

const whoText = (who) => WHO[who] ? t(WHO[who]) : who;
async function showLog() {
  events = await server.get('/api/log');
  const chosen = $('logWho').value, names = [...new Set(events.map(e => e.who).concat(chosen || []))];
  $('logWho').replaceChildren(new Option(t('cat_all'), ''), ...names.map(n => new Option(whoText(n), n, false, n === chosen)));
  showEvents();
}
function showEvents() {
  const who = $('logWho').value, text = $('logRef').value.trim().toLowerCase();
  const entries = events.filter(e => (!who || e.who === who) && e.ref.toLowerCase().includes(text)).slice(0, LOG_ROWS);
  const when = { dateStyle: 'medium', timeStyle: 'medium' };
  $('log').innerHTML = entries.length ? `<div class="ds-table-wrap" tabindex="0" role="region" aria-labelledby="logHead"><table class="ds-table"><tbody>${entries.map(e => `<tr>
    <td class="muted nowrap">${esc(ui.date(e.at, when))}</td><td>${esc(whoText(e.who))}</td><td>${esc(t('ev_' + e.what.replaceAll(' ', '_')))}</td><td class="mono">${esc(e.ref)}</td></tr>`).join('')}</tbody></table></div>`
    : `<p class="muted">${esc(t(events.length ? 'no_match' : 'log_empty'))}</p>`;
}
$('logWho').onchange = $('logRef').oninput = showEvents;

async function showAll() {
  try {
    await showPassword();
    await showPrefs();
    await showGuard();
    await showBackups();
    await showStorage();
    await showLog();
    await showPassword();  // the list of readable copies needs the session the steps above may have opened
    await showChecks();
  } catch (err) { $('log').innerHTML = `<p class="ds-error" role="alert">${esc(t('load_failed'))}: ${esc(err.message)}</p>`; }
}
i18n.ready.then(showAll);
