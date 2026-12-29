# User guide

## What this app is for

Many tools need an API key or a token. People often keep them in chats, notes or config files, where they leak. This app keeps them in one vault on your computer and hands them out through a local API: each script or AI agent gets only what you allow.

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

1. Start the app with `local-agent-hub` (or `./run.sh` from the source code) and open http://127.0.0.1:8766.
2. Open **Add or update a secret**. The section is usually the service, for example `github`. The key is what the value is, for example `token`.
3. Save. Click the section to see its keys, then **Show** or **Copy**.

To change a value, its name or its expiry date, choose **Edit**. You can also save again with the same section and key; the app asks before it replaces the value.

To rename a section, choose **Appearance** in it. Its dates, looks and "ask me first" go along, and tokens keep their access. Scripts that use the old name have to be changed.

With an expiry date, the app reminds you at the top of the page from 14 days before.

**Appearance** also sets the category, colour and icon of a section. **Export .env** downloads the section as a file with readable values.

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

Open **Protection** and set a master password. Write it down first.

The app also makes a **recovery key**. Print it and keep it away from the computer. If you forget the password, choose **Forgot password?** where the app asks for it, and type the key. You set a new password and get a new recovery key, because each one works once. You can make a new key at any time; the earlier one then stops working. Without the password and the key nobody can open the vault.

From then on you enter the password after each start, and scripts need a token:

1. Open **API**. Under **Tokens for tools**, enter a name, choose the sections it may read and how long it works. Tick **May also save values in these sections** only for a tool that has to change them.
2. Copy the token. It is shown only once.
3. Give it to the tool as `SECRETS_TOKEN`.

A token covers everything in its sections, also what you add or bring back there later.

To change what a token may do or how long it works, choose **Edit** beside it. The token itself stays the same, so the tool needs nothing new. Its name cannot change, because the activity log knows it by that name.

The list shows when each token was last used, and its requests on each of the last 14 days. The app reminds you before a token ends, and warns you when a token sends far more requests in a day than ever before: more than 20, and more than three times its busiest earlier day. A whole section counts as one request.

To be asked before a value is handed out, open the section, choose **Appearance** and tick **Ask me before a tool uses this section**. Keep the page open, as the question appears there. You choose whether your answer counts only this time, for 15 minutes, for an hour, or until you lock the vault. An answer that is remembered counts for the whole section, separately for reading and saving. Questions are off for every section until you turn them on.

**Security check**, at the top of the Protection page, shows what is in order and what is missing: a master password, a recovery key, a copy downloaded in the last 30 days, and keys or tokens that end soon.

**Activity** lists the newest events: what was read, changed or refused, and by whom. Filter it by who did it, or by section or key.

## Use secrets in commands

`secret` gives a value to a command and hides it in the output:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
secret run --section github -- ./deploy.sh
secret run --file KEY=server.ssh_key -- sh -c 'ssh -i "$KEY" me@server'
secret exec API_KEY=openai.api_key -- some-interactive-program
secret set github.token < new-token.txt
```

`--section` passes a whole section in one request. The names are made from section and key: `github.token` becomes `GITHUB_TOKEN`. `set` saves a value and needs a token that may save.

`--file` writes the value to a temporary file for tools that expect one. `exec` is for interactive programs and hides nothing.

If you started from the source code, use `.venv/bin/python -m local_agent_hub.cli` instead of `secret`.

## Connect an AI agent

Open **API > For AI agents**, copy the text and paste it into the instructions of your agent, for example `AGENTS.md` or `CLAUDE.md`. It tells the agent where the secrets are and to use them through `secret run`, so that values stay out of its output. Create a token for the agent and start it with that token in `SECRETS_TOKEN`.

For more than this short text, choose **Install as a skill**. It adds the skill `use-my-secrets` to the Skills page, where you pick your tools and choose **Import**. The agent then knows the rules, what each error means, and [recipes](../local_agent_hub/agent_skill/use-my-secrets/references/recipes.md) for git, Docker, SSH and n8n. It can also [move the keys of a project](../local_agent_hub/agent_skill/use-my-secrets/references/move-a-project.md) into the vault. After an update of the app, add the skill again and import it with **Replace existing**.

The agent chooses the command, so it could still send a value somewhere. Give it only the sections it needs, and use "ask me first" for the sensitive ones.

## Keep values out of chats and commits

Text that an AI agent has seen is stored with the chat and was sent to the maker of the agent. Going back in the chat does not undo that. So it is better when the agent never sees a value.

**Claude Code.** Choose **Protection > Keep values out of AI chats > Turn on**, or run `secret guard on`. From the next session on:

- What a command prints and what a file contains is searched for your saved values. The agent sees `[hidden: github.token]` instead. This also works when a command fails.
- Commands that would print values are refused, for example `env`, or a request to the API whose answer goes to the screen. The agent is told to use `secret run`.
- It cannot overwrite a value in a file with the placeholder.

The search happens inside the app, so values do not leave it. **Activity** shows what was kept out. `secret guard status` lists what is not watched: values with fewer than 8 characters, and those that look like a name, an address or ordinary words. Of a longer text, such as a config file, only the parts that look like a key are watched.

The filter adds four hooks to `settings.json` of Claude Code and keeps a copy of the file beside it. `secret guard off` takes them out again. With a master password, start Claude Code with a token in `SECRETS_TOKEN`; the filter then knows the sections of that token. While the vault is locked or the app is not running, nothing is hidden, and Claude Code says so once in a session.

**Commits.** In a git repository, run:

```bash
secret guard repo          # look at every commit from now on
secret guard repo --off    # stop it
```

A commit with a saved value is stopped, and you see the file, the line and the name of the secret. If the repository already has a `pre-commit` hook, add the line `secret guard commit || exit 1` to it. The message of the commit is not looked at.

**Other tools.** `some-program | secret hide` passes text on without the values.

**What it cannot do.** It finds exact values and their usual encodings (JSON, URL, hex, base64), not a value that was cut or changed. It knows only what is saved in the vault. When a tool other than the shell fails and its error message holds a value, Claude Code does not let anybody change that message; you get a warning instead. It prevents accidents and does not stop a program that wants to get around it.

**If a value was shown anyway,** make a new one at the service, save it under the same name and switch the old one off.

## Skills

If you do not need the Skills page, hide it under **Protection > Preferences**.

A skill is a folder with instructions that an AI tool can follow. The app can install skills into Claude Code, Codex, Hermes, OpenCode, Gemini CLI, GitHub Copilot and Cursor. Because the tool acts on those instructions, a bad skill can do harm.

1. Open **Skills**, then **Add skills**. Paste a link to a git repository or to one folder in it, or choose a `.zip`, `.skill` or `SKILL.md` file. Nothing is preset.
2. Check the mark on each skill:

| Mark | Meaning |
|---|---|
| scan clean | No known pattern found. Not a guarantee |
| warnings | Something to read first, for example use of `sudo` |
| blocked by scan | A dangerous pattern, for example downloading code and running it |

3. Open **View details** to read the skill and the findings.
4. Select skills, choose where to install them, then **Import**. Start a new session in your tool.

OpenCode, Gemini CLI, GitHub Copilot and Cursor can also read the folder `~/.agents/skills` that Codex uses. If a skill shows up twice there, install it in one place only.

A blocked skill can only be installed after you tick the box saying that you reviewed the findings. Some useful skills are blocked because they describe attacks or installers, so read before you decide.

**Check for updates** downloads the newest version from your links. Removing a source does not touch skills that are already installed.

**My files** shows the texts your AI tools read about you and your rules, such as `CLAUDE.md`, `AGENTS.md` and Hermes' `SOUL.md`, as readable pages. **Edit** changes a text, **New file** adds one, empty or filled from a file on your computer, **Rename** gives a file of your own another name, and **Delete** removes one. The app writes only to the known places of your tools and to what `AGENT_FILES` names. It keeps the last 20 texts of each file in the `file-backups` folder of `SKILLS_DATA_DIR`; the list of earlier texts in the editor brings back any of them, and **Deleted files** below the list brings back a deleted file. To remove a text for good, delete it in `file-backups` too. Your tools read a change in their next session.

Tools read `CLAUDE.md`, `AGENTS.md` and `SOUL.md` by themselves. Files in a folder of your own are read only when something points to them, for example a skill called `about-me` that says: "Read about-me.md and decisions.md in ~/persona before you write or suggest something for me." `local-agent-hub --demo` shows such a set for a made-up person.

**Uninstall** takes the selected skills out of the tools you ticked. They stay in the list, and each copy goes to `backups` in the skills folder. A folder that is a link to another place is left alone.

**View details** also has two buttons. **Edit** changes the `SKILL.md` of a skill that you wrote, uploaded or collected from a tool; skills from a link cannot be changed here, because the next update would undo it. **Remove from catalog** takes a skill out of the list and leaves installed copies alone. Under **Add skills** you can bring a removed skill back.

**Write a skill** makes a skill from a name, a description and instructions, adds it to the list and selects it. **Import** then puts it into your tools.

**Map** shows the same skills as a mind map, grouped by topic. Open a topic, then a skill, to read what it does and how to start it. Solid boxes are installed in one of your tools. The topic is a guess from the name and the description.

**Sync with my tools** compares the list with the folders of the tools you ticked and shows the differences before it does anything:

- Skills you made or changed in a tool are copied into the list, under **My skills**.
- Tools that hold an older version get the newer one.
- If you changed a skill that came from a link, or both sides changed, both copies stay as they are. To take the version from the list, import it with **Replace existing**.

Every copy is scanned first, replaced copies go to `backups` in the skills folder, and nothing is deleted. A skill is not installed into a tool that does not have it yet; use **Import** for that.

To update a skill that came from a file, add the file again under the same name. The app asks before it replaces the earlier one.

## Start with the computer

The app runs until you close its terminal. To start it whenever you log in, use the way of your system. With a master password you still enter the password after each start. These examples expect an installation with `pipx`.

**macOS:** paste this into a terminal.

```bash
mkdir -p ~/Library/LaunchAgents
cat > ~/Library/LaunchAgents/local-agent-hub.plist <<END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>local-agent-hub</string>
  <key>ProgramArguments</key><array><string>$HOME/.local/bin/local-agent-hub</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict></plist>
END
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local-agent-hub.plist
```

To stop it and turn this off: `launchctl bootout gui/$(id -u)/local-agent-hub`, then delete the file.

**Linux, and WSL with systemd:**

```bash
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/local-agent-hub.service <<'END'
[Unit]
Description=Local Agent Hub

[Service]
ExecStart=%h/.local/bin/local-agent-hub
Restart=on-failure

[Install]
WantedBy=default.target
END
systemctl --user enable --now local-agent-hub
```

To stop it and turn this off: `systemctl --user disable --now local-agent-hub`. On WSL the app runs only while WSL itself runs.

**Docker:** change `restart: "no"` to `restart: unless-stopped` in `docker-compose.yml` and start it with `docker compose up --build --detach`. On Windows, also let Docker Desktop start when you sign in.

Settings such as `PORT` go into the same place: `Environment=PORT=8800` under `[Service]`, or an `EnvironmentVariables` entry in the macOS file. After an update, restart the app: `launchctl kickstart -k gui/$(id -u)/local-agent-hub` or `systemctl --user restart local-agent-hub`.

## Settings

Set these as environment variables before you start the app.

| Name | Default | Meaning |
|---|---|---|
| `SECRETS_DIR` | `~/.secrets` | Folder of the vault |
| `PORT` | `8766` | Port |
| `SECRETS_HOST` | `127.0.0.1` | Address to listen on. Leave it unless you know why |
| `ALLOWED_HOSTS` | empty | Extra host names to accept, separated by commas |
| `SECRETS_BACKUPS` | `20` | Previous versions to keep; `0` turns backups off |
| `SKILLS_TOOLS` | all | Tools to offer on the Skills page, for example `claude,codex` |
| `SKILLS_CLAUDE_DIR`, `SKILLS_CODEX_DIR`, `SKILLS_HERMES_DIR` and so on | the usual folder of each tool | Where to install its skills. Codex: `~/.codex/skills` if it exists, otherwise `~/.agents/skills` |
| `AGENT_FILES` | empty | More texts for **My files**: `About me=/folder:Rules=/home/me/CLAUDE.md`. A folder adds its `.md` files. Separate with `;` on Windows |
| `SKILLS_DATA_DIR` | `~/.secrets/skills`, or `data` in the source folder if it exists | Skills you added |

For `secret`: `SECRETS_TOKEN`, and `SECRETS_URL` if the app uses another address.

**Preferences** on the Protection page set how long an approval lasts, when copied and shown values disappear, how early you are reminded, how many earlier versions are kept, and whether the Skills page is shown.

## The API

Scripts can use the app directly: [API](API.md). To check a secret, open **API > Examples** and choose **Try it**. The app asks for the value and tells you whether it came, without showing it.

## Backups

Before every change to a secret the app saves the previous version in `~/.secrets/backups`. The newest 20 are kept. With a master password they are encrypted too.

- **Go back:** open **Protection > Backups**. Each version shows which names differ from now. Choose **Restore**, then all secrets or only one of them, for example one that you deleted. The secrets of now are kept as a backup, so you can bring them back. These versions hold secrets only: a secret that comes back has no expiry date and no look of its own until you set them again.
- **Second place:** these backups are on the same disk as the vault. Choose **Download a copy** now and then and keep the file elsewhere, for example on a USB drive. Set a master password first, so the copy is encrypted. The app shows when you last did this and reminds you after 30 days, but it cannot know whether you still have the file.
- **Use a downloaded copy:** open **Protection > Backups > Use a downloaded copy** and choose the file. This also works in a fresh installation on another computer. An encrypted copy opens with the password or the recovery key that was valid when you downloaded it. Secrets come from the copy, and from an encrypted one their dates and looks too; your password, tokens and preferences stay as they are.

To remove a deleted secret completely, also delete the backups that contain it.

## Move to another computer

Copy the `~/.secrets` folder over a safe connection, for example `scp`, into the same place on the new computer. Then run `chmod -R go= ~/.secrets`.

## Update the app

Stop the app, then run `pipx reinstall local-agent-hub`, or `git pull` and `./run.sh`. If it starts with the computer, restart it as described there. Your secrets are stored outside the app and are not touched.

## Common questions

**The page does not open.** Check that the app is still running in its terminal, or see "Start with the computer". If it says the address is in use, start with another port: `PORT=8800 local-agent-hub`.

**I get "unknown host name".** Open the app as `127.0.0.1` or `localhost`. If you use another local name on purpose, add it to `ALLOWED_HOSTS`.

**My script stopped working after I set a password.** It needs a token now. See "Protect the vault".

**The clipboard still holds the value after 30 seconds.** Browsers let a page change the clipboard only while its window is in front. It is cleared when you come back to the page. A clipboard manager may keep its own copy.

**My comments in `secrets.md` are gone.** The app rewrites the file when it saves and keeps only sections, keys and values. The previous version is in `backups`.

**I forgot the master password.** Use your recovery key: choose **Forgot password?** where the app asks for the password. Without a key the vault cannot be opened. You can only start again: move `~/.secrets` away and add your secrets anew.

## Remove the app

If it starts with the computer, turn that off first. Then run `pipx uninstall local-agent-hub`, or delete the app folder. Your secrets stay in `~/.secrets` until you delete that folder too. Imported skills stay in the folders of your tools, for example `~/.claude/skills`.
