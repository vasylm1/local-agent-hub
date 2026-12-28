# User guide

## What this app is for

Many tools need an API key or a token. People often keep them in chats, notes or config files, where they leak. This app keeps them in one vault on your computer, shows them only when you ask, and gives your scripts and AI tools only what you allow.

It is made for one person on one computer. For a team, or for passwords you need on your phone, use a password manager.

```mermaid
flowchart LR
  you[You in the browser] --> app[App on 127.0.0.1]
  tools[Your scripts and AI tools] -- token --> app
  app -. asks first .-> you
  app --> file[(encrypted vault)]
  app --> backups[(backups)]
  other[Other websites] -. refused .-> app
```

## First steps

1. Start the app with `secrets-webui` (or `./run.sh` from the source code) and open http://127.0.0.1:8766.
2. Open **Add or update a secret**. The section is usually the service, for example `github`. The key is what the value is, for example `token`.
3. Save. Click the section to see its keys, then **Show** or **Copy**.

To change a value, choose **Edit**, or save again with the same section and key.

To set an expiry date, choose **Edit** and fill in the date. The app reminds you at the top of the page from 14 days before.

**Appearance** in an open section sets its category, colour and icon. **Export .env** downloads the section as a file with readable values.

## Import

Open **Import from a file**. You see the names it found before anything is saved, and existing values stay unless you choose to overwrite them.

| From | File |
|---|---|
| Any project | `.env` |
| Bitwarden | Export as `.json` (not encrypted) or `.csv` |
| 1Password | Export as `.1pux` or `.csv` |

Attachments, passkeys and older passwords in the export are not imported. If an entry holds two values with the same name, the second one is saved as, for example, `password 2`.

Delete the export afterwards. Anyone who has the file can read it.

## Protect the vault

Open **Protection** and set a master password. Write it down first: nobody can recover it.

From then on you enter the password after each start, and scripts need a token:

1. Under **Tokens for tools**, enter a name and choose the sections it may read.
2. Copy the token. It is shown only once.
3. Give it to the tool as `SECRETS_TOKEN`.

To be asked before a value is handed out, open the section, choose **Appearance** and tick **Ask me before a tool reads this section**. Keep the page open, as the question appears there. You choose whether your answer counts only this time, for 15 minutes, for an hour, or until you lock the vault. Questions are off for every section until you turn them on.

**Activity** lists the newest events: what was read, changed or refused, and by whom.

## Use secrets in commands

`secret` gives a value to a command and hides it in the output:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
secret run --file KEY=server.ssh_key -- sh -c 'ssh -i "$KEY" me@server'
secret exec API_KEY=openai.api_key -- some-interactive-program
```

`--file` writes the value to a temporary file for tools that expect one. `exec` is for interactive programs and hides nothing.

If you started from the source code, use `.venv/bin/python -m secrets_webui.cli` instead of `secret`.

## Connect an AI tool

`secrets-webui-mcp` is an MCP server. It offers two tools: list the names, and run a command with secrets. The AI tool never receives a value, and values are hidden in what the command prints.

Claude Code:

```bash
claude mcp add secrets -e SECRETS_TOKEN=swt_... -- secrets-webui-mcp
```

Codex, in `~/.codex/config.toml`:

```toml
[mcp_servers.secrets]
command = "secrets-webui-mcp"
env = { SECRETS_TOKEN = "swt_..." }
```

The AI tool chooses the command, so it could still send a value somewhere. Give it only the sections it needs.

## Skills

A skill is a folder with instructions that Claude Code or Codex can follow. Because the tool acts on those instructions, a bad skill can do harm.

1. Open **Skills**, then **Add skills**. Paste a link to a git repository or to one folder in it, or choose a `.zip`, `.skill` or `SKILL.md` file. Nothing is preset.
2. Check the mark on each skill:

| Mark | Meaning |
|---|---|
| scan clean | No known pattern found. Not a guarantee |
| warnings | Something to read first, for example use of `sudo` |
| blocked by scan | A dangerous pattern, for example downloading code and running it |

3. Open **View details** to read the skill and the findings.
4. Select skills, choose where to install them, then **Import**. Start a new session in your tool.

A blocked skill can only be installed after you tick the box saying that you reviewed the findings. Some useful skills are blocked because they describe attacks or installers, so read before you decide.

**Check for updates** downloads the newest version from your links. Removing a source does not touch skills that are already installed.

To update a skill that came from a file, add the file again under the same name. The app asks before it replaces the earlier one.

To bring back a skill that you removed from the catalog, run this with its name:

```bash
curl -X POST http://127.0.0.1:8766/api/skills/removed/SKILL_NAME/restore
```

With a master password only the page can do this, so remove the password first or delete the name from `removed.json` in the skills folder and restart the app.

## Settings

Set these as environment variables before you start the app.

| Name | Default | Meaning |
|---|---|---|
| `SECRETS_DIR` | `~/.secrets` | Folder of the vault |
| `PORT` | `8766` | Port |
| `SECRETS_HOST` | `127.0.0.1` | Address to listen on. Leave it unless you know why |
| `ALLOWED_HOSTS` | empty | Extra host names to accept, separated by commas |
| `SECRETS_BACKUPS` | `20` | Previous versions to keep; `0` turns backups off |
| `SKILLS_DATA_DIR` | `~/.secrets/skills`, or `data` in the source folder if it exists | Skills you added |

For `secret` and `secrets-webui-mcp`: `SECRETS_TOKEN`, and `SECRETS_URL` if the app uses another address.

**Preferences** on the Protection page set how long an approval lasts, when copied and shown values disappear, how early you are reminded, and how many earlier versions are kept.

## The API

Scripts can use the app directly: [API](API.md).

## Backups

Before every change to a secret the app saves the previous version in `~/.secrets/backups`. The newest 20 are kept. With a master password they are encrypted too.

- **Go back:** open **Protection > Backups**. Each version shows which names differ from now. Choose **Restore**. The current version is kept as a backup, so you can undo it.
- **Second place:** these backups are on the same disk as the vault. Choose **Download a copy** now and then and keep the file elsewhere, for example on a USB drive. Set a master password first, so the copy is encrypted.
- **Use a downloaded copy:** stop the app, save the file as `~/.secrets/secrets.enc` (or `secrets.md` if it was not encrypted) and start the app. An encrypted copy opens with the password that was set when you downloaded it.

To remove a deleted secret completely, also delete the backups that contain it.

## Move to another computer

Copy the `~/.secrets` folder over a safe connection, for example `scp`, into the same place on the new computer. Then run `chmod -R go= ~/.secrets`.

## Update the app

Stop the app, then run `pipx reinstall secrets-webui`, or `git pull` and `./run.sh`. Your secrets are stored outside the app and are not touched.

## Common questions

**The page does not open.** Check that the app is still running in its terminal. If it says the address is in use, start with another port: `PORT=8800 secrets-webui`.

**I get "unknown host name".** Open the app as `127.0.0.1` or `localhost`. If you use another local name on purpose, add it to `ALLOWED_HOSTS`.

**My script stopped working after I set a password.** It needs a token now. See "Protect the vault".

**The clipboard still holds the value after 30 seconds.** Browsers let a page change the clipboard only while its window is in front. It is cleared when you come back to the page. A clipboard manager may keep its own copy.

**My comments in `secrets.md` are gone.** The app rewrites the file when it saves and keeps only sections, keys and values. The previous version is in `backups`.

**I forgot the master password.** The vault cannot be opened. You can only start again: move `~/.secrets` away and add your secrets anew.

## Remove the app

Run `pipx uninstall secrets-webui`, or delete the app folder. Your secrets stay in `~/.secrets` until you delete that folder too. Imported skills stay in `~/.claude/skills` and `~/.codex/skills`.
