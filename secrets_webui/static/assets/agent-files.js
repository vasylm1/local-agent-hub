/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* "My files" on the Skills page: what AI tools read about you, as a readable page.
   The files are text from outside: everything is built with textContent, never as HTML. */
const agentFiles = (() => {
  const box = document.getElementById('files');
  const node = (tag, cls, ...inside) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...inside); return e; };
  let files = null, open = null;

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

  function draw() {
    if (!files.length) { box.replaceChildren(node('div', 'state', node('h2', '', t('files_none')), node('p', '', t('files_none_text')))); return; }
    const chosen = files.find((f) => f.path === open) || files[0];
    const menu = node('nav', 'files__menu');
    menu.setAttribute('aria-label', t('view_files'));
    let group = null;
    for (const file of files) {
      if (file.group !== group) menu.append(node('h2', '', group = file.group));
      const b = button('files__item', () => {
        open = file.path;
        draw();
        box.querySelector('[aria-current]').focus({ preventScroll: true });
        if (matchMedia('(max-width: 1000px)').matches) box.querySelector('.files__page').scrollIntoView();
      }, node('b', '', title(file)), ...(title(file) === file.name ? [] : [node('span', 'muted', file.name)]));
      if (file === chosen) b.setAttribute('aria-current', 'true');
      menu.append(b);
    }
    const copy = button('ds-btn ds-btn--outline ds-btn--sm', async () => {
      try { await ui.copy(chosen.text); ui.toast(t('files_copied')); } catch (e) { ui.toast(t('copy_failed'), 'err'); }
    }, t('copy'));
    const about = node('div', 'files__about', node('span', 'files__path', chosen.path),
      node('span', 'muted', t('files_facts', { date: ui.date(chosen.changed), size: Math.max(1, Math.round(chosen.size / 1024)) })), copy);
    box.replaceChildren(menu, node('article', 'ds-card files__page', about, node('div', 'md', ...render(chosen.text))));
  }

  return {
    async show() {
      if (files) return draw();
      box.replaceChildren(node('div', 'state', t('loading')));
      try { files = (await server.get('/api/agent-files')).files; draw(); }
      catch (e) { box.replaceChildren(node('div', 'state', t('could_not_load', { error: e.message }))); }
    },
  };
})();
