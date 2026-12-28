/* SPDX-License-Identifier: AGPL-3.0-or-later */
const $ = (id) => document.getElementById(id);
const sectionsEl = $('sections'), sectionListEl = $('sectionList'), searchEl = $('search');
const countEl = $('count'), toggleAllBtn = $('toggleAll'), revealAllBtn = $('revealAll');
const { icon, esc, toast } = ui;

const REMASK_MS = 45000;
let DATA = {};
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
  b.innerHTML = icon(ico, 'ico--16') + `<span>${esc(label)}</span>`;
  if (onclick) b.onclick = onclick;
  return b;
}
function setBtn(b, label, ico) { b.innerHTML = icon(ico, 'ico--16') + `<span>${esc(label)}</span>`; }

async function loadSections() {
  try {
    const res = await fetch('/api/sections');
    if (!res.ok) throw new Error(res.statusText);
    DATA = await res.json();
  } catch (e) {
    sectionsEl.innerHTML = `<div class="ds-alert ds-alert--danger" role="alert"><span class="ds-alert__mark">!</span><div><div class="ds-alert__title">${esc(t('load_failed'))}</div><div class="ds-alert__body">${esc(e.message)}. <a class="ds-alert__link" href="#" id="retry">${esc(t('try_again'))}</a></div></div></div>`;
    $('retry').onclick = (ev) => { ev.preventDefault(); loadSections(); };
    return;
  }
  sectionListEl.innerHTML = '';
  for (const name of Object.keys(DATA)) { const o = document.createElement('option'); o.value = name; sectionListEl.appendChild(o); }
  render();
}

const HUES = ['green','blue','orange','purple','pink','yellow','teal'];
const ICONS = [
  [/proxmox|kopia|backup|immich/, 'database'], [/n8n|netlify|coolify/, 'bolt'],
  [/home_assistant|^lab|orange_?pi/, 'home'], [/vaultwarden|windows|keystore|ssh/, 'shield'],
  [/git|forg|forj|repo|open_?router/, 'code'], [/matrix|telegram|discord/, 'send'],
  [/learning/, 'book'], [/vikunja/, 'check'], [/crm/, 'users'], [/kindle|phone|pixel/, 'phone'],
];
const CATS = [
  { id: 'messaging', hue: 'purple', re: /matrix|discord|telegram|slack|signal/ },
  { id: 'homelab', hue: 'green', re: /proxmox|home_assistant|orange_?pi|kopia|usb_backup|vaultwarden|^lab|immich|coolify|n8n|repo_sync|kindle/ },
  { id: 'services', hue: 'blue', re: /git|forg|forj|netlify|open_?router|openai|anthropic|cloudflare/ },
  { id: 'keys', hue: 'pink', re: /keystore|windows|ssh|offline|pass/ },
  { id: 'apps', hue: 'orange', re: /vikunja|learning|crm|pixel/ },
];
const OTHER = { id: 'other', hue: 'teal' };
function catOf(name) { const n = name.toLowerCase(); return CATS.find(c => c.re.test(n)) || OTHER; }
let activeCat = '';
let BRANDS = new Set();
function slug(name) { return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
function hueOf(name) { let h = 0; for (const c of name.toLowerCase()) h = (h * 31 + c.charCodeAt(0)) >>> 0; return HUES[h % HUES.length]; }
function tileHtml(name, size) {
  const sl = slug(name);
  const cls = `tile tile--${catOf(name).hue}${size ? ' tile--' + size : ''}`;
  if (BRANDS.has(sl)) return `<span class="${cls} tile--brand"><img src="/assets/brands/${sl}.svg" alt="" width="26" height="26"></span>`;
  const hit = ICONS.find(([re]) => re.test(name.toLowerCase()));
  return `<span class="${cls}" aria-hidden="true">${hit ? icon(hit[1], 'ico--20') : `<b>${esc(name.trim()[0].toUpperCase())}</b>`}</span>`;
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
  for (const c of [...CATS, OTHER]) if (counts[c.id]) mk(c.id, t('cat_' + c.id), counts[c.id]);
}

function render() {
  const q = searchEl.value.trim().toLowerCase();
  sectionsEl.innerHTML = '';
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

    const tools = document.createElement('div');
    tools.className = 'group__tools';
    const head = document.createElement('button');
    head.type = 'button';
    head.className = 'group__head';
    head.setAttribute('aria-expanded', String(isOpen));
    const countTxt = (q && matchKeys.length !== keys.length ? matchKeys.length + ' / ' : '') + t('keys', { n: keys.length });
    head.innerHTML = `${tileHtml(name)}<span class="group__text"><span class="group__name">${highlight(name, q)}</span><span class="group__count">${esc(countTxt)}</span></span>`;
    head.onclick = () => {
      if (searchEl.value.trim()) return;
      if (opened.has(name)) opened.delete(name); else opened.add(name);
      saveOpened();
      render();
      const again = [...sectionsEl.querySelectorAll('.group__head')].find(h => h.querySelector('.group__name')?.textContent === name);
      if (again) again.focus();
    };
    tools.append(head);
    if (isOpen) {
      const delSection = btn(t('delete_section'), 'trash', '', () => deleteSection(name));
      delSection.setAttribute('aria-label', t('delete_section_title', { name }));
      tools.append(delSection);
    }
    card.appendChild(tools);

    if (isOpen) {
      const rows = document.createElement('div');
      rows.className = 'rows';
      for (const key of matchKeys) rows.appendChild(renderRow(name, key, q));
      card.appendChild(rows);
    }
    if (!buckets.has(cat.id)) buckets.set(cat.id, []);
    buckets.get(cat.id).push(card);
  }
  for (const c of [...CATS, OTHER]) {
    const list = buckets.get(c.id);
    if (!list) continue;
    const h = document.createElement('h2');
    h.className = 'cat-h';
    h.innerHTML = `<span class="cat-dot cat-dot--${c.hue}"></span>${esc(t('cat_' + c.id))}<span class="cat-n">${list.length}</span>`;
    sectionsEl.append(h, ...list);
  }
  renderChips(counts);

  if (shownSections === 0) {
    sectionsEl.innerHTML = q
      ? `<div class="state"><h2>${esc(t('no_match'))}</h2><p>${esc(t('no_match_text', { q: searchEl.value.trim() }))}</p></div>`
      : `<div class="state"><h2>${esc(t('no_secrets'))}</h2><p>${esc(t('no_secrets_text'))}</p></div>`;
  }
  countEl.textContent = (q ? shownKeys + ' / ' : '') + t('keys', { n: totalKeys }) + (q ? '' : ' · ' + t('sections', { n: names.length }));
  $('navCount').textContent = totalKeys || '';
  toggleAllBtn.textContent = t(opened.size ? 'collapse_all' : 'expand_all');
}

function renderRow(section, key, q) {
  const ref = `${section}.${key}`;
  const row = document.createElement('div');
  row.className = 'srow';

  const keyEl = document.createElement('div');
  keyEl.className = 'key';
  keyEl.innerHTML = highlight(key, q);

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
  const copyBtn = btn(t('copy'), 'copy', '', guard(async () => { await navigator.clipboard.writeText(await fetchValue()); toast(t('value_copied')); }));
  const refBtn = btn(t('copy_ref'), 'link', '', async () => { await navigator.clipboard.writeText(ref); toast(t('ref_copied', { ref })); });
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
    valEl.replaceWith(ta);
    ta.focus();
    const save = btn(t('save'), 'check', '', async () => {
      const res = await fetch('/api/secret', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ section, key, value: ta.value }) });
      if (!res.ok) { toast(t('not_saved', { error: await reason(res) }), 'err'); return; }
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

/* The server answers in English; the two input rules have translations. */
async function reason(res) {
  const { detail } = await res.json().catch(() => ({}));
  if (typeof detail !== 'string') return res.statusText;
  return detail.startsWith('section names') ? t('err_section') : detail.startsWith('key names') ? t('err_key') : detail;
}
async function remove(url, done) {
  try {
    const res = await fetch(url, { method: 'DELETE' });
    if (!res.ok) throw new Error(await reason(res));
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
    errBox.firstElementChild.textContent = await reason(res);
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
