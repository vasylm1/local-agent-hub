# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · [Українська](README.uk.md) · **Polski** · [Français](README.fr.md) · [Español](README.es.md)

Mała aplikacja webowa, która trzyma klucze API, tokeny i hasła w jednym pliku na Twoim komputerze. Instaluje też umiejętności (skills) dla Claude Code i Codex, a każdą z nich najpierw sprawdza pod kątem ryzyka.

![Strona sekretów z przykładowymi danymi](../images/secrets.png)

## Co potrafi

- **Sekrety:** wartości są ukryte, dopóki nie wybierzesz Pokaż, i po 45 sekundach znów się ukrywają. Wyszukiwanie, kopiowanie, edycja, wartości wieloliniowe, np. klucze SSH.
- **Kopie zapasowe:** przed każdą zmianą zapisywana jest poprzednia wersja. Zostaje 20 najnowszych.
- **Umiejętności:** pobiera je z wybranych repozytoriów git, szuka ryzykownych wzorców i kopiuje do Claude Code i Codex.
- **Siedem języków:** angielski, niemiecki, chiński, ukraiński, polski, francuski i hiszpański. Wyniki skanu i opisy umiejętności pozostają w oryginalnym języku.
- **Prywatność:** bez konta, śledzenia i zapytań na zewnątrz. Aplikacja łączy się z internetem tylko wtedy, gdy wybierzesz Aktualizuj źródła.

## Instalacja

Potrzebujesz Pythona 3.11 lub nowszego i gita, na macOS lub Linuksie. W Windows użyj WSL albo Dockera.

```bash
git clone https://github.com/vasylm1/secrets-webui.git
cd secrets-webui
./run.sh
```

Otwórz http://127.0.0.1:8766. Pierwsze uruchomienie trwa trochę dłużej, bo zależności instalują się w `.venv`. Zatrzymanie: Ctrl+C.

### Z Dockerem

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

## Używanie

1. Otwórz **Dodaj lub zmień sekret**, wpisz sekcję (`github`), klucz (`token`) i wartość, a potem zapisz.
2. Wybierz sekcję, aby zobaczyć jej klucze. Każdą wartość możesz pokazać, skopiować, edytować lub usunąć.
3. Aby dodać umiejętności, otwórz **Umiejętności**, wybierz **Aktualizuj źródła**, zaznacz je i zaimportuj. Zacznij nową sesję w swoim narzędziu, aby je wczytać.

Skrypty też mogą odczytać sekret:

```bash
TOKEN=$(curl -s "http://127.0.0.1:8766/api/secret?section=github&key=token" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["value"])')
```

Pełny opis API znajdziesz pod `/openapi.json`.

Pomoc krok po kroku i częste pytania: [User guide](../USER_GUIDE.md) (po angielsku).

## Ustawienia

Ustaw te zmienne środowiskowe przed uruchomieniem.

| Nazwa | Domyślnie | Znaczenie |
|---|---|---|
| `SECRETS_DIR` | `~/.secrets` | Folder z `secrets.md` i `backups/` |
| `PORT` | `8766` | Port na 127.0.0.1 |
| `SECRETS_BACKUPS` | `20` | Liczba poprzednich wersji; `0` wyłącza kopie |
| `ALLOWED_HOSTS` | puste | Dodatkowe dozwolone nazwy hostów, po przecinku |

Aby wybrać własne źródła umiejętności, skopiuj `sources.example.json` do `data/sources.json` i zmień jego treść.

## Bezpieczeństwo

- **Plik nie jest szyfrowany.** `secrets.md` to zwykły tekst, który może czytać tylko Twoje konto. Włącz szyfrowanie dysku i nie synchronizuj tego folderu z chmurą.
- **Nie ma logowania.** Każdy program działający na Twoim koncie może odczytać sekrety. Nie udostępniaj aplikacji w sieci.
- **Inne strony nie mają dostępu.** Zapytania z innych witryn i nieznanych nazw hostów są odrzucane.
- **Usunięte sekrety zostają w kopiach zapasowych**, dopóki nie zastąpią ich nowsze wersje. Jeśli sekret wyciekł, zmień go w usłudze, która go wydała.
- **Skan umiejętności to wyszukiwanie wzorców.** Wykrywa typowe problemy, ale nie dowodzi, że umiejętność jest bezpieczna.

Znasz lukę w zabezpieczeniach? Zobacz [SECURITY.md](../../SECURITY.md) (po angielsku).

## Rozwój

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

Zobacz [CONTRIBUTING.md](../../CONTRIBUTING.md) (po angielsku).

## Licencja

Copyright (C) 2026 vasylm1. Wolne oprogramowanie na licencji [GNU Affero General Public License w wersji 3.0 lub nowszej](../../LICENSE). Możesz go używać, badać je, zmieniać i udostępniać. Jeśli je rozpowszechniasz albo udostępniasz innym zmienioną wersję przez sieć, musisz zaoferować im kod źródłowy na tej samej licencji. Program nie jest objęty gwarancją. Wiążący jest angielski tekst licencji.
