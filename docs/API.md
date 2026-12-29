# API

The **API** page of the app has ready examples for your own secrets, and a text for the instructions of an AI agent.

The app answers on `http://127.0.0.1:8766`. The complete description for tools, with all fields, is at `/openapi.json`.

## Access

| Vault | What a script needs |
|---|---|
| No master password | Nothing. Every program under your account has full access |
| Master password set | A token from the **API** page, sent as `Authorization: Bearer swt_...` |

A token can read (`GET /api/sections`, `GET /api/secret`, `GET /api/section`) in the sections you chose. If you allowed it to save, it can also use `POST /api/secret` there. It can also have its values taken out of a text with `POST /api/hide`. After its end date it stops working. Everything else needs the browser session you get by entering the password.

Open to every program on this computer, also while the vault is locked: `GET /api/status`, `GET /api/brands`, `POST /api/lock`, `POST /api/unlock` and `POST /api/recover` (with the password or the recovery key), and reading the skills catalog (`GET /api/skills` and below). None of them returns a secret from the vault.

## Read

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" http://127.0.0.1:8766/api/sections
# {"github": ["token", "webhook_secret"]}

curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
# {"value": "..."}

curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/section?section=github"
# {"token": "...", "webhook_secret": "..."}
```

If the section is marked "ask me first", a request for its values waits up to 60 seconds for your answer. A whole section is one question. If you choose to have your answer remembered, it counts for the whole section, separately for reading and saving.

## Change

```bash
curl -s -X POST http://127.0.0.1:8766/api/secret -H "Content-Type: application/json" \
  -H "Authorization: Bearer $SECRETS_TOKEN" \
  -d '{"section": "github", "key": "token", "value": "..."}'
```

| Request | Purpose |
|---|---|
| `GET /api/status` | Version, and whether the vault is protected or locked. Always open |
| `POST /api/secret` | Add or change one value |
| `POST /api/secret/rename` | Rename a key: `section`, `key`, `name` |
| `POST /api/section/rename` | Rename a section: `section`, `name`. Dates, looks, "ask me first" and the rights of tokens go along |
| `DELETE /api/secret?section=&key=` | Delete one value |
| `POST /api/hide` | `texts` (a list): the same texts with `[hidden: section.key]` in the place of saved values, and the names `found`. A token may use it for its own sections |
| `GET /api/guard`, `PUT /api/guard` | The filter for Claude Code: `on`, `found` (is Claude Code there), and the names `watched` and `skipped`; switch it with `on`. A token may read it |
| `DELETE /api/section?section=` | Delete a section |
| `GET /api/meta`, `PUT /api/meta/key`, `PUT /api/meta/section`, `PUT /api/meta/prefs` | Expiry dates, appearance, "ask me first" and preferences |
| `POST /api/import/preview`, `POST /api/import` | Import a file |
| `POST /api/tokens` | Create a token: `name`, `sections` (`["*"]` for all), and if you like `expires` (last day, `YYYY-MM-DD`) and `write` |
| `PUT /api/tokens/{id}` | Change a token: `sections`, `expires` and `write`, all three as they should be. The token itself and its name stay |
| `GET /api/tokens`, `DELETE /api/tokens/{id}` | Tokens with their last use, `unusual` and `days` (requests on each of the last 14 days, today last); delete one |
| `POST /api/recovery` | Make a recovery key: `password` |
| `POST /api/recover` | Set a new password with it: `recovery`, `password` |
| `GET /api/export?section=` | One section as `.env` |
| `GET /api/backups`, `POST /api/backups/{id}/restore` | Earlier versions; bring one back. `differs` lists the names that differ from now, `holds` those of them that the version has |
| `POST /api/backups/{id}/secret` | Bring back one secret: `section`, `key` |
| `POST /api/backup/restore` | Use a downloaded copy: `filename`, `data` as base64, and for an encrypted one `password`, which can also be the recovery key |
| `GET /api/storage` | Folder of the earlier versions, their number and size in bytes, and when the vault file was last downloaded |
| `GET /api/backup` | The vault file |
| `GET /api/log` | Activity |
| `POST /api/lock` | Lock the vault and end all sessions |
| `POST /api/skills/import` | Install skills: `ids`, `targets` such as `["claude"]`, and `replace` for a copy that exists |
| `POST /api/skills/uninstall` | Take skills out of tools: `ids`, `targets`. Each result is `uninstalled`, `missing`, `link`, `unknown` or `error` |
| `PUT /api/skills/{id}` | Change a skill whose `editable` is true: `text` of its `SKILL.md` and `version` from `GET /api/skills/{id}` |
| `DELETE /api/skills/{id}` | Take a skill out of the catalog. Installed copies stay |
| `GET /api/skills/removed`, `POST /api/skills/removed/{id}/restore` | Skills taken out of the catalog; bring one back |
| `POST /api/skills/own` | Add the skill that comes with the app, or update it in the list |
| `POST /api/skills/sources` | Add skills from a link: `{"url": "..."}` |
| `GET /api/skills/sync` | What differs between the catalog and your tools, without changing anything. `targets=claude,codex` picks the tools |
| `POST /api/skills/sync` | Bring both in step: `{"targets": ["claude"]}`. Each result is `collected`, `updated`, `same`, `left`, `blocked`, `invalid`, `name-conflict` or `error` |
| `GET /api/agent-files` | The texts your AI tools read about you (`CLAUDE.md`, `AGENTS.md`, `SOUL.md` and what `AGENT_FILES` names). Needs a session; a token cannot read them. `places` lists where a new file can go |
| `PUT /api/agent-files` | Change one: `{"path": "...", "text": "...", "version": "..."}` with `path` and `version` from the list. 409 when the file changed since. Needs a session |
| `POST /api/agent-files` | Add one: `{"place": "...", "name": "about-me.md", "text": "..."}` with `place` from the list. Never replaces a file. Needs a session |
| `POST /api/skills/upload` | Add skills from a file: `filename`, `data` as base64, and `replace` to overwrite an earlier upload with the same name |

## Answers that are not 200

| Code | Meaning |
|---|---|
| 400, 422 | Something in the request is not valid; `detail` says what |
| 401 | A token or session is missing, wrong or no longer valid |
| 403 | The token may not use this section, may only read or may not do this at all, you refused, or the request came from another website |
| 404 | No such section, key, version or skill |
| 409 | Not possible right now: this needs a master password first, or the name exists already |
| 413 | The file is too large |
| 423 | The vault is locked; enter the password in the browser |
| 507 | The files cannot be read or saved, for example because the disk is full |
