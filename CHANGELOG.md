# Changelog

## 2.4.1

- When the filter for chats is stopped by force, a command waits at most 9 seconds for it. On a Mac it could be half a minute.

## 2.4.0

- **Keep values out of AI chats:** a switch on the Protection page, or `secret guard on`. Claude Code then sees the name of a secret in the place of its value, in the output of commands, also failed ones, and in files. Commands that would print values are refused.
- **Check commits:** `secret guard repo` stops a commit that contains a saved value and names the file and the line.
- `secret hide` passes text on without saved values, for scripts and other tools.
- The activity log shows what was kept out of a chat.
- API: `POST /api/hide`, `GET /api/guard` and `PUT /api/guard` are new. A token can use the first two for its own sections.

## 2.3.0

- **Rename** a key under **Edit** and a section under **Appearance**. Dates, looks, "ask me first" and the access of tokens go along.
- **Bring back one secret** from an earlier version, without restoring everything else.
- **Use a downloaded copy** on the Protection page. It also works on a new computer, with the password or the recovery key of the copy.
- **Change a token:** other sections, another end date, or the right to save, while the token itself stays the same.
- Saving a secret under a name that exists asks first, instead of replacing the value without a word.
- **Uninstall** skills from your tools. Each copy is kept in the backup folder.
- **Edit** a skill that you wrote or uploaded, remove any skill from the list, and bring it back on the page.
- The Skills page is shown from the start. You can hide it under **Protection > Preferences**; if you already chose, nothing changes.
- The user guide explains how to start the app with the computer on macOS, Linux, WSL and Docker.
- `secret list` says when there are no secrets yet, and the empty page points to the right form.
- A skill that was removed from the list comes back when you add its file again.
- API: `POST /api/secret/rename`, `/api/section/rename`, `/api/backups/{id}/secret`, `/api/backup/restore` and `/api/skills/uninstall`, `PUT /api/tokens/{id}` and `PUT /api/skills/{id}` are new. They need a session; a token cannot use them.

## 2.2.0

- **My files** can rename a file whose name you chose yourself. Its earlier texts go along. `CLAUDE.md`, `SOUL.md` and the like keep their names, because the tools look for exactly these.
- The editor lists all earlier texts of a file with their dates, up to 20, not only the latest one. Nothing changes until you press **Save**.
- API: `POST /api/agent-files/rename` and `GET /api/agent-files/earlier` are new. In `GET /api/agent-files` the number `earlier` replaces the text `previous`.

## 2.1.0

- **My files** can delete a file. The app asks first, and a file that somebody else has just changed stays. **Deleted files** below the list brings it back.
- API: `DELETE /api/agent-files` and `POST /api/agent-files/restore` are new. They need a session; a token cannot use them.

## 2.0.0

- **The app has a new name: Local Agent Hub.** It was called secrets-webui and Local Secrets Manager. It started as a vault with an API, and now it also looks after the skills of your agents and the files they read about you.
- The command is `local-agent-hub`. `secrets-webui` and `secret` still work. Your vault, password, tokens, settings and the address of the API stay the same.
- To update an earlier installation: `pipx uninstall secrets-webui`, then `pipx install git+https://github.com/vasylm1/local-agent-hub`. From the source code: `git pull`, then `./run.sh`. With Docker: `docker compose down` before `git pull`.
- If you start the app with Python yourself, for example in a service, use `python -m local_agent_hub`.
- The app has a new sign.

## 1.9.2

- The demo shows a made-up person with files about them, and more example skills.
- The README explains skills and your files, with a second film, in all seven languages.

## 1.9.1

- On a phone the Skills page no longer gets too wide when a source has a very long name.

## 1.9.0

- **My files** has an editor. Change a text, start a new file, or fill it from a file on your computer. Only the known places of your tools and what `AGENT_FILES` names can be written, a change by somebody else is never overwritten, and the last 20 texts of each file are kept.
- `~/.claude/rules` is a known place now, so there is always one where you can add a file.
- **Write a skill** on the Skills page makes a skill from a name, a description and instructions. It goes through the same safety scan as every other skill.
- List, Map and **My files** are large tabs at the top of the Skills page. The About page says who made the app.
- API: `PUT` and `POST /api/agent-files` are new. They need a session; a token cannot use them.

## 1.8.0

- **My files** on the Skills page shows what your AI tools read about you and your rules (`CLAUDE.md`, `AGENTS.md`, `SOUL.md` and others) as readable pages. `AGENT_FILES` adds your own. Read only.
- API: `GET /api/agent-files` is new. It needs a session; a token cannot read it.

## 1.7.0

- **A skill for your agents:** `use-my-secrets` teaches an AI agent to use the vault without showing values. It holds the rules, what to do when a request fails, recipes for git, GitHub, Docker, SSH and n8n, and guides to move the keys of a project into the vault and to set the app up. Add it on the API page with **Install as a skill**, or on the Skills page. It is never added by itself.
- `secret run --file` ends a text of several lines with a line break. Without it `ssh` refused keys saved with `secret set`.
- API: `POST /api/skills/own`.

## 1.6.0

- **Security check** on the Protection page: whether a master password and a recovery key exist, when you last downloaded a copy, and which keys and tokens end soon.
- **Try it** under Examples on the API page asks the server for the chosen secret and says whether it works. The value stays hidden.
- **Use per token:** each token shows its requests on each of the last 14 days. This makes the warning about unusual use easier to judge.
- **Activity** can be filtered by who did it and by section or key.
- **Backups** shows the folder, the number and size of the earlier versions, and the last download.
- API: `GET /api/tokens` also returns `days`, and `GET /api/storage` is new.

## 1.5.0

- **Map:** the Skills page can show the skills as a mind map, grouped by topic. Each skill says what it does, how to start it and where it is installed.
- **Sync with my tools:** skills you made or changed in a tool come into the list as "My skills", and newer versions from the list go into the tools. It shows what it will do first, scans every copy, keeps backups and deletes nothing. If both sides changed, it leaves both alone and says so.
- The skills API also returns `topic` and `manual`, and has `GET` and `POST /api/skills/sync`.

## 1.4.2

- API, Protection and About: the cards of a row start and end at the same line. Activity and backups scroll inside their card.
- Without a master password, the API page explains what tokens are for.
- The recovery key is part of the master password card.

## 1.4.1

- The API page uses the whole width: the columns end at about the same height, with and without a master password.
- The API page no longer says "only on this computer" when it is opened through a network address, as in a demo.

## 1.4.0

- A new **API** page: the address, tokens, ready examples for your own secrets in curl, Python, JavaScript and n8n, and a text for the instructions of an AI agent.
- **Recovery key:** print it, and set a new password with it if you forget the old one.
- Tokens can have an end date and show when they were last used. The first page warns before a token ends and when a token sends unusually many requests.
- A token can be allowed to save values in its sections. Sections that ask first also ask before saving.
- `GET /api/section` returns a whole section in one request. New: `secret run --section github` and `secret set github.token`.
- A new **About** page: version, license, links, privacy, security and limits.
- The Skills page is optional and off for new users. Turn it on under **Protection > Preferences**.
- Skills can also be installed into Hermes, OpenCode, Gemini CLI, GitHub Copilot and Cursor. For Codex the app uses `~/.agents/skills`, or `~/.codex/skills` if that folder exists.
- **Removed:** the MCP server `secrets-webui-mcp`. Use `secret run` or the API. **If an AI tool still starts it, remove it from the settings of that tool.**
- **Docker:** skills for Codex now go to `~/.agents/skills`. Create that folder first.
- New tokens need a name that no other token has.

## 1.3.0

Please update if you use a master password.

- Security: with an older version of the web framework, a crafted `Host` header could get past the login. The app now accepts only a plain host name there and no longer depends on it.
- Changing only a date, a colour or a preference no longer uses up a backup. A restore can always be undone, also with backups turned off.
- If the app is stopped while it encrypts the vault, it finishes the work at the next unlock. No readable copy is left behind.
- A damaged activity log or a full disk no longer gets in the way of unlocking, and locking waits for a running change.
- Import keeps values that share a name and reads the custom fields of a Bitwarden `.csv`.
- `secret run` passes a stop signal on to the command and reports how it ended.
- Adding a skill file with a name that is already there asks before it replaces the earlier one.
- Messages on the Skills page are translated. The activity log also shows changed dates, looks and preferences.
- A section that you delete and bring back starts closed.
- Adding and importing secrets moved to the top of the page. Passwords can be shown while you type them.
- Easier on a phone and with a screen reader: larger buttons, named checkboxes, better contrast, fewer interruptions.
- Names with a space, such as `home assistant`, get the right category and picture.
- The setting `HOST` is now called `SECRETS_HOST`, because some systems set `HOST` by themselves. **Change it if you use it.**
- Inside: the vault, the skills catalog, the server requests of the pages and the styles have one place each. The online demo is tested against the real server.

## 1.2.1

- A skill you add is shown right away. Before, filters that were still on could hide it.
- The question before deleting a section points to the backups on the Protection page.
- "Add or update a secret", "Import from a file" and "Add skills" are normal buttons now, not bars across the page.
- A new test uses every button, link, field and menu, both on this computer and over a home network.

## 1.2.0

- The Protection page lists earlier versions. Restore one, or download a copy of the vault.
- When you allow a tool, choose how long that lasts: only this time, 15 minutes, 1 hour or until you lock the vault.
- Preferences for that choice, the clipboard, hiding values, reminders and the number of backups.
- The API has its own page in the documentation.
- The pages use the full width of large screens. Sections are shown in columns.
- Opening a section is animated and moves only the cards below it.
- A hidden label no longer shows up on very wide screens.
- The browser tab has an icon.

## 1.1.0

- A master password can encrypt the vault, its backups and the activity log.
- Each script or AI tool can have its own token, limited to the sections you choose.
- Sections can ask you in the browser before a tool gets a value.
- The Protection page shows who read what and when.
- Expiry dates with a reminder 14 days before.
- Copied values are cleared from the clipboard after 30 seconds.
- Import from `.env`, Bitwarden and 1Password. Export a section as `.env`.
- Your own categories, colours and icons.
- New commands: `secret` uses a value without showing it, `secrets-webui-mcp` does the same for AI tools.
- Skills come only from links and files that you add. There are no preset sources any more.
- Install with `pipx`. `secrets-webui --demo` starts with made-up data.

## 1.0.0

First public version.

- Changes made at the same time no longer overwrite each other, and a failed save no longer empties the file.
- Every change keeps a backup of the previous version.
- Requests from other websites and unknown host names are refused.
- Skill files are served only as plain text downloads.
- A skill made to stall the safety scan is now blocked after 20 seconds.
- Values keep their final line breaks and Windows line endings.
- Interface and README in seven languages.
- One start script, working Docker files, pinned dependencies and automatic tests.
