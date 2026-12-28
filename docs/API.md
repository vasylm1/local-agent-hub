# API

The app answers on `http://127.0.0.1:8766`. The complete description for tools, with all fields, is at `/openapi.json`.

## Access

| Vault | What a script needs |
|---|---|
| No master password | Nothing. Every program under your account has full access |
| Master password set | A token from the **Protection** page, sent as `Authorization: Bearer swt_...` |

A token can only read: `GET /api/sections` and `GET /api/secret`. Everything else needs the browser session you get by entering the password.

Open to every program on this computer, also while the vault is locked: `GET /api/status`, `GET /api/brands`, `POST /api/lock`, and reading the skills catalog (`GET /api/skills` and below). None of them returns anything from the vault.

## Read

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" http://127.0.0.1:8766/api/sections
# {"github": ["token", "webhook_secret"]}

curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
# {"value": "..."}
```

If the section is marked "ask me first", the second call waits up to 60 seconds for your answer.

## Change

```bash
curl -s -X POST http://127.0.0.1:8766/api/secret -H "Content-Type: application/json" \
  -d '{"section": "github", "key": "token", "value": "..."}'
```

| Request | Purpose |
|---|---|
| `GET /api/status` | Version, and whether the vault is protected or locked. Always open |
| `POST /api/secret` | Add or change one value |
| `DELETE /api/secret?section=&key=` | Delete one value |
| `DELETE /api/section?section=` | Delete a section |
| `GET /api/meta`, `PUT /api/meta/key`, `PUT /api/meta/section`, `PUT /api/meta/prefs` | Expiry dates, appearance, "ask me first" and preferences |
| `POST /api/import/preview`, `POST /api/import` | Import a file |
| `GET /api/export?section=` | One section as `.env` |
| `GET /api/backups`, `POST /api/backups/{id}/restore` | Earlier versions |
| `GET /api/backup` | The vault file |
| `GET /api/log` | Activity |
| `POST /api/lock` | Lock the vault and end all sessions |
| `POST /api/skills/sources` | Add skills from a link: `{"url": "..."}` |
| `POST /api/skills/upload` | Add skills from a file: `filename`, `data` as base64, and `replace` to overwrite an earlier upload with the same name |

## Answers that are not 200

| Code | Meaning |
|---|---|
| 400, 422 | Something in the request is not valid; `detail` says what |
| 401 | A token or session is missing or wrong |
| 403 | The token may not read this section, you refused, or the request came from another website |
| 404 | No such section, key, version or skill |
| 409 | Not possible right now: this needs a master password first, or it exists already |
| 413 | The file is too large |
| 423 | The vault is locked; enter the password in the browser |
