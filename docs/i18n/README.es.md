<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/banner-dark.svg">
  <img src="../../docs/images/banner-light.svg" alt="Local Agent Hub" width="100%">
</picture>

# Local Agent Hub

[![Tests](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml/badge.svg)](https://github.com/vasylm1/local-agent-hub/actions/workflows/tests.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](../../LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](../../README.md) · [Deutsch](README.de.md) · [简体中文](README.zh.md) · [Українська](README.uk.md) · [Polski](README.pl.md) · [Français](README.fr.md) · **Español**

Una API de secretos local para tus scripts y agentes de IA. Claves, tokens y contraseñas quedan en una bóveda cifrada en tu ordenador, y cada herramienta recibe solo lo que permites. La misma aplicación cuida las habilidades de tus agentes y los archivos que leen sobre ti.

![Buscar y copiar una clave, definir una contraseña maestra, crear un token y responder a la pregunta de una herramienta](../../docs/images/demo.gif)

## Qué hace

<table>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/code.svg" width="22" alt=""><br><b>Una API local</b><br>Una petición devuelve un valor o una sección entera, desde cualquier lenguaje, herramienta o agente. Un comando mantiene los valores fuera de la salida.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/shield.svg" width="22" alt=""><br><b>Un token por herramienta</b><br>Cada script o agente de IA tiene su token para las secciones elegidas. Puede caducar solo y guarda valores únicamente si lo permites.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/bell.svg" width="22" alt=""><br><b>Preguntarme antes</b><br>En las secciones delicadas el navegador te pregunta antes de dar el valor a una herramienta.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/lock.svg" width="22" alt=""><br><b>Cifrado</b><br>Una contraseña maestra cifra la bóveda con AES-256. Una clave de recuperación en papel te ayuda si la olvidas.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/eye.svg" width="22" alt=""><br><b>Registro de actividad</b><br>Quién leyó qué y cuándo. Nunca los valores.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/clock.svg" width="22" alt=""><br><b>Fechas de caducidad</b><br>Un aviso 14 días antes de que caduque una clave.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/refresh.svg" width="22" alt=""><br><b>Copias de seguridad</b><br>Se guardan las 20 versiones anteriores. Restaura con un clic.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/import.svg" width="22" alt=""><br><b>Importar y exportar</b><br>Desde <code>.env</code>, Bitwarden y 1Password. Cualquier sección a <code>.env</code>.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/palette.svg" width="22" alt=""><br><b>Tu propio orden</b><br>Categorías, colores e iconos a tu gusto.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/doc.svg" width="22" alt=""><br><b>Tus archivos</b><br>Lo que tus agentes leen sobre ti: quién eres, tus reglas, tu tono. Léelos, cámbialos, añádelos y elimínalos en un solo lugar. Los textos anteriores se conservan.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/edit.svg" width="22" alt=""><br><b>Escribir una habilidad</b><br>Un nombre, cuándo usarla y los pasos. Se analiza como las demás y va a las herramientas que marques.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/zap.svg" width="22" alt=""><br><b>Nada en el chat</b><br>En Claude Code, un filtro muestra el nombre de un secreto en lugar de su valor, también cuando un comando falla. Una skill lista enseña a los agentes a usar tus claves.</td>
</tr>
<tr>
<td width="33%" valign="top"><img src="../../docs/images/icons/book.svg" width="22" alt=""><br><b>Habilidades</b><br>Añade habilidades a Claude Code, Codex, Hermes y otras herramientas de IA. Cada una se analiza primero.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/globe.svg" width="22" alt=""><br><b>Siete idiomas</b><br>Inglés, alemán, chino, ucraniano, polaco, francés y español.</td>
<td width="33%" valign="top"><img src="../../docs/images/icons/user.svg" width="22" alt=""><br><b>Privado</b><br>Sin cuenta ni seguimiento. Solo se conecta a internet cuando añades o actualizas habilidades desde un enlace.</td>
</tr>
</table>

## Habilidades y tus archivos

![Ver las habilidades, escribir una, instalarla en varias herramientas y luego leer y cambiar los archivos que los agentes leen sobre ti](../../docs/images/skills.gif)

Si no necesitas esta página, ocúltala en **Protección**, **Preferencias**.

- **Reúne.** Añade habilidades desde un enlace o un archivo, o elige **Escribir una habilidad**. Cada una se analiza.
- **Instala.** Marca tus herramientas y pulsa **Importar**. **Sincronizar con mis herramientas** recoge las habilidades que creó un agente y actualiza las copias antiguas.
- **Di a tus agentes quién eres.** **Mis archivos** muestra `CLAUDE.md`, `AGENTS.md`, `SOUL.md` y tu propia carpeta, por ejemplo con `about-me.md` y `decisions.md`. Nombra la carpeta en una habilidad o en tus reglas, y el agente la lee antes de escribir para ti.

Tu propia carpeta es un ajuste:

```bash
AGENT_FILES="About me=$HOME/persona" local-agent-hub
```

## Instalación

Necesitas Python 3.11 o posterior en macOS o Linux, y git para las habilidades desde un enlace. En Windows usa WSL o Docker.

```bash
pipx install git+https://github.com/vasylm1/local-agent-hub
local-agent-hub
```

Después abre http://127.0.0.1:8766. Para parar, Ctrl+C.

Desde el código fuente o con Docker:

```bash
git clone https://github.com/vasylm1/local-agent-hub.git && cd local-agent-hub
./run.sh
```

```bash
mkdir -p ~/.secrets ~/.claude/skills ~/.agents/skills data
HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose up --build
```

Tu agente de IA puede hacer la instalación y preguntarte el resto. Dale esta página: [guía de instalación para agentes](../../local_agent_hub/agent_skill/use-my-secrets/references/setup.md) (en inglés).

### Probar

Datos inventados en una carpeta temporal que desaparece al parar:

```bash
local-agent-hub --demo
```

## Uso

1. Abre **Añadir o actualizar un secreto** e introduce una sección (`github`), una clave (`token`) y el valor. O elige **Importar desde un archivo**.
2. Define una contraseña maestra en **Protección** y crea un token para cada herramienta en la página **API**.
3. Lee secretos en tus scripts. El valor llega al comando y se oculta en su salida:

```bash
export SECRETS_TOKEN=swt_...
secret list
secret run TOKEN=github.token -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user'
```

O pregunta directamente a la API. La página **API** tiene ejemplos listos para tus propios secretos en curl, Python, JavaScript y n8n, y un texto para las instrucciones de un agente de IA:

```bash
curl -s -H "Authorization: Bearer $SECRETS_TOKEN" "http://127.0.0.1:8766/api/secret?section=github&key=token"
```

Ayuda paso a paso, ajustes y preguntas frecuentes: [guía](../../docs/USER_GUIDE.md) (en inglés).

## Seguridad

- **Sin contraseña maestra, la bóveda es un archivo de texto legible.** Cualquier programa de tu cuenta puede leerlo. Los tokens y las preguntas requieren contraseña.
- **Si pierdes la contraseña y la clave de recuperación, nadie podrá abrir la bóveda.**
- **El comando decide qué pasa con el valor.** Ocultar la salida no impide que lo envíe a otro sitio. Permite solo lo que sea de confianza.
- **Mantén la aplicación en tu ordenador.** No está hecha para ser accesible desde una red.
- **El análisis de habilidades busca patrones.** No demuestra que una habilidad sea segura.

Detalles y cómo informar de un problema: [SECURITY.md](../../SECURITY.md) (en inglés).

## Participar

Se agradecen informes de errores, ideas y mejores traducciones: [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Licencia

Copyright (C) 2026 vasylm1. Software libre bajo la [GNU Affero General Public License v3.0 o posterior](../../LICENSE). Puedes usarlo, estudiarlo, modificarlo y compartirlo. Si lo distribuyes, o dejas que otros usen una versión modificada a través de una red, debes ofrecerles el código fuente bajo la misma licencia. Sin garantía.

Creado por [Vasyl Madei](https://github.com/vasylm1) · [LinkedIn](https://www.linkedin.com/in/vasyl-madei)
