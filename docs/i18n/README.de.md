# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · **Deutsch** · [简体中文](README.zh.md) · [Українська](README.uk.md) · [Polski](README.pl.md) · [Français](README.fr.md) · [Español](README.es.md)

Eine kleine Web-App, die Ihre API-Schlüssel, Tokens und Passwörter in einer Datei auf Ihrem eigenen Rechner aufbewahrt. Außerdem installiert sie Skills für Claude Code und Codex und prüft jeden vorher auf Risiken.

![Die Seite Secrets mit Beispieldaten](../images/secrets.png)

## Funktionen

- **Secrets:** Werte bleiben verdeckt, bis Sie Anzeigen wählen, und werden nach 45 Sekunden wieder verdeckt. Suchen, kopieren, bearbeiten, mehrzeilige Werte wie SSH-Schlüssel.
- **Sicherungen:** Vor jeder Änderung wird die vorige Version gespeichert. Die neuesten 20 bleiben erhalten.
- **Skills:** lädt Skills aus Git-Repositorys Ihrer Wahl, sucht nach riskanten Mustern und kopiert sie in Claude Code und Codex.
- **Sieben Sprachen:** Englisch, Deutsch, Chinesisch, Ukrainisch, Polnisch, Französisch und Spanisch. Prüfergebnisse und Skill-Beschreibungen bleiben in ihrer Originalsprache.
- **Privat:** kein Konto, kein Tracking, keine Anfragen nach außen. Die App geht nur online, wenn Sie Quellen aktualisieren wählen.

## Installation

Sie brauchen Python 3.11 oder neuer und git, unter macOS oder Linux. Unter Windows verwenden Sie WSL oder Docker.

```bash
git clone https://github.com/vasylm1/secrets-webui.git
cd secrets-webui
./run.sh
```

Öffnen Sie http://127.0.0.1:8766. Der erste Start dauert etwas länger, weil die Abhängigkeiten in `.venv` installiert werden. Beenden mit Strg+C.

### Mit Docker

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

## Verwendung

1. Öffnen Sie **Secret hinzufügen oder ändern**, geben Sie Abschnitt (`github`), Schlüssel (`token`) und Wert ein und speichern Sie.
2. Wählen Sie einen Abschnitt, um seine Schlüssel zu sehen. Jeden Wert können Sie anzeigen, kopieren, bearbeiten oder löschen.
3. Für Skills öffnen Sie **Skills**, wählen **Quellen aktualisieren**, markieren Skills und importieren sie. Starten Sie in Ihrem Werkzeug eine neue Sitzung, um sie zu laden.

Auch Skripte können ein Secret lesen:

```bash
TOKEN=$(curl -s "http://127.0.0.1:8766/api/secret?section=github&key=token" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["value"])')
```

Die vollständige API ist unter `/openapi.json` beschrieben.

Schritt-für-Schritt-Hilfe und häufige Fragen: [User guide](../USER_GUIDE.md) (Englisch).

## Einstellungen

Setzen Sie diese Umgebungsvariablen vor dem Start.

| Name | Standard | Bedeutung |
|---|---|---|
| `SECRETS_DIR` | `~/.secrets` | Ordner mit `secrets.md` und `backups/` |
| `PORT` | `8766` | Port auf 127.0.0.1 |
| `SECRETS_BACKUPS` | `20` | Anzahl früherer Versionen; `0` schaltet Sicherungen aus |
| `ALLOWED_HOSTS` | leer | Weitere erlaubte Hostnamen, durch Kommas getrennt |

Für eigene Skill-Quellen kopieren Sie `sources.example.json` nach `data/sources.json` und passen die Datei an.

## Sicherheit

- **Die Datei ist nicht verschlüsselt.** `secrets.md` ist reiner Text, den nur Ihr Benutzerkonto lesen kann. Aktivieren Sie die Festplattenverschlüsselung und halten Sie den Ordner aus der Cloud-Synchronisierung heraus.
- **Es gibt keine Anmeldung.** Jedes Programm unter Ihrem Konto kann die Secrets lesen. Machen Sie die App nicht im Netzwerk erreichbar.
- **Websites bleiben draußen.** Anfragen von anderen Seiten und von unbekannten Hostnamen werden abgelehnt.
- **Gelöschte Secrets bleiben in den Sicherungen**, bis neuere Versionen sie ersetzen. Ist ein Secret bekannt geworden, ändern Sie es beim Anbieter.
- **Die Skill-Prüfung ist eine Mustersuche.** Sie findet häufige Probleme, beweist aber nicht, dass ein Skill sicher ist.

Sicherheitsproblem gefunden? Siehe [SECURITY.md](../../SECURITY.md) (Englisch).

## Entwicklung

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

Siehe [CONTRIBUTING.md](../../CONTRIBUTING.md) (Englisch).

## Lizenz

Copyright (C) 2026 vasylm1. Freie Software unter der [GNU Affero General Public License v3.0 oder neuer](../../LICENSE). Sie dürfen sie nutzen, untersuchen, ändern und weitergeben. Wenn Sie sie verbreiten oder anderen eine geänderte Version über ein Netzwerk bereitstellen, müssen Sie den Quellcode unter derselben Lizenz anbieten. Es gibt keine Gewährleistung. Verbindlich ist der englische Lizenztext.
