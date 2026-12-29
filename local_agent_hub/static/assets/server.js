/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* The only way the pages talk to the server. A call returns the data, or throws an
   error whose text can be shown as it is. When the vault is locked or the session
   has ended, it asks for the password once and then repeats the call. */
const server = (() => {
  /* The server answers in English; the rules people meet most have translations. */
  const REASONS = [
    ['section names', 'err_section'], ['key names', 'err_key'], ['wrong password', 'wrong_password'],
    ['wrong recovery key', 'wrong_recovery'],
    ['a key with this name', 'err_key_twice'], ['a section with this name', 'err_section_twice'],
    ['the copy is encrypted', 'err_copy_password'], ['the file is not a copy', 'err_copy'], ['SKILL.md needs a name', 'err_skill_header'],
    ['another token', 'err_token_name'], ['use a link', 'err_link'], ['this link was', 'err_link_twice'], ['no skills found', 'err_no_skills'],
    ['an upload with this name', 'err_skill_twice'], ['the file was changed', 'err_file_changed'], ['a file with this name', 'err_file_twice'],
    ['a file name', 'err_file_name'], ['the text is empty', 'err_text_empty'],
    ['the secret command', 'err_no_command'], ['Claude Code was not', 'guard_none'], ['the settings of Claude', 'err_claude_settings'],
    ['the file is not a readable .zip', 'err_archive'], ['the archive', 'err_archive'],
  ];
  let unlock = async () => false;

  async function answer(method, path, body) {
    const options = { method };
    if (body !== undefined) Object.assign(options, { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    return fetch(path, options);
  }
  async function checked(res) {
    if (res.ok) return res;
    const { detail } = await res.json().catch(() => ({}));
    const known = typeof detail === 'string' && REASONS.find(([start]) => detail.startsWith(start));
    const error = new Error(known ? t(known[1]) : typeof detail === 'string' ? detail : res.statusText || String(res.status));
    error.status = res.status;
    throw error;
  }
  async function patient(method, path, body) {
    const res = await answer(method, path, body);
    return checked((res.status === 401 || res.status === 423) && await unlock() ? await answer(method, path, body) : res);
  }
  const url = (path, query) => query ? `${path}?${new URLSearchParams(query)}` : path;

  return {
    get: async (path, query) => (await patient('GET', url(path, query))).json(),
    post: async (path, body = {}) => (await patient('POST', path, body)).json(),
    put: async (path, body) => (await patient('PUT', path, body)).json(),
    remove: async (path, query, body) => (await patient('DELETE', url(path, query), body)).json(),
    /* The same without asking for the password, for what runs by itself. */
    quietly: async (method, path, body) => (await checked(await answer(method, path, body))).json(),
    async download(path, query, name) {
      const link = document.createElement('a');
      link.href = URL.createObjectURL(await (await patient('GET', url(path, query))).blob());
      link.download = name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    },
    /* ask() shows the password question; it resolves to true when the vault is open again. */
    whenLocked(ask) {
      let asking = null;
      unlock = () => asking ??= ask().finally(() => { asking = null; });
    },
  };
})();
