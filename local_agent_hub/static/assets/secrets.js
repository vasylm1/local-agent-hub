/* SPDX-License-Identifier: AGPL-3.0-or-later */
const $ = (id) => document.getElementById(id);
const sectionsEl = $('sections'), sectionListEl = $('sectionList'), searchEl = $('search');
const countEl = $('count'), toggleAllBtn = $('toggleAll'), revealAllBtn = $('revealAll');
const { icon, esc, toast } = ui;

let DATA = {};
let META = { expires: {}, style: {}, ask: [] };
let isProtected = false, tokens = [];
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
    [DATA, META] = [await server.get('/api/sections'), await server.get('/api/meta')];
    isProtected = (await ui.status).protected;
    ui.setPrefs(META.prefs);
    tokens = isProtected ? await server.get('/api/tokens') : [];
    opened = new Set([...opened].filter(name => name in DATA));  // a deleted section that comes back starts closed
    saveOpened();
  } catch (e) {
    sectionsEl.innerHTML = `<div class="ds-alert ds-alert--danger" role="alert"><span class="ds-alert__mark">!</span><div><div class="ds-alert__title">${esc(t('load_failed'))}</div><div class="ds-alert__body">${esc(e.message)}. <a class="ds-alert__link" href="#" id="retry">${esc(t('try_again'))}</a></div></div></div>`;
    $('retry').onclick = (ev) => { ev.preventDefault(); loadSections(); };
    return;
  }
  sectionListEl.innerHTML = '';
  for (const name of Object.keys(DATA)) { const o = document.createElement('option'); o.value = name; sectionListEl.appendChild(o); }
  render();
}

const styleOf = (name) => META.style[name] || {};
const lookOf = (name) => looks.of(name, styleOf(name), BRANDS);
const catName = (id) => looks.isBuiltIn(id) ? t('cat_' + id) : id;
let activeCat = '';
let BRANDS = new Set();
function tileHtml(name) {
  const look = lookOf(name), cls = `tile tile--${look.hue}`;
  if (look.brand) return `<span class="${cls} tile--brand"><img src="/assets/brands/${look.brand}.svg" alt="" width="26" height="26"></span>`;
  return `<span class="${cls}" aria-hidden="true">${look.icon ? icon(look.icon, 'ico--20') : `<b>${esc(look.letter)}</b>`}</span>`;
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
  for (const id of looks.order(Object.keys(counts))) mk(id, catName(id), counts[id]);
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
    const { category, categoryHue } = lookOf(name);
    counts[category] = (counts[category] || 0) + 1;
    if (activeCat && activeCat !== category) continue;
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
    if (!buckets.has(category)) buckets.set(category, { id: category, hue: categoryHue, cards: [] });
    buckets.get(category).cards.push(card);
  }
  blocks = looks.order([...buckets.keys()]).map(id => buckets.get(id));
  arrange(true);
  renderChips(counts);
  renderExpiring();
  renderUnusual();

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
    badge.className = 'ds-badge ds-badge--' + (daysLeft(expires) < 0 ? 'danger' : daysLeft(expires) <= ui.prefs.remind_days ? 'warning' : 'success');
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
    remaskTimer = setTimeout(mask, ui.prefs.hide_seconds * 1000);
  }
  const fetchValue = async () => (await server.get('/api/secret', { section, key })).value;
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
    field.innerHTML = `<div class="pick-two"><label class="ds-field"><span class="ds-label">${esc(t('key'))}</span><input class="ds-input" name="name" value="${esc(key)}" autocomplete="off" autocapitalize="none" spellcheck="false"></label>
      <label class="ds-field"><span class="ds-label">${esc(t('expiry'))}</span><input class="ds-input" name="date" type="date" value="${esc(expires || '')}"></label></div>
      <span class="ds-hint" hidden>${esc(t('rename_hint'))}</span>`;
    field.prepend(ta);
    const name = field.querySelector('[name=name]'), date = field.querySelector('[name=date]');
    const renamed = () => name.value.trim() !== key;
    name.oninput = () => { field.querySelector('.ds-hint').hidden = !renamed(); };
    valEl.replaceWith(field);
    ta.focus();
    let called = key;
    const save = btn(t('save'), 'check', '', async () => {
      try {
        if (name.value.trim() !== called) {  // first, because only this can fail for a reason the person can repair
          await server.post('/api/secret/rename', { section, key: called, name: name.value });
          called = name.value.trim();
        }
        if (ta.value !== shown) await server.post('/api/secret', { section, key: called, value: ta.value });
        if (date.value !== (expires || '')) await server.put('/api/meta/key', { section, key: called, expires: date.value || null });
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
const { daysLeft, expiryText } = ui;
function renderExpiring() {
  const soon = [];
  for (const [section, dates] of Object.entries(META.expires)) {
    for (const [key, iso] of Object.entries(dates)) if ((DATA[section] || []).includes(key) && daysLeft(iso) <= ui.prefs.remind_days) soon.push([iso, `${section}.${key}`]);
  }
  for (const token of tokens) if (token.expires && daysLeft(token.expires) <= ui.prefs.remind_days) soon.push([token.expires, t('token_ref', { name: token.name })]);
  const box = $('expiring');
  box.hidden = !soon.length;
  box.innerHTML = soon.length ? `<span class="ds-alert__mark">!</span><div><div class="ds-alert__title">${esc(t('expiring_title'))}</div>
    <div class="ds-alert__body">${soon.sort().map(([iso, ref]) => `<div><span class="mono">${esc(ref)}</span>: ${esc(expiryText(iso))}</div>`).join('')}</div></div>` : '';
}

function renderUnusual() {
  const names = tokens.filter(token => token.unusual).map(token => token.name);
  $('unusual').hidden = !names.length;
  $('unusual').innerHTML = `<span class="ds-alert__mark">!</span><div><div class="ds-alert__title">${esc(t('unusual_title', { list: names.join(', ') }))}</div>
    <div class="ds-alert__body">${esc(t('unusual_body'))} <a class="ds-alert__link" href="/connect">${esc(t('nav_api'))}</a></div></div>`;
}

/* ---- appearance, export and import */
async function customize(name) {
  const look = styleOf(name), asked = META.ask.includes(name);
  const cats = [...new Set([...looks.CATEGORIES, ...Object.values(META.style).map(s => s.category).filter(Boolean)])];
  const hues = ['', ...looks.HUES].map(h => `<option value="${h}"${h === (look.hue || '') ? ' selected' : ''}>${esc(h ? t('hue_' + h) : t('automatic'))}</option>`).join('');
  const icons = ['', ...looks.PICTURES].map((c, i) => `<label><input type="radio" name="icon" value="${c}"${c === (look.icon || '') ? ' checked' : ''} aria-label="${esc(c ? `${t('icon')} ${i}` : t('automatic'))}"><span>${c ? icon(c) : 'A'}</span></label>`).join('');
  const ask = isProtected ? `<label class="ds-check"><input type="checkbox" name="ask"${asked ? ' checked' : ''}><span>${esc(t('ask_first'))}</span></label>` : '';
  const ok = await ui.form({
    title: name, action: t('save'),
    body: `<label class="ds-field"><span class="ds-label">${esc(t('section'))}</span><input class="ds-input" name="section" value="${esc(name)}" maxlength="500" autocomplete="off" autocapitalize="none" spellcheck="false" required><span class="ds-hint">${esc(t('rename_hint'))}</span></label>
      <label class="ds-field"><span class="ds-label">${esc(t('category_name'))}</span><input class="ds-input" name="category" maxlength="40" list="catList" autocomplete="off" value="${esc(look.category ? catName(look.category) : '')}" placeholder="${esc(t('automatic'))}"></label>
      <datalist id="catList">${cats.map(c => `<option value="${esc(catName(c))}"></option>`).join('')}</datalist>
      <label class="ds-field"><span class="ds-label">${esc(t('colour'))}</span><select class="ds-select" name="hue">${hues}</select></label>
      <fieldset class="icons"><legend class="ds-label">${esc(t('icon'))}</legend>${icons}</fieldset>${ask}`,
    async submit(form) {
      const text = form.category.value.trim();
      const known = cats.find(c => catName(c) === text), called = form.section.value.trim();
      if (called !== name) {
        await server.post('/api/section/rename', { section: name, name: called });
        if (opened.delete(name)) { opened.add(called); saveOpened(); }
        name = called;  // a second try after an error starts from here
      }
      const change = { section: name, category: known || text, hue: form.hue.value, icon: form.icon.value };
      if (isProtected && form.ask.checked !== asked) change.ask = form.ask.checked;
      await server.put('/api/meta/section', change);
    },
  });
  if (ok) { activeCat = ''; toast(t('saved')); loadSections(); }
}
async function exportSection(name) {
  if (!(await ui.confirm({ title: `${t('export_env')}: ${name}`, body: t('export_body'), action: t('export_env') }))) return;
  try { await server.download('/api/export', { section: name }, (looks.slug(name) || 'section') + '.env'); } catch (e) { toast(t('read_failed', { error: e.message }), 'err'); }
}
let importing = null;
$('importFile').addEventListener('change', async (e) => {
  const file = e.target.files[0], error = $('importErr');
  importing = null; error.hidden = true; $('importFound').hidden = true;
  if (!file) return;
  try {
    const upload = { filename: file.name, data: await ui.base64(file) };
    const found = await server.post('/api/import/preview', upload);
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
    const done = await server.post('/api/import', { ...importing, replace: $('importReplace').checked });
    e.target.reset(); importing = null; $('importFound').hidden = true; $('importBox').open = false;
    toast(t('import_done', done));
    loadSections();
  } catch (err) { $('importErr').firstElementChild.textContent = err.message; $('importErr').hidden = false; }
});

async function remove(path, query, done) {
  try { await server.remove(path, query); toast(t(done)); } catch (e) { toast(t('not_deleted', { error: e.message }), 'err'); }
  loadSections();
}
async function deleteKey(section, key) {
  const ok = await ui.confirm({ title: t('delete_title', { ref: `${section}.${key}` }), body: t('delete_secret_body'), action: t('delete_secret'), danger: true });
  if (!ok) return;
  await remove('/api/secret', { section, key }, 'secret_deleted');
}
async function deleteSection(section) {
  const keys = t('keys', { n: (DATA[section] || []).length });
  const ok = await ui.confirm({ title: t('delete_section_title', { name: section }), body: t('delete_section_body', { keys }), action: t('delete_section'), danger: true });
  if (!ok) return;
  await remove('/api/section', { section }, 'section_deleted');
}

$('addForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const errBox = $('addErr');
  errBox.hidden = true;
  const section = $('section').value.trim(), key = $('key').value.trim(), value = $('value').value;
  try {
    const have = await server.get('/api/sections');
    if (Object.hasOwn(have, section) && have[section].includes(key) && !(await ui.confirm({ title: t('replace_secret', { ref: `${section}.${key}` }), body: t('replace_secret_body'), action: t('replace') }))) return;
    await server.post('/api/secret', { section, key, value });
  } catch (err) {
    errBox.firstElementChild.textContent = err.message;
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

i18n.ready.then(() => server.get('/api/brands')).catch(() => []).then(l => { BRANDS = new Set(l); loadSections(); });
