<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Agent Hub" width="100%">
</picture>

# Local Agent Hub

[![Tests](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · **简体中文** · [Українська](README.uk.md) · [Polski](README.pl.md) · [Français](README.fr.md) · [Español](README.es.md)

面向脚本和 AI 代理的本地密钥 API。密钥、令牌和密码保存在您电脑上的加密保险库中，每个工具只能获得您允许的内容。同一个应用还管理您的代理的技能，以及它们读取的关于您的文件。

![搜索并复制密钥、设置主密码、创建令牌并回应工具的请求](../../docs/images/demo.gif)

## 功能

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>本地 API</b><br>一次请求即可获取一个值或整个分组，适用于任何语言、工具或代理。附带的命令可避免值出现在输出中。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>每个工具一个令牌</b><br>每个脚本或 AI 代理都有自己的令牌，只能使用您选择的分组。令牌可以自动到期，并且只有在您允许时才能保存值。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>先询问我</b><br>对于敏感分组，工具获得值之前浏览器会先询问您。</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>加密</b><br>主密码使用 AES-256 加密保险库。忘记密码时，纸上的恢复密钥可以帮助您。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>活动记录</b><br>谁在何时读取了什么。从不记录值。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>到期日期</b><br>密钥到期前 14 天提醒。</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>备份</b><br>保留最近 20 个历史版本，一键即可恢复。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>导入和导出</b><br>支持 <code>.env</code>、Bitwarden 和 1Password。任意分组可导出为 <code>.env</code>。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>自定义整理</b><br>自选类别、颜色和图标。</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/doc.svg" width="22" alt=""><br><b>您的文件</b><br>代理读取的关于您的内容：您是谁、您的规则、您的语气。在一处阅读、编辑、添加和删除，并保留之前的文本。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/edit.svg" width="22" alt=""><br><b>编写技能</b><br>名称、使用时机和步骤。它会像其他技能一样接受扫描，并安装到您勾选的工具中。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/zap.svg" width="22" alt=""><br><b>不进入聊天</b><br>在 Claude Code 中，过滤器用密钥的名称代替它的值，命令失败时也一样。现成的技能教代理如何使用您的密钥。</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>技能</b><br>为 Claude Code、Codex、Hermes 和其他 AI 工具添加技能。每个技能都会先进行风险扫描。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>七种语言</b><br>英语、德语、中文、乌克兰语、波兰语、法语和西班牙语。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>私密</b><br>无需账户，没有跟踪。仅在您通过链接添加或更新技能时联网。</td>
</tr>
</table>

## 技能和您的文件

![查看技能、编写一个技能、安装到多个工具，然后阅读和编辑代理读取的关于您的文件](../../docs/images/skills.gif)

如果不需要此页面，可在**保护**的**偏好设置**中隐藏它。

- **收集。** 通过链接或文件添加技能，或点击**编写技能**。每个技能都会进行风险扫描。
- **安装。** 勾选您的工具并点击**导入**。**与我的工具同步**会收录代理创建的技能，并更新较旧的副本。
- **告诉代理您是谁。** **我的文件**显示 `CLAUDE.md`、`AGENTS.md`、`SOUL.md` 以及您自己的文件夹，例如包含 `about-me.md` 和 `decisions.md` 的文件夹。在技能或规则中写明该文件夹，代理在为您写作之前就会读取它。

您自己的文件夹通过设置指定：

```bash
AGENT_FILES="About me=$HOME/persona" local-agent-hub
```

## 安装

需要 macOS 或 Linux 上的 Python 3.11 或更高版本；通过链接添加技能还需要 git。Windows 请使用 WSL 或 Docker。

```bash
pipx install git+https://github.com/vasylm1/local-agent-hub
local-agent-hub
```

然后打开 http://127.0.0.1:8766。按 Ctrl+C 停止。

从源代码运行，或使用 Docker：

```bash
git clone https://github.com/vasylm1/local-agent-hub.git && cd local-agent-hub
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.agents/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

您的 AI 代理可以完成安装，其余部分会询问您。请把此页面交给它：[代理安装指南](../../local_agent_hub/agent_skill/use-my-secrets/references/setup.md)（英文）。

### 试用

使用临时文件夹中的示例数据，停止后自动删除：

```bash
local-agent-hub --demo
```

## 使用

1. 打开**添加或更新密钥**，输入分组（`github`）、键（`token`）和值。也可以选择**从文件导入**。
2. 在**保护**页面设置主密码，然后在 **API** 页面为每个工具创建令牌。
3. 在脚本中读取密钥。值会传给命令，并在其输出中隐藏：

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

也可以直接请求 API。**API** 页面提供针对您自己密钥的 curl、Python、JavaScript 和 n8n 示例，以及可粘贴到 AI 代理说明中的文本：

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
```

分步说明、设置和常见问题：[用户指南](../../docs/USER_GUIDE.md)（英文）。

## 安全

- **没有主密码时，保险库是明文文件。** 您账户下的任何程序都能读取。令牌和询问功能需要密码。
- **如果密码和恢复密钥都丢失，任何人都无法打开保险库。**
- **如何处理值由命令决定。** 隐藏输出并不能阻止命令把值发送出去。只允许您信任的命令。
- **请只在本机使用。** 本应用不适合通过网络访问。
- **技能扫描只是查找模式。** 它不能证明技能是安全的。

详细信息和问题报告方式：[SECURITY.md](../../SECURITY.md)（英文）。

## 参与

欢迎提交错误报告、想法和更好的翻译：[CONTRIBUTING.md](../../CONTRIBUTING.md)。

## 许可证

Copyright (C) 2026 vasylm1。本软件是自由软件，采用 [GNU Affero 通用公共许可证 v3.0 或更高版本](../../LICENSE)。您可以使用、研究、修改和分享。如果您分发它，或让他人通过网络使用修改后的版本，则必须以相同许可证提供源代码。不提供任何担保。

作者： [Vasyl Madei](https://github.com/vasylm1) · [LinkedIn](https://www.linkedin.com/in/vasyl-madei)
