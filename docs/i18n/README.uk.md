<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Agent Hub" width="100%">
</picture>

# Local Agent Hub

[![Tests](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · **Українська** · [Polski](README.pl.md) · [Français](README.fr.md) · [Español](README.es.md)

Локальний API секретів для ваших скриптів і AI-агентів. Ключі, токени й паролі залишаються в зашифрованому сховищі на вашому комп’ютері, а кожен інструмент отримує лише те, що ви дозволили. Той самий застосунок дбає про навички ваших агентів і файли, які вони читають про вас.

![Пошук і копіювання ключа, встановлення головного пароля, створення токена та відповідь на запит інструмента](../../docs/images/demo.gif)

## Що вміє

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>Локальний API</b><br>Один запит повертає значення або цілий розділ, для будь-якої мови, інструмента чи агента. Окрема команда не дає значенням потрапити у вивід.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>Токен для кожного інструмента</b><br>Кожен скрипт чи AI-агент має власний токен для вибраних розділів. Він може завершитися сам і зберігає значення, лише якщо ви це дозволили.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>Спершу питати</b><br>Для важливих розділів браузер питає вас, перш ніж інструмент отримає значення.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>Шифрування</b><br>Головний пароль шифрує сховище за AES-256. Якщо ви його забудете, допоможе ключ відновлення на папері.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>Журнал</b><br>Хто, що й коли прочитав. Самих значень там немає.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>Терміни дії</b><br>Нагадування за 14 днів до завершення терміну ключа.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>Резервні копії</b><br>Зберігаються 20 попередніх версій. Відновлення одним натисканням.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>Імпорт та експорт</b><br>Із <code>.env</code>, Bitwarden та 1Password. Будь-який розділ назад у <code>.env</code>.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>Власний порядок</b><br>Категорії, кольори та іконки на ваш смак.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/doc.svg" width="22" alt=""><br><b>Ваші файли</b><br>Що агенти читають про вас: хто ви, ваші правила, ваш тон. Читайте, змінюйте, додавайте й видаляйте в одному місці. Попередні тексти зберігаються.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/edit.svg" width="22" alt=""><br><b>Написати навичку</b><br>Назва, коли її використовувати, і кроки. Її перевіряємо, як і кожну іншу, і вона потрапляє у вибрані інструменти.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/zap.svg" width="22" alt=""><br><b>Нічого в чаті</b><br>У Claude Code фільтр показує назву секрету замість значення, навіть коли команда завершується помилкою. Готова навичка вчить агентів користуватися вашими ключами.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>Навички</b><br>Додавайте навички до Claude Code, Codex, Hermes та інших AI-інструментів. Кожну спершу перевіряємо на ризики.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>Сім мов</b><br>Англійська, німецька, китайська, українська, польська, французька та іспанська.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>Приватність</b><br>Без облікового запису й стеження. Застосунок виходить в інтернет, лише коли ви додаєте чи оновлюєте навички за посиланням.</td>
</tr>
</table>

## Навички та ваші файли

![Перегляд навичок, написання власної, встановлення в кілька інструментів, читання й редагування файлів, які агенти читають про вас](../../docs/images/skills.gif)

Якщо сторінка не потрібна, сховайте її в розділі **Захист**, **Налаштування**.

- **Збирайте.** Додавайте навички за посиланням або з файлу чи натисніть **Написати навичку**. Кожну перевіряємо на ризики.
- **Встановлюйте.** Позначте свої інструменти й натисніть **Імпортувати**. **Синхронізувати з моїми інструментами** забирає навички, які створив агент, і оновлює старіші копії.
- **Розкажіть агентам, хто ви.** **Мої файли** показують `CLAUDE.md`, `AGENTS.md`, `SOUL.md` і вашу власну папку, наприклад з `about-me.md` і `decisions.md`. Назвіть папку в навичці або у своїх правилах, і агент прочитає її, перш ніж писати для вас.

Власна папка задається налаштуванням:

```bash
AGENT_FILES="About me=$HOME/persona" local-agent-hub
```

## Встановлення

Потрібен Python 3.11 або новіший на macOS чи Linux, а для навичок за посиланням ще й git. На Windows використовуйте WSL або Docker.

```bash
pipx install git+https://github.com/vasylm1/local-agent-hub
local-agent-hub
```

Потім відкрийте http://127.0.0.1:8766. Зупинити: Ctrl+C.

Із вихідного коду або через Docker:

```bash
git clone https://github.com/vasylm1/local-agent-hub.git && cd local-agent-hub
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.agents/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

Ваш AI-агент може виконати встановлення й запитати вас про решту. Дайте йому цю сторінку: [налаштування для агентів](../../local_agent_hub/agent_skill/use-my-secrets/references/setup.md) (англійською).

### Спробувати

Вигадані дані в тимчасовій папці, яка зникає після зупинки:

```bash
local-agent-hub --demo
```

## Користування

1. Відкрийте **Додати або оновити секрет** і введіть розділ (`github`), ключ (`token`) та значення. Або виберіть **Імпорт із файлу**.
2. Встановіть головний пароль на сторінці **Захист** і створіть токен для кожного інструмента на сторінці **API**.
3. Читайте секрети у своїх скриптах. Значення отримує команда, а в її виводі воно приховане:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

Або звертайтеся до API напряму. На сторінці **API** є готові приклади для ваших секретів у curl, Python, JavaScript і n8n, а також текст для інструкцій AI-агента:

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
```

Покрокова допомога, налаштування та відповіді на запитання: [посібник](../../docs/USER_GUIDE.md) (англійською).

## Безпека

- **Без головного пароля сховище є звичайним текстовим файлом.** Його може прочитати будь-яка програма у вашому обліковому записі. Токени й запити працюють лише з паролем.
- **Якщо ви втратите і пароль, і ключ відновлення, ніхто не зможе відкрити сховище.**
- **Що станеться зі значенням, вирішує команда.** Прихований вивід не заважає їй кудись його надіслати. Дозволяйте лише те, чому довіряєте.
- **Тримайте застосунок на своєму комп’ютері.** Він не призначений для доступу з мережі.
- **Перевірка навичок шукає шаблони.** Вона не доводить, що навичка безпечна.

Подробиці та як повідомити про проблему: [SECURITY.md](../../SECURITY.md) (англійською).

## Долучитися

Раді повідомленням про помилки, ідеям і кращим перекладам: [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Ліцензія

Copyright (C) 2026 vasylm1. Вільне програмне забезпечення за [GNU Affero General Public License v3.0 або новішою](../../LICENSE). Його можна використовувати, вивчати, змінювати й поширювати. Якщо ви поширюєте його або даєте іншим користуватися зміненою версією через мережу, ви маєте надати їм вихідний код за тією самою ліцензією. Гарантій немає.

Автор: [Vasyl Madei](https://github.com/vasylm1) · [LinkedIn](https://www.linkedin.com/in/vasyl-madei)
