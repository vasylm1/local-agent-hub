/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* The API page: the address, tokens, examples for the person's own secrets, and a text for agents. */
const $ = (id) => document.getElementById(id);
let sectionNames = [];
const { esc, icon, toast } = ui;
const BASE = document.documentElement.hasAttribute('data-demo') ? 'http://127.0.0.1:8766' : location.origin;
let isProtected = false;

function problem(id, text) { $(id).textContent = text; $(id).hidden = !text; }
function copyButton(id, text, name) { $(id).onclick = () => ui.copy(text()).then(() => toast(t('ref_copied', { ref: t(name) })), () => toast(t('copy_failed'), 'err')); }

/* ---- tokens */
function tokenRow(token) {
  const row = document.createElement('div');
  row.className = 'token';
  const over = token.expires && ui.daysLeft(token.expires) < 0;
  const soon = token.expires && ui.daysLeft(token.expires) <= ui.prefs.remind_days;
  const badges = [
    token.write && ['info', t('token_writes')], token.unusual && ['danger', t('token_unusual')],
    token.expires && [over ? 'danger' : soon ? 'warning' : 'success', ui.expiryText(token.expires)],
  ].filter(Boolean).map(([kind, text]) => `<span class="ds-badge ds-badge--${kind}">${esc(text)}</span>`).join('');
  const used = token.last_used ? t('token_used', { date: ui.date(token.last_used, { dateStyle: 'medium', timeStyle: 'short' }) }) : t('token_unused');
  row.innerHTML = `<div><b>${esc(token.name)}</b><span class="muted">${esc(token.sections.includes('*') ? t('token_all') : token.sections.join(', '))}</span><span class="muted">${esc(used)}</span>${token.days.some(Boolean) ? `<span class="muted">${esc(useText(token.days))}</span>` : ''}${badges}</div>
    ${useChart(token.days)}
    <span class="btn-row"><button class="ds-btn ds-btn--ghost ds-btn--sm" type="button" aria-label="${esc(`${t('edit')} ${token.name}`)}">${icon('edit', 'ico--16')}<span>${esc(t('edit'))}</span></button>
    <button class="ds-btn ds-btn--ghost ds-btn--sm" type="button" aria-label="${esc(`${t('delete')} ${token.name}`)}">${icon('trash', 'ico--16')}<span>${esc(t('delete'))}</span></button></span>`;
  const [edit, remove] = row.querySelectorAll('button');
  edit.onclick = () => changeToken(token);
  remove.onclick = async () => {
    if (!(await ui.confirm({ title: t('delete_title', { ref: token.name }), action: t('delete'), danger: true }))) return;
    try { await server.remove('/api/tokens/' + token.id); } catch (err) { toast(t('not_deleted', { error: err.message }), 'err'); }
    $('tokNew').hidden = true;
    showTokens();
  };
  return row;
}
/* One bar per day, today on the right. The numbers are in the description and in the tooltips. */
function useChart(days) {
  const most = Math.max(...days);
  if (!most) return '';
  const day = (i) => { const date = new Date(); date.setDate(date.getDate() - days.length + 1 + i); return `${ui.date(date)}: ${days[i]}`; };
  const bar = (n, i) => {
    const x = i * 8, top = 30 - Math.max(3, Math.round(n / most * 28));
    return `<g>${n ? `<path d="M${x} 30V${top + 2}q0-2 2-2h2q2 0 2 2V30z"/>` : ''}<rect x="${x - 1}" width="8" height="32"><title>${esc(day(i))}</title></rect></g>`;
  };
  const words = days.map((n, i) => n && day(i)).filter(Boolean).join('; ');
  return `<svg class="use" viewBox="-1 0 112 32" role="img" aria-label="${esc(`${useText(days)} ${words}`)}">${days.map(bar).join('')}<line x1="-1" x2="111" y1="31" y2="31"/></svg>`;
}
const useText = (days) => t('token_days', { n: days.reduce((a, b) => a + b), most: Math.max(...days) });
async function showTokens() {
  const tokens = isProtected ? await server.get('/api/tokens') : [];
  $('tokList').replaceChildren(...tokens.map(tokenRow));
  if (!tokens.length) $('tokList').innerHTML = `<p class="muted">${esc(t('token_none'))}</p>`;
}
/* The parts that a new token and a changed one have in common. */
function fillSections(box, chosen = []) {
  const pick = (value, label) => `<label class="ds-check"><input type="checkbox" name="section" value="${esc(value)}"${chosen.includes(value) ? ' checked' : ''}><span>${esc(label)}</span></label>`;
  const names = [...new Set([...sectionNames, ...chosen.filter(s => s !== '*')])];  // a token can name a section that is gone
  box.innerHTML = pick('*', t('token_all')) + names.map(s => pick(s, s)).join('');
  const all = box.querySelector('[value="*"]');
  all.onchange = () => box.querySelectorAll('input').forEach(i => { if (i !== all) i.disabled = all.checked; });
  all.onchange();
}
const pickedSections = (form) => [...form.querySelectorAll('[name=section]:checked:not(:disabled)')].map(i => i.value);
const dayChoices = () => [[30, ui.amount(30, 'day')], [90, ui.amount(90, 'day')], [365, ui.amount(1, 'year')], [0, t('token_forever')]];
function lastDay(days) {
  if (!Number(days)) return null;
  const last = new Date();
  last.setDate(last.getDate() + Number(days));
  return last.toLocaleDateString('sv');
}
function prepareForm() {
  fillSections($('tokSections'));
  $('tokForm').days.replaceChildren(...dayChoices().map(([value, label]) => new Option(label, value, value === 90, value === 90)));
}
async function changeToken(token) {
  const goesOn = token.expires && ui.daysLeft(token.expires) >= 0;
  const days = [...(goesOn ? [['keep', ui.expiryText(token.expires)]] : []), ...dayChoices()];
  const ok = await ui.form({
    title: t('token_change', { name: token.name }), action: t('save'),
    body: `<p>${esc(t('token_same'))}</p>
      <label class="ds-field"><span class="ds-label">${esc(t('token_until'))}</span><select class="ds-select" name="days">${days.map(([value, label]) => `<option value="${value}"${!token.expires && value === 0 ? ' selected' : ''}>${esc(label)}</option>`).join('')}</select></label>
      <fieldset class="picks"><legend class="ds-label">${esc(t('token_may_read'))}</legend><div class="pick-list"></div></fieldset>
      <label class="ds-check"><input name="write" type="checkbox"${token.write ? ' checked' : ''}><span>${esc(t('token_write'))}</span></label>`,
    ready: (form) => fillSections(form.querySelector('.pick-list'), token.sections),
    async submit(form) {
      const sections = pickedSections(form);
      if (!sections.length) return t('token_pick');
      const { days: { value }, write } = form.elements;
      await server.put('/api/tokens/' + token.id, { sections, write: write.checked, expires: value === 'keep' ? token.expires : lastDay(value) });
    },
  });
  if (ok) { toast(t('saved')); showTokens(); }
}
$('tokForm').onsubmit = async (e) => {
  e.preventDefault();
  const form = e.target, { name, days, write } = form.elements;
  const sections = pickedSections(form);
  problem('tokErr', sections.length ? '' : t('token_pick'));
  if (!sections.length) return;
  try {
    const { token } = await server.post('/api/tokens', { name: name.value, sections, write: write.checked, expires: lastDay(days.value) });
    const called = name.value;
    form.reset();
    form.querySelectorAll('[name=section]').forEach(i => { i.disabled = false; });
    $('tokNew').innerHTML = `<span class="ds-alert__mark">${icon('check')}</span><div><div class="ds-alert__title">${esc(t('token_once'))}</div><code class="once">${esc(token)}</code>
      <button class="ds-btn ds-btn--outline ds-btn--sm" type="button">${icon('copy', 'ico--16')}<span>${esc(t('copy'))}</span></button></div>`;
    $('tokNew').querySelector('button').onclick = () => ui.copySecret(token, called).catch(() => toast(t('copy_failed'), 'err'));
    $('tokNew').hidden = false;
    await showTokens();
  } catch (err) { problem('tokErr', err.message); }
};

/* ---- examples */
const variable = (text) => text.replace(/[^A-Za-z0-9_]/g, '_').toUpperCase().replace(/^(?=\d|$)/, '_');
const word = (text) => /^[\w@%+=:,./-]+$/.test(text) ? text : `'${text.replaceAll("'", `'\\''`)}'`;  // for a shell
const address = (path, query) => `${BASE}${path}?${String(new URLSearchParams(query)).replaceAll("'", '%27')}`;

const EXAMPLES = {
  curl: (section, key) => {
    const header = isProtected ? '-H "Authorization: Bearer $SECRETS_TOKEN" ' : '';
    return `curl -s ${header}"${address('/api/secret', { section, key })}"\n\n# ${t('req_section')}\ncurl -s ${header}"${address('/api/section', { section })}"`;
  },
  secret: (section, key) => `secret run ${variable(`${section}_${key}`)}=${word(`${section}.${key}`)} -- ./my-script.sh\n\n# ${t('req_section')}\nsecret run --section ${word(section)} -- ./my-script.sh`,
  Python: (section, key) => `import json${isProtected ? ', os' : ''}\nfrom urllib.request import Request, urlopen\n\nurl = "${address('/api/secret', { section, key })}"\n`
    + `request = Request(url${isProtected ? ', headers={"Authorization": "Bearer " + os.environ["SECRETS_TOKEN"]}' : ''})\nvalue = json.load(urlopen(request))["value"]`,
  JavaScript: (section, key) => `const url = "${address('/api/secret', { section, key })}";\n`
    + `const response = await fetch(url${isProtected ? ', {\n  headers: { Authorization: `Bearer ${process.env.SECRETS_TOKEN}` },\n}' : ''});\nconst { value } = await response.json();`,
  n8n: (section, key) => `curl ${isProtected ? '-H "Authorization: Bearer swt_..." ' : ''}"${address('/api/secret', { section, key })}"`,
};
function showExample() {
  $('exResult').textContent = '';
  $('exTry').disabled = !$('exRef').value;  // an empty vault has nothing to try
  const [section, key] = JSON.parse($('exRef').value || '["github","token"]'), way = $('exWith').value;
  $('exCode').textContent = EXAMPLES[way](section, key);
  $('exHint').textContent = [way === 'secret' ? t('ex_command') : way === 'n8n' ? t('ex_n8n') : '', isProtected && way !== 'n8n' ? t('ex_token') : ''].join(' ').trim();
}
$('exRef').onchange = $('exWith').onchange = showExample;
/* The page asks with its own session, so this checks the secret and the server, not a token. */
$('exTry').onclick = async () => {
  const chosen = $('exRef').value, [section, key] = JSON.parse(chosen);
  let result;
  try {
    const { value } = await server.get('/api/secret', { section, key });
    result = `<span class="ds-badge ds-badge--success">${esc(t('ex_works'))}</span> <span class="muted">${esc(t('ex_length', { n: [...value].length }))}</span>`;
  } catch (err) { result = `<span class="ds-error">${esc(t('read_failed', { error: err.message }))}</span>`; }
  if ($('exRef').value === chosen) $('exResult').innerHTML = result;
};
copyButton('exCopy', () => $('exCode').textContent, 'ex_title');

/* In English in every language: it is written for the agent, not for the person. */
const forAgents = () => `## Secrets

My API keys and passwords are in a local secrets API at ${BASE}.
Never ask me to paste a key. Never print, log or save a value.

- See which secrets exist, without values: secret list
- Use one in a command: secret run GITHUB_TOKEN=github.token -- your-command
  The value is in the variable and is hidden in the output.
- Use a whole section: secret run --section github -- your-command
  github.token becomes GITHUB_TOKEN.
- Without that command: GET ${BASE}/api/secret?section=github&key=token${isProtected ? '\n  with the header "Authorization: Bearer $SECRETS_TOKEN".' : ''}
- "not approved" means that I said no. "locked" means that I must enter my password.
  Tell me, and do not look for another way.
`;
copyButton('agCopy', forAgents, 'agent_title');

copyButton('addrCopy', () => BASE, 'api_address');

/* The same as a skill, with recipes: add it to the list, then the Skills page scans and installs it. */
$('agSkill').onclick = async (e) => {
  e.preventDefault();
  const { href } = e.currentTarget;
  try {
    await server.post('/api/skills/own');
    await server.put('/api/meta/prefs', { skills: true });
    location.assign(href);
  } catch (err) { toast(t('add_failed', { error: err.message }), 'err'); }
};

function showAddress(address) {
  $('addr').textContent = address;
  $('addrLocal').hidden = !['127.0.0.1', 'localhost', '[::1]'].includes(new URL(address).hostname);  // the demo can run on a network
}

i18n.ready.then(async () => {
  showAddress(BASE);
  $('exWith').replaceChildren(...Object.keys(EXAMPLES).map(name => new Option(name)));
  showExample();
  try {
    const all = await server.get('/api/sections');  // asks for the password when the vault is locked
    isProtected = (await server.get('/api/status')).protected;
    ui.setPrefs((await server.get('/api/meta')).prefs);
    const names = Object.keys(all).sort((a, b) => a.localeCompare(b));
    $('apiState').textContent = t(isProtected ? 'api_closed' : 'api_open');
    $('tokIntro').textContent = t(isProtected ? 'tokens_intro' : 'tokens_need');
    $('tokWhy').hidden = isProtected;
    $('tokArea').hidden = !isProtected;
    $('exRef').replaceChildren(...names.flatMap(s => all[s].map(k => new Option(`${s}.${k}`, JSON.stringify([s, k])))));
    sectionNames = names;
    prepareForm();
    await showTokens();
  } catch (err) { $('apiState').textContent = `${t('load_failed')}: ${err.message}`; }
  showExample();
  $('agText').textContent = forAgents();
});
