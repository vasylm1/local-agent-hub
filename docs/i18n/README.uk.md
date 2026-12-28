<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Secrets Manager" width="100%">
</picture>

# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · **Українська** · [Polski](README.pl.md) · [Français](README.fr.md) · [Español](README.es.md)

Зберігає ваші API-ключі, токени й паролі в одному зашифрованому сховищі на вашому комп’ютері. Скрипти та AI-інструменти отримують лише те, що ви дозволили.

![Пошук і копіювання ключа, встановлення головного пароля, створення токена та відповідь на запит інструмента](../../docs/images/demo.gif)

## Що вміє

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>Шифрування</b><br>Головний пароль шифрує сховище за AES-256. Необов’язково, але радимо.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>Токен для кожного інструмента</b><br>Кожен скрипт чи AI-інструмент має власний токен і читає лише вибрані розділи.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>Спершу питати</b><br>Для важливих розділів браузер питає вас, перш ніж інструмент отримає значення.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>Журнал</b><br>Хто, що й коли прочитав. Самих значень там немає.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>Терміни дії</b><br>Нагадування за 14 днів до завершення терміну ключа.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>Резервні копії</b><br>Зберігаються 20 попередніх версій. Відновлення одним натисканням.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>Імпорт та експорт</b><br>Із <code>.env</code>, Bitwarden та 1Password. Будь-який розділ назад у <code>.env</code>.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>Власний порядок</b><br>Категорії, кольори та іконки на ваш смак.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>Командний рядок і MCP</b><br>Використовуйте секрет у команді, не бачачи його, також з AI-інструментів.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>Навички</b><br>Додавайте навички для Claude Code і Codex посиланням або файлом. Кожну спершу перевіряємо на ризики.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>Сім мов</b><br>Англійська, німецька, китайська, українська, польська, французька та іспанська.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>Приватність</b><br>Без облікового запису й стеження. Застосунок виходить в інтернет, лише коли ви додаєте чи оновлюєте навички за посиланням.</td>
</tr>
</table>

## Встановлення

Потрібен Python 3.11 або новіший на macOS чи Linux, а для навичок за посиланням ще й git. На Windows використовуйте WSL або Docker.

```bash
pipx install git+https://github.com/vasylm1/secrets-webui
secrets-webui
```

Потім відкрийте http://127.0.0.1:8766. Зупинити: Ctrl+C.

Із вихідного коду або через Docker:

```bash
git clone https://github.com/vasylm1/secrets-webui.git && cd secrets-webui
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

### Спробувати

Вигадані дані в тимчасовій папці, яка зникає після зупинки:

```bash
secrets-webui --demo
```

## Користування

1. Відкрийте **Додати або оновити секрет** і введіть розділ (`github`), ключ (`token`) та значення. Або виберіть **Імпорт із файлу**.
2. Встановіть головний пароль на сторінці **Захист** і створіть токен для кожного інструмента.
3. Читайте секрети у своїх скриптах. Значення отримує команда, а в її виводі воно приховане:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

AI-інструменти користуються тим самим токеном через MCP. Вони бачать назви, але не значення:

```bash
claude mcp add secrets -e SECRETS_TOKEN=swt_... -- secrets-webui-mcp
```

Покрокова допомога, налаштування та відповіді на запитання: [посібник](../../docs/USER_GUIDE.md) (англійською).

## Безпека

- **Без головного пароля сховище є звичайним текстовим файлом.** Його може прочитати будь-яка програма у вашому обліковому записі. Токени й запити працюють лише з паролем.
- **Забутий пароль відновити неможливо.**
- **Що станеться зі значенням, вирішує команда.** Прихований вивід не заважає їй кудись його надіслати. Дозволяйте лише те, чому довіряєте.
- **Тримайте застосунок на своєму комп’ютері.** Він не призначений для доступу з мережі.
- **Перевірка навичок шукає шаблони.** Вона не доводить, що навичка безпечна.

Подробиці та як повідомити про проблему: [SECURITY.md](../../SECURITY.md) (англійською).

## Долучитися

Раді повідомленням про помилки, ідеям і кращим перекладам: [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Ліцензія

Copyright (C) 2026 vasylm1. Вільне програмне забезпечення за [GNU Affero General Public License v3.0 або новішою](../../LICENSE). Його можна використовувати, вивчати, змінювати й поширювати. Якщо ви поширюєте його або даєте іншим користуватися зміненою версією через мережу, ви маєте надати їм вихідний код за тією самою ліцензією. Гарантій немає.
