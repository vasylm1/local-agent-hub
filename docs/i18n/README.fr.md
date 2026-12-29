<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Agent Hub" width="100%">
</picture>

# Local Agent Hub

[![Tests](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · [Українська](README.uk.md) · [Polski](README.pl.md) · **Français** · [Español](README.es.md)

Une API de secrets locale pour vos scripts et agents d’IA. Clés, jetons et mots de passe restent dans un coffre chiffré sur votre ordinateur, et chaque outil ne reçoit que ce que vous autorisez. La même application s’occupe des compétences de vos agents et des fichiers qu’ils lisent sur vous.

![Chercher et copier une clé, définir un mot de passe principal, créer un jeton et répondre à la demande d’un outil](../../docs/images/demo.gif)

## Fonctions

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>Une API locale</b><br>Une requête renvoie une valeur ou toute une section, depuis tout langage, outil ou agent. Une commande garde les valeurs hors de la sortie.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>Un jeton par outil</b><br>Chaque script ou agent d’IA a son propre jeton pour les sections choisies. Il peut expirer tout seul et n’enregistre des valeurs que si vous l’autorisez.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>Me demander d’abord</b><br>Pour les sections sensibles, le navigateur vous demande avant de donner la valeur à un outil.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>Chiffrement</b><br>Un mot de passe principal chiffre le coffre en AES-256. Une clé de secours sur papier vous aide si vous l’oubliez.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>Journal d’activité</b><br>Qui a lu quoi, et quand. Jamais les valeurs.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>Dates d’expiration</b><br>Un rappel 14 jours avant la fin d’une clé.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>Sauvegardes</b><br>Les 20 versions précédentes sont gardées. Restauration en un clic.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>Import et export</b><br>Depuis <code>.env</code>, Bitwarden et 1Password. Toute section vers <code>.env</code>.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>Votre classement</b><br>Catégories, couleurs et icônes à votre goût.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/doc.svg" width="22" alt=""><br><b>Vos fichiers</b><br>Ce que vos agents lisent sur vous : qui vous êtes, vos règles, votre ton. Lisez-les, modifiez-les, ajoutez-en et supprimez-les au même endroit. Les textes précédents sont conservés.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/edit.svg" width="22" alt=""><br><b>Écrire une compétence</b><br>Un nom, quand l’utiliser et les étapes. Elle est analysée comme les autres et va dans les outils cochés.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/zap.svg" width="22" alt=""><br><b>Rien dans le chat</b><br>Dans Claude Code, un filtre montre le nom d’un secret à la place de sa valeur, même quand une commande échoue. Un skill prêt à l’emploi apprend aux agents à utiliser vos clés.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>Compétences</b><br>Ajoutez des compétences à Claude Code, Codex, Hermes et d’autres outils d’IA. Chacune est d’abord analysée.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>Sept langues</b><br>Anglais, allemand, chinois, ukrainien, polonais, français et espagnol.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>Privé</b><br>Ni compte ni suivi. L’application ne va en ligne que lorsque vous ajoutez ou mettez à jour des compétences par lien.</td>
</tr>
</table>

## Compétences et vos fichiers

![Parcourir les compétences, en écrire une, l’installer dans plusieurs outils, puis lire et modifier les fichiers que les agents lisent sur vous](../../docs/images/skills.gif)

Si vous n’avez pas besoin de cette page, masquez-la sous **Protection**, **Préférences**.

- **Rassembler.** Ajoutez des compétences depuis un lien ou un fichier, ou choisissez **Écrire une compétence**. Chacune est analysée.
- **Installer.** Cochez vos outils et cliquez sur **Importer**. **Synchroniser avec mes outils** récupère les compétences créées par un agent et met à jour les copies plus anciennes.
- **Dites à vos agents qui vous êtes.** **Mes fichiers** montre `CLAUDE.md`, `AGENTS.md`, `SOUL.md` et votre propre dossier, par exemple avec `about-me.md` et `decisions.md`. Nommez ce dossier dans une compétence ou dans vos règles, et l’agent le lit avant d’écrire pour vous.

Votre propre dossier est un réglage :

```bash
AGENT_FILES="About me=$HOME/persona" local-agent-hub
```

## Installation

Il faut Python 3.11 ou plus récent sous macOS ou Linux, et git pour les compétences par lien. Sous Windows, utilisez WSL ou Docker.

```bash
pipx install git+https://github.com/vasylm1/local-agent-hub
local-agent-hub
```

Ouvrez ensuite http://127.0.0.1:8766. Arrêt avec Ctrl+C.

Depuis le code source, ou avec Docker :

```bash
git clone https://github.com/vasylm1/local-agent-hub.git && cd local-agent-hub
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.agents/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

Votre agent IA peut faire l’installation et vous demander le reste. Donnez-lui cette page : [guide d’installation pour agents](../../local_agent_hub/agent_skill/use-my-secrets/references/setup.md) (en anglais).

### Essayer

Des données fictives dans un dossier temporaire, effacé à l’arrêt :

```bash
local-agent-hub --demo
```

## Utilisation

1. Ouvrez **Ajouter ou modifier un secret** et saisissez une section (`github`), une clé (`token`) et la valeur. Ou choisissez **Importer depuis un fichier**.
2. Définissez un mot de passe principal sous **Protection**, puis créez un jeton par outil sur la page **API**.
3. Lisez les secrets dans vos scripts. La valeur va à la commande et reste masquée dans sa sortie :

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

Ou interrogez l’API directement. La page **API** propose des exemples prêts pour vos propres secrets en curl, Python, JavaScript et n8n, et un texte à coller dans les instructions d’un agent d’IA :

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
```

Aide pas à pas, réglages et questions fréquentes : [guide](../../docs/USER_GUIDE.md) (en anglais).

## Sécurité

- **Sans mot de passe principal, le coffre est un fichier texte lisible.** Tout programme de votre compte peut le lire. Jetons et demandes exigent un mot de passe.
- **Si vous perdez le mot de passe et la clé de secours, personne ne pourra ouvrir le coffre.**
- **La commande décide de ce que devient la valeur.** Masquer la sortie n’empêche pas de l’envoyer ailleurs. N’autorisez que ce qui mérite votre confiance.
- **Gardez l’application sur votre ordinateur.** Elle n’est pas faite pour être accessible depuis un réseau.
- **L’analyse des compétences cherche des motifs.** Elle ne prouve pas qu’une compétence est sûre.

Détails et signalement d’un problème : [SECURITY.md](../../SECURITY.md) (en anglais).

## Participer

Rapports d’erreur, idées et meilleures traductions sont les bienvenus : [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Licence

Copyright (C) 2026 vasylm1. Logiciel libre sous [GNU Affero General Public License v3.0 ou ultérieure](../../LICENSE). Vous pouvez l’utiliser, l’étudier, le modifier et le partager. Si vous le distribuez, ou laissez d’autres utiliser une version modifiée par un réseau, vous devez leur proposer le code source sous la même licence. Aucune garantie.

Créé par [Vasyl Madei](https://github.com/vasylm1) · [LinkedIn](https://www.linkedin.com/in/vasyl-madei)
