/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* "My files" on the Skills page: what AI tools read about you, as readable pages with an editor.
   The files are text from outside: everything is built with textContent, never as HTML. */
const agentFiles = (() => {
  const box = document.getElementById('files');
  const node = (tag, cls, ...inside) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...inside); return e; };
  let files = null, places = [], deleted = [], open = null;
  let draft = null; // the text being written: { title, text, save } and the field it is typed in

  const INLINE = /`([^`]+)`|\*\*(.+?)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g;
  function inline(text) {
    const out = [];
    let from = 0;
    for (const m of text.matchAll(INLINE)) {
      out.push(text.slice(from, m.index));
      if (m[1]) out.push(node('code', '', m[1]));
      else if (m[2]) out.push(node('strong', '', ...inline(m[2])));
      else { const a = node('a', '', m[3]); a.href = m[4]; a.target = '_blank'; a.rel = 'noreferrer'; out.push(a); }
      from = m.index + m[0].length;
    }
    return [...out, text.slice(from)];
  }

  const cells = (line) => line.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((c) => c.trim().replaceAll('\\|', '|'));
  const ITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/, HEAD = /^(#{1,6})\s+(.*)$/, FENCE = /^\s*(```|~~~)/, RULE = /^\s*([-*_])(\s*\1){2,}\s*$/;
  const special = (line) => !line.trim() || HEAD.test(line) || ITEM.test(line) || FENCE.test(line) || RULE.test(line) || /^\s*[|>]/.test(line);

  function render(text) {
    const lines = text.replace(/\r/g, '').replace(/^<!--[^]*?-->$/gm, '').split('\n'), out = [];
    let i = 0;
    if (lines[0] === '---') { const end = lines.indexOf('---', 1); if (end > 0) i = end + 1; } // the header for the tool
    while (i < lines.length) {
      const line = lines[i];
      let m;
      if (!line.trim()) { i++; continue; }
      if (FENCE.test(line)) {
        const mark = line.match(FENCE)[1], code = [];
        for (i++; i < lines.length && !lines[i].trim().startsWith(mark); i++) code.push(lines[i]);
        i++;
        out.push(node('pre', 'preview', code.join('\n')));
      } else if (RULE.test(line)) { out.push(node('hr')); i++; }
      else if ((m = line.match(HEAD))) { out.push(node('h' + Math.min(6, m[1].length + 2), '', ...inline(m[2]))); i++; }
      else if (ITEM.test(line)) {
        const stack = []; // open lists, from the outside in
        for (; i < lines.length; i++) {
          if ((m = lines[i].match(ITEM)) && !RULE.test(lines[i])) {
            const depth = m[1].length;
            while (stack.length > 1 && depth < stack.at(-1).depth) stack.pop();
            if (!stack.length || depth > stack.at(-1).depth + 1) {
              const list = node(/\d/.test(m[2]) ? 'ol' : 'ul');
              if (list.tagName === 'OL') list.start = parseInt(m[2], 10);
              if (stack.length) stack.at(-1).list.lastChild.append(list); else out.push(list);
              stack.push({ depth, list });
            }
            stack.at(-1).list.append(node('li', '', ...inline(m[3])));
          } else if (!special(lines[i]) && /^\s/.test(lines[i])) stack.at(-1).list.lastChild.append(' ', ...inline(lines[i].trim()));
          else break;
        }
      } else if (/^\s*\|/.test(line) && /^\s*\|?[\s:|-]*-[\s:|-]*$/.test(lines[i + 1] || '')) {
        const head = node('tr', '', ...cells(line).map((c) => node('th', '', ...inline(c)))), body = node('tbody');
        for (i += 2; i < lines.length && /^\s*\|/.test(lines[i]); i++) body.append(node('tr', '', ...cells(lines[i]).map((c) => node('td', '', ...inline(c)))));
        const wrap = node('div', 'md__table', node('table', '', node('thead', '', head), body));
        wrap.tabIndex = 0;
        out.push(wrap);
      } else if (/^\s*>/.test(line)) {
        const quote = [];
        for (; i < lines.length && /^\s*>/.test(lines[i]); i++) quote.push(lines[i].replace(/^\s*>\s?/, ''));
        out.push(node('blockquote', '', ...inline(quote.join(' '))));
      } else {
        const part = [line.trim()];
        for (i++; i < lines.length && !special(lines[i]); i++) part.push(lines[i].trim());
        out.push(node('p', '', ...inline(part.join(' '))));
      }
    }
    return out;
  }

  const title = (file) => (file.text.match(/^#\s+(.+)$/m) || [])[1]?.replace(/[`*]/g, '') || file.name;
  const button = (cls, act, ...inside) => { const b = node('button', cls, ...inside); b.type = 'button'; b.onclick = act; return b; };

  const plain = (text, act, main) => button('ds-btn ds-btn--sm ' + (main ? 'ds-btn--primary' : 'ds-btn--outline'), act, text);
  const dirty = () => !!draft && draft.field.value !== draft.text;
  const mayLeave = async () => !dirty() || ui.confirm({ title: t('files_discard'), body: t('files_discard_body'), action: t('files_discard_yes'), danger: true });

  async function load() { ({ files, places, deleted } = await server.get('/api/agent-files')); }

  /* text: what is there now. start: what the field begins with, when that is something else. */
  function write({ title, text, start = text, earlier = [], save }) {
    const field = node('textarea', 'ds-textarea files__field');
    field.value = start;
    field.spellcheck = false;
    field.setAttribute('aria-label', title);
    draft = { title, text, earlier, save, field };
    draw();
    field.focus();
    field.setSelectionRange(0, 0);
    field.scrollTop = 0;
  }
  async function edit(file) {
    let earlier = [];
    try { if (file.earlier) earlier = await server.get('/api/agent-files/earlier', { path: file.path }); }
    catch (e) { ui.toast(e.message, 'err'); return; }
    write({ title: file.path, text: file.text, earlier,
    save: async (text) => { await server.put('/api/agent-files', { path: file.path, text, version: file.version }); return file.path; } });
  }

  const asName = (typed) => typed.trim().replace(/(\.md)?$/i, '.md');

  async function rename(file) {
    let path;
    const ok = await ui.form({
      title: t('files_rename_title', { name: file.name }), action: t('files_rename'),
      body: `<label class="ds-field"><span class="ds-label">${ui.esc(t('files_name'))}</span><input class="ds-input" name="file" value="${ui.esc(file.name)}" maxlength="80" autocomplete="off" spellcheck="false" required autofocus></label>
        <p class="ds-hint">${ui.esc(t('files_rename_hint'))}</p>`,
      async submit(form) {
        const name = asName(form.file.value);
        path = name === file.name ? file.path : (await server.post('/api/agent-files/rename', { path: file.path, name })).path;
      },
    });
    if (!ok || path === file.path) return;
    open = path;
    await load();
    draw();
    ui.toast(t('files_renamed'));
  }

  async function create() {
    if (!(await mayLeave())) return;
    let start = '', place, name;
    const options = places.map((p, i) => `<option value="${i}">${ui.esc(`${p.group}: ${p.name || t('files_any')}`)}</option>`).join('');
    const ok = await ui.form({
      title: t('files_new'), action: t('files_write'),
      body: `<label class="ds-field"><span class="ds-label">${ui.esc(t('files_place'))}</span><select class="ds-select" name="place" autofocus>${options}</select></label>
        <label class="ds-field" data-name><span class="ds-label">${ui.esc(t('files_name'))}</span><input class="ds-input" name="file" placeholder="about-me.md" maxlength="80" autocomplete="off" spellcheck="false"></label>
        <label class="ds-field"><span class="ds-label">${ui.esc(t('files_from'))}</span><input class="ds-input" name="from" type="file" accept=".md,.txt,.markdown"></label>`,
      ready(form) {
        const free = () => !places[form.place.value].name;
        const show = () => { form.querySelector('[data-name]').hidden = !free(); form.file.required = free(); };
        form.place.onchange = show;
        form.from.onchange = async () => {
          const file = form.from.files[0];
          start = file ? await file.text() : '';
          if (file && !form.file.value) form.file.value = file.name.replace(/\.[^.]*$/, '') + '.md';
        };
        show();
      },
      async submit(form) {
        place = places[form.place.value];
        name = place.name || asName(form.file.value);
      },
    });
    if (!ok) return;
    write({ title: `${place.group}: ${name}`, text: '', start,
      save: async (text) => (await server.post('/api/agent-files', { place: place.place, name, text })).path });
  }

  async function remove(file) {
    const body = t('files_delete_body');
    if (!(await ui.confirm({ title: t('files_delete_title', { name: file.name }), body, action: t('delete'), danger: true }))) return;
    try {
      await server.remove('/api/agent-files', null, { path: file.path, version: file.version });
      open = null;
      await load();
      draw();
      ui.toast(t('files_is_deleted', { name: file.name }));
    } catch (e) { ui.toast(e.message, 'err'); }
  }

  async function bringBack(file) {
    if (!(await mayLeave())) return;
    try {
      open = (await server.post('/api/agent-files/restore', { path: file.path })).path;
      draft = null;
      await load();
      draw();
      ui.toast(t('files_is_back', { name: file.name }));
    } catch (e) { ui.toast(e.message, 'err'); }
  }

  function trash() {
    if (!deleted.length) return [];
    const rows = deleted.map((file) => {
      const back = plain(t('restore'), () => bringBack(file));
      back.setAttribute('aria-label', `${t('restore')}: ${file.name}`);
      return node('div', 'files__gone', node('div', '', node('b', '', file.name), node('span', 'muted', `${file.group}, ${ui.date(file.deleted)}`)), back);
    });
    return [node('details', 'files__trash', node('summary', '', `${t('files_deleted')} (${deleted.length})`), ...rows)];
  }

  function editor() {
    const { title, earlier, save, field } = draft;
    const keep = plain(t('save'), async () => {
      keep.disabled = true;
      try {
        open = await save(field.value);
        draft = null;
        await load();
        draw();
        ui.toast(t('files_saved'));
      } catch (e) { ui.toast(e.message, 'err'); keep.disabled = false; }
    }, true);
    const stop = plain(t('cancel'), async () => { if (await mayLeave()) { draft = null; draw(); } });
    const back = [];
    if (earlier.length) {
      const pick = node('select', 'ds-select files__earlier', new Option('', ''),
        ...earlier.map((e, i) => new Option(t('files_until', { date: ui.date(e.until, { dateStyle: 'medium', timeStyle: 'short' }) }), i)));
      pick.setAttribute('aria-label', t('files_earlier'));
      let typed = field.value;
      const name = () => { pick.options[0].text = pick.value ? t('files_yours') : `${t('files_earlier')} (${earlier.length})`; };
      pick.onchange = () => { field.value = pick.value ? earlier[pick.value].text : typed; field.scrollTop = 0; name(); };
      field.oninput = () => { typed = field.value; pick.value = ''; name(); };
      name();
      back.push(pick);
    }
    return node('article', 'ds-card files__page', node('div', 'files__about', node('span', 'files__path', title), node('div', 'files__acts', ...back, stop, keep)), field);
  }

  function draw() {
    const add = places.length ? [node('div', 'files__new', button('ds-btn ds-btn--outline ds-btn--sm', create))] : [];
    if (add.length) add[0].firstChild.innerHTML = ui.icon('plus', 'ico--16') + `<span>${ui.esc(t('files_new'))}</span>`;
    if (!files.length && draft) { box.replaceChildren(node('div', 'files__menu', ...add, ...trash()), editor()); return; }
    if (!files.length) { box.replaceChildren(node('div', 'state', node('h2', '', t('files_none')), node('p', '', t('files_none_text')), ...add, ...trash())); return; }
    const chosen = files.find((f) => f.path === open) || files[0];
    const menu = node('nav', 'files__menu', ...add);
    menu.setAttribute('aria-label', t('view_files'));
    let group = null;
    for (const file of files) {
      if (file.group !== group) menu.append(node('h2', '', group = file.group));
      const b = button('files__item', async () => {
        if (!(await mayLeave())) return;
        draft = null;
        open = file.path;
        draw();
        box.querySelector('[aria-current]').focus({ preventScroll: true });
        if (matchMedia('(max-width: 1000px)').matches) box.querySelector('.files__page').scrollIntoView();
      }, node('b', '', title(file)), ...(title(file) === file.name ? [] : [node('span', 'muted', file.name)]));
      if (file === chosen && !(draft && draft.text === '')) b.setAttribute('aria-current', 'true');
      menu.append(b);
    }
    menu.append(...trash());
    if (draft) { box.replaceChildren(menu, editor()); return; }
    const copy = button('ds-btn ds-btn--outline ds-btn--sm', async () => {
      try { await ui.copy(chosen.text); ui.toast(t('files_copied')); } catch (e) { ui.toast(t('copy_failed'), 'err'); }
    }, t('copy'));
    const about = node('div', 'files__about', node('span', 'files__path', chosen.path),
      node('span', 'muted', t('files_facts', { date: ui.date(chosen.changed), size: Math.max(1, Math.round(chosen.size / 1024)) })),
      node('div', 'files__acts', copy, plain(t('edit'), () => edit(chosen)), ...(chosen.renamable ? [plain(t('files_rename'), () => rename(chosen))] : []), plain(t('delete'), () => remove(chosen))));
    box.replaceChildren(menu, node('article', 'ds-card files__page', about, node('div', 'md', ...render(chosen.text))));
  }

  addEventListener('beforeunload', (e) => { if (dirty()) e.preventDefault(); });

  return {
    async show() {
      if (files) { if (!draft) draw(); return; } // a text being written stays as it is
      box.replaceChildren(node('div', 'state', t('loading')));
      try { await load(); draw(); }
      catch (e) { box.replaceChildren(node('div', 'state', t('could_not_load', { error: e.message }))); }
    },
  };
})();
