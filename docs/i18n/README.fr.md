# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · [Українська](README.uk.md) · [Polski](README.pl.md) · **Français** · [Español](README.es.md)

Une petite application web qui garde vos clés d’API, jetons et mots de passe dans un seul fichier sur votre propre ordinateur. Elle installe aussi des compétences (skills) pour Claude Code et Codex, après avoir analysé les risques de chacune.

![La page des secrets avec des données d’exemple](../images/secrets.png)

## Fonctions

- **Secrets :** les valeurs restent masquées jusqu’à ce que vous choisissiez Afficher, puis se masquent après 45 secondes. Recherche, copie, modification, valeurs sur plusieurs lignes comme les clés SSH.
- **Sauvegardes :** chaque changement enregistre d’abord la version précédente. Les 20 plus récentes sont conservées.
- **Compétences :** télécharge des compétences depuis les dépôts git de votre choix, cherche des motifs à risque et les copie dans Claude Code et Codex.
- **Sept langues :** anglais, allemand, chinois, ukrainien, polonais, français et espagnol. Les résultats d’analyse et les descriptions restent dans leur langue d’origine.
- **Vie privée :** pas de compte, pas de suivi, pas de requête extérieure. L’application ne se connecte à Internet que si vous choisissez Mettre à jour les sources.

## Installation

Il vous faut Python 3.11 ou plus récent et git, sous macOS ou Linux. Sous Windows, utilisez WSL ou Docker.

```bash
git clone https://github.com/vasylm1/secrets-webui.git
cd secrets-webui
./run.sh
```

Ouvrez http://127.0.0.1:8766. Le premier démarrage est un peu plus long, car les dépendances s’installent dans `.venv`. Arrêtez avec Ctrl+C.

### Avec Docker

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

## Utilisation

1. Ouvrez **Ajouter ou modifier un secret**, saisissez une section (`github`), une clé (`token`) et la valeur, puis enregistrez.
2. Choisissez une section pour voir ses clés. Chaque valeur peut être affichée, copiée, modifiée ou supprimée.
3. Pour les compétences, ouvrez **Compétences**, choisissez **Mettre à jour les sources**, sélectionnez-les et importez-les. Ouvrez une nouvelle session dans votre outil pour les charger.

Un script peut aussi lire un secret :

```bash
TOKEN=$(curl -s "http://127.0.0.1:8766/api/secret?section=github&key=token" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["value"])')
```

L’API complète est décrite dans `/openapi.json`.

Aide pas à pas et questions fréquentes : [User guide](../USER_GUIDE.md) (en anglais).

## Réglages

Définissez ces variables d’environnement avant de démarrer.

| Nom | Par défaut | Signification |
|---|---|---|
| `SECRETS_DIR` | `~/.secrets` | Dossier contenant `secrets.md` et `backups/` |
| `PORT` | `8766` | Port sur 127.0.0.1 |
| `SECRETS_BACKUPS` | `20` | Versions précédentes à garder ; `0` désactive les sauvegardes |
| `ALLOWED_HOSTS` | vide | Autres noms d’hôte acceptés, séparés par des virgules |

Pour choisir vos propres sources de compétences, copiez `sources.example.json` vers `data/sources.json` et modifiez-le.

## Sécurité

- **Le fichier n’est pas chiffré.** `secrets.md` est du texte brut que seul votre compte peut lire. Activez le chiffrement du disque et ne synchronisez pas ce dossier dans le cloud.
- **Il n’y a pas de connexion.** Tout programme lancé avec votre compte peut lire les secrets. Ne rendez pas l’application accessible depuis le réseau.
- **Les sites web n’y ont pas accès.** Les requêtes d’autres sites et de noms d’hôte inconnus sont refusées.
- **Les secrets supprimés restent dans les sauvegardes** jusqu’à leur remplacement par des versions plus récentes. Si un secret a fuité, changez-le auprès du service concerné.
- **L’analyse des compétences est une recherche de motifs.** Elle repère les problèmes courants, mais ne prouve pas qu’une compétence est sûre.

Vous avez trouvé une faille ? Consultez [SECURITY.md](../../SECURITY.md) (en anglais).

## Développement

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

Consultez [CONTRIBUTING.md](../../CONTRIBUTING.md) (en anglais).

## Licence

Copyright (C) 2026 vasylm1. Logiciel libre sous [licence publique générale GNU Affero v3.0 ou ultérieure](../../LICENSE). Vous pouvez l’utiliser, l’étudier, le modifier et le partager. Si vous le distribuez, ou si vous donnez accès à une version modifiée par un réseau, vous devez proposer le code source sous la même licence. Il est fourni sans garantie. Seul le texte anglais de la licence fait foi.
