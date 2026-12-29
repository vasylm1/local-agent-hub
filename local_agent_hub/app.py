# SPDX-License-Identifier: AGPL-3.0-or-later
"""The web app: turns HTTP into calls of the vault, the gate and the skills catalog."""

import base64
import binascii
import datetime
import threading
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, access, agent_files, agent_guard, guard, skills_api, state, transfer
from .errors import Locked, NotAllowed, NotFound, Refused
from .vault import WrongPassword

STATIC = Path(__file__).parent / "static"
MIN_PASSWORD = 10

# The built-in docs pages load scripts from a CDN, so only /openapi.json stays.
app = FastAPI(title="Local Agent Hub", version=__version__, docs_url=None, redoc_url=None)
_password_lock = threading.Lock()

# What works without a session. Everything else under /api/ needs one, except reading the skills catalog.
OPEN_PATHS = {("GET", "/api/status"), ("POST", "/api/unlock"), ("POST", "/api/recover"), ("POST", "/api/lock"), ("GET", "/api/brands")}
TOKEN_PATHS = {("GET", "/api/sections"), ("GET", "/api/section"), ("GET", "/api/secret"), ("POST", "/api/secret"),
               ("POST", "/api/hide"), ("GET", "/api/guard")}


@app.middleware("http")
async def check_caller(request: Request, call_next):
    path = request.scope["path"]  # what the router uses; request.url also depends on the Host header
    where = (request.method, path)
    if not path.startswith("/api/") or where in OPEN_PATHS or (request.method == "GET" and path.startswith("/api/skills")):
        return await call_next(request)
    if state.store.locked:
        return JSONResponse({"detail": str(Locked())}, 423)
    caller = state.gate.identify(request, state.store)
    if caller is None:
        return JSONResponse({"detail": "log in or use a token"}, 401)
    if not (caller.owner or where in TOKEN_PATHS):
        return JSONResponse({"detail": "a token may not do this"}, 403)
    request.state.caller = caller
    return await call_next(request)


app.add_middleware(guard.LocalOnly)  # added last, so it runs first
app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")
app.include_router(skills_api.router)


@app.exception_handler(Refused)
async def on_refused(request, err):
    return JSONResponse({"detail": str(err)}, err.code)


@app.exception_handler(WrongPassword)
async def on_wrong_password(request, err):
    return JSONResponse({"detail": "wrong password, or the file is damaged"}, 403)


@app.exception_handler(UnicodeEncodeError)
async def on_bad_text(request, err):
    return JSONResponse({"detail": "the text contains characters that can't be saved"}, 400)


@app.exception_handler(OSError)
async def on_disk_error(request, err):
    return JSONResponse({"detail": f"the files can't be read or saved: {err.strerror or 'unknown reason'}"}, 507)


def who(request):
    return request.state.caller.who


# -------------------------------------------------------------------- secrets


class SecretIn(BaseModel):
    section: str = Field(max_length=500)
    key: str = Field(max_length=500)
    value: str


@app.get("/api/sections")
def api_sections(request: Request):
    caller = request.state.caller
    return {name: keys for name, keys in state.store.names().items() if caller.may_use(name)}


@app.get("/api/secret")
def api_get(section: str, key: str, request: Request):
    return {"value": state.gate.read(state.store, request.state.caller, section, key)}


@app.get("/api/section")
def api_get_section(section: str, request: Request):
    """Every key and value of one section, in one request."""
    return state.gate.read_section(state.store, request.state.caller, section)


@app.post("/api/secret")
def api_set(item: SecretIn, request: Request):
    state.gate.write(state.store, request.state.caller, item.section, item.key, item.value)
    return {"ok": True}


class TextsIn(BaseModel):
    texts: list[str]


class GuardIn(BaseModel):
    on: bool


@app.post("/api/hide")
def api_hide(item: TextsIn, request: Request):
    """The same texts with the name of a secret in the place of its value."""
    texts, found = state.gate.hide(state.store, request.state.caller, item.texts)
    return {"texts": texts, "found": found}


@app.get("/api/guard")
def api_guard(request: Request):
    """Is the filter for Claude Code on, and which secrets does it look for? Names only."""
    shield = state.gate.shield(state.store, request.state.caller)
    return {"found": agent_guard.found(), "on": agent_guard.is_on(), "watched": shield.watched, "skipped": shield.skipped}


@app.put("/api/guard")
def api_set_guard(item: GuardIn, request: Request):
    agent_guard.switch(item.on)
    state.store.log.add(who(request), "guard on" if item.on else "guard off")
    return {"ok": True}


class KeyName(BaseModel):
    section: str
    key: str
    name: str = Field(max_length=500)


class SectionName(BaseModel):
    section: str
    name: str = Field(max_length=500)


@app.post("/api/secret/rename")
def api_rename(item: KeyName, request: Request):
    state.store.rename(who(request), item.section, item.key, item.name)
    return {"ok": True}


@app.post("/api/section/rename")
def api_rename_section(item: SectionName, request: Request):
    state.store.rename_section(who(request), item.section, item.name)
    state.gate.forget_sections({item.section, item.name.strip()})
    return {"ok": True}


@app.delete("/api/secret")
def api_delete(section: str, key: str, request: Request):
    state.store.delete(who(request), section, key)
    return {"ok": True}


@app.delete("/api/section")
def api_delete_section(section: str, request: Request):
    state.store.delete_section(who(request), section)
    return {"ok": True}


# ----------------------------------------------------- dates, looks and rules


class KeyMeta(BaseModel):
    section: str
    key: str
    expires: datetime.date | None = None


class SectionMeta(BaseModel):
    section: str
    category: str | None = Field(None, max_length=40)
    hue: Literal["", "green", "blue", "orange", "purple", "pink", "yellow", "teal"] | None = None
    icon: str | None = Field(None, pattern=r"^[a-z]{0,20}$")
    ask: bool | None = None


class Prefs(BaseModel):
    allow_minutes: Literal[0, 15, 60, 720] | None = None  # 720: until the vault is locked or the session ends
    clipboard_seconds: Literal[0, 15, 30, 60, 120] | None = None
    hide_seconds: Literal[15, 45, 120, 300] | None = None
    remind_days: Literal[7, 14, 30, 60] | None = None
    backups: Literal[0, 5, 20, 50, 100] | None = None
    skills: bool | None = None  # show the skills page


@app.get("/api/meta")
def api_meta():
    facts = state.store.facts()
    facts["prefs"].setdefault("skills", True)
    return facts


@app.put("/api/meta/prefs")
def api_prefs(item: Prefs, request: Request):
    state.store.set_preferences(who(request), **item.model_dump(exclude_none=True))
    return {"ok": True}


@app.put("/api/meta/key")
def api_key_meta(item: KeyMeta, request: Request):
    state.store.set_expiry(who(request), item.section, item.key, item.expires and item.expires.isoformat())
    return {"ok": True}


@app.put("/api/meta/section")
def api_section_meta(item: SectionMeta, request: Request):
    if item.ask is not None:
        state.store.set_ask(who(request), item.section, item.ask)
    look = item.model_dump(include={"category", "hue", "icon"}, exclude_none=True)
    if look:
        state.store.set_look(who(request), item.section, look)
    return {"ok": True}


# ----------------------------------------------------------- import and export


class FileIn(BaseModel):
    filename: str = Field(max_length=300)
    data: str  # base64
    replace: bool = False

    def secrets(self):
        try:
            return transfer.read(self.filename, base64.b64decode(self.data, validate=True))
        except (binascii.Error, transfer.Unreadable) as err:
            raise Refused(str(err)) from None


@app.post("/api/import/preview")
def api_import_preview(item: FileIn):
    have = state.store.names()
    return [{"section": s, "key": k, "exists": k in have.get(s, [])} for s, kv in item.secrets().items() for k in kv]


@app.post("/api/import")
def api_import(item: FileIn, request: Request):
    return state.store.import_(who(request), item.secrets(), item.replace)


@app.get("/api/export")
def api_export(section: str, request: Request):
    text = transfer.to_env(state.store.export(who(request), section))
    return PlainTextResponse(text, headers={"Content-Disposition": 'attachment; filename="section.env"'})


# -------------------------------------------------------------------- backups


@app.get("/api/backups")
def api_backups():
    return state.store.versions()


@app.get("/api/storage")
def api_storage():
    return state.store.storage()


@app.post("/api/backups/{name}/restore")
def api_restore(name: str, request: Request):
    state.store.restore(who(request), name)
    return {"ok": True}


class OneSecret(BaseModel):
    section: str
    key: str


@app.post("/api/backups/{name}/secret")
def api_restore_one(name: str, item: OneSecret, request: Request):
    state.store.restore_one(who(request), name, item.section, item.key)
    return {"ok": True}


class CopyIn(BaseModel):
    filename: str = Field(max_length=300)
    data: str  # base64
    password: str = Field("", max_length=1000)  # or the recovery key, as they were when the copy was made


@app.post("/api/backup/restore")
def api_use_copy(item: CopyIn):
    """Replace the secrets with those of a downloaded copy. The version of now is kept as a backup."""
    try:
        raw = base64.b64decode(item.data, validate=True)
    except binascii.Error:
        raise Refused("the file could not be read") from None
    return {"secrets": with_password(state.store.restore_copy, item.filename, raw, item.password)}


@app.get("/api/backup")
def api_backup(request: Request):
    name, data = state.store.download(who(request))
    return Response(data, media_type="application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ------------------------------------------------- password, tokens, approvals


class PasswordIn(BaseModel):
    password: str = Field(max_length=1000)
    current: str = Field("", max_length=1000)


class RecoverIn(BaseModel):
    recovery: str = Field(max_length=1000)
    password: str = Field(max_length=1000)


class TokenRights(BaseModel):
    sections: list[str] = Field(min_length=1)
    expires: datetime.date | None = None  # the last day it works
    write: bool = False


class TokenIn(TokenRights):
    name: str = Field(min_length=1, max_length=60)


class AnswerIn(BaseModel):
    allow: bool
    minutes: int = Field(0, ge=0, le=720)


def check_new_password(password):
    if len(password) < MIN_PASSWORD:
        raise Refused(f"use at least {MIN_PASSWORD} characters")
    password.encode("utf-8")


def with_password(action, *args):
    """Run one password check at a time, slowly after a wrong one."""
    with _password_lock:
        try:
            return action("browser", *args)
        except WrongPassword:
            time.sleep(1)
            raise


def with_session(response):
    response.set_cookie(access.COOKIE, state.gate.open_session(), max_age=access.SESSION_SECONDS, httponly=True, samesite="strict")
    return {"ok": True}


@app.get("/api/status")
def api_status(request: Request):
    store = state.store
    session = state.gate.has_session(request.cookies.get(access.COOKIE))
    return {"version": __version__, "protected": store.protected, "locked": store.locked,
            "session": session or not store.protected, "recovery": store.recoverable,
            "plain_copies": store.plain_copies() if session else []}


@app.post("/api/unlock")
def api_unlock(item: PasswordIn, response: Response):
    with_password(state.store.unlock, item.password)
    return with_session(response)


@app.post("/api/lock")
def api_lock():
    """Open to everyone: locking is always safe, and it must work after the session has ended."""
    state.store.lock("browser")
    state.gate.close_all()
    return {"ok": True}


@app.post("/api/protection")
def api_protect(item: PasswordIn, response: Response):
    check_new_password(item.password)
    if state.store.protected:
        with_password(state.store.change_password, item.current, item.password)
        state.gate.close_all()
    else:
        with_password(state.store.protect, item.password)
    return with_session(response)


@app.delete("/api/protection")
def api_unprotect(item: PasswordIn):
    with_password(state.store.unprotect, item.password)
    state.gate.close_all()
    return {"ok": True}


@app.post("/api/recovery")
def api_new_recovery(item: PasswordIn):
    """Make a recovery key. It is shown once; an earlier one stops working."""
    return {"recovery": with_password(state.store.add_recovery, item.password)}


@app.post("/api/recover")
def api_recover(item: RecoverIn, response: Response):
    """Open to everyone, like unlocking: set a new password with the recovery key."""
    check_new_password(item.password)
    try:
        code = with_password(state.store.recover, item.recovery, item.password)
    except WrongPassword:
        raise NotAllowed("wrong recovery key") from None
    state.gate.close_all()
    return {**with_session(response), "recovery": code}


@app.get("/api/tokens")
def api_tokens():
    return state.store.tokens()


@app.post("/api/tokens")
def api_new_token(item: TokenIn, request: Request):
    number, token = state.store.add_token(who(request), item.name, item.sections, item.expires and item.expires.isoformat(), item.write)
    return {"token": token, "id": number}


@app.put("/api/tokens/{token_id}")
def api_change_token(token_id: str, item: TokenRights, request: Request):
    state.store.change_token(who(request), token_id, item.sections, item.expires and item.expires.isoformat(), item.write)
    state.gate.forget_token(token_id)  # what you allowed counted for the rights it had then
    return {"ok": True}


@app.delete("/api/tokens/{token_id}")
def api_delete_token(token_id: str, request: Request):
    state.store.delete_token(who(request), token_id)
    state.gate.forget_token(token_id)
    return {"ok": True}


@app.get("/api/approvals")
def api_approvals():
    return state.gate.questions()


@app.post("/api/approvals/{question_id}")
def api_answer(question_id: str, item: AnswerIn):
    if not state.gate.answer(question_id, item.allow, item.minutes):
        raise NotFound("this question is no longer open")
    return {"ok": True}


@app.get("/api/agent-files")
def api_agent_files():
    return agent_files.read()


class AgentFileIn(BaseModel):
    path: str
    text: str
    version: str  # of the text the person was looking at


class NewAgentFileIn(BaseModel):
    place: str
    name: str = ""
    text: str


@app.put("/api/agent-files")
def api_save_agent_file(item: AgentFileIn):
    agent_files.save(item.path, item.text, item.version)
    return {"ok": True}


@app.post("/api/agent-files")
def api_add_agent_file(item: NewAgentFileIn):
    return {"path": agent_files.add(item.place, item.name, item.text)}


class GoneAgentFileIn(BaseModel):
    path: str
    version: str


@app.delete("/api/agent-files")
def api_delete_agent_file(item: GoneAgentFileIn):
    agent_files.delete(item.path, item.version)
    return {"ok": True}


class RenameAgentFileIn(BaseModel):
    path: str
    name: str


@app.post("/api/agent-files/rename")
def api_rename_agent_file(item: RenameAgentFileIn):
    return {"path": agent_files.rename(item.path, item.name)}


@app.get("/api/agent-files/earlier")
def api_earlier_agent_file(path: str):
    return agent_files.earlier(path)


class BackAgentFileIn(BaseModel):
    path: str


@app.post("/api/agent-files/restore")
def api_restore_agent_file(item: BackAgentFileIn):
    return {"path": agent_files.restore(item.path)}


@app.get("/api/log")
def api_log():
    return state.store.log.read()


# ---------------------------------------------------------------------- pages


@app.get("/api/brands")
def api_brands():
    return sorted(f.stem for f in (STATIC / "assets" / "brands").glob("*.svg"))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/skills")
def skills_page():
    return FileResponse(STATIC / "skills.html")


@app.get("/connect")
def connect_page():
    return FileResponse(STATIC / "connect.html")


@app.get("/about")
def about_page():
    return FileResponse(STATIC / "about.html")


@app.get("/access")
def access_page():
    return FileResponse(STATIC / "access.html")
