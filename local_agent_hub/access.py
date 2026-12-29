# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who may do what: browser sessions, tokens and approvals.

Without a master password every local program has full access, as there is
nothing it could be checked against. With one, a browser needs a session (from
entering the password) and a tool needs a token. A token reads the sections the
person chose and, if they allowed it, saves values there. It can do nothing else.
"""

import secrets
import threading
import time
from dataclasses import dataclass, field

from . import leaks
from .errors import NotAllowed

COOKIE = "secrets_webui_session"
SESSION_SECONDS = 12 * 3600
ASK_SECONDS = 60
MAX_WAITING = 10
TELL_AGAIN = 600


@dataclass
class Caller:
    who: str
    owner: bool  # may do everything
    token: str = ""
    write: bool = False  # a token that may save values in its sections
    sections: list = field(default_factory=list)

    def may_use(self, section):
        return self.owner or "*" in self.sections or section in self.sections


@dataclass
class Question:
    id: str
    who: str
    token: str
    ref: str
    section: str
    action: str  # read, section (all of it) or write
    answered: threading.Event = field(default_factory=threading.Event)
    allowed: bool = False


class Gate:
    def __init__(self):
        self._lock = threading.Lock()
        self._sessions = {}
        self._waiting = {}
        self._granted = {}
        self._shields = {}
        self._told = {}

    # -------------------------------------------------- reading and writing

    def read(self, vault, caller, section, key):
        """The value, if this caller may have it. Refusals are logged like reads."""
        known = lambda: key in vault.names().get(section, [])  # noqa: E731  nobody is asked about what does not exist
        self._check(vault, caller, "read", section, f"{section}.{key}", known)
        return vault.read(caller.who, section, key)  # it may have changed or been locked while waiting

    def read_section(self, vault, caller, section):
        """{key: value} of a whole section, asked for once."""
        self._check(vault, caller, "section", section, section, lambda: section in vault.names())
        return vault.read_section(caller.who, section)

    def write(self, vault, caller, section, key, value):
        section, key = section.strip(), key.strip()  # as the vault will store it
        if not (caller.owner or caller.write):
            vault.log.add(caller.who, "denied", f"{section}.{key}")
            raise NotAllowed("this token may only read")
        self._check(vault, caller, "write", section, f"{section}.{key}", lambda: vault.check(section, key, value))
        vault.set(caller.who, section, key, value)

    def hide(self, vault, caller, texts):
        """The texts with names in the place of values, from the sections this caller may use."""
        shield = self.shield(vault, caller)
        clean, found = [], {}
        for text in texts:
            new, names = shield.hide(text)
            clean.append(new)
            found.update(dict.fromkeys(names))
        for ref in found:
            key = (caller.who, ref)
            if self._told.get(key, float("-inf")) < time.monotonic() - TELL_AGAIN:  # one line, not one for each command
                self._told[key] = time.monotonic()
                vault.log.add(caller.who, "hidden", ref)
        return clean, list(found)

    def shield(self, vault, caller):
        secrets = {s: kv for s, kv in vault.all().items() if caller.may_use(s)}
        shield = self._shields.get(caller.token)
        if shield is None or shield.secrets != secrets:
            shield = self._shields[caller.token] = leaks.Shield(secrets)
        return shield

    def _check(self, vault, caller, action, section, ref, worth_asking):
        if not caller.may_use(section):
            vault.log.add(caller.who, "denied", ref)
            raise NotAllowed("this token may not read that section" if action != "write" else "this token may not change that section")
        if not caller.owner and vault.asks_first(section) and worth_asking():
            if not self._ask(caller, action, section, ref) or not vault.has_token(caller.token):  # it may have ended meanwhile
                vault.log.add(caller.who, "refused", ref)
                raise NotAllowed("not approved in the browser")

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
            self._shields.clear()  # they hold values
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
        return Caller(known["name"], False, known["id"], known["write"], known["sections"]) if known else None

    # ----------------------------------------------------------- approvals

    def _ask(self, caller, action, section, ref):
        """Wait until the person at the browser answers. No answer means no."""
        grant = (caller.token, section, action == "write")  # a yes to reading is no yes to writing
        with self._lock:
            if self._granted.get(grant, 0) > time.monotonic():
                return True
            if len(self._waiting) >= MAX_WAITING:
                return False
            question = Question(secrets.token_urlsafe(12), caller.who, caller.token, ref, section, action)
            self._waiting[question.id] = question
        try:
            question.answered.wait(ASK_SECONDS)
            return question.allowed
        finally:
            with self._lock:
                self._waiting.pop(question.id, None)

    def questions(self):
        with self._lock:
            return [{"id": q.id, "who": q.who, "ref": q.ref, "action": q.action} for q in self._waiting.values() if not q.answered.is_set()]

    def answer(self, question_id, allow, minutes):
        with self._lock:
            question = self._waiting.get(question_id)
            if question is None or question.answered.is_set():
                return False
            question.allowed = allow
            if allow and minutes:
                self._granted[(question.token, question.section, question.action == "write")] = time.monotonic() + minutes * 60
            question.answered.set()
        return True

    def forget_sections(self, names):
        """End what was granted for these sections, as other secrets are behind the names now."""
        with self._lock:
            self._granted = {k: v for k, v in self._granted.items() if k[1] not in names}

    def forget_token(self, token):
        """End what it was granted and refuse what it is still asking for."""
        with self._lock:
            self._granted = {k: v for k, v in self._granted.items() if k[0] != token}
            self._shields.pop(token, None)
            for question in self._waiting.values():
                if question.token == token:
                    question.answered.set()
