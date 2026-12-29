<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Agent Hub" width="100%">
</picture>

# Local Agent Hub

[![Tests](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · **Deutsch** · [简体中文](README.zh.md) · [Українська](README.uk.md) · [Polski](README.pl.md) · [Français](README.fr.md) · [Español](README.es.md)

Eine lokale Secrets-API für Ihre Skripte und KI-Agenten. Schlüssel, Tokens und Passwörter bleiben in einem verschlüsselten Tresor auf Ihrem Rechner, und jedes Werkzeug bekommt nur, was Sie erlauben. Dieselbe App verwaltet die Skills Ihrer Agenten und die Dateien, die sie über Sie lesen.

![Schlüssel suchen und kopieren, Hauptpasswort setzen, Token erstellen und die Rückfrage eines Werkzeugs beantworten](../../docs/images/demo.gif)

## Funktionen

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>Eine lokale API</b><br>Eine Anfrage liefert einen Wert oder einen ganzen Abschnitt, für jede Sprache, jedes Werkzeug und jeden Agenten. Ein Befehl hält Werte aus der Ausgabe heraus.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>Ein Token pro Werkzeug</b><br>Jedes Skript und jeder KI-Agent bekommt ein eigenes Token für die gewählten Abschnitte. Es kann von selbst ablaufen und speichert Werte nur, wenn Sie es erlauben.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>Erst fragen</b><br>Bei heiklen Abschnitten fragt der Browser, bevor ein Werkzeug den Wert bekommt.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>Verschlüsselung</b><br>Ein Hauptpasswort verschlüsselt den Tresor mit AES-256. Ein Wiederherstellungsschlüssel auf Papier hilft, wenn Sie es vergessen.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>Protokoll</b><br>Wer wann was gelesen hat. Niemals die Werte.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>Ablaufdaten</b><br>Eine Erinnerung 14 Tage bevor ein Schlüssel abläuft.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>Sicherungen</b><br>Die letzten 20 Versionen bleiben erhalten. Wiederherstellen mit einem Klick.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>Import und Export</b><br>Aus <code>.env</code>, Bitwarden und 1Password. Jeder Abschnitt wieder als <code>.env</code>.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>Eigene Ordnung</b><br>Kategorien, Farben und Symbole nach Wunsch.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/doc.svg" width="22" alt=""><br><b>Ihre Dateien</b><br>Was Ihre Agenten über Sie lesen: wer Sie sind, Ihre Regeln, Ihr Ton. An einem Ort lesen, ändern, ergänzen und löschen. Frühere Texte bleiben erhalten.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/edit.svg" width="22" alt=""><br><b>Skill schreiben</b><br>Ein Name, wann er gebraucht wird und die Schritte. Er wird geprüft wie jeder andere und kommt in die gewählten Werkzeuge.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/zap.svg" width="22" alt=""><br><b>Nichts im Chat</b><br>In Claude Code zeigt ein Filter den Namen eines Geheimnisses statt des Werts, auch wenn ein Befehl fehlschlägt. Ein fertiger Skill zeigt Agenten, wie sie Ihre Schlüssel benutzen.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>Skills</b><br>Skills für Claude Code, Codex, Hermes und andere KI-Werkzeuge hinzufügen. Jeder wird zuerst auf Risiken geprüft.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>Sieben Sprachen</b><br>Englisch, Deutsch, Chinesisch, Ukrainisch, Polnisch, Französisch und Spanisch.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>Privat</b><br>Kein Konto, kein Tracking. Online geht die App nur, wenn Sie Skills über einen Link hinzufügen oder aktualisieren.</td>
</tr>
</table>

## Skills und Ihre Dateien

![Skills ansehen, einen schreiben, in mehrere Werkzeuge installieren, dann die Dateien lesen und ändern, die Agenten über Sie lesen](../../docs/images/skills.gif)

Wenn Sie die Seite nicht brauchen, blenden Sie sie unter **Schutz**, **Einstellungen** aus.

- **Sammeln.** Fügen Sie Skills über einen Link oder eine Datei hinzu, oder wählen Sie **Skill schreiben**. Jeder wird auf Risiken geprüft.
- **Installieren.** Wählen Sie Ihre Werkzeuge und klicken Sie auf **Importieren**. **Mit meinen Tools abgleichen** übernimmt Skills, die ein Agent erstellt hat, und aktualisiert ältere Kopien.
- **Sagen Sie Ihren Agenten, wer Sie sind.** **Meine Dateien** zeigt `CLAUDE.md`, `AGENTS.md`, `SOUL.md` und Ihren eigenen Ordner, zum Beispiel mit `about-me.md` und `decisions.md`. Nennen Sie den Ordner in einem Skill oder in Ihren Regeln, dann liest der Agent ihn, bevor er für Sie schreibt.

Der eigene Ordner ist eine Einstellung:

```bash
AGENT_FILES="About me=$HOME/persona" local-agent-hub
```

## Installation

Sie brauchen Python 3.11 oder neuer unter macOS oder Linux, und git für Skills per Link. Unter Windows nutzen Sie WSL oder Docker.

```bash
pipx install git+https://github.com/vasylm1/local-agent-hub
local-agent-hub
```

Öffnen Sie dann http://127.0.0.1:8766. Beenden mit Strg+C.

Aus dem Quellcode oder mit Docker:

```bash
git clone https://github.com/vasylm1/local-agent-hub.git && cd local-agent-hub
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.agents/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

Ihr KI-Agent kann die Installation übernehmen und fragt Sie nach dem Rest. Geben Sie ihm diese Seite: [Einrichtung für Agenten](../../local_agent_hub/agent_skill/use-my-secrets/references/setup.md) (Englisch).

### Ausprobieren

Beispieldaten in einem temporären Ordner, der beim Beenden verschwindet:

```bash
local-agent-hub --demo
```

## Verwendung

1. Öffnen Sie **Secret hinzufügen oder ändern** und geben Sie Abschnitt (`github`), Schlüssel (`token`) und Wert ein. Oder wählen Sie **Aus Datei importieren**.
2. Setzen Sie unter **Schutz** ein Hauptpasswort und erstellen Sie auf der Seite **API** für jedes Werkzeug ein Token.
3. Lesen Sie Secrets in Ihren Skripten. Der Wert geht an den Befehl und wird in dessen Ausgabe verborgen:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

Oder fragen Sie die API direkt. Die Seite **API** zeigt fertige Beispiele für Ihre eigenen Secrets in curl, Python, JavaScript und n8n und einen Text für die Anweisungen eines KI-Agenten:

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
```

Schritt-für-Schritt-Hilfe, Einstellungen und häufige Fragen: [Benutzerhandbuch](../../docs/USER_GUIDE.md) (Englisch).

## Sicherheit

- **Ohne Hauptpasswort ist der Tresor eine Klartextdatei.** Jedes Programm unter Ihrem Konto kann sie lesen. Tokens und Rückfragen funktionieren nur mit Passwort.
- **Wenn Sie Passwort und Wiederherstellungsschlüssel verlieren, kann niemand den Tresor öffnen.**
- **Der Befehl entscheidet, was mit dem Wert geschieht.** Eine verborgene Ausgabe hindert ihn nicht daran, den Wert zu versenden. Erlauben Sie nur, was Sie für vertrauenswürdig halten.
- **Lassen Sie die App auf Ihrem Rechner.** Sie ist nicht für den Zugriff aus einem Netzwerk gedacht.
- **Die Skill-Prüfung sucht nach Mustern.** Sie beweist nicht, dass ein Skill sicher ist.

Details und wie Sie ein Problem melden: [SECURITY.md](../../SECURITY.md) (Englisch).

## Mitmachen

Fehlerberichte, Ideen und bessere Übersetzungen sind willkommen: [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Lizenz

Copyright (C) 2026 vasylm1. Freie Software unter der [GNU Affero General Public License v3.0 oder neuer](../../LICENSE). Sie dürfen sie nutzen, untersuchen, ändern und weitergeben. Wenn Sie sie verbreiten oder andere eine geänderte Version über ein Netzwerk nutzen lassen, müssen Sie den Quellcode unter derselben Lizenz anbieten. Es gibt keine Gewährleistung.

Erstellt von [Vasyl Madei](https://github.com/vasylm1) · [LinkedIn](https://www.linkedin.com/in/vasyl-madei)
