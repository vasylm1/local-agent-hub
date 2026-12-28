# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who may do what: browser sessions, tokens and approvals.

Without a master password every local program has full access, as there is
nothing it could be checked against. With one, a browser needs a session (from
entering the password) and a tool needs a token. Tokens only read.
"""

import secrets
import threading
import time
from dataclasses import dataclass, field

from .errors import NotAllowed

COOKIE = "secrets_webui_session"
SESSION_SECONDS = 12 * 3600
ASK_SECONDS = 60
MAX_WAITING = 10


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


class Gate:
    def __init__(self):
        self._lock = threading.Lock()
        self._sessions = {}
        self._waiting = {}
        self._granted = {}

    # ------------------------------------------------------------- reading

    def read(self, vault, caller, section, key):
        """The value, if this caller may have it. Refusals are logged like reads."""
        ref = f"{section}.{key}"
        if not caller.may_read(section):
            vault.log.add(caller.who, "denied", ref)
            raise NotAllowed("this token may not read that section")
        if not caller.owner and vault.asks_first(section) and key in vault.names().get(section, []):
            if not self._ask(caller, section, ref):
                vault.log.add(caller.who, "refused", ref)
                raise NotAllowed("not approved in the browser")
        return vault.read(caller.who, section, key)  # it may have changed or been locked while waiting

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

    def identify(self, request, vault):
        """The caller, or None when it has to log in first. The vault must be unlocked."""
        if not vault.protected:
            browser = request.headers.get("sec-fetch-site") == "same-origin"
            return Caller("browser" if browser else "local program", owner=True)
        if self.has_session(request.cookies.get(COOKIE)):
            return Caller("browser", owner=True)
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        known = vault.find_token(token.strip()) if scheme.lower() == "bearer" else None
        return Caller(known["name"], False, known["id"], known["sections"]) if known else None

    # ----------------------------------------------------------- approvals

    def _ask(self, caller, section, ref):
        """Wait until the person at the browser answers. No answer means no."""
        with self._lock:
            if self._granted.get((caller.token, section), 0) > time.monotonic():
                return True
            if len(self._waiting) >= MAX_WAITING:
                return False
            question = Question(secrets.token_urlsafe(12), caller.who, caller.token, ref, section)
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
        """End what it was granted and refuse what it is still asking for."""
        with self._lock:
            self._granted = {k: v for k, v in self._granted.items() if k[0] != token}
            for question in self._waiting.values():
                if question.token == token:
                    question.answered.set()
