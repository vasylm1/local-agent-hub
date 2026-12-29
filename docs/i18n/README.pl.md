<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Agent Hub" width="100%">
</picture>

# Local Agent Hub

[![Tests](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · [Українська](README.uk.md) · **Polski** · [Français](README.fr.md) · [Español](README.es.md)

Lokalne API sekretów dla Twoich skryptów i agentów AI. Klucze, tokeny i hasła zostają w zaszyfrowanym sejfie na Twoim komputerze, a każde narzędzie dostaje tylko to, na co pozwolisz. Ta sama aplikacja dba o umiejętności Twoich agentów i o pliki, które czytają o Tobie.

![Wyszukanie i skopiowanie klucza, ustawienie hasła głównego, utworzenie tokena i odpowiedź na pytanie narzędzia](../../docs/images/demo.gif)

## Co potrafi

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>Lokalne API</b><br>Jedno żądanie zwraca wartość albo całą sekcję, w dowolnym języku, narzędziu lub agencie. Osobne polecenie ukrywa wartości w wyniku.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>Token dla każdego narzędzia</b><br>Każdy skrypt lub agent AI ma własny token do wybranych sekcji. Może sam wygasnąć i zapisuje wartości tylko za Twoją zgodą.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>Najpierw zapytaj</b><br>Przy wrażliwych sekcjach przeglądarka pyta Cię, zanim narzędzie dostanie wartość.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>Szyfrowanie</b><br>Hasło główne szyfruje sejf algorytmem AES-256. Jeśli je zapomnisz, pomoże klucz odzyskiwania na papierze.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>Dziennik aktywności</b><br>Kto, co i kiedy odczytał. Nigdy same wartości.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>Daty ważności</b><br>Przypomnienie 14 dni przed wygaśnięciem klucza.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>Kopie zapasowe</b><br>Zachowuje 20 poprzednich wersji. Przywracasz jednym kliknięciem.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>Import i eksport</b><br>Z <code>.env</code>, Bitwarden i 1Password. Każda sekcja z powrotem do <code>.env</code>.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>Własny porządek</b><br>Kategorie, kolory i ikony według uznania.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/doc.svg" width="22" alt=""><br><b>Twoje pliki</b><br>Co agenci czytają o Tobie: kim jesteś, Twoje zasady, Twój ton. Czytaj, zmieniaj, dodawaj i usuwaj w jednym miejscu. Wcześniejsze teksty zostają.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/edit.svg" width="22" alt=""><br><b>Napisz umiejętność</b><br>Nazwa, kiedy jej używać i kolejne kroki. Jest sprawdzana jak każda inna i trafia do zaznaczonych narzędzi.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/zap.svg" width="22" alt=""><br><b>Nic w czacie</b><br>W Claude Code filtr pokazuje nazwę sekretu zamiast wartości, także gdy polecenie się nie powiedzie. Gotowy skill uczy agentów, jak używać Twoich kluczy.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>Umiejętności</b><br>Dodawaj umiejętności do Claude Code, Codex, Hermes i innych narzędzi AI. Każda jest najpierw sprawdzana pod kątem ryzyka.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>Siedem języków</b><br>Angielski, niemiecki, chiński, ukraiński, polski, francuski i hiszpański.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>Prywatność</b><br>Bez konta i śledzenia. Aplikacja łączy się z internetem tylko, gdy dodajesz lub aktualizujesz umiejętności z linku.</td>
</tr>
</table>

## Umiejętności i Twoje pliki

![Przegląd umiejętności, napisanie własnej, instalacja w kilku narzędziach, a potem czytanie i zmiana plików, które agenci czytają o Tobie](../../docs/images/skills.gif)

Jeśli nie potrzebujesz tej strony, ukryj ją w części **Ochrona**, **Preferencje**.

- **Zbieraj.** Dodaj umiejętności z linku lub pliku albo wybierz **Napisz umiejętność**. Każda jest sprawdzana pod kątem ryzyka.
- **Instaluj.** Zaznacz swoje narzędzia i wybierz **Importuj**. **Synchronizuj z moimi narzędziami** zbiera umiejętności utworzone przez agenta i aktualizuje starsze kopie.
- **Powiedz agentom, kim jesteś.** **Moje pliki** pokazują `CLAUDE.md`, `AGENTS.md`, `SOUL.md` i Twój własny folder, na przykład z `about-me.md` i `decisions.md`. Wymień folder w umiejętności lub w swoich zasadach, a agent przeczyta go, zanim coś dla Ciebie napisze.

Własny folder podajesz w ustawieniu:

```bash
AGENT_FILES="About me=$HOME/persona" local-agent-hub
```

## Instalacja

Potrzebujesz Pythona 3.11 lub nowszego na macOS lub Linuksie, a do umiejętności z linku także git. W Windows użyj WSL lub Dockera.

```bash
pipx install git+https://github.com/vasylm1/local-agent-hub
local-agent-hub
```

Następnie otwórz http://127.0.0.1:8766. Zatrzymanie: Ctrl+C.

Z kodu źródłowego lub przez Dockera:

```bash
git clone https://github.com/vasylm1/local-agent-hub.git && cd local-agent-hub
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.agents/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

Twój agent AI może przeprowadzić instalację i zapytać Cię o resztę. Daj mu tę stronę: [instrukcja dla agentów](../../local_agent_hub/agent_skill/use-my-secrets/references/setup.md) (po angielsku).

### Wypróbuj

Zmyślone dane w folderze tymczasowym, który znika po zatrzymaniu:

```bash
local-agent-hub --demo
```

## Użycie

1. Otwórz **Dodaj lub zmień sekret** i podaj sekcję (`github`), klucz (`token`) i wartość. Albo wybierz **Importuj z pliku**.
2. Ustaw hasło główne na stronie **Ochrona**, a na stronie **API** utwórz token dla każdego narzędzia.
3. Czytaj sekrety w skryptach. Wartość trafia do polecenia i jest ukryta w jego wyniku:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

Możesz też pytać API bezpośrednio. Strona **API** ma gotowe przykłady dla Twoich sekretów w curl, Pythonie, JavaScripcie i n8n oraz tekst do instrukcji agenta AI:

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
```

Pomoc krok po kroku, ustawienia i częste pytania: [podręcznik](../../docs/USER_GUIDE.md) (po angielsku).

## Bezpieczeństwo

- **Bez hasła głównego sejf jest zwykłym plikiem tekstowym.** Może go odczytać każdy program na Twoim koncie. Tokeny i pytania działają tylko z hasłem.
- **Jeśli stracisz i hasło, i klucz odzyskiwania, nikt nie otworzy sejfu.**
- **O tym, co stanie się z wartością, decyduje polecenie.** Ukryty wynik nie powstrzyma go przed jej wysłaniem. Zezwalaj tylko na to, czemu ufasz.
- **Trzymaj aplikację na swoim komputerze.** Nie jest przeznaczona do dostępu z sieci.
- **Skan umiejętności szuka wzorców.** Nie dowodzi, że umiejętność jest bezpieczna.

Szczegóły i zgłaszanie problemów: [SECURITY.md](../../SECURITY.md) (po angielsku).

## Współpraca

Zgłoszenia błędów, pomysły i lepsze tłumaczenia są mile widziane: [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Licencja

Copyright (C) 2026 vasylm1. Wolne oprogramowanie na licencji [GNU Affero General Public License v3.0 lub nowszej](../../LICENSE). Możesz go używać, badać je, zmieniać i udostępniać. Jeśli je rozpowszechniasz lub pozwalasz innym korzystać ze zmienionej wersji przez sieć, musisz udostępnić kod źródłowy na tej samej licencji. Bez gwarancji.

Autor: [Vasyl Madei](https://github.com/vasylm1) · [LinkedIn](https://www.linkedin.com/in/vasyl-madei)
