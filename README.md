<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
  <img src="docs/images/banner-light.svg" alt="Local Secrets Manager" width="100%">
</picture>

# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

**English** · [Deutsch](docs/i18n/README.de.md) · [简体中文](docs/i18n/README.zh.md) · [Українська](docs/i18n/README.uk.md) · [Polski](docs/i18n/README.pl.md) · [Français](docs/i18n/README.fr.md) · [Español](docs/i18n/README.es.md)

Keeps your API keys, tokens and passwords in one encrypted vault on your own computer. Your scripts and AI tools get only what you allow.

![Search for a key, copy it, set a master password, create a token and answer a question from a tool](docs/images/demo.gif)

## What it does

<table>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/lock.svg" width="22" alt=""><br><b>Encryption</b><br>A master password encrypts the vault with AES-256. Optional, and recommended.</td>
<td width="33%" valign="top"><img src="docs/images/icons/shield.svg" width="22" alt=""><br><b>A token per tool</b><br>Each script or AI tool gets its own token and reads only the sections you choose.</td>
<td width="33%" valign="top"><img src="docs/images/icons/bell.svg" width="22" alt=""><br><b>Ask me first</b><br>For sensitive sections the browser asks you before a tool gets the value.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/eye.svg" width="22" alt=""><br><b>Activity log</b><br>Who read what, and when. Never the values.</td>
<td width="33%" valign="top"><img src="docs/images/icons/clock.svg" width="22" alt=""><br><b>Expiry dates</b><br>A reminder 14 days before a key runs out.</td>
<td width="33%" valign="top"><img src="docs/images/icons/refresh.svg" width="22" alt=""><br><b>Backups</b><br>The previous 20 versions are kept. Restore one with a click.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/import.svg" width="22" alt=""><br><b>Import and export</b><br>From <code>.env</code>, Bitwarden and 1Password. Any section back to <code>.env</code>.</td>
<td width="33%" valign="top"><img src="docs/images/icons/palette.svg" width="22" alt=""><br><b>Your own order</b><br>Categories, colours and icons as you like them.</td>
<td width="33%" valign="top"><img src="docs/images/icons/code.svg" width="22" alt=""><br><b>Command line and MCP</b><br>Use a secret in a command without seeing it, also from AI tools.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="docs/images/icons/book.svg" width="22" alt=""><br><b>Skills</b><br>Add skills for Claude Code and Codex from a link or a file. Each one is scanned for risks first.</td>
<td width="33%" valign="top"><img src="docs/images/icons/globe.svg" width="22" alt=""><br><b>Seven languages</b><br>English, German, Chinese, Ukrainian, Polish, French and Spanish.</td>
<td width="33%" valign="top"><img src="docs/images/icons/user.svg" width="22" alt=""><br><b>Private</b><br>No account and no tracking. It goes online only when you add or update skills from a link.</td>
</tr>
</table>

## Install

You need Python 3.11 or newer on macOS or Linux, and git for skills from a link. On Windows, use WSL or Docker.

```bash
pipx install git+https://github.com/vasylm1/secrets-webui
secrets-webui
```

Then open http://127.0.0.1:8766. Stop with Ctrl+C.

From the source code, or with Docker:

```bash
git clone https://github.com/vasylm1/secrets-webui.git && cd secrets-webui
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

### Try it

Made-up data in a temporary folder, gone when you stop it:

```bash
secrets-webui --demo
```

## Use

1. Open **Add or update a secret** and enter a section (`github`), a key (`token`) and the value. Or choose **Import from a file**.
2. Set a master password under **Protection**, then create a token for each tool.
3. Read secrets in your scripts. The value goes to the command and is hidden in its output:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

AI tools use the same token through MCP. They see the names, never the values:

```bash
claude mcp add secrets -e SECRETS_TOKEN=swt_... -- secrets-webui-mcp
```

Step by step help, settings and answers to common questions: [User guide](docs/USER_GUIDE.md) (English).

## Security

- **Without a master password the vault is a plain text file.** Any program under your account can read it. Tokens and questions work only with a password.
- **Nobody can recover a forgotten password.**
- **A command decides what happens with a value.** Hidden output does not stop a command from sending the value somewhere. Allow only what you trust.
- **Keep it on your computer.** The app is not made to be reachable from a network.
- **The skill scan searches for patterns.** It does not prove that a skill is safe.

Details, and how to report a problem: [SECURITY.md](SECURITY.md).

## Take part

Bug reports, ideas and better translations are welcome: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Copyright (C) 2026 vasylm1. Free software under the [GNU Affero General Public License v3.0 or later](LICENSE). You may use, study, change and share it. If you distribute it, or let others use a changed version over a network, you must offer them the source code under the same license. There is no warranty.
