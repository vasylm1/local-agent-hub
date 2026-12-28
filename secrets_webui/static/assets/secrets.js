/* SPDX-License-Identifier: AGPL-3.0-or-later */
const $ = (id) => document.getElementById(id);
const sectionsEl = $('sections'), sectionListEl = $('sectionList'), searchEl = $('search');
const countEl = $('count'), toggleAllBtn = $('toggleAll'), revealAllBtn = $('revealAll');
const { icon, esc, toast } = ui;

const REMASK_MS = 45000;
const WARN_DAYS = 14;
let DATA = {};
let META = { expires: {}, style: {}, ask: [] };
let isProtected = false;
let opened = loadOpened();
let allRevealed = false;

function loadOpened() {
  try { return new Set(JSON.parse(localStorage.getItem('opened') || '[]')); } catch { return new Set(); }
}
function saveOpened() { try { localStorage.setItem('opened', JSON.stringify([...opened])); } catch {} }

function btn(label, ico, cls, onclick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'ds-btn ds-btn--ghost ds-btn--sm ' + (cls || '');
  b.title = label;
  b.innerHTML = icon(ico, 'ico--16') + `<span>${esc(label)}</span>`;
  if (onclick) b.onclick = onclick;
  return b;
}
function setBtn(b, label, ico) { b.title = label; b.innerHTML = icon(ico, 'ico--16') + `<span>${esc(label)}</span>`; }

async function loadSections() {
  try {
    const res = await fetch('/api/sections');
    if (!res.ok) throw new Error(res.statusText);
    DATA = await res.json();
    const meta = await fetch('/api/meta');
    if (meta.ok) META = await meta.json();
    isProtected = (await ui.status).protected;
  } catch (e) {
    sectionsEl.innerHTML = `<div class="ds-alert ds-alert--danger" role="alert"><span class="ds-alert__mark">!</span><div><div class="ds-alert__title">${esc(t('load_failed'))}</div><div class="ds-alert__body">${esc(e.message)}. <a class="ds-alert__link" href="#" id="retry">${esc(t('try_again'))}</a></div></div></div>`;
    $('retry').onclick = (ev) => { ev.preventDefault(); loadSections(); };
    return;
  }
  sectionListEl.innerHTML = '';
  for (const name of Object.keys(DATA)) { const o = document.createElement('option'); o.value = name; sectionListEl.appendChild(o); }
  render();
}

const HUES = ['green', 'blue', 'orange', 'purple', 'pink', 'yellow', 'teal'];
/* Guesses from the name. Appearance in the section's header overrides them. */
const ICONS = [
  [/proxmox|kopia|backup|immich|database|postgres|mysql/, 'database'], [/n8n|netlify|vercel|coolify/, 'bolt'],
  [/home_?assistant|raspberry|orange_?pi/, 'home'], [/vaultwarden|windows|keystore|ssh|gpg/, 'shield'],
  [/git|forgejo|repo|open_?router|openai|anthropic/, 'code'], [/matrix|telegram|discord|slack|signal/, 'send'],
  [/mail|smtp|imap/, 'mail'], [/cloudflare|domain|dns/, 'globe'], [/stripe|paypal|bank/, 'coins'], [/phone|android/, 'phone'],
];
const CATS = [
  { id: 'messaging', hue: 'purple', re: /matrix|discord|telegram|slack|signal|mail|smtp/ },
  { id: 'homelab', hue: 'green', re: /proxmox|home_?assistant|raspberry|orange_?pi|kopia|backup|vaultwarden|immich|coolify|n8n|docker|router/ },
  { id: 'services', hue: 'blue', re: /git|forgejo|netlify|vercel|open_?router|openai|anthropic|cloudflare|aws|azure|google|stripe/ },
  { id: 'keys', hue: 'pink', re: /keystore|windows|ssh|gpg|offline|pass|cert/ },
  { id: 'apps', hue: 'orange', re: /vikunja|notion|jira|crm|database|postgres|mysql/ },
];
const OTHER = { id: 'other', hue: 'teal' };
const BUILT_IN = [...CATS, OTHER];
const CHOICES = ['lock', 'database', 'bolt', 'home', 'shield', 'code', 'send', 'mail', 'globe', 'phone', 'coins', 'briefcase',
  'users', 'user', 'book', 'folder', 'image', 'palette', 'play', 'calendar', 'tag', 'star', 'flag', 'layers'];
const styleOf = (name) => META.style[name] || {};
const catName = (id) => BUILT_IN.some(c => c.id === id) ? t('cat_' + id) : id;
function catOf(name) {
  const own = styleOf(name).category;
  if (own) return BUILT_IN.find(c => c.id === own) || { id: own, hue: hueOf(own) };
  const n = name.toLowerCase();
  return CATS.find(c => c.re.test(n)) || OTHER;
}
let activeCat = '';
let BRANDS = new Set();
function slug(name) { return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
function hueOf(name) { let h = 0; for (const c of name.toLowerCase()) h = (h * 31 + c.charCodeAt(0)) >>> 0; return HUES[h % HUES.length]; }
function tileHtml(name, size) {
  const sl = slug(name), look = styleOf(name);
  const cls = `tile tile--${look.hue || catOf(name).hue}${size ? ' tile--' + size : ''}`;
  if (!look.icon && BRANDS.has(sl)) return `<span class="${cls} tile--brand"><img src="/assets/brands/${sl}.svg" alt="" width="26" height="26"></span>`;
  const guess = ICONS.find(([re]) => re.test(name.toLowerCase()));
  const ico = look.icon || (guess && guess[1]);
  return `<span class="${cls}" aria-hidden="true">${ico ? icon(ico, 'ico--20') : `<b>${esc(name.trim()[0].toUpperCase())}</b>`}</span>`;
}

/* Built-in categories first, then the user's own by name. */
function order(ids) {
  const own = ids.filter(id => !BUILT_IN.some(c => c.id === id)).sort((a, b) => a.localeCompare(b));
  return [...BUILT_IN.filter(c => ids.includes(c.id)), ...own.map(id => ({ id, hue: hueOf(id) }))];
}

function renderChips(counts) {
  const box = $('cats');
  const total = Object.values(counts).reduce((x, y) => x + y, 0);
  box.replaceChildren();
  const mk = (id, label, n) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ds-btn ds-btn--sm ' + (activeCat === id ? 'ds-btn--primary' : 'ds-btn--outline');
    b.setAttribute('aria-pressed', String(activeCat === id));
    b.textContent = `${label} ${n}`;
    b.onclick = () => { activeCat = id; render(); };
    box.append(b);
  };
  mk('', t('cat_all'), total);
  for (const c of order(Object.keys(counts))) mk(c.id, catName(c.id), counts[c.id]);
}

function render() {
  const q = searchEl.value.trim().toLowerCase();
  sectionsEl.innerHTML = '';
  blocks = [];
  const names = Object.keys(DATA).sort((a, b) => a.localeCompare(b));
  let shownSections = 0, shownKeys = 0, totalKeys = 0;

  const buckets = new Map();
  const counts = {};
  for (const name of names) {
    const keys = DATA[name];
    totalKeys += keys.length;
    const cat = catOf(name);
    counts[cat.id] = (counts[cat.id] || 0) + 1;
    if (activeCat && activeCat !== cat.id) continue;
    const sectionHit = name.toLowerCase().includes(q);
    const matchKeys = q ? keys.filter(k => sectionHit || k.toLowerCase().includes(q)) : keys;
    if (q && matchKeys.length === 0) continue;
    shownSections++; shownKeys += matchKeys.length;

    const isOpen = !!q || opened.has(name);
    const card = document.createElement('section');
    card.className = 'ds-card group' + (isOpen ? ' open' : '');

    const head = document.createElement('button');
    head.type = 'button';
    head.className = 'group__head';
    head.setAttribute('aria-expanded', String(isOpen));
    const countTxt = (q && matchKeys.length !== keys.length ? matchKeys.length + ' / ' : '') + t('keys', { n: keys.length });
    head.innerHTML = `${tileHtml(name)}<span class="group__text"><span class="group__name">${highlight(name, q)}</span><span class="group__count">${esc(countTxt)}${META.ask.includes(name) ? ' · ' + esc(t('ask_on')) : ''}</span></span>${icon('chevron', 'chev')}`;
    const body = document.createElement('div');
    body.className = 'group__body';
    const fill = () => {
      const look = btn(t('customize'), 'palette', '', () => customize(name));
      look.setAttribute('aria-label', `${t('customize')} ${name}`);
      const save = btn(t('export_env'), 'download', '', () => exportSection(name));
      save.setAttribute('aria-label', `${t('export_env')} ${name}`);
      const delSection = btn(t('delete_section'), 'trash', '', () => deleteSection(name));
      delSection.setAttribute('aria-label', t('delete_section_title', { name }));
      const acts = document.createElement('div');
      acts.className = 'group__acts';
      acts.append(look, save, delSection);
      const rows = document.createElement('div');
      rows.className = 'rows';
      rows.append(...matchKeys.map(key => renderRow(name, key, q)), acts);
      body.replaceChildren(rows);
    };
    let emptying = null;
    head.onclick = () => {
      if (searchEl.value.trim()) return;
      const open = !opened.has(name);
      if (open) opened.add(name); else opened.delete(name);
      saveOpened();
      clearTimeout(emptying);
      if (open) { fill(); void card.offsetHeight; }  // lets the browser see the closed state, so it can animate
      else emptying = setTimeout(() => body.replaceChildren(), 250);  // shown values go away with the rows
      card.classList.toggle('open', open);
      head.setAttribute('aria-expanded', String(open));
      showToggle();
    };
    if (isOpen) fill();
    card.append(head, body);
    if (!buckets.has(cat.id)) buckets.set(cat.id, []);
    buckets.get(cat.id).push(card);
  }
  blocks = order([...buckets.keys()]).map(c => ({ ...c, cards: buckets.get(c.id) }));
  arrange(true);
  renderChips(counts);
  renderExpiring();

  if (shownSections === 0) {
    sectionsEl.innerHTML = q
      ? `<div class="state"><h2>${esc(t('no_match'))}</h2><p>${esc(t('no_match_text', { q: searchEl.value.trim() }))}</p></div>`
      : `<div class="state"><h2>${esc(t('no_secrets'))}</h2><p>${esc(t('no_secrets_text'))}</p></div>`;
  }
  countEl.textContent = (q ? shownKeys + ' / ' : '') + t('keys', { n: totalKeys }) + (q ? '' : ' · ' + t('sections', { n: names.length }));
  $('navCount').textContent = totalKeys || '';
  showToggle();
}
function showToggle() { toggleAllBtn.textContent = t(opened.size ? 'collapse_all' : 'expand_all'); }

/* Categories fill as many columns as fit. Each column is independent, so opening
   a section moves only what is below it. A long category continues in the next column. */
const COLUMN = 400;
let blocks = [], columns = 0;
function arrange(force) {
  const n = Math.max(1, Math.floor(sectionsEl.clientWidth / COLUMN));
  if (!blocks.length || (n === columns && !force)) return;
  columns = n;
  const total = blocks.reduce((sum, b) => sum + b.cards.length + 0.6, 0);
  const longest = Math.max(3, Math.ceil(total / n));
  const cols = Array.from({ length: n }, () => ({ size: 0, el: Object.assign(document.createElement('div'), { className: 'col' }) }));
  for (const c of blocks) {
    for (let i = 0; i < c.cards.length; i += longest) {
      const part = c.cards.slice(i, i + longest);
      const h = document.createElement('h2');
      h.className = 'cat-h';
      h.innerHTML = `<span class="cat-dot cat-dot--${c.hue}"></span>${esc(catName(c.id))}<span class="cat-n">${c.cards.length}</span>`;
      const col = cols.reduce((best, x) => x.size < best.size ? x : best);
      col.el.append(h, ...part);
      col.size += part.length + 0.6;
    }
  }
  sectionsEl.replaceChildren(...cols.map(c => c.el));
}
new ResizeObserver(() => arrange(false)).observe(sectionsEl);

function renderRow(section, key, q) {
  const ref = `${section}.${key}`;
  const row = document.createElement('div');
  row.className = 'srow';

  const keyEl = document.createElement('div');
  keyEl.className = 'key';
  keyEl.innerHTML = highlight(key, q);
  const expires = (META.expires[section] || {})[key];
  if (expires) {
    const badge = document.createElement('span');
    badge.className = 'ds-badge ds-badge--' + (daysLeft(expires) < 0 ? 'danger' : daysLeft(expires) <= WARN_DAYS ? 'warning' : 'success');
    badge.textContent = expiryText(expires);
    keyEl.append(badge);
  }

  const valEl = document.createElement('div');
  valEl.className = 'val';
  valEl.textContent = '••••••••';
  let revealedValue = null, remaskTimer = null;

  const acts = document.createElement('div');
  acts.className = 'acts';

  const showBtn = btn(t('show'), 'eye');
  function mask() {
    valEl.textContent = '••••••••';
    valEl.classList.remove('multiline', 'shown');
    revealedValue = null;
    setBtn(showBtn, t('show'), 'eye'); showBtn.setAttribute('aria-label', `${t('show')} ${ref}`);
    clearTimeout(remaskTimer);
  }
  function reveal(v) {
    revealedValue = v;
    valEl.textContent = v;
    valEl.classList.add('shown');
    if (v.includes('\n')) valEl.classList.add('multiline');
    setBtn(showBtn, t('hide'), 'eye'); showBtn.setAttribute('aria-label', `${t('hide')} ${ref}`);
    clearTimeout(remaskTimer);
    remaskTimer = setTimeout(mask, REMASK_MS);
  }
  async function fetchValue() {
    const res = await fetch(`/api/secret?${new URLSearchParams({ section, key })}`);
    if (!res.ok) throw new Error(res.statusText);
    return (await res.json()).value;
  }
  const guard = (fn) => async () => { try { await fn(); } catch (e) { toast(t('read_failed', { error: e.message }), 'err'); } };

  showBtn.onclick = guard(async () => { if (revealedValue === null) reveal(await fetchValue()); else mask(); });
  const copyBtn = btn(t('copy'), 'copy', '', guard(async () => { await ui.copySecret(await fetchValue(), ref); }));
  const refBtn = btn(t('copy_ref'), 'link', '', guard(async () => { await ui.copy(ref); toast(t('ref_copied', { ref })); }));
  refBtn.title = ref;
  const editBtn = btn(t('edit'), 'edit', '', guard(async () => startEdit(await fetchValue())));
  const delBtn = btn(t('delete'), 'trash', '', () => deleteKey(section, key));
  for (const [b, l] of [[showBtn, 'show'], [copyBtn, 'copy'], [refBtn, 'copy_ref'], [editBtn, 'edit'], [delBtn, 'delete']]) b.setAttribute('aria-label', `${t(l)} ${ref}`);

  function startEdit(currentValue) {
    clearTimeout(remaskTimer);
    const ta = document.createElement('textarea');
    ta.className = 'ds-textarea';
    ta.value = currentValue;
    ta.setAttribute('aria-label', t('value_of', { ref }));
    const shown = ta.value;
    const field = document.createElement('div');
    field.className = 'edit-fields';
    field.innerHTML = `<label class="ds-field"><span class="ds-label">${esc(t('expiry'))}</span><input class="ds-input" type="date" value="${esc(expires || '')}"></label>`;
    field.prepend(ta);
    const date = field.querySelector('input');
    valEl.replaceWith(field);
    ta.focus();
    const save = btn(t('save'), 'check', '', async () => {
      try {
        if (ta.value !== shown) await ui.send('POST', '/api/secret', { section, key, value: ta.value });
        if (date.value !== (expires || '')) await ui.send('PUT', '/api/meta/key', { section, key, expires: date.value || null });
      } catch (e) { toast(t('not_saved', { error: e.message }), 'err'); return; }
      toast(t('saved'));
      loadSections();
    });
    save.classList.replace('ds-btn--ghost', 'ds-btn--primary');
    const cancel = btn(t('cancel'), 'x', '', () => loadSections());
    acts.replaceChildren(save, cancel);
  }

  acts.append(showBtn, copyBtn, refBtn, editBtn, delBtn);
  row.append(keyEl, valEl, acts);
  row._mask = mask;
  row._reveal = async () => { if (revealedValue === null) reveal(await fetchValue()); };
  return row;
}

/* ---- expiry dates */
function localDay(iso) { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d); }
function daysLeft(iso) { return Math.round((localDay(iso) - new Date().setHours(0, 0, 0, 0)) / 86400000); }
function expiryText(iso) { return t(daysLeft(iso) < 0 ? 'expired' : 'valid_until', { date: ui.date(localDay(iso)) }); }
function renderExpiring() {
  const soon = [];
  for (const [section, dates] of Object.entries(META.expires)) {
    for (const [key, iso] of Object.entries(dates)) if ((DATA[section] || []).includes(key) && daysLeft(iso) <= WARN_DAYS) soon.push([iso, `${section}.${key}`]);
  }
  const box = $('expiring');
  box.hidden = !soon.length;
  box.innerHTML = soon.length ? `<span class="ds-alert__mark">!</span><div><div class="ds-alert__title">${esc(t('expiring_title'))}</div>
    <div class="ds-alert__body">${soon.sort().map(([iso, ref]) => `<div><span class="mono">${esc(ref)}</span>: ${esc(expiryText(iso))}</div>`).join('')}</div></div>` : '';
}

/* ---- appearance, export and import */
async function customize(name) {
  const look = styleOf(name);
  const cats = [...new Set([...BUILT_IN.map(c => c.id), ...Object.values(META.style).map(s => s.category).filter(Boolean)])];
  const hues = ['', ...HUES].map(h => `<option value="${h}"${h === (look.hue || '') ? ' selected' : ''}>${esc(h ? t('hue_' + h) : t('automatic'))}</option>`).join('');
  const icons = ['', ...CHOICES].map((c, i) => `<label><input type="radio" name="icon" value="${c}"${c === (look.icon || '') ? ' checked' : ''} aria-label="${esc(c ? `${t('icon')} ${i}` : t('automatic'))}"><span>${c ? icon(c) : 'A'}</span></label>`).join('');
  const ask = isProtected ? `<label class="ds-check"><input type="checkbox" name="ask"${META.ask.includes(name) ? ' checked' : ''}><span>${esc(t('ask_first'))}</span></label>` : '';
  const ok = await ui.form({
    title: name, action: t('save'),
    body: `<label class="ds-field"><span class="ds-label">${esc(t('category_name'))}</span><input class="ds-input" name="category" maxlength="40" list="catList" autocomplete="off" value="${esc(look.category ? catName(look.category) : '')}" placeholder="${esc(t('automatic'))}"></label>
      <datalist id="catList">${cats.map(c => `<option value="${esc(catName(c))}"></option>`).join('')}</datalist>
      <label class="ds-field"><span class="ds-label">${esc(t('colour'))}</span><select class="ds-select" name="hue">${hues}</select></label>
      <fieldset class="icons"><legend class="ds-label">${esc(t('icon'))}</legend>${icons}</fieldset>${ask}`,
    async submit(form) {
      const text = form.category.value.trim();
      const known = cats.find(c => catName(c) === text);
      const change = { section: name, category: known || text, hue: form.hue.value, icon: form.icon.value };
      if (isProtected && form.ask.checked !== META.ask.includes(name)) change.ask = form.ask.checked;
      await ui.send('PUT', '/api/meta/section', change);
    },
  });
  if (ok) { activeCat = ''; toast(t('saved')); loadSections(); }
}
async function exportSection(name) {
  if (!(await ui.confirm({ title: `${t('export_env')}: ${name}`, body: t('export_body'), action: t('export_env') }))) return;
  const res = await fetch(`/api/export?${new URLSearchParams({ section: name })}`);
  if (!res.ok) { toast(t('read_failed', { error: await ui.reason(res) }), 'err'); return; }
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await res.blob());
  link.download = (slug(name) || 'section') + '.env';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}
let importing = null;
$('importFile').addEventListener('change', async (e) => {
  const file = e.target.files[0], error = $('importErr');
  importing = null; error.hidden = true; $('importFound').hidden = true;
  if (!file) return;
  try {
    const upload = { filename: file.name, data: await ui.base64(file) };
    const found = await ui.send('POST', '/api/import/preview', upload);
    const have = found.filter(f => f.exists).length;
    importing = upload;
    $('importText').textContent = t('import_found', { n: found.length, have });
    $('importList').textContent = found.map(f => `${f.section}.${f.key}${f.exists ? ' *' : ''}`).join('\n');
    $('importReplaceRow').hidden = !have;
    $('importReplace').checked = false;
    $('importFound').hidden = false;
  } catch (err) { error.firstElementChild.textContent = err.message; error.hidden = false; }
});
$('importForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  if (!importing) return;
  try {
    const done = await ui.send('POST', '/api/import', { ...importing, replace: $('importReplace').checked });
    e.target.reset(); importing = null; $('importFound').hidden = true; $('importBox').open = false;
    toast(t('import_done', done));
    loadSections();
  } catch (err) { $('importErr').firstElementChild.textContent = err.message; $('importErr').hidden = false; }
});

async function remove(url, done) {
  try {
    const res = await fetch(url, { method: 'DELETE' });
    if (!res.ok) throw new Error(await ui.reason(res));
    toast(t(done));
  } catch (e) { toast(t('not_deleted', { error: e.message }), 'err'); }
  loadSections();
}
async function deleteKey(section, key) {
  const ok = await ui.confirm({ title: t('delete_title', { ref: `${section}.${key}` }), body: t('delete_secret_body'), action: t('delete_secret'), danger: true });
  if (!ok) return;
  await remove(`/api/secret?${new URLSearchParams({ section, key })}`, 'secret_deleted');
}
async function deleteSection(section) {
  const keys = t('keys', { n: (DATA[section] || []).length });
  const ok = await ui.confirm({ title: t('delete_section_title', { name: section }), body: t('delete_section_body', { keys }), action: t('delete_section'), danger: true });
  if (!ok) return;
  await remove(`/api/section?${new URLSearchParams({ section })}`, 'section_deleted');
}

$('addForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const errBox = $('addErr');
  errBox.hidden = true;
  const section = $('section').value.trim(), key = $('key').value.trim(), value = $('value').value;
  const res = await fetch('/api/secret', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ section, key, value }) });
  if (!res.ok) {
    errBox.firstElementChild.textContent = await ui.reason(res);
    errBox.hidden = false;
    return;
  }
  e.target.reset();
  $('addBox').open = false;
  toast(t('saved'));
  loadSections();
});

let searchDebounce;
searchEl.addEventListener('input', () => { clearTimeout(searchDebounce); searchDebounce = setTimeout(render, 80); });
document.addEventListener('keydown', (e) => {
  if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); searchEl.focus(); searchEl.select(); }
  else if (e.key === 'Escape' && document.activeElement === searchEl) { searchEl.value = ''; render(); }
});

toggleAllBtn.addEventListener('click', () => {
  opened = opened.size ? new Set() : new Set(Object.keys(DATA));
  saveOpened();
  render();
});
revealAllBtn.addEventListener('click', async () => {
  const rows = [...document.querySelectorAll('.srow')];
  allRevealed = !allRevealed;
  revealAllBtn.innerHTML = icon('eye') + `<span>${esc(t(allRevealed ? 'hide_all' : 'reveal_all'))}</span>`;
  for (const r of rows) { try { if (allRevealed) await r._reveal(); else r._mask && r._mask(); } catch (e) {} }
});

function highlight(text, q) {
  const safe = esc(text);
  if (!q) return safe;
  const i = text.toLowerCase().indexOf(q);
  if (i < 0) return safe;
  return esc(text.slice(0, i)) + '<mark>' + esc(text.slice(i, i + q.length)) + '</mark>' + esc(text.slice(i + q.length));
}

i18n.ready.then(() => fetch('/api/brands')).then(r => r.ok ? r.json() : []).catch(() => []).then(l => { BRANDS = new Set(l); loadSections(); });
