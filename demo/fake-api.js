/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Answers the app's requests inside the page, so the online demo needs no server.
   Changes live in this browser tab only. FAKE_DATA comes from build.py.
   tests/test_contract.py sends the same requests here and to the real server. */
(function () {
  const realFetch = window.fetch.bind(window);
  const KEEP = 'demo-state', LOOKS = ['category', 'hue', 'icon'], SKILLS = '/api/skills';
  const RESERVED = ['browser', 'local program', 'someone', 'this app'];
  let state;
  try { state = JSON.parse(sessionStorage.getItem(KEEP)); } catch (e) {}
  state ??= { ...structuredClone(FAKE_DATA.state), tokens: [], password: '', recovery: '', locked: false, installed: {} };

  class Refused extends Error { constructor(status, detail) { super(detail); this.status = status; } }
  const refuse = (status, detail) => { throw new Refused(status, detail); };
  const missing = () => refuse(404, 'not found');
  const needPassword = () => state.password || refuse(409, 'set a master password first');
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const digits = (n) => String(Math.floor(Math.random() * 10 ** n)).padStart(n, '0');
  const now = () => new Date().toLocaleString('sv').replace(' ', 'T');
  const log = (what, ref = '', who = 'browser') => { state.log.unshift({ at: now(), who, what, ref: state.locked ? '' : ref }); };
  const done = { ok: true };

  const letters = () => Array.from({ length: 8 }, () => Array.from({ length: 4 }, () => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'[Math.floor(Math.random() * 32)]).join('')).join('-');
  const typed = (code) => code.toUpperCase().replace(/[^A-Z0-9]/g, '').replace(/[018]/g, c => ({ 0: 'O', 1: 'I', 8: 'B' })[c]);
  const longEnough = (password) => password.length >= 10 || refuse(400, 'use at least 10 characters');

  function check(password) {
    needPassword();
    if (password !== state.password) { log('wrong password', '', 'someone'); refuse(403, 'wrong password, or the file is damaged'); }
  }
  /* Like the vault: edit, forget what belongs to deleted secrets, keep the earlier version, write the log. */
  function change(what, ref, edit, undo = false) {
    const before = structuredClone(state.secrets);
    edit(state.secrets, state.meta);
    const { style, expires, prefs } = state.meta;
    for (const s of Object.keys(style)) if (!(s in state.secrets) || !Object.keys(style[s]).length) delete style[s];
    for (const s of Object.keys(expires)) {
      for (const k of Object.keys(expires[s])) if (!(k in (state.secrets[s] || {}))) delete expires[s][k];
      if (!Object.keys(expires[s]).length) delete expires[s];
    }
    if ((prefs.backups || undo) && !same(before, state.secrets)) {
      const at = now();
      state.backups.unshift({ id: `secrets-${at.replace(/[-:]/g, '').replace('T', '-')}-${digits(9)}`, at, secrets: before });
      if (prefs.backups) state.backups.length = Math.min(state.backups.length, prefs.backups);
    }
    log(what, ref);
    return done;
  }

  const renamed = (values, old, name) => Object.fromEntries(Object.entries(values).map(([k, v]) => [k === old ? name : k, v]));
  const goodSection = (name) => {
    if (!name || /[.\r\n]/.test(name)) refuse(400, "section names can't contain '.' or line breaks");
    if (name === '*') refuse(400, "'*' means all sections for a token; choose another name");
  };
  const goodKey = (name) => (name && !/[:\r\n]|^#/.test(name)) || refuse(400, "key names can't contain ':' or line breaks, or start with '#'");

  const texts = () => state.texts ??= structuredClone(FAKE_DATA.get['/api/agent-files']);
  const FILE_NAME = /^[^\\/:*?"<>|\x00-\x1f.][^\\/:*?"<>|\x00-\x1f]{0,79}\.md$/i;
  const earlier = (path) => (state.earlier ??= {})[path] ??= [];
  const longText = (text) => text.trim() || refuse(400, 'the text is empty');

  /* .env files only; the real app also reads exports of password managers. */
  function readEnv({ filename, data }) {
    const text = new TextDecoder().decode(Uint8Array.from(atob(data), c => c.charCodeAt(0)));
    const LINE = /^[ \t]*(?:export[ \t]+)?([A-Za-z_][\w.-]*)[ \t]*=[ \t]*(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|([^\r\n]*?))(?:[ \t]+#[^\r\n]*)?[ \t]*\r?$/gms;
    const ESCAPES = { n: '\n', r: '\r', t: '\t' }, found = {};
    for (const [, name, double, single, bare] of text.matchAll(LINE)) found[name] = double ? double.replace(/\\(.)/gs, (_, c) => ESCAPES[c] ?? c) : single || bare || '';
    if (/\.(json|csv|1pux)$/i.test(filename)) refuse(400, 'the online demo reads .env files only');
    if (!Object.keys(found).length) refuse(400, 'no secrets found in the file');
    const name = filename.replace(/\.env$/, '').replace(/^\.+|\.+$/g, '') || 'env';
    return [name.replace(/[.\r\n]/g, '_'), found];
  }
  function writeEnv(values) {
    const used = new Set();
    return Object.entries(values).map(([key, value]) => {
      let base = key.replace(/[^A-Za-z0-9_]/g, '_').toUpperCase();
      if (!base || /^\d/.test(base)) base = '_' + base;
      let name = base;
      for (let n = 2; used.has(name); n++) name = `${base}_${n}`;
      used.add(name);
      return `${name}="${value.replace(/([\\"$`])/g, '\\$1').replaceAll('\r', '\\r')}"\n`;
    }).join('');
  }

  function install({ ids, targets = ['claude', 'codex'], replace = false }) {
    const known = FAKE_DATA.get[SKILLS + '/targets'];
    if (!targets.length || targets.some(x => !(x in known))) refuse(400, 'targets must be a non-empty list of: ' + Object.keys(known).join(', '));
    return { targets, results: ids.map((id) => {
      const scan = FAKE_DATA.get[`${SKILLS}/${id}/scan`];
      if (!scan) return { id, status: 'unknown' };
      const placed = Object.fromEntries(targets.map((target) => {
        const have = state.installed[target] ??= [];
        if (have.includes(id) && !replace) return [target, { status: 'exists' }];
        if (!have.includes(id)) have.push(id);
        return [target, { status: 'installed' }];
      }));
      return { id, status: 'ok', targets: placed, verdict: scan.verdict, overridden: false, report: null };  // the examples are harmless
    }) };
  }

  function uninstall({ ids, targets }) {
    const known = FAKE_DATA.get[SKILLS + '/targets'];
    if (!targets.length || targets.some(x => !(x in known))) refuse(400, 'targets must be a non-empty list of: ' + Object.keys(known).join(', '));
    return { targets, results: ids.map(id => ({ id, targets: Object.fromEntries(targets.map((target) => {
      const have = state.installed[target] ??= [];
      if (!have.includes(id)) return [target, { status: catalog().some(s => s.id === id) ? 'missing' : 'unknown' }];
      state.installed[target] = have.filter(x => x !== id);
      return [target, { status: 'uninstalled', backup: '~/backups' }];
    })) })) };
  }

  /* The example skills with the changes made here, without the removed ones. */
  const allSkills = () => FAKE_DATA.get[SKILLS].skills.map(s => ({ ...s, ...state.skills?.[s.id] }));
  const catalog = () => allSkills().filter(s => !(s.id in (state.removed ??= {})));
  const skill = (id) => catalog().find(s => s.id === id) || refuse(404, 'unknown skill');
  const fullSkill = (id) => { skill(id); return { ...FAKE_DATA.get[`${SKILLS}/${id}`], ...state.skills?.[id], ...state.skillTexts?.[id] }; };
  function editSkill({ text, version }, id) {
    const now = fullSkill(id), header = /^---\n(.*?)\n---/s.exec(text)?.[1] || '';
    const field = (name) => new RegExp(`^${name}:[ \\t]*(?:[>|]-?[ \\t]*\\n((?:[ \\t]+.*\\n?)*)|(.*))$`, 'm').exec(header)?.slice(1).find(Boolean)?.replace(/\s+/g, ' ').trim();
    if (!text.trim()) refuse(400, 'the text is empty');
    if (!field('name') || !field('description')) refuse(400, 'SKILL.md needs a name and a description at the top');
    if (version !== now.version) refuse(409, 'the file was changed by somebody else in the meantime');
    state.skills = { ...state.skills, [id]: { name: field('name'), description: field('description') } };
    state.skillTexts = { ...state.skillTexts, [id]: { content: text, version: digits(16) } };
    return done;
  }

  /* Copies in the tools change only through this page, so a difference means an edit here. */
  function sync(targets, more) {
    const known = FAKE_DATA.get[SKILLS + '/targets'];
    if (!targets.length || targets.some(x => !(x in known))) refuse(400, 'targets must be a non-empty list of: ' + Object.keys(known).join(', '));
    return { items: targets.flatMap(tool => [...state.installed[tool] ?? []].sort().map(id => ({ id, tool, state: id in (state.removed ?? {}) ? 'hidden' : 'same', ...(more && { result: id in (state.removed ?? {}) ? 'left' : 'same' }) }))) };
  }

  const routes = {
    'GET /api/status': () => ({ version: 'demo', protected: !!state.password, locked: state.locked, session: !state.locked, recovery: !!state.recovery, plain_copies: [] }),
    'GET /api/brands': () => [],
    'GET /api/sections': () => Object.fromEntries(Object.entries(state.secrets).map(([s, kv]) => [s, Object.keys(kv)])),
    'GET /api/meta': () => state.meta,
    'GET /api/log': () => state.log.slice(0, 500),
    'GET /api/approvals': () => [],
    'POST /api/approvals/*': () => refuse(404, 'this question is no longer open'),

    'GET /api/secret': (_, { section, key }) => {
      const value = state.secrets[section]?.[key] ?? missing();
      log('read', `${section}.${key}`);
      return { value };
    },
    'GET /api/section': (_, { section }) => {
      const values = state.secrets[section] || missing();
      log('read', section);
      return values;
    },
    'POST /api/secret': ({ section, key, value }) => {
      [section, key] = [section.trim(), key.trim()];
      goodSection(section); goodKey(key);
      return change('saved', `${section}.${key}`, (secrets) => { (secrets[section] ??= {})[key] = value; });
    },
    'POST /api/secret/rename': ({ section, key, name }) => {
      name = name.trim();
      goodKey(name);
      const values = state.secrets[section] || missing();
      if (!(key in values)) missing();
      if (name in values) refuse(409, 'a key with this name already exists');
      return change('renamed', `${section}.${key} > ${name}`, (secrets, { expires }) => {
        for (const all of [secrets, expires]) if (section in all) all[section] = renamed(all[section], key, name);
      });
    },
    'POST /api/section/rename': ({ section, name }) => {
      name = name.trim();
      goodSection(name);
      if (!(section in state.secrets)) missing();
      if (name in state.secrets) refuse(409, 'a section with this name already exists');
      return change('renamed', `${section} > ${name}`, (_, meta) => {
        for (const [box, part] of [[state, 'secrets'], [meta, 'expires'], [meta, 'style']]) box[part] = renamed(box[part], section, name);
        if (meta.ask.includes(section)) meta.ask = [...new Set([...meta.ask, name])].sort();
        for (const token of state.tokens) {
          const rights = token.sections.filter(s => s !== name);
          token.sections = [...new Set(rights.map(s => s === section ? name : s))].sort();
        }
      });
    },
    'DELETE /api/secret': (_, { section, key }) => change('deleted', `${section}.${key}`, (secrets) => {
      delete secrets[section]?.[key];
      if (secrets[section] && !Object.keys(secrets[section]).length) delete secrets[section];
    }),
    'DELETE /api/section': (_, { section }) => change('deleted', section, (secrets) => { delete secrets[section]; }),

    'PUT /api/meta/key': ({ section, key, expires }) => {
      if (!(key in (state.secrets[section] || {}))) missing();
      return change('date', `${section}.${key}`, (_, meta) => {
        const dates = meta.expires[section] ??= {};
        delete dates[key];
        if (expires) dates[key] = expires;
      });
    },
    'PUT /api/meta/section': ({ section, ask, ...look }) => {
      if (ask != null) needPassword();
      if (!(section in state.secrets)) missing();
      if (ask != null) change(ask ? 'ask on' : 'ask off', section, (_, meta) => {
        meta.ask = [...new Set(meta.ask.filter(s => s !== section).concat(ask ? [section] : []))].sort();
      });
      const chosen = LOOKS.filter(k => look[k] != null);
      if (chosen.length) change('look', section, (_, meta) => {
        const have = meta.style[section] ??= {};
        for (const k of chosen) { delete have[k]; if (look[k].trim()) have[k] = look[k].trim(); }
      });
      return done;
    },
    'PUT /api/meta/prefs': (chosen) => change('preferences',
      Object.keys(state.meta.prefs).filter(k => k in chosen).map(k => `${k}: ${chosen[k]}`).join(', '), (_, meta) => { Object.assign(meta.prefs, chosen); }),

    'GET /api/guard': () => ({ ...FAKE_DATA.get['/api/guard'], on: !!state.guard }),
    'PUT /api/guard': ({ on }) => { state.guard = on; log(on ? 'guard on' : 'guard off'); return done; },

    'GET /api/backups': () => state.backups.map(({ id, at, secrets }) => {
      const flat = (all) => Object.fromEntries(Object.entries(all).flatMap(([s, kv]) => Object.entries(kv).map(([k, v]) => [`${s}.${k}`, v])));
      const current = flat(state.secrets), then = flat(secrets);
      const differs = [...new Set([...Object.keys(current), ...Object.keys(then)])].filter(r => current[r] !== then[r]).sort();
      return { id, at, keys: Object.keys(then).length, differs, holds: differs.filter(r => r in then) };
    }),
    'POST /api/backups/*/restore': (_, __, id) => {
      const old = state.backups.find(b => b.id === id) || missing();
      return change('restored', id, () => { state.secrets = structuredClone(old.secrets); }, true);
    },
    'POST /api/backups/*/secret': ({ section, key }, _, id) => {
      const value = state.backups.find(b => b.id === id)?.secrets[section]?.[key] ?? missing();
      return change('restored', `${section}.${key}`, (secrets) => { (secrets[section] ??= {})[key] = value; }, true);
    },
    /* The copy that this demo hands out: readable JSON. */
    'POST /api/backup/restore': ({ filename, data }) => {
      let secrets;
      try { secrets = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(data), c => c.charCodeAt(0)))); } catch (e) {}
      const values = secrets && typeof secrets === 'object' ? Object.values(secrets) : [];
      if (!values.length || !values.every(kv => kv && typeof kv === 'object' && Object.values(kv).every(v => typeof v === 'string'))) refuse(400, 'the file is not a copy of a vault');
      change('restored', filename, () => { state.secrets = secrets; }, true);
      return { secrets: values.reduce((n, kv) => n + Object.keys(kv).length, 0) };
    },
    'GET /api/storage': () => ({ folder: '~/.secrets/backups', versions: state.backups.length, downloaded: state.downloaded ?? null,
      size: state.backups.reduce((sum, b) => sum + JSON.stringify(b.secrets).length, 0) }),
    'GET /api/backup': () => { log('exported'); state.downloaded = now(); return JSON.stringify(state.secrets, null, 2); },

    'POST /api/import/preview': (file) => {
      const [section, found] = readEnv(file);
      return Object.keys(found).map(key => ({ section, key, exists: key in (state.secrets[section] || {}) }));
    },
    'POST /api/import': (file) => {
      const [section, found] = readEnv(file), count = { added: 0, replaced: 0, skipped: 0 };
      change('imported', section, (secrets) => {
        const have = secrets[section] ??= {};
        for (const [key, value] of Object.entries(found)) {
          const what = !(key in have) ? 'added' : file.replace ? 'replaced' : 'skipped';
          count[what]++;
          if (what !== 'skipped') have[key] = value;
        }
      });
      return count;
    },
    'GET /api/export': (_, { section }) => {
      const values = state.secrets[section] || missing();
      log('exported', section);
      return writeEnv(values);
    },

    'POST /api/protection': ({ password, current }) => {
      longEnough(password);
      if (state.password) check(current);
      state.password = password; log('password set'); return done;
    },
    'DELETE /api/protection': ({ password }) => {
      check(password);
      Object.assign(state, { password: '', recovery: '', tokens: [] }); state.meta.ask = []; log('password removed'); return done;
    },
    'POST /api/lock': () => { needPassword(); log('locked'); state.locked = true; return done; },
    'POST /api/unlock': ({ password }) => { check(password); state.locked = false; log('unlocked'); return done; },
    'POST /api/recovery': ({ password }) => { check(password); state.recovery = letters(); log('recovery key made'); return { recovery: state.recovery }; },
    'POST /api/recover': ({ recovery, password }) => {
      longEnough(password);
      needPassword();
      if (!state.recovery || typed(recovery) !== typed(state.recovery)) { log('wrong recovery key', '', 'someone'); refuse(403, 'wrong recovery key'); }
      Object.assign(state, { password, recovery: letters(), locked: false });
      log('recovered');
      return { ok: true, recovery: state.recovery };
    },
    'GET /api/tokens': () => state.tokens,
    'POST /api/tokens': (wanted) => {
      needPassword();
      const name = wanted.name.trim() || 'token', id = digits(12);
      if (RESERVED.includes(name.toLowerCase())) refuse(400, 'choose another name; the activity log uses this one itself');
      if (wanted.expires && wanted.expires < now().slice(0, 10)) refuse(400, 'the end date is in the past');
      if (state.tokens.some(x => x.name.toLowerCase() === name.toLowerCase())) refuse(409, 'another token has this name');
      state.tokens.push({ id, name, sections: [...new Set(wanted.sections)].sort(), created: now().slice(0, 10), days: Array(14).fill(0),
        expires: wanted.expires ?? null, write: !!wanted.write, last_used: null, unusual: false });
      log('token created', name);
      return { token: 'swt_example_' + id, id };
    },
    'PUT /api/tokens/*': ({ sections, expires, write }, _, id) => {
      if (expires && expires < now().slice(0, 10)) refuse(400, 'the end date is in the past');
      const token = state.tokens.find(x => x.id === id) || missing();
      Object.assign(token, { sections: [...new Set(sections)].sort(), expires: expires ?? null, write: !!write });
      log('token changed', token.name);
      return done;
    },
    'DELETE /api/tokens/*': (_, __, id) => {
      const name = state.tokens.find(x => x.id === id)?.name || '';
      state.tokens = state.tokens.filter(x => x.id !== id); log('token deleted', name); return done;
    },

    'GET /api/agent-files': () => texts(),
    'PUT /api/agent-files': ({ path, text, version }) => {
      longText(text);
      const file = texts().files.find(f => f.path === path) || refuse(404, 'unknown file');
      if (file.version !== version) refuse(409, 'the file was changed by somebody else in the meantime');
      if (file.text !== text) {
        const now = new Date().toISOString();
        earlier(path).unshift({ until: now, text: file.text });
        Object.assign(file, { earlier: earlier(path).length, text, size: text.length, changed: now, version: digits(16) });
      }
      return done;
    },
    'POST /api/agent-files': ({ place, name = '', text }) => {
      longText(text);
      const { files, places } = texts(), at = places.findIndex(p => p.place === place), chosen = places[at] || refuse(404, 'unknown place');
      if (!chosen.name && !FILE_NAME.test(name)) refuse(400, 'a file name ends with .md and has no / in it');
      const path = chosen.name ? place : `${place}/${name}`;
      if (files.some(f => f.path === path)) refuse(409, 'a file with this name already exists');
      const order = ['About me', 'Claude Code', 'Codex', 'Hermes'], near = files.findLastIndex(f => order.indexOf(f.group) <= order.indexOf(chosen.group));
      files.splice(near + 1, 0, { group: chosen.group, name: path.split('/').pop(), path, size: text.length, changed: new Date().toISOString(), text, version: digits(16), earlier: earlier(path).length, renamable: !chosen.name });
      if (chosen.name) places.splice(at, 1);
      texts().deleted = texts().deleted.filter(d => d.path !== path);
      return { path };
    },
    'GET /api/agent-files/earlier': (_, query) => {
      const path = query.path;
      if (!texts().files.some(f => f.path === path)) refuse(404, 'unknown file');
      return earlier(path);
    },
    'POST /api/agent-files/rename': ({ path, name }) => {
      const { files } = texts(), file = files.find(f => f.path === path) || refuse(404, 'unknown file');
      if (!file.renamable) refuse(400, 'the tool looks for exactly this file name');
      if (!FILE_NAME.test(name)) refuse(400, 'a file name ends with .md and has no / in it');
      const next = path.replace(/[^/]*$/, () => name);
      if (files.some(f => f.path === next)) refuse(409, 'a file with this name already exists');
      state.earlier[next] = [...earlier(path), ...earlier(next)];
      delete state.earlier[path];
      texts().deleted = texts().deleted.filter(d => d.path !== next);
      Object.assign(file, { path: next, name, earlier: earlier(next).length });
      return { path: next };
    },
    'DELETE /api/agent-files': ({ path, version }) => {
      const all = texts(), file = all.files.find(f => f.path === path) || refuse(404, 'unknown file');
      if (file.version !== version) refuse(409, 'the file was changed by somebody else in the meantime');
      state.gone = { ...state.gone, [path]: { file, at: all.files.indexOf(file) } };
      all.files = all.files.filter(f => f !== file);
      if (!all.places.some(p => p.name === null && path.startsWith(p.place + '/'))) all.places.push({ group: file.group, name: file.name, place: path });
      all.deleted.unshift({ group: file.group, name: file.name, path, deleted: new Date().toISOString() });
      return done;
    },
    'POST /api/agent-files/restore': ({ path }) => {
      const all = texts();
      if (!all.deleted.some(d => d.path === path)) refuse(404, 'unknown file');
      const { file, at } = state.gone[path];
      all.files.splice(at, 0, file);
      all.deleted = all.deleted.filter(d => d.path !== path);
      all.places = all.places.filter(p => p.place !== path);
      return { path };
    },

    'GET /api/skills/targets': () => {
      const targets = structuredClone(FAKE_DATA.get[SKILLS + '/targets']), order = FAKE_DATA.get[SKILLS].skills.map(s => s.id);
      for (const [name, target] of Object.entries(targets)) {
        target.installed = target.managed = order.filter(id => state.installed[name]?.includes(id));
      }
      return targets;
    },
    'POST /api/skills/import': install,
    'GET /api/skills/sync': (_, query) => sync((query.targets || 'claude,codex').split(',')),
    'POST /api/skills/sync': ({ targets = ['claude', 'codex'] }) => sync(targets, true),
    'POST /api/skills/uninstall': uninstall,
    'GET /api/skills': () => ({ count: catalog().length, skills: catalog() }),
    'GET /api/skills/categories': () => catalog().reduce((all, s) => ({ ...all, [s.category]: (all[s.category] || 0) + 1 }), {}),
    'GET /api/skills/sources': () => FAKE_DATA.get[SKILLS + '/sources'].map(source => ({ ...source, skills: catalog().filter(s => s.source === source.id).length })),
    'GET /api/skills/scan/status': () => {
      const status = structuredClone(FAKE_DATA.get[SKILLS + '/scan/status']), n = catalog().length;
      return { ...status, scanned: n, total: n, verdicts: { ...status.verdicts, clean: n } };  // the examples are harmless
    },
    'GET /api/skills/removed': () => state.removed ??= {},
    'POST /api/skills/removed/*/restore': (_, __, id) => {
      if (!(id in (state.removed ??= {}))) refuse(404, 'not in the removed list');
      delete state.removed[id];
      return { ok: true, restored: id };
    },
    'DELETE /api/skills/*': (_, __, id) => {
      const { source, path, risk } = skill(id);
      state.removed[id] = { source, path, verdict: risk, at: now() };
      return { ok: true, removed: id };
    },
    'PUT /api/skills/*': (body, _, id) => editSkill(body, id),
    'GET /api/skills/*': (_, __, id) => id === 'targets' || id === 'sync' ? refuse(404, 'unknown skill') : fullSkill(id),
  };
  const table = Object.entries(routes).map(([route, act]) => [new RegExp(`^${route.replaceAll('/', '\\/').replace('*', '([^/]+)')}$`), act]);

  function handle(method, path, body, query) {
    const open = path.startsWith(SKILLS) || ['/api/status', '/api/brands', '/api/lock', '/api/unlock', '/api/recover'].includes(path);
    if (state.locked && !open) refuse(423, 'locked; enter the master password in the browser');
    for (const [route, act] of table) {
      const hit = `${method} ${path}`.match(route);
      if (hit) return act(body, query, hit[1]);
    }
    if (method === 'GET' && path.startsWith('/api/')) return FAKE_DATA.get[path] ?? refuse(404, 'unknown skill');
    return refuse(400, 'not available in the online demo');
  }

  window.fetch = async (url, options = {}) => {
    const { pathname, searchParams } = new URL(url, location.origin);
    if (!pathname.startsWith('/api/')) return realFetch(url, options);
    let status = 200, answer;
    try {
      answer = handle(options.method || 'GET', pathname, options.body ? JSON.parse(options.body) : {}, Object.fromEntries(searchParams));
    } catch (e) {
      if (!(e instanceof Refused)) throw e;
      [status, answer] = [e.status, { detail: e.message }];
    }
    try { sessionStorage.setItem(KEEP, JSON.stringify(state)); } catch (e) {}
    return new Response(typeof answer === 'string' ? answer : JSON.stringify(answer), { status });
  };
})();
