# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

**English** · [Deutsch](docs/i18n/README.de.md) · [简体中文](docs/i18n/README.zh.md) · [Українська](docs/i18n/README.uk.md) · [Polski](docs/i18n/README.pl.md) · [Français](docs/i18n/README.fr.md) · [Español](docs/i18n/README.es.md)

A small web app that keeps your API keys, tokens and passwords in one file on your own computer. It also installs skills for Claude Code and Codex, and scans each one for risks first.

![The secrets page with example data](docs/images/secrets.png)

## What it does

- **Secrets:** values stay masked until you choose Show and hide again after 45 seconds. Search, copy, edit, multi-line values such as SSH keys.
- **Backups:** every change first saves the previous version. The newest 20 are kept.
- **Skills:** downloads skills from git repositories you choose, scans them for risky patterns and copies them into Claude Code and Codex.
- **Seven languages:** English, German, Chinese, Ukrainian, Polish, French and Spanish. Scan findings and skill descriptions stay in their original language.
- **Private:** no account, no tracking, no outside requests. The app only goes online when you choose Update sources.

## Install

You need Python 3.11 or newer and git, on macOS or Linux. On Windows, use WSL or Docker.

```bash
git clone https://github.com/vasylm1/secrets-webui.git
cd secrets-webui
./run.sh
```

Open http://127.0.0.1:8766. The first start takes a little longer because it installs the dependencies into `.venv`. Stop with Ctrl+C.

### With Docker

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

## Use

1. Open **Add or update a secret**, enter a section (`github`), a key (`token`) and the value, then save.
2. Choose a section to see its keys. Show, copy, edit or delete each value.
3. For skills, open **Skills**, choose **Update sources**, select skills and import them. Start a new session in your tool to load them.

Scripts can read a secret too:

```bash
TOKEN=$(curl -s "http://127.0.0.1:8766/api/secret?section=github&key=token" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["value"])')
```

The full API is described at `/openapi.json`.

Step by step help and answers to common questions: [User guide](docs/USER_GUIDE.md).

## Settings

Set these as environment variables before you start the app.

| Name | Default | Meaning |
|---|---|---|
| `SECRETS_DIR` | `~/.secrets` | Folder with `secrets.md` and `backups/` |
| `PORT` | `8766` | Port on 127.0.0.1 |
| `SECRETS_BACKUPS` | `20` | Previous versions to keep; `0` turns backups off |
| `ALLOWED_HOSTS` | empty | Extra host names to accept, separated by commas |

To choose your own skill sources, copy `sources.example.json` to `data/sources.json` and edit it.

## Security

- **The file is not encrypted.** `secrets.md` is plain text that only your user account can read. Turn on disk encryption and keep the folder out of cloud sync.
- **There is no login.** Any program running under your account can read the secrets. Do not make the app reachable from the network.
- **Websites are kept out.** Requests from other sites and from unknown host names are refused.
- **Deleted secrets stay in the backups** until newer versions replace them. If a secret has leaked, change it at the service that issued it.
- **The skill scan is a pattern search.** It catches common problems but does not prove that a skill is safe.

Found a security problem? See [SECURITY.md](SECURITY.md).

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Copyright (C) 2026 vasylm1. Free software under the [GNU Affero General Public License v3.0 or later](LICENSE). You may use, study, change and share it. If you distribute it, or let others use a changed version over a network, you must offer them the source code under the same license. There is no warranty.
