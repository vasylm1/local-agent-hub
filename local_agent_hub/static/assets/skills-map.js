/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* The skills as a mind map: the middle, the topics around it, the skills of a topic when it is open.
   Plain buttons in lists; the curves behind them are decoration. skills.js decides what is shown. */
const skillMap = (() => {
  const LOOK = {
    build: ['code', 'blue'], check: ['checkcircle', 'green'], plan: ['flag', 'yellow'], ship: ['upload', 'teal'], ai: ['sparkles', 'purple'],
    design: ['palette', 'pink'], data: ['linechart', 'blue'], documents: ['doc', 'teal'], marketing: ['send', 'orange'], business: ['briefcase', 'yellow'],
    home: ['home', 'green'], print3d: ['layers', 'orange'], media: ['play', 'pink'], learning: ['book', 'purple'], other: ['grid', 'teal'],
  };
  const open = new Set(), box = document.getElementById('map');
  let chosen = null, last = null;

  const node = (tag, cls, ...inside) => { const e = document.createElement(tag); e.className = cls; e.append(...inside); return e; };
  const button = (cls, act, ...inside) => { const b = node('button', cls, ...inside); b.type = 'button'; b.onclick = act; return b; };

  function details(skill) {
    const card = node('div', 'leaf__card', node('p', '', skill.description || t('no_description')),
      node('p', 'leaf__call', t(skill.manual ? 'call_manual' : 'call_auto', { name: skill.id })));
    const tools = last.toolsOf(skill.id);
    card.append(node('p', 'muted', tools.length ? t('in_tools', { tools: tools.join(', ') }) : t('not_installed')),
      button('ds-btn ds-btn--outline ds-btn--sm', () => last.show(skill.id), t('show_in_list')));
    return card;
  }

  function branch(topic, skills) {
    const [icon, hue] = LOOK[topic], isOpen = open.has(topic);
    const have = skills.filter((s) => last.toolsOf(s.id).length).length;
    const tile = node('span', `tile tile--${hue}`);
    tile.innerHTML = ui.icon(icon, 'ico--20');
    const head = button('topic', () => { isOpen ? open.delete(topic) : open.add(topic); draw(`[data-topic=${topic}]`); }, tile,
      node('span', 'topic__text', node('b', '', t('topic_' + topic)), node('span', 'muted', t('topic_count', { have, n: skills.length }))));
    head.dataset.topic = topic;
    head.setAttribute('aria-expanded', isOpen);
    const part = node('div', `branch branch--${hue}`, head);
    if (isOpen) {
      const mine = (s) => last.toolsOf(s.id).length ? 0 : 1;
      part.append(node('ul', 'leaves', ...[...skills].sort((a, b) => mine(a) - mine(b) || a.id.localeCompare(b.id)).map((skill) => {
        const on = chosen === skill.id, tools = last.toolsOf(skill.id);
        const leaf = button('leaf' + (tools.length ? ' have' : ''), () => { chosen = on ? null : skill.id; draw(`[data-skill="${CSS.escape(skill.id)}"]`); }, skill.id);
        leaf.dataset.skill = skill.id;
        leaf.setAttribute('aria-expanded', on);
        return node('li', on ? 'on' : '', leaf, ...(on ? [details(skill)] : []));
      })));
    }
    return part;
  }

  function lines() {
    const svg = box.querySelector('svg'), root = box.querySelector('.map__root');
    if (!svg || !box.offsetParent) return;
    const area = box.getBoundingClientRect(), from = root.getBoundingClientRect();
    svg.setAttribute('viewBox', `0 0 ${area.width} ${area.height}`);
    svg.innerHTML = [...box.querySelectorAll('.branch')].map((part) => {
      const to = part.firstChild.getBoundingClientRect(), left = to.right < from.left;
      const x1 = (left ? from.left : from.right) - area.left, y1 = from.top + from.height / 2 - area.top;
      const x2 = (left ? to.right : to.left) - area.left, y2 = to.top + to.height / 2 - area.top, mid = (x1 + x2) / 2;
      return `<path class="${part.classList[1]}" d="M${x1} ${y1}C${mid} ${y1} ${mid} ${y2} ${x2} ${y2}"/>`;
    }).join('');
  }

  function draw(focus) {
    // The page draws again while the safety scan runs; whoever uses the keyboard stays where they were.
    const at = box.contains(document.activeElement) && document.activeElement.dataset;
    if (!focus && at) focus = at.skill ? `[data-skill="${CSS.escape(at.skill)}"]` : at.topic ? `[data-topic=${at.topic}]` : null;
    const topics = Object.keys(LOOK).map((key) => [key, last.skills.filter((s) => (s.topic in LOOK ? s.topic : 'other') === key)]).filter(([, s]) => s.length);
    if (!topics.length) { box.replaceChildren(node('div', 'state', t(last.total ? 'no_skill_match' : 'no_skills'))); return; }
    const all = topics.every(([key]) => open.has(key));
    const root = node('div', 'map__root', node('b', '', t('nav_skills')), node('span', 'muted', t('shown_of', { shown: last.skills.length, total: last.total })),
      button('ds-btn ds-btn--ghost ds-btn--sm', () => { topics.forEach(([key]) => all ? open.delete(key) : open.add(key)); draw('.map__root button'); }, t(all ? 'close_all' : 'open_all')));
    // Two sides of about the same height: the next topic goes to the shorter one.
    const sides = [[], []], height = [0, 0];
    for (const [key, skills] of topics) {
      const side = height[1] < height[0] ? 1 : 0;
      sides[side].push(branch(key, skills));
      height[side] += 2 + (open.has(key) ? skills.length : 0);
    }
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('aria-hidden', 'true');
    box.replaceChildren(svg, node('div', 'map__side map__side--left', ...sides[0]), root, node('div', 'map__side', ...sides[1]));
    lines();
    if (focus) box.querySelector(focus)?.focus({ preventScroll: true });
  }

  new ResizeObserver(lines).observe(box);
  return {
    /* view: { skills, total, toolsOf(id) -> names, show(id) } */
    draw(view, searching) {
      last = view;
      if (searching) for (const s of view.skills) open.add(s.topic in LOOK ? s.topic : 'other');
      draw();
    },
  };
})();
