# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who may do what: browser sessions, tokens, approvals and the activity log.

Without a master password every local program has full access, as there is
nothing it could be checked against. With one, a browser needs a session (from
entering the password) and a tool needs a token. Tokens only read.
"""

import contextlib
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from dataclasses import dataclass, field

COOKIE = "secrets_webui_session"
SESSION_SECONDS = 12 * 3600
ASK_SECONDS = 60
MAX_WAITING = 10
LOG_LINES = 5000
OWN_NAMES = {"browser", "local program", "someone"}


@dataclass
class Caller:
    who: str
    owner: bool  # may change things
    token: str = ""
    sections: list = field(default_factory=list)

    def may_read(self, section):
        return self.owner or "*" in self.sections or section in self.sections


@dataclass
class Question:
    id: str
    who: str
    token: str
    ref: str
    section: str
    answered: threading.Event = field(default_factory=threading.Event)
    allowed: bool = False


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


class Gate:
    def __init__(self):
        self._lock = threading.Lock()
        self._sessions = {}
        self._waiting = {}
        self._granted = {}

    # ------------------------------------------------------------ sessions

    def open_session(self):
        session = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[session] = time.monotonic() + SESSION_SECONDS
        return session

    def close_all(self):
        with self._lock:
            self._sessions.clear()
            self._granted.clear()
            waiting = list(self._waiting.values())
        for question in waiting:
            question.answered.set()

    def has_session(self, session):
        return self._sessions.get(session or "", 0) > time.monotonic()

    # ------------------------------------------------------------- callers

    def identify(self, request, store):
        """The caller, or None when it has to log in first. The vault must be unlocked."""
        if not store.protected:
            browser = request.headers.get("sec-fetch-site") == "same-origin"
            return Caller("browser" if browser else "local program", owner=True)
        if self.has_session(request.cookies.get(COOKIE)):
            return Caller("browser", owner=True)
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() == "bearer":
            digest = token_hash(token.strip())
            for entry in store.meta().get("tokens", []):
                if hmac.compare_digest(entry["hash"], digest):
                    return Caller(entry["name"], False, entry["id"], entry["sections"])
        return None

    # ----------------------------------------------------------- approvals

    def ask(self, caller, section, key):
        """Wait until the person at the browser answers. No answer means no."""
        with self._lock:
            if self._granted.get((caller.token, section), 0) > time.monotonic():
                return True
            if len(self._waiting) >= MAX_WAITING:
                return False
            question = Question(secrets.token_urlsafe(12), caller.who, caller.token, f"{section}.{key}", section)
            self._waiting[question.id] = question
        try:
            question.answered.wait(ASK_SECONDS)
            return question.allowed
        finally:
            with self._lock:
                self._waiting.pop(question.id, None)

    def questions(self):
        with self._lock:
            return [{"id": q.id, "who": q.who, "ref": q.ref} for q in self._waiting.values() if not q.answered.is_set()]

    def answer(self, question_id, allow, minutes):
        with self._lock:
            question = self._waiting.get(question_id)
            if question is None or question.answered.is_set():
                return False
            question.allowed = allow
            if allow and minutes:
                self._granted[(question.token, question.section)] = time.monotonic() + minutes * 60
            question.answered.set()
        return True

    def forget_token(self, token):
        with self._lock:
            self._granted = {k: v for k, v in self._granted.items() if k[0] != token}


class Log:
    """One line per event, never a value. Encrypted together with the vault."""

    _lock = threading.Lock()

    def __init__(self, store):
        self.store = store
        self.file = store.dir / "activity.log"

    def _encode(self, entry):
        line = json.dumps(entry, ensure_ascii=False)
        if self.store.protected and not self.store.locked:
            return "enc:" + self.store.seal(line.encode("utf-8"), b"log")
        return line

    def _decode(self, line):
        if line.startswith("enc:"):
            line = self.store.unseal(line[4:], b"log")
        return json.loads(line)

    def add(self, who, what, ref=""):
        if self.store.locked:
            ref = ""  # no key to encrypt it with, so leave names out
        line = self._encode({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "who": who, "what": what, "ref": ref})
        with self._lock, contextlib.suppress(OSError):
            self.store.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(self.file, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as out:
                out.write(line + "\n")
            if self.file.stat().st_size > LOG_LINES * 400:
                self._write(self._lines()[-LOG_LINES // 2:])

    def _lines(self):
        try:
            return self.file.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []

    def _write(self, lines):
        from .vault import write_private

        write_private(self.file, "".join(line + "\n" for line in lines).encode("utf-8"))

    def read(self, limit=500):
        """Newest first. Lines that cannot be read are left out."""
        out = []
        for line in reversed(self._lines()[-limit:]):
            with contextlib.suppress(Exception):
                out.append(self._decode(line))
        return out

    @contextlib.contextmanager
    def rewritten(self):
        """Keep the log readable while the vault switches between plain and encrypted."""
        with self._lock:
            entries = [e for e in reversed(self.read(LOG_LINES))]
            yield
            if entries:
                self._write([self._encode(e) for e in entries])
