<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Secrets Manager" width="100%">
</picture>

# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · [Українська](README.uk.md) · [Polski](README.pl.md) · **Français** · [Español](README.es.md)

Garde vos clés API, jetons et mots de passe dans un coffre chiffré sur votre propre ordinateur. Vos scripts et outils d’IA ne reçoivent que ce que vous autorisez.

![Chercher et copier une clé, définir un mot de passe principal, créer un jeton et répondre à la demande d’un outil](../../docs/images/demo.gif)

## Fonctions

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>Chiffrement</b><br>Un mot de passe principal chiffre le coffre en AES-256. Facultatif, mais conseillé.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>Un jeton par outil</b><br>Chaque script ou outil d’IA a son propre jeton et ne lit que les sections choisies.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>Me demander d’abord</b><br>Pour les sections sensibles, le navigateur vous demande avant de donner la valeur à un outil.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>Journal d’activité</b><br>Qui a lu quoi, et quand. Jamais les valeurs.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>Dates d’expiration</b><br>Un rappel 14 jours avant la fin d’une clé.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>Sauvegardes</b><br>Les 20 versions précédentes sont gardées. Restauration en un clic.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>Import et export</b><br>Depuis <code>.env</code>, Bitwarden et 1Password. Toute section vers <code>.env</code>.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>Votre classement</b><br>Catégories, couleurs et icônes à votre goût.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>Ligne de commande et MCP</b><br>Utilisez un secret dans une commande sans le voir, y compris depuis un outil d’IA.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>Compétences</b><br>Ajoutez des compétences pour Claude Code et Codex par lien ou fichier. Chacune est d’abord analysée.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>Sept langues</b><br>Anglais, allemand, chinois, ukrainien, polonais, français et espagnol.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>Privé</b><br>Ni compte ni suivi. L’application ne va en ligne que lorsque vous ajoutez ou mettez à jour des compétences par lien.</td>
</tr>
</table>

## Installation

Il faut Python 3.11 ou plus récent sous macOS ou Linux, et git pour les compétences par lien. Sous Windows, utilisez WSL ou Docker.

```bash
pipx install git+https://github.com/vasylm1/secrets-webui
secrets-webui
```

Ouvrez ensuite http://127.0.0.1:8766. Arrêt avec Ctrl+C.

Depuis le code source, ou avec Docker :

```bash
git clone https://github.com/vasylm1/secrets-webui.git && cd secrets-webui
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

### Essayer

Des données fictives dans un dossier temporaire, effacé à l’arrêt :

```bash
secrets-webui --demo
```

## Utilisation

1. Ouvrez **Ajouter ou modifier un secret** et saisissez une section (`github`), une clé (`token`) et la valeur. Ou choisissez **Importer depuis un fichier**.
2. Définissez un mot de passe principal sous **Protection**, puis créez un jeton par outil.
3. Lisez les secrets dans vos scripts. La valeur va à la commande et reste masquée dans sa sortie :

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

Les outils d’IA utilisent le même jeton par MCP. Ils voient les noms, jamais les valeurs :

```bash
claude mcp add secrets -e SECRETS_TOKEN=swt_... -- secrets-webui-mcp
```

Aide pas à pas, réglages et questions fréquentes : [guide](../../docs/USER_GUIDE.md) (en anglais).

## Sécurité

- **Sans mot de passe principal, le coffre est un fichier texte lisible.** Tout programme de votre compte peut le lire. Jetons et demandes exigent un mot de passe.
- **Personne ne peut récupérer un mot de passe oublié.**
- **La commande décide de ce que devient la valeur.** Masquer la sortie n’empêche pas de l’envoyer ailleurs. N’autorisez que ce qui mérite votre confiance.
- **Gardez l’application sur votre ordinateur.** Elle n’est pas faite pour être accessible depuis un réseau.
- **L’analyse des compétences cherche des motifs.** Elle ne prouve pas qu’une compétence est sûre.

Détails et signalement d’un problème : [SECURITY.md](../../SECURITY.md) (en anglais).

## Participer

Rapports d’erreur, idées et meilleures traductions sont les bienvenus : [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Licence

Copyright (C) 2026 vasylm1. Logiciel libre sous [GNU Affero General Public License v3.0 ou ultérieure](../../LICENSE). Vous pouvez l’utiliser, l’étudier, le modifier et le partager. Si vous le distribuez, ou laissez d’autres utiliser une version modifiée par un réseau, vous devez leur proposer le code source sous la même licence. Aucune garantie.
