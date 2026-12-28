/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Answers the app's requests inside the page, so the online demo needs no server.
   Changes live in this browser tab only. FAKE_DATA comes from build.py. */
(function () {
  const realFetch = window.fetch.bind(window);
  const KEEP = 'demo-state', CHOICES = ['category', 'hue', 'icon'];
  let state;
  try { state = JSON.parse(sessionStorage.getItem(KEEP)); } catch (e) {}
  state ??= { ...structuredClone(FAKE_DATA.state), tokens: [], log: [], backups: FAKE_DATA.state.backups, password: '', locked: false, installed: {} };

  const save = () => { try { sessionStorage.setItem(KEEP, JSON.stringify(state)); } catch (e) {} };
  const answer = (body, status = 200) => new Response(typeof body === 'string' ? body : JSON.stringify(body), { status });
  const refuse = (status, detail) => answer({ detail }, status);
  const log = (what, ref = '') => state.log.unshift({ at: new Date().toISOString(), who: 'browser', what, ref });
  const ok = () => answer({ ok: true });
  const readEnv = (item) => {
    const text = new TextDecoder().decode(Uint8Array.from(atob(item.data), c => c.charCodeAt(0)));
    const found = [...text.matchAll(/^\s*(?:export\s+)?(\w+)\s*=\s*(.*?)\s*$/gm)].map(m => [m[1], m[2].replace(/^(["'])(.*)\1$/, '$2')]);
    return { section: item.filename.replace(/\.env$/, '').replace(/\./g, '-') || 'imported', found };
  };

  const routes = {
    'GET /api/status': () => answer({ version: 'demo', protected: !!state.password, locked: state.locked, session: !state.locked, plain_copies: [] }),
    'GET /api/brands': () => answer([]),
    'GET /api/sections': () => answer(Object.fromEntries(Object.entries(state.secrets).map(([s, kv]) => [s, Object.keys(kv)]))),
    'GET /api/meta': () => answer(state.meta),
    'GET /api/secret': (_, q) => { log('read', `${q.section}.${q.key}`); return answer({ value: state.secrets[q.section][q.key] }); },
    'POST /api/secret': (b) => {
      if (!b.section || /[.\n]/.test(b.section)) return refuse(400, 'section names');
      if (!b.key || /[:\n]|^#/.test(b.key)) return refuse(400, 'key names');
      (state.secrets[b.section] ??= {})[b.key] = b.value; log('saved', `${b.section}.${b.key}`); return ok();
    },
    'DELETE /api/secret': (_, q) => {
      delete state.secrets[q.section][q.key];
      if (!Object.keys(state.secrets[q.section]).length) delete state.secrets[q.section];
      log('deleted', `${q.section}.${q.key}`); return ok();
    },
    'DELETE /api/section': (_, q) => { delete state.secrets[q.section]; log('deleted', q.section); return ok(); },
    'PUT /api/meta/key': (b) => {
      const dates = state.meta.expires[b.section] ??= {};
      if (b.expires) dates[b.key] = b.expires; else delete dates[b.key];
      return ok();
    },
    'PUT /api/meta/section': (b) => {
      const look = state.meta.style[b.section] ??= {};
      for (const k of CHOICES) if (b[k]) look[k] = b[k]; else if (b[k] === '') delete look[k];
      if ('ask' in b) {
        state.meta.ask = state.meta.ask.filter(s => s !== b.section).concat(b.ask ? [b.section] : []);
        log(b.ask ? 'ask on' : 'ask off', b.section);
      }
      return ok();
    },
    'PUT /api/meta/prefs': (b) => { Object.assign(state.meta.prefs, b); return ok(); },
    'GET /api/backups': () => answer(state.backups.map(({ secrets, ...b }) => {
      const flat = (all) => Object.fromEntries(Object.entries(all).flatMap(([s, kv]) => Object.entries(kv).map(([k, v]) => [`${s}.${k}`, v])));
      const now = flat(state.secrets), then = flat(secrets);
      return { ...b, keys: Object.keys(then).length, differs: [...new Set([...Object.keys(now), ...Object.keys(then)])].filter(r => now[r] !== then[r]).sort() };
    })),
    'GET /api/backup': () => { log('exported'); return answer(state.password ? 'the online demo does not encrypt anything' : state.secrets); },
    'POST /api/import/preview': (b) => {
      const { section, found } = readEnv(b);
      if (!found.length) return refuse(400, 'the online demo reads .env files only');
      return answer(found.map(([key]) => ({ section, key, exists: key in (state.secrets[section] || {}) })));
    },
    'POST /api/import': (b) => {
      const { section, found } = readEnv(b), count = { added: 0, replaced: 0, skipped: 0 }, have = state.secrets[section] ??= {};
      for (const [key, value] of found) {
        const what = !(key in have) ? 'added' : b.replace ? 'replaced' : 'skipped';
        count[what]++;
        if (what !== 'skipped') have[key] = value;
      }
      log('imported', section); return answer(count);
    },
    'GET /api/export': (_, q) => {
      log('exported', q.section);
      return answer(Object.entries(state.secrets[q.section]).map(([k, v]) => `${k.toUpperCase().replace(/\W/g, '_')}=${JSON.stringify(v)}\n`).join(''));
    },
    'POST /api/protection': (b) => {
      if (state.password && b.current !== state.password) return refuse(403, 'wrong password');
      state.password = b.password; log('password set'); return ok();
    },
    'DELETE /api/protection': (b) => {
      if (b.password !== state.password) return refuse(403, 'wrong password');
      Object.assign(state, { password: '', tokens: [] }); state.meta.ask = []; log('password removed'); return ok();
    },
    'POST /api/lock': () => { state.locked = true; log('locked'); return ok(); },
    'GET /api/tokens': () => answer(state.tokens),
    'POST /api/tokens': (b) => {
      const id = Math.random().toString(36).slice(2);
      state.tokens.push({ id, name: b.name, sections: b.sections, created: new Date().toISOString().slice(0, 10) });
      log('token created', b.name); return answer({ id, token: 'swt_example_' + id });
    },
    'GET /api/approvals': () => answer([]),
    'GET /api/log': () => answer(state.log),
    'GET /api/skills/targets': () => {
      const targets = structuredClone(FAKE_DATA.get['/api/skills/targets']);
      for (const [name, target] of Object.entries(targets)) target.installed = state.installed[name] || [];
      return answer(targets);
    },
    'POST /api/skills/import': (b) => {
      const risk = Object.fromEntries(FAKE_DATA.get['/api/skills'].skills.map(s => [s.id, s.risk]));
      return answer({ results: b.ids.map(id => {
        if (risk[id] === 'block' && !b.allow_blocked.includes(id)) return { id, status: 'blocked', targets: {} };
        for (const target of b.targets) state.installed[target] = [...new Set([...(state.installed[target] || []), id])];
        return { id, status: 'ok', verdict: risk[id], targets: Object.fromEntries(b.targets.map(target => [target, { status: 'installed' }])) };
      }) });
    },
  };

  window.fetch = async (url, options = {}) => {
    const at = new URL(url, location.origin);
    if (!at.pathname.startsWith('/api/')) return realFetch(url, options);
    const method = options.method || 'GET', body = options.body ? JSON.parse(options.body) : {}, query = Object.fromEntries(at.searchParams);
    if (method === 'POST' && at.pathname === '/api/unlock') {
      if (body.password !== state.password) return refuse(403, 'wrong password');
      state.locked = false; log('unlocked'); save(); return ok();
    }
    const open = at.pathname.startsWith('/api/skills') || ['/api/status', '/api/brands'].includes(at.pathname);
    if (state.locked && !open) return refuse(423, 'locked');
    const [, base, id] = at.pathname.match(/^(\/api\/tokens)\/(.+)$/) || [];
    const [, restore] = at.pathname.match(/^\/api\/backups\/(.+)\/restore$/) || [];
    let result;
    if (base && method === 'DELETE') { state.tokens = state.tokens.filter(x => x.id !== id); log('token deleted'); result = ok(); }
    else if (restore) {
      const old = state.backups.find(b => b.id === restore).secrets;
      const now = new Date().toISOString();
      state.backups.unshift({ id: 'demo-' + now, at: now, secrets: state.secrets });
      state.secrets = structuredClone(old); log('restored', restore); result = ok();
    } else if (routes[`${method} ${at.pathname}`]) result = routes[`${method} ${at.pathname}`](body, query);
    else if (method === 'GET' && at.pathname in FAKE_DATA.get) result = answer(FAKE_DATA.get[at.pathname]);
    else result = refuse(400, 'not available in the online demo');
    save();
    return result;
  };
})();
