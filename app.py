# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local secrets vault and skills importer. Run it with ./run.sh."""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import guard
import secretstore
import skills_api
import vault

STATIC = Path(__file__).parent / "static"
SECRETS_DIR = Path(os.environ.get("SECRETS_DIR", "~/.secrets")).expanduser()

SECTION_MSG = "section names can't contain '.' or line breaks"
KEY_MSG = "key names can't contain ':' or line breaks, or start with '#'"

store = vault.Vault(SECRETS_DIR, keep=int(os.environ.get("SECRETS_BACKUPS", "20")))

# The built-in docs pages load scripts from a CDN, so only /openapi.json stays.
app = FastAPI(title="Local secrets manager", docs_url=None, redoc_url=None)
app.add_middleware(guard.LocalOnly)
app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")
app.include_router(skills_api.router)
skills_api.startup()


class SecretIn(BaseModel):
    section: str
    key: str
    value: str


@app.get("/api/sections")
def api_sections():
    return {name: list(kv) for name, kv in store.load().items()}


@app.get("/api/secret")
def api_get(section: str, key: str):
    sections = store.load()
    if section not in sections or key not in sections[section]:
        raise HTTPException(404, "not found")
    return {"value": sections[section][key]}


@app.post("/api/secret")
def api_set(item: SecretIn):
    section, key = item.section.strip(), item.key.strip()
    if not secretstore.valid_section(section):
        raise HTTPException(400, SECTION_MSG)
    if not secretstore.valid_key(key):
        raise HTTPException(400, KEY_MSG)
    try:
        store.set(section, key, item.value)
    except UnicodeEncodeError:
        raise HTTPException(400, "the text contains characters that can't be saved") from None
    return {"ok": True}


@app.delete("/api/secret")
def api_delete(section: str, key: str):
    store.delete(section, key)
    return {"ok": True}


@app.delete("/api/section")
def api_delete_section(section: str):
    store.delete_section(section)
    return {"ok": True}


@app.get("/api/brands")
def api_brands():
    return sorted(f.stem for f in (STATIC / "assets" / "brands").glob("*.svg"))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/skills")
def skills_page():
    return FileResponse(STATIC / "skills.html")
