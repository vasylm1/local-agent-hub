# SPDX-License-Identifier: AGPL-3.0-or-later
"""The web app: secrets, protection, import and export."""

import base64
import binascii
import datetime
import secrets
import threading
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, access, guard, secretstore, skills_api, state, transfer
from .vault import Locked, WrongPassword

STATIC = Path(__file__).parent / "static"
SECTION_MSG = "section names can't contain '.' or line breaks"
KEY_MSG = "key names can't contain ':' or line breaks, or start with '#'"
MIN_PASSWORD = 10

# The built-in docs pages load scripts from a CDN, so only /openapi.json stays.
app = FastAPI(title="Local secrets manager", version=__version__, docs_url=None, redoc_url=None)
_password_lock = threading.Lock()

# What works without a session. Everything else under /api/ needs one.
OPEN_PATHS = {("GET", "/api/status"), ("POST", "/api/unlock"), ("GET", "/api/brands")}
TOKEN_PATHS = {("GET", "/api/sections"), ("GET", "/api/secret")}


@app.middleware("http")
async def check_caller(request: Request, call_next):
    where = (request.method, request.url.path)
    path = request.url.path
    if not path.startswith("/api/") or where in OPEN_PATHS or (request.method == "GET" and path.startswith("/api/skills")):
        return await call_next(request)
    if state.store.locked:
        return JSONResponse({"detail": "locked; enter the master password in the browser"}, 423)
    caller = state.gate.identify(request, state.store)
    if caller is None or not (caller.owner or where in TOKEN_PATHS):
        return JSONResponse({"detail": "log in or use a token that allows this"}, 401)
    request.state.caller = caller
    return await call_next(request)


app.add_middleware(guard.LocalOnly)  # added last, so it runs first
app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")
app.include_router(skills_api.router)
skills_api.startup()


@app.exception_handler(Locked)
async def on_locked(request, err):
    return JSONResponse({"detail": "locked; enter the master password in the browser"}, 423)


@app.exception_handler(UnicodeEncodeError)
async def on_bad_text(request, err):
    return JSONResponse({"detail": "the text contains characters that can't be saved"}, 400)


def log(who, what, ref=""):
    access.Log(state.store).add(who, what, ref)


# -------------------------------------------------------------------- secrets


class SecretIn(BaseModel):
    section: str
    key: str
    value: str


@app.get("/api/sections")
def api_sections(request: Request):
    caller = request.state.caller
    return {name: list(kv) for name, kv in state.store.load().items() if caller.may_read(name)}


@app.get("/api/secret")
def api_get(section: str, key: str, request: Request):
    caller, ref = request.state.caller, f"{section}.{key}"
    if not caller.may_read(section):
        log(caller.who, "denied", ref)
        raise HTTPException(403, "this token may not read that section")
    content = state.store.content()
    if key not in content["secrets"].get(section, {}):
        raise HTTPException(404, "not found")
    if not caller.owner and section in content["meta"].get("ask", []):
        if not state.gate.ask(caller, section, key):
            log(caller.who, "refused", ref)
            raise HTTPException(403, "not approved in the browser")
        content = state.store.content()  # it may have changed or been locked while waiting
        if key not in content["secrets"].get(section, {}):
            raise HTTPException(404, "not found")
    log(caller.who, "read", ref)
    return {"value": content["secrets"][section][key]}


@app.post("/api/secret")
def api_set(item: SecretIn, request: Request):
    section, key = item.section.strip(), item.key.strip()
    if not secretstore.valid_section(section):
        raise HTTPException(400, SECTION_MSG)
    if not secretstore.valid_key(key):
        raise HTTPException(400, KEY_MSG)
    f"{section}{key}{item.value}".encode("utf-8")
    state.store.set(section, key, item.value)
    log(request.state.caller.who, "saved", f"{section}.{key}")
    return {"ok": True}


@app.delete("/api/secret")
def api_delete(section: str, key: str, request: Request):
    state.store.delete(section, key)
    log(request.state.caller.who, "deleted", f"{section}.{key}")
    return {"ok": True}


@app.delete("/api/section")
def api_delete_section(section: str, request: Request):
    state.store.delete_section(section)
    log(request.state.caller.who, "deleted", section)
    return {"ok": True}


# ----------------------------------------------------- dates, looks and rules


Hue = Literal["", "green", "blue", "orange", "purple", "pink", "yellow", "teal"]


class KeyMeta(BaseModel):
    section: str
    key: str
    expires: datetime.date | None = None


class SectionMeta(BaseModel):
    section: str
    category: str | None = Field(None, max_length=40)
    hue: Hue | None = None
    icon: str | None = Field(None, pattern=r"^[a-z]{0,20}$")
    ask: bool | None = None


class Prefs(BaseModel):
    allow_minutes: Literal[0, 15, 60, 720] = 0  # 720: until the vault is locked or the session ends
    clipboard_seconds: Literal[0, 15, 30, 60, 120] = 30
    hide_seconds: Literal[15, 45, 120, 300] = 45
    remind_days: Literal[7, 14, 30, 60] = 14
    backups: Literal[0, 5, 20, 50, 100] | None = None


@app.get("/api/meta")
def api_meta():
    meta = state.store.meta()
    prefs = {**Prefs(backups=None).model_dump(exclude_none=True), "backups": state.store.keep, **meta.get("prefs", {})}
    return {"expires": meta.get("expires", {}), "style": meta.get("style", {}), "ask": meta.get("ask", []), "prefs": prefs}


@app.put("/api/meta/prefs")
def api_prefs(item: Prefs):
    with state.store.change() as content:
        content["meta"].setdefault("prefs", {}).update(item.model_dump(exclude_unset=True, exclude_none=True))
    return {"ok": True}


@app.put("/api/meta/key")
def api_key_meta(item: KeyMeta):
    with state.store.change() as content:
        if item.key not in content["secrets"].get(item.section, {}):
            raise HTTPException(404, "not found")
        dates = content["meta"].setdefault("expires", {}).setdefault(item.section, {})
        dates.pop(item.key, None)
        if item.expires:
            dates[item.key] = item.expires.isoformat()
    return {"ok": True}


@app.put("/api/meta/section")
def api_section_meta(item: SectionMeta, request: Request):
    if item.ask is not None:
        need_protection()
    with state.store.change() as content:
        if item.section not in content["secrets"]:
            raise HTTPException(404, "not found")
        look = content["meta"].setdefault("style", {}).setdefault(item.section, {})
        for name in ("category", "hue", "icon"):
            value = getattr(item, name)
            if value is not None:
                look.pop(name, None)
                if value.strip():
                    look[name] = value.strip()
        if item.ask is not None:
            asks = set(content["meta"].get("ask", [])) - {item.section}
            content["meta"]["ask"] = sorted(asks | ({item.section} if item.ask else set()))
    if item.ask is not None:
        log(request.state.caller.who, "ask on" if item.ask else "ask off", item.section)
    return {"ok": True}


# ----------------------------------------------------------- import and export


class FileIn(BaseModel):
    filename: str = Field(max_length=300)
    data: str  # base64
    replace: bool = False

    def secrets(self):
        try:
            found = transfer.read(self.filename, base64.b64decode(self.data, validate=True))
        except (binascii.Error, transfer.Unreadable) as err:
            raise HTTPException(400, str(err)) from None
        return found


@app.post("/api/import/preview")
def api_import_preview(item: FileIn):
    have = state.store.load()
    return [{"section": s, "key": k, "exists": k in have.get(s, {})} for s, kv in item.secrets().items() for k in kv]


@app.post("/api/import")
def api_import(item: FileIn, request: Request):
    found, count = item.secrets(), {"added": 0, "replaced": 0, "skipped": 0}
    with state.store.change() as content:
        for section, values in found.items():
            have = content["secrets"].setdefault(section, {})
            for key, value in values.items():
                what = "added" if key not in have else "replaced" if item.replace else "skipped"
                count[what] += 1
                if what != "skipped":
                    have[key] = value
    log(request.state.caller.who, "imported", ", ".join(found)[:300])
    return count


@app.get("/api/export")
def api_export(section: str, request: Request):
    values = state.store.load().get(section)
    if values is None:
        raise HTTPException(404, "not found")
    log(request.state.caller.who, "exported", section)
    return PlainTextResponse(transfer.to_env(values), headers={"Content-Disposition": 'attachment; filename="section.env"'})


# -------------------------------------------------------------------- backups


def refs(secrets):
    return {f"{s}.{k}": v for s, kv in secrets.items() for k, v in kv.items()}


@app.get("/api/backups")
def api_backups():
    """Earlier versions, newest first, with the names that differ from now. No values."""
    now, out = refs(state.store.load()), []
    for name, secrets in state.store.earlier():
        then = refs(secrets)
        differs = sorted(r for r in now.keys() | then.keys() if now.get(r) != then.get(r))
        _, day, clock, _ = name.split("-", 3)
        at = time.strptime(day + clock, "%Y%m%d%H%M%S")
        out.append({"id": name, "at": time.strftime("%Y-%m-%dT%H:%M:%S", at), "keys": len(then), "differs": differs})
    return out


@app.post("/api/backups/{name}/restore")
def api_restore(name: str, request: Request):
    """Bring back the secrets of an earlier version. Tokens and preferences stay as they are."""
    old = dict(state.store.earlier()).get(name)
    if old is None:
        raise HTTPException(404, "not found")
    with state.store.change() as content:
        content["secrets"] = old
    log(request.state.caller.who, "restored", name)
    return {"ok": True}


@app.get("/api/backup")
def api_backup(request: Request):
    """The vault file itself: encrypted when a master password is set."""
    file = state.store.sealed if state.store.protected else state.store.file
    if not file.exists():
        raise HTTPException(404, "not found")
    log(request.state.caller.who, "exported")
    name = f"{file.stem}-{time.strftime('%Y%m%d')}{file.suffix}"
    return Response(file.read_bytes(), media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ------------------------------------------------- password, tokens, approvals


class PasswordIn(BaseModel):
    password: str = Field(max_length=1000)
    current: str = Field("", max_length=1000)


class TokenIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    sections: list[str] = Field(min_length=1)


class AnswerIn(BaseModel):
    allow: bool
    minutes: int = Field(0, ge=0, le=720)


def need_protection():
    if not state.store.protected:
        raise HTTPException(409, "set a master password first")


def with_password(action, *args):
    """Run one password check at a time, slowly after a wrong one."""
    with _password_lock:
        try:
            return action(*args)
        except WrongPassword:
            time.sleep(1)
            log("someone", "wrong password")
            raise HTTPException(403, "wrong password, or the file is damaged") from None


def with_session(request, response):
    response.set_cookie(access.COOKIE, state.gate.open_session(), max_age=access.SESSION_SECONDS, httponly=True, samesite="strict")
    return {"ok": True}


@app.get("/api/status")
def api_status(request: Request):
    store = state.store
    session = state.gate.has_session(request.cookies.get(access.COOKIE))
    return {"version": __version__, "protected": store.protected, "locked": store.locked,
            "session": session or not store.protected,
            "plain_copies": store.plain_copies() if session else []}


@app.post("/api/unlock")
def api_unlock(item: PasswordIn, request: Request, response: Response):
    need_protection()
    with_password(state.store.unlock, item.password)
    log("browser", "unlocked")
    return with_session(request, response)


@app.post("/api/lock")
def api_lock():
    need_protection()
    log("browser", "locked")
    state.store.lock()
    state.gate.close_all()
    return {"ok": True}


@app.post("/api/protection")
def api_protect(item: PasswordIn, request: Request, response: Response):
    if len(item.password) < MIN_PASSWORD:
        raise HTTPException(400, f"use at least {MIN_PASSWORD} characters")
    item.password.encode("utf-8")
    if state.store.protected:
        with_password(state.store.change_password, item.current, item.password)
        state.gate.close_all()
    else:
        with access.Log(state.store).rewritten():
            state.store.protect(item.password)
    log("browser", "password set")
    return with_session(request, response)


@app.delete("/api/protection")
def api_unprotect(item: PasswordIn):
    need_protection()
    with access.Log(state.store).rewritten():
        with_password_unlogged(state.store.unprotect, item.password)
    state.gate.close_all()
    log("browser", "password removed")
    return {"ok": True}


def with_password_unlogged(action, *args):
    with _password_lock:
        try:
            return action(*args)
        except WrongPassword:
            time.sleep(1)
            raise HTTPException(403, "wrong password, or the file is damaged") from None


@app.get("/api/tokens")
def api_tokens():
    return [{k: t[k] for k in ("id", "name", "sections", "created")} for t in state.store.meta().get("tokens", [])]


@app.post("/api/tokens")
def api_new_token(item: TokenIn, request: Request):
    need_protection()
    if item.name.strip().lower() in access.OWN_NAMES:
        raise HTTPException(400, "choose another name; the activity log uses this one itself")
    token = "swt_" + secrets.token_urlsafe(32)
    entry = {"id": secrets.token_hex(6), "name": item.name.strip() or "token", "sections": sorted(set(item.sections)),
             "created": time.strftime("%Y-%m-%d"), "hash": access.token_hash(token)}
    with state.store.change() as content:
        content["meta"].setdefault("tokens", []).append(entry)
    log(request.state.caller.who, "token created", entry["name"])
    return {"token": token, "id": entry["id"]}


@app.delete("/api/tokens/{token_id}")
def api_delete_token(token_id: str, request: Request):
    with state.store.change() as content:
        tokens = content["meta"].get("tokens", [])
        gone = [t["name"] for t in tokens if t["id"] == token_id]
        content["meta"]["tokens"] = [t for t in tokens if t["id"] != token_id]
    state.gate.forget_token(token_id)
    if gone:
        log(request.state.caller.who, "token deleted", gone[0])
    return {"ok": True}


@app.get("/api/approvals")
def api_approvals():
    return state.gate.questions()


@app.post("/api/approvals/{question_id}")
def api_answer(question_id: str, item: AnswerIn):
    if not state.gate.answer(question_id, item.allow, item.minutes):
        raise HTTPException(404, "this question is no longer open")
    return {"ok": True}


@app.get("/api/log")
def api_log():
    return access.Log(state.store).read()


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


@app.get("/access")
def access_page():
    return FileResponse(STATIC / "access.html")
