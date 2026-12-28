# Local Secrets Manager

[![Tests](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/secrets-webui/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · [Українська](README.uk.md) · [Polski](README.pl.md) · [Français](README.fr.md) · **Español**

Una pequeña aplicación web que guarda tus claves de API, tokens y contraseñas en un solo archivo en tu propio equipo. También instala habilidades (skills) para Claude Code y Codex, y antes analiza los riesgos de cada una.

![La página de secretos con datos de ejemplo](../images/secrets.png)

## Qué hace

- **Secretos:** los valores están ocultos hasta que eliges Mostrar y se ocultan de nuevo a los 45 segundos. Búsqueda, copia, edición y valores de varias líneas, como claves SSH.
- **Copias de seguridad:** cada cambio guarda antes la versión anterior. Se conservan las 20 más recientes.
- **Habilidades:** descarga habilidades de los repositorios git que elijas, busca patrones de riesgo y las copia en Claude Code y Codex.
- **Siete idiomas:** inglés, alemán, chino, ucraniano, polaco, francés y español. Los resultados del análisis y las descripciones quedan en su idioma original.
- **Privacidad:** sin cuenta, sin seguimiento y sin peticiones externas. La aplicación solo se conecta a internet cuando eliges Actualizar fuentes.

## Instalación

Necesitas Python 3.11 o posterior y git, en macOS o Linux. En Windows, usa WSL o Docker.

```bash
git clone https://github.com/vasylm1/secrets-webui.git
cd secrets-webui
./run.sh
```

Abre http://127.0.0.1:8766. El primer inicio tarda un poco más porque instala las dependencias en `.venv`. Detén la aplicación con Ctrl+C.

### Con Docker

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.codex/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

## Uso

1. Abre **Añadir o actualizar un secreto**, escribe una sección (`github`), una clave (`token`) y el valor, y guarda.
2. Elige una sección para ver sus claves. Puedes mostrar, copiar, editar o eliminar cada valor.
3. Para las habilidades, abre **Habilidades**, elige **Actualizar fuentes**, selecciónalas e impórtalas. Inicia una sesión nueva en tu herramienta para cargarlas.

Los scripts también pueden leer un secreto:

```bash
TOKEN=$(curl -s "http://127.0.0.1:8766/api/secret?section=github&key=token" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["value"])')
```

La API completa se describe en `/openapi.json`.

Ayuda paso a paso y preguntas frecuentes: [User guide](../USER_GUIDE.md) (en inglés).

## Ajustes

Define estas variables de entorno antes de iniciar.

| Nombre | Por defecto | Significado |
|---|---|---|
| `SECRETS_DIR` | `~/.secrets` | Carpeta con `secrets.md` y `backups/` |
| `PORT` | `8766` | Puerto en 127.0.0.1 |
| `SECRETS_BACKUPS` | `20` | Versiones anteriores que se conservan; `0` desactiva las copias |
| `ALLOWED_HOSTS` | vacío | Otros nombres de host aceptados, separados por comas |

Para elegir tus propias fuentes de habilidades, copia `sources.example.json` en `data/sources.json` y edítalo.

## Seguridad

- **El archivo no está cifrado.** `secrets.md` es texto sin formato que solo tu cuenta puede leer. Activa el cifrado del disco y no sincronices la carpeta con la nube.
- **No hay inicio de sesión.** Cualquier programa que se ejecute con tu cuenta puede leer los secretos. No hagas la aplicación accesible desde la red.
- **Los sitios web no tienen acceso.** Se rechazan las peticiones de otros sitios y de nombres de host desconocidos.
- **Los secretos eliminados siguen en las copias** hasta que versiones más nuevas las sustituyen. Si un secreto se ha filtrado, cámbialo en el servicio que lo emitió.
- **El análisis de habilidades es una búsqueda de patrones.** Detecta problemas comunes, pero no demuestra que una habilidad sea segura.

¿Has encontrado un problema de seguridad? Consulta [SECURITY.md](../../SECURITY.md) (en inglés).

## Desarrollo

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

Consulta [CONTRIBUTING.md](../../CONTRIBUTING.md) (en inglés).

## Licencia

Copyright (C) 2026 vasylm1. Software libre bajo la [Licencia Pública General Affero de GNU v3.0 o posterior](../../LICENSE). Puedes usarlo, estudiarlo, modificarlo y compartirlo. Si lo distribuyes, o si das acceso a una versión modificada a través de una red, debes ofrecer el código fuente con la misma licencia. No tiene garantía. El texto que vale es el inglés.
