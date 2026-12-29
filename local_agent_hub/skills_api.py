# SPDX-License-Identifier: AGPL-3.0-or-later
"""The skills catalog over HTTP, under /api/skills. guard.py checks every request first.

Reading needs no session, so the installer script works without a token. What
is in the catalog comes from links and files the person added, never from the vault.
"""

import base64
import binascii
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel

from . import skills_install, state
from .errors import Refused

INSTALLER = Path(__file__).parent / "skills_install.py"
router = APIRouter(prefix="/api/skills")


class ImportIn(BaseModel):
    ids: list[str]
    targets: list[str] | None = None  # Claude Code and Codex
    replace: bool = False
    # Skills the user reviewed and explicitly accepts despite a "block" verdict.
    allow_blocked: list[str] = []


class LinkIn(BaseModel):
    url: str


class UploadIn(BaseModel):
    filename: str
    data: str  # base64
    replace: bool = False


@router.get("")
def list_skills(q: str = "", category: str = "", source: str = ""):
    skills = state.catalog.skills(q, category, source)
    return {"count": len(skills), "skills": skills}


@router.get("/categories")
def categories():
    return state.catalog.categories()


@router.get("/sources")
def sources():
    return state.catalog.sources()


@router.get("/scan/status")
def scan_status():
    return state.catalog.scan_status()


@router.get("/install.py", response_class=PlainTextResponse)
def installer():
    return INSTALLER.read_text(encoding="utf-8")


@router.get("/targets")
def targets():
    return state.catalog.installed()


@router.post("/import")
def import_skills(item: ImportIn):
    return state.catalog.install(item.ids, skills_install.usual(state.catalog.targets) if item.targets is None else item.targets, item.replace, item.allow_blocked)


class UninstallIn(BaseModel):
    ids: list[str]
    targets: list[str]


@router.post("/uninstall")
def uninstall(item: UninstallIn):
    return state.catalog.uninstall(item.ids, item.targets)


@router.post("/refresh")
def refresh():
    return state.catalog.refresh()


class SyncIn(BaseModel):
    targets: list[str] | None = None


@router.get("/sync")
def compare(targets: str = ""):
    return state.catalog.compare(targets.split(",") if targets else skills_install.usual(state.catalog.targets))


@router.post("/sync")
def sync(item: SyncIn):
    return state.catalog.sync(skills_install.usual(state.catalog.targets) if item.targets is None else item.targets)


@router.post("/sources")
def add_link(item: LinkIn):
    return state.catalog.add_link(item.url)


@router.post("/upload")
def add_file(item: UploadIn):
    try:
        data = base64.b64decode(item.data, validate=True)
    except binascii.Error:
        raise Refused("the file could not be read") from None
    return state.catalog.add_file(item.filename, data, item.replace)


@router.post("/own")
def add_own():
    return state.catalog.add_own()


@router.delete("/sources/{source_id}")
def remove_source(source_id: str):
    state.catalog.remove_source(source_id)
    return {"ok": True}


@router.get("/removed")
def removed():
    return state.catalog.hidden()


@router.post("/removed/{sid}/restore")
def restore_to_catalog(sid: str):
    state.catalog.unhide(sid)
    return {"ok": True, "restored": sid}


@router.delete("/{sid}")
def remove_from_catalog(sid: str):
    state.catalog.hide(sid)
    return {"ok": True, "removed": sid}


@router.get("/{sid}")
def get_skill(sid: str):
    return state.catalog.skill(sid)


class SkillText(BaseModel):
    text: str
    version: str  # of the text the person was looking at


@router.put("/{sid}")
def edit_skill(sid: str, item: SkillText):
    state.catalog.edit(sid, item.text, item.version)
    return {"ok": True}


@router.get("/{sid}/scan")
def scan_one(sid: str):
    return state.catalog.report(sid)


@router.get("/{sid}/files/{path:path}")
def get_file(sid: str, path: str):
    target = state.catalog.file(sid, path)
    # A skill is untrusted. Served as HTML or a script it would run with access to
    # the secrets API, so it always goes out as a plain text download.
    return FileResponse(target, media_type="text/plain", filename=target.name)


@router.get("/{sid}/archive.zip")
def get_archive(sid: str, allow_blocked: bool = False):
    return Response(state.catalog.archive(sid, allow_blocked), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{sid}.zip"'})
