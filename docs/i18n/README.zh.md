# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · **简体中文** · [Українська](README.uk.md) · [Polski](README.pl.md) · [Français](README.fr.md) · [Español](README.es.md)

一个小型网页应用，把您的 API 密钥、令牌和密码保存在自己电脑上的一个文件里。它还能为 Claude Code 和 Codex 安装技能，并在安装前逐一扫描风险。

![使用示例数据的密钥页面](../images/secrets.png)

## 功能

- **密钥：** 值默认隐藏，点击“显示”后可见，45 秒后重新隐藏。支持搜索、复制、编辑，以及 SSH 密钥等多行内容。
- **备份：** 每次修改前都会保存上一个版本，保留最近 20 个。
- **技能：** 从您选择的 git 仓库下载技能，扫描危险模式，并复制到 Claude Code 和 Codex。
- **七种语言：** 英语、德语、中文、乌克兰语、波兰语、法语和西班牙语。扫描结果和技能说明保留原文。
- **隐私：** 无需账号，没有跟踪，也没有外部请求。只有点击“更新来源”时才会联网。

## 安装

需要 macOS 或 Linux，以及 Python 3.11 或更高版本和 git。Windows 用户请使用 WSL 或 Docker。

```bash
git clone https://github.com/vasylm1/secrets-webui.git
cd secrets-webui
./run.sh
```

打开 http://127.0.0.1:8766 。首次启动会把依赖安装到 `.venv`，因此稍慢一些。按 Ctrl+C 停止。

### 使用 Docker

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

## 使用方法

1. 打开**添加或更新密钥**，输入分组（`github`）、键名（`token`）和值，然后保存。
2. 点击分组查看其中的键。每个值都可以显示、复制、编辑或删除。
3. 安装技能时，打开**技能**，点击**更新来源**，选择技能并导入。在您的工具中开启新会话即可加载。

脚本也可以读取密钥：

```bash
TOKEN=$(curl -s "http://127.0.0.1:8766/api/secret?section=github&key=token" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["value"])')
```

完整的 API 说明见 `/openapi.json`。

分步帮助和常见问题：[User guide](../USER_GUIDE.md)（英文）。

## 设置

启动应用前设置以下环境变量。

| 名称 | 默认值 | 含义 |
|---|---|---|
| `SECRETS_DIR` | `~/.secrets` | 存放 `secrets.md` 和 `backups/` 的文件夹 |
| `PORT` | `8766` | 127.0.0.1 上的端口 |
| `SECRETS_BACKUPS` | `20` | 保留的历史版本数；`0` 表示关闭备份 |
| `ALLOWED_HOSTS` | 空 | 额外允许的主机名，用逗号分隔 |

如需自定义技能来源，请把 `sources.example.json` 复制为 `data/sources.json` 并编辑。

## 安全

- **文件未加密。** `secrets.md` 是纯文本，只有您的用户账户可以读取。请开启磁盘加密，并且不要把该文件夹放入云同步。
- **没有登录功能。** 您账户下运行的任何程序都能读取密钥。请勿让网络上的其他设备访问本应用。
- **阻止其他网站访问。** 来自其他网站和未知主机名的请求会被拒绝。
- **已删除的密钥仍留在备份中**，直到被更新的版本取代。如果密钥已泄露，请在签发它的服务中更换。
- **技能扫描只是模式搜索。** 它能发现常见问题，但不能证明技能是安全的。

发现安全问题？请参阅 [SECURITY.md](../../SECURITY.md)（英文）。

## 开发

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

请参阅 [CONTRIBUTING.md](../../CONTRIBUTING.md)（英文）。

## 许可证

Copyright (C) 2026 vasylm1。本软件是自由软件，采用 [GNU Affero 通用公共许可证 v3.0 或更高版本](../../LICENSE)。您可以使用、研究、修改和分享。如果您分发本软件，或通过网络让他人使用修改后的版本，则必须以相同许可证提供源代码。不提供任何担保。以英文许可证文本为准。
