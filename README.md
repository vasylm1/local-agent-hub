<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
  <img src="docs/images/banner-light.svg" alt="Local Agent Hub" width="100%">
</picture>

# Local Agent Hub

[![Tests](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

**English** · [Deutsch](docs/i18n/README.de.md) · [简体中文](docs/i18n/README.zh.md) · [Українська](docs/i18n/README.uk.md) · [Polski](docs/i18n/README.pl.md) · [Français](docs/i18n/README.fr.md) · [Español](docs/i18n/README.es.md)

A local secrets API for your scripts and AI agents. Keys, tokens and passwords stay in an encrypted vault on your computer, and each tool gets only what you allow. The same app looks after the skills of your agents and the files they read about you.

![Search for a key, copy it, set a master password, create a token and answer a question from a tool](docs/images/demo.gif)

## What it does

<table>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/code.svg" width="22" alt=""><br><b>A local API</b><br>One request returns a value or a whole section, from any language, tool or agent. A command keeps values out of the output.</td>
<td width="33%" valign="top"><img src="docs/images/icons/shield.svg" width="22" alt=""><br><b>A token per tool</b><br>Each script or AI agent gets its own token for the sections you choose. It can end by itself, and it saves values only if you allow it.</td>
<td width="33%" valign="top"><img src="docs/images/icons/bell.svg" width="22" alt=""><br><b>Ask me first</b><br>For sensitive sections the browser asks you before a tool gets the value.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/lock.svg" width="22" alt=""><br><b>Encryption</b><br>A master password encrypts the vault with AES-256. A recovery key on paper helps if you forget it.</td>
<td width="33%" valign="top"><img src="docs/images/icons/eye.svg" width="22" alt=""><br><b>Activity log</b><br>Who read what, and when. Never the values.</td>
<td width="33%" valign="top"><img src="docs/images/icons/clock.svg" width="22" alt=""><br><b>Expiry dates</b><br>A reminder 14 days before a key runs out.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/refresh.svg" width="22" alt=""><br><b>Backups</b><br>The previous 20 versions are kept. Restore one with a click.</td>
<td width="33%" valign="top"><img src="docs/images/icons/import.svg" width="22" alt=""><br><b>Import and export</b><br>From <code>.env</code>, Bitwarden and 1Password. Any section back to <code>.env</code>.</td>
<td width="33%" valign="top"><img src="docs/images/icons/palette.svg" width="22" alt=""><br><b>Your own order</b><br>Categories, colours and icons as you like them.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/doc.svg" width="22" alt=""><br><b>Your files</b><br>What your agents read about you: who you are, your rules, your tone. Read, edit, add and delete them in one place. Earlier texts are kept.</td>
<td width="33%" valign="top"><img src="docs/images/icons/edit.svg" width="22" alt=""><br><b>Write a skill</b><br>A name, when to use it, and the steps. It is scanned like any other and goes into the tools you tick.</td>
<td width="33%" valign="top"><img src="docs/images/icons/zap.svg" width="22" alt=""><br><b>Nothing in the chat</b><br>In Claude Code a filter shows the name of a secret in the place of its value, also when a command fails. A ready skill teaches agents to use your keys.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/book.svg" width="22" alt=""><br><b>Skills</b><br>Add skills to Claude Code, Codex, Hermes and other AI tools. Each one is scanned for risks first.</td>
<td width="33%" valign="top"><img src="docs/images/icons/globe.svg" width="22" alt=""><br><b>Seven languages</b><br>English, German, Chinese, Ukrainian, Polish, French and Spanish.</td>
<td width="33%" valign="top"><img src="docs/images/icons/user.svg" width="22" alt=""><br><b>Private</b><br>No account and no tracking. It goes online only when you add or update skills from a link.</td>
</tr>
</table>

## Skills and your files

![Look at the skills, write one, install it into several tools, then read and edit the files that agents read about you](docs/images/skills.gif)

If you don't need this page, hide it under **Protection**, **Preferences**.

- **Collect.** Add skills from a link or a file, or press **Write a skill**. Each one is scanned for risks.
- **Install.** Tick your tools and press **Import**. **Sync with my tools** picks up skills that an agent made and brings older copies up to date.
- **Tell your agents who you are.** **My files** shows `CLAUDE.md`, `AGENTS.md`, `SOUL.md` and your own folder, for example one with `about-me.md` and `decisions.md`. Name the folder in a skill or in your rules, and the agent reads it before it writes for you.

Your own folder is a setting:

```bash
AGENT_FILES="About me=$HOME/persona" local-agent-hub
```

## Install

You need Python 3.11 or newer on macOS or Linux, and git for skills from a link. On Windows, use WSL or Docker.

```bash
pipx install git+https://github.com/vasylm1/local-agent-hub
local-agent-hub
```

Then open http://127.0.0.1:8766. Stop with Ctrl+C.

From the source code, or with Docker:

```bash
git clone https://github.com/vasylm1/local-agent-hub.git && cd local-agent-hub
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.agents/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

Your AI agent can do the installation and ask you for the rest. Give it this page: [setup guide for agents](local_agent_hub/agent_skill/use-my-secrets/references/setup.md).

### Try it

Made-up data in a temporary folder, gone when you stop it:

```bash
local-agent-hub --demo
```

## Use

1. Open **Add or update a secret** and enter a section (`github`), a key (`token`) and the value. Or choose **Import from a file**.
2. Set a master password under **Protection**, then create a token for each tool on the **API** page.
3. Read secrets in your scripts. The value goes to the command and is hidden in its output:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

Or ask the API directly. The **API** page has ready examples for your own secrets in curl, Python, JavaScript and n8n, and a text to paste into the instructions of an AI agent:

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
```

Step by step help, settings and answers to common questions: [User guide](docs/USER_GUIDE.md) (English).

## Security

- **Without a master password the vault is a plain text file.** Any program under your account can read it. Tokens and questions work only with a password.
- **If you lose both the password and the recovery key, nobody can open the vault.**
- **A command decides what happens with a value.** Hidden output does not stop a command from sending the value somewhere. Allow only what you trust.
- **Keep it on your computer.** The app is not made to be reachable from a network.
- **The skill scan searches for patterns.** It does not prove that a skill is safe.

Details, and how to report a problem: [SECURITY.md](SECURITY.md).

## Take part

Bug reports, ideas and better translations are welcome: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Copyright (C) 2026 vasylm1. Free software under the [GNU Affero General Public License v3.0 or later](LICENSE). You may use, study, change and share it. If you distribute it, or let others use a changed version over a network, you must offer them the source code under the same license. There is no warranty.

Created by [Vasyl Madei](https://github.com/vasylm1) · [LinkedIn](https://www.linkedin.com/in/vasyl-madei)
