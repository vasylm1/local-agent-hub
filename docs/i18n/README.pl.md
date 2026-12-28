<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Secrets Manager" width="100%">
</picture>

# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · [Українська](README.uk.md) · **Polski** · [Français](README.fr.md) · [Español](README.es.md)

Przechowuje klucze API, tokeny i hasła w jednym zaszyfrowanym sejfie na Twoim komputerze. Skrypty i narzędzia AI dostają tylko to, na co pozwolisz.

![Wyszukanie i skopiowanie klucza, ustawienie hasła głównego, utworzenie tokena i odpowiedź na pytanie narzędzia](../../docs/images/demo.gif)

## Co potrafi

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>Szyfrowanie</b><br>Hasło główne szyfruje sejf algorytmem AES-256. Opcjonalne, ale zalecane.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>Token dla każdego narzędzia</b><br>Każdy skrypt lub narzędzie AI ma własny token i czyta tylko wybrane sekcje.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>Najpierw zapytaj</b><br>Przy wrażliwych sekcjach przeglądarka pyta Cię, zanim narzędzie dostanie wartość.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>Dziennik aktywności</b><br>Kto, co i kiedy odczytał. Nigdy same wartości.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>Daty ważności</b><br>Przypomnienie 14 dni przed wygaśnięciem klucza.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>Kopie zapasowe</b><br>Zachowuje 20 poprzednich wersji. Przywracasz jednym kliknięciem.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>Import i eksport</b><br>Z <code>.env</code>, Bitwarden i 1Password. Każda sekcja z powrotem do <code>.env</code>.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>Własny porządek</b><br>Kategorie, kolory i ikony według uznania.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>Wiersz poleceń i MCP</b><br>Użyj sekretu w poleceniu, nie widząc go, także z narzędzi AI.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>Umiejętności</b><br>Dodawaj umiejętności do Claude Code i Codex linkiem lub plikiem. Każda jest najpierw sprawdzana pod kątem ryzyka.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>Siedem języków</b><br>Angielski, niemiecki, chiński, ukraiński, polski, francuski i hiszpański.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>Prywatność</b><br>Bez konta i śledzenia. Aplikacja łączy się z internetem tylko, gdy dodajesz lub aktualizujesz umiejętności z linku.</td>
</tr>
</table>

## Instalacja

Potrzebujesz Pythona 3.11 lub nowszego na macOS lub Linuksie, a do umiejętności z linku także git. W Windows użyj WSL lub Dockera.

```bash
pipx install git+https://github.com/vasylm1/secrets-webui
secrets-webui
```

Następnie otwórz http://127.0.0.1:8766. Zatrzymanie: Ctrl+C.

Z kodu źródłowego lub przez Dockera:

```bash
git clone https://github.com/vasylm1/secrets-webui.git && cd secrets-webui
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

### Wypróbuj

Zmyślone dane w folderze tymczasowym, który znika po zatrzymaniu:

```bash
secrets-webui --demo
```

## Użycie

1. Otwórz **Dodaj lub zmień sekret** i podaj sekcję (`github`), klucz (`token`) i wartość. Albo wybierz **Importuj z pliku**.
2. Ustaw hasło główne na stronie **Ochrona** i utwórz token dla każdego narzędzia.
3. Czytaj sekrety w skryptach. Wartość trafia do polecenia i jest ukryta w jego wyniku:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

Narzędzia AI używają tego samego tokena przez MCP. Widzą nazwy, nigdy wartości:

```bash
claude mcp add secrets -e SECRETS_TOKEN=swt_... -- secrets-webui-mcp
```

Pomoc krok po kroku, ustawienia i częste pytania: [podręcznik](../../docs/USER_GUIDE.md) (po angielsku).

## Bezpieczeństwo

- **Bez hasła głównego sejf jest zwykłym plikiem tekstowym.** Może go odczytać każdy program na Twoim koncie. Tokeny i pytania działają tylko z hasłem.
- **Zapomnianego hasła nikt nie odzyska.**
- **O tym, co stanie się z wartością, decyduje polecenie.** Ukryty wynik nie powstrzyma go przed jej wysłaniem. Zezwalaj tylko na to, czemu ufasz.
- **Trzymaj aplikację na swoim komputerze.** Nie jest przeznaczona do dostępu z sieci.
- **Skan umiejętności szuka wzorców.** Nie dowodzi, że umiejętność jest bezpieczna.

Szczegóły i zgłaszanie problemów: [SECURITY.md](../../SECURITY.md) (po angielsku).

## Współpraca

Zgłoszenia błędów, pomysły i lepsze tłumaczenia są mile widziane: [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Licencja

Copyright (C) 2026 vasylm1. Wolne oprogramowanie na licencji [GNU Affero General Public License v3.0 lub nowszej](../../LICENSE). Możesz go używać, badać je, zmieniać i udostępniać. Jeśli je rozpowszechniasz lub pozwalasz innym korzystać ze zmienionej wersji przez sieć, musisz udostępnić kod źródłowy na tej samej licencji. Bez gwarancji.
