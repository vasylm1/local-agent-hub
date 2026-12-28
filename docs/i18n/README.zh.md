<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Secrets Manager" width="100%">
</picture>

# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · **简体中文** · [Українська](README.uk.md) · [Polski](README.pl.md) · [Français](README.fr.md) · [Español](README.es.md)

将您的 API 密钥、令牌和密码保存在自己电脑上的一个加密保险库中。脚本和 AI 工具只能获得您允许的内容。

![搜索并复制密钥、设置主密码、创建令牌并回应工具的请求](../../docs/images/demo.gif)

## 功能

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>加密</b><br>主密码使用 AES-256 加密保险库。可选，但建议启用。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>每个工具一个令牌</b><br>每个脚本或 AI 工具都有自己的令牌，只能读取您选择的分组。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>先询问我</b><br>对于敏感分组，工具获得值之前浏览器会先询问您。</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>活动记录</b><br>谁在何时读取了什么。从不记录值。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>到期日期</b><br>密钥到期前 14 天提醒。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>备份</b><br>保留最近 20 个历史版本，一键即可恢复。</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>导入和导出</b><br>支持 <code>.env</code>、Bitwarden 和 1Password。任意分组可导出为 <code>.env</code>。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>自定义整理</b><br>自选类别、颜色和图标。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>命令行和 MCP</b><br>在命令中使用密钥而无需看到它，AI 工具同样适用。</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>技能</b><br>通过链接或文件为 Claude Code 和 Codex 添加技能。每个技能都会先进行风险扫描。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>七种语言</b><br>英语、德语、中文、乌克兰语、波兰语、法语和西班牙语。</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>私密</b><br>无需账户，没有跟踪。仅在您通过链接添加或更新技能时联网。</td>
</tr>
</table>

## 安装

需要 macOS 或 Linux 上的 Python 3.11 或更高版本；通过链接添加技能还需要 git。Windows 请使用 WSL 或 Docker。

```bash
pipx install git+https://github.com/vasylm1/secrets-webui
secrets-webui
```

然后打开 http://127.0.0.1:8766。按 Ctrl+C 停止。

从源代码运行，或使用 Docker：

```bash
git clone https://github.com/vasylm1/secrets-webui.git && cd secrets-webui
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

### 试用

使用临时文件夹中的示例数据，停止后自动删除：

```bash
secrets-webui --demo
```

## 使用

1. 打开**添加或更新密钥**，输入分组（`github`）、键（`token`）和值。也可以选择**从文件导入**。
2. 在**保护**页面设置主密码，然后为每个工具创建令牌。
3. 在脚本中读取密钥。值会传给命令，并在其输出中隐藏：

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

AI 工具通过 MCP 使用同样的令牌。它们能看到名称，但看不到值：

```bash
claude mcp add secrets -e SECRETS_TOKEN=swt_... -- secrets-webui-mcp
```

分步说明、设置和常见问题：[用户指南](../../docs/USER_GUIDE.md)（英文）。

## 安全

- **没有主密码时，保险库是明文文件。** 您账户下的任何程序都能读取。令牌和询问功能需要密码。
- **忘记密码后无人可以找回。**
- **如何处理值由命令决定。** 隐藏输出并不能阻止命令把值发送出去。只允许您信任的命令。
- **请只在本机使用。** 本应用不适合通过网络访问。
- **技能扫描只是查找模式。** 它不能证明技能是安全的。

详细信息和问题报告方式：[SECURITY.md](../../SECURITY.md)（英文）。

## 参与

欢迎提交错误报告、想法和更好的翻译：[CONTRIBUTING.md](../../CONTRIBUTING.md)。

## 许可证

Copyright (C) 2026 vasylm1。本软件是自由软件，采用 [GNU Affero 通用公共许可证 v3.0 或更高版本](../../LICENSE)。您可以使用、研究、修改和分享。如果您分发它，或让他人通过网络使用修改后的版本，则必须以相同许可证提供源代码。不提供任何担保。
