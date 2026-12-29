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

  const texts = () => state.texts ??= structuredClone(FAKE_DATA.get['/api/agent-files']);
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

  /* The examples cannot be edited in a tool, so both sides are always equal. */
  function sync(targets, more) {
    const known = FAKE_DATA.get[SKILLS + '/targets'];
    if (!targets.length || targets.some(x => !(x in known))) refuse(400, 'targets must be a non-empty list of: ' + Object.keys(known).join(', '));
    return { items: targets.flatMap(tool => [...state.installed[tool] ?? []].sort().map(id => ({ id, tool, state: 'same', ...more }))) };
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
      if (!section || /[.\r\n]/.test(section)) refuse(400, "section names can't contain '.' or line breaks");
      if (!key || /[:\r\n]|^#/.test(key)) refuse(400, "key names can't contain ':' or line breaks, or start with '#'");
      return change('saved', `${section}.${key}`, (secrets) => { (secrets[section] ??= {})[key] = value; });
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

    'GET /api/backups': () => state.backups.map(({ id, at, secrets }) => {
      const flat = (all) => Object.fromEntries(Object.entries(all).flatMap(([s, kv]) => Object.entries(kv).map(([k, v]) => [`${s}.${k}`, v])));
      const current = flat(state.secrets), then = flat(secrets);
      return { id, at, keys: Object.keys(then).length, differs: [...new Set([...Object.keys(current), ...Object.keys(then)])].filter(r => current[r] !== then[r]).sort() };
    }),
    'POST /api/backups/*/restore': (_, __, id) => {
      const old = state.backups.find(b => b.id === id) || missing();
      return change('restored', id, () => { state.secrets = structuredClone(old.secrets); }, true);
    },
    'GET /api/storage': () => ({ folder: '~/.secrets/backups', versions: state.backups.length, downloaded: state.downloaded ?? null,
      size: state.backups.reduce((sum, b) => sum + JSON.stringify(b.secrets).length, 0) }),
    'GET /api/backup': () => { log('exported'); state.downloaded = now(); return state.password ? 'the online demo does not encrypt anything' : JSON.stringify(state.secrets, null, 2); },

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
    'DELETE /api/tokens/*': (_, __, id) => {
      const name = state.tokens.find(x => x.id === id)?.name || '';
      state.tokens = state.tokens.filter(x => x.id !== id); log('token deleted', name); return done;
    },

    'GET /api/agent-files': () => texts(),
    'PUT /api/agent-files': ({ path, text, version }) => {
      longText(text);
      const file = texts().files.find(f => f.path === path) || refuse(404, 'unknown file');
      if (file.version !== version) refuse(409, 'the file was changed by somebody else in the meantime');
      if (file.text !== text) Object.assign(file, { previous: file.text, text, size: text.length, changed: new Date().toISOString(), version: digits(16) });
      return done;
    },
    'POST /api/agent-files': ({ place, name = '', text }) => {
      longText(text);
      const { files, places } = texts(), at = places.findIndex(p => p.place === place), chosen = places[at] || refuse(404, 'unknown place');
      if (!chosen.name && !/^[^\\/:*?"<>|\x00-\x1f.][^\\/:*?"<>|\x00-\x1f]{0,79}\.md$/i.test(name)) refuse(400, 'a file name ends with .md and has no / in it');
      const path = chosen.name ? place : `${place}/${name}`;
      if (files.some(f => f.path === path)) refuse(409, 'a file with this name already exists');
      const order = ['About me', 'Claude Code', 'Codex', 'Hermes'], near = files.findLastIndex(f => order.indexOf(f.group) <= order.indexOf(chosen.group));
      files.splice(near + 1, 0, { group: chosen.group, name: path.split('/').pop(), path, size: text.length, changed: new Date().toISOString(), text, version: digits(16), previous: null });
      if (chosen.name) places.splice(at, 1);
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
    'POST /api/skills/sync': ({ targets = ['claude', 'codex'] }) => sync(targets, { result: 'same' }),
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
