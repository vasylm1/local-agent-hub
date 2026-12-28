# SPDX-License-Identifier: AGPL-3.0-or-later
"""The vault: secrets, what is known about them, tokens, preferences, backups and the log.

Callers name what they want; how it is stored stays in here. Everything that
reads a value or changes something takes `who` first and writes the activity
log itself, so no caller can forget it.

On disk, without a master password: secrets.md (plain text) and settings.json
(dates, looks, preferences). With one: a single encrypted secrets.enc holding
both. Changes are locked, written in one step, and keep the previous secrets.
"""

import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets as random
import tempfile
import threading
import time
from pathlib import Path

from . import crypto, secretstore
from .activity import Log
from .crypto import WrongPassword
from .errors import Conflict, Locked, NotFound, Refused

try:
    import fcntl
except ImportError:  # Windows: only the in-process lock is available
    fcntl = None

SECTION_MSG = "section names can't contain '.' or line breaks"
KEY_MSG = "key names can't contain ':' or line breaks, or start with '#'"
RESERVED_NAMES = {"browser", "local program", "someone", "this app"}  # who the log means by itself
PREFERENCES = {"allow_minutes": 0, "clipboard_seconds": 30, "hide_seconds": 45, "remind_days": 14}
BACKUP = re.compile(r"secrets-(\d{8}-\d{6})-\d{9}\.(md|enc)")
UNREADABLE = (OSError, ValueError, KeyError, TypeError, WrongPassword)  # what a damaged file can raise

_thread_lock = threading.RLock()


class Vault:
    def __init__(self, folder, keep=20):
        self.dir = Path(folder)
        self.file = self.dir / "secrets.md"
        self.settings = self.dir / "settings.json"
        self.sealed = self.dir / "secrets.enc"
        self.backups = self.dir / "backups"
        self.keep = keep
        self.log = Log(self)
        self._key = None

    # ------------------------------------------------------------- secrets

    def names(self):
        """{section: [key, ...]}"""
        return {section: list(values) for section, values in self._content()["secrets"].items()}

    def read(self, who, section, key):
        value = self._find(self._content(), section, key)
        self.log.add(who, "read", f"{section}.{key}")
        return value

    def set(self, who, section, key, value):
        section, key = section.strip(), key.strip()
        if not secretstore.valid_section(section):
            raise Refused(SECTION_MSG)
        if not secretstore.valid_key(key):
            raise Refused(KEY_MSG)
        f"{section}{key}{value}".encode("utf-8")  # raises before anything is touched
        with self._change(who, "saved", f"{section}.{key}") as content:
            content["secrets"].setdefault(section, {})[key] = value

    def delete(self, who, section, key):
        with self._change(who, "deleted", f"{section}.{key}") as content:
            secrets = content["secrets"]
            secrets.get(section, {}).pop(key, None)
            if not secrets.get(section, True):
                del secrets[section]

    def delete_section(self, who, section):
        with self._change(who, "deleted", section) as content:
            content["secrets"].pop(section, None)

    def export(self, who, section):
        """{key: value} of one section."""
        values = self._content()["secrets"].get(section)
        if values is None:
            raise NotFound
        self.log.add(who, "exported", section)
        return values

    def import_(self, who, found, replace=False):
        """Add {section: {key: value}}. Existing values stay unless replace is set."""
        count = {"added": 0, "replaced": 0, "skipped": 0}
        with self._change(who, "imported", ", ".join(found)[:300]) as content:
            for section, values in found.items():
                have = content["secrets"].setdefault(section, {})
                for key, value in values.items():
                    what = "added" if key not in have else "replaced" if replace else "skipped"
                    count[what] += 1
                    if what != "skipped":
                        have[key] = value
        return count

    # ------------------------------------------- dates, looks, preferences

    def facts(self):
        """Dates, looks, sections that ask first, and preferences."""
        meta = self._content()["meta"]
        return {"expires": meta.get("expires", {}), "style": meta.get("style", {}), "ask": meta.get("ask", []),
                "prefs": {**PREFERENCES, "backups": self.keep, **meta.get("prefs", {})}}

    def set_expiry(self, who, section, key, day):
        """day is an ISO date, or None to remove it."""
        with self._change(who, "date", f"{section}.{key}") as content:
            self._find(content, section, key)
            dates = content["meta"].setdefault("expires", {}).setdefault(section, {})
            dates.pop(key, None)
            if day:
                dates[key] = day

    def set_look(self, who, section, look):
        """look may hold category, hue and icon; an empty text goes back to automatic."""
        with self._change(who, "look", section) as content:
            if section not in content["secrets"]:
                raise NotFound
            have = content["meta"].setdefault("style", {}).setdefault(section, {})
            for name, value in look.items():
                have.pop(name, None)
                if value.strip():
                    have[name] = value.strip()

    def asks_first(self, section):
        return section in self._content()["meta"].get("ask", [])

    def set_ask(self, who, section, on):
        self._need_protection()
        with self._change(who, "ask on" if on else "ask off", section) as content:
            if section not in content["secrets"]:
                raise NotFound
            others = set(content["meta"].get("ask", [])) - {section}
            content["meta"]["ask"] = sorted(others | ({section} if on else set()))

    def set_preferences(self, who, **choices):
        with self._change(who, "preferences", ", ".join(f"{k}: {v}" for k, v in choices.items())) as content:
            content["meta"].setdefault("prefs", {}).update(choices)

    # -------------------------------------------------------------- tokens

    def tokens(self):
        return [{k: t[k] for k in ("id", "name", "sections", "created")} for t in self._content()["meta"].get("tokens", [])]

    def add_token(self, who, name, sections):
        """(id, token). The token itself is not stored, only its hash."""
        self._need_protection()
        name = name.strip() or "token"
        if name.lower() in RESERVED_NAMES:
            raise Refused("choose another name; the activity log uses this one itself")
        token, number = "swt_" + random.token_urlsafe(32), random.token_hex(6)
        with self._change(who, "token created", name) as content:
            content["meta"].setdefault("tokens", []).append({
                "id": number, "name": name, "sections": sorted(set(sections)), "created": time.strftime("%Y-%m-%d"), "hash": _hash(token)})
        return number, token

    def find_token(self, token):
        """What tokens() says about it, or None."""
        for entry in self._content()["meta"].get("tokens", []):
            if hmac.compare_digest(entry["hash"], _hash(token)):
                return {k: entry[k] for k in ("id", "name", "sections")}
        return None

    def delete_token(self, who, number):
        name = next((t["name"] for t in self.tokens() if t["id"] == number), "")
        with self._change(who, "token deleted", name) as content:
            content["meta"]["tokens"] = [t for t in content["meta"].get("tokens", []) if t["id"] != number]

    # ------------------------------------------------------------- backups

    def versions(self):
        """Earlier versions, newest first, with the names that differ from now. No values."""
        now, out = _refs(self._content()["secrets"]), []
        for path in reversed(self._backup_files()):
            old = self._open_backup(path)
            if old is not None:
                then = _refs(old)
                at = time.strptime(BACKUP.fullmatch(path.name)[1], "%Y%m%d-%H%M%S")
                out.append({"id": path.stem, "at": time.strftime("%Y-%m-%dT%H:%M:%S", at), "keys": len(then),
                            "differs": sorted(r for r in now.keys() | then.keys() if now.get(r) != then.get(r))})
        return out

    def restore(self, who, number):
        """Bring back the secrets of an earlier version. Tokens and preferences stay as they are."""
        path = next((p for p in self._backup_files() if p.stem == number), None)
        old = path and self._open_backup(path)
        if old is None:
            raise NotFound
        with self._change(who, "restored", number, undo=True) as content:
            content["secrets"] = old

    def download(self, who):
        """(file name, bytes) of the vault file: encrypted when a master password is set."""
        file = self.sealed if self.protected else self.file
        if not file.exists():
            raise NotFound
        self.log.add(who, "exported")
        return f"{file.stem}-{time.strftime('%Y%m%d')}{file.suffix}", file.read_bytes()

    def _backup(self, source, content, undo):
        keep = content["meta"].get("prefs", {}).get("backups", self.keep)
        if (keep <= 0 and not undo) or not source.exists():
            return
        self.backups.mkdir(exist_ok=True, mode=0o700)
        now = time.time_ns()
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now // 10**9))
        write_private(self.backups / f"secrets-{stamp}-{now % 10**9:09d}{source.suffix}", source.read_bytes())
        for old in self._backup_files()[:-keep] if keep > 0 else ():  # 0: keep no new ones, but do not delete the others
            old.unlink()

    def _backup_files(self):
        """Only the files this app made; anything else in the folder belongs to the person."""
        return sorted(p for p in self.backups.glob("secrets-*") if BACKUP.fullmatch(p.name))

    def _open_backup(self, path):
        """The secrets in it, or None when it is damaged or was made with another key."""
        key = self._key
        try:
            raw = path.read_bytes()
            if path.suffix == ".md":
                return secretstore.parse(raw.decode("utf-8"))
            return crypto.load(key, raw)["secrets"] if key else None
        except UNREADABLE:
            return None

    # ----------------------------------------------------- master password

    @property
    def protected(self):
        return self.sealed.exists()

    @property
    def locked(self):
        return self.protected and self._key is None

    def protect(self, who, password):
        """Encrypt the vault, its backups and its log, then remove the plain files."""
        with self._locked_folder():
            if self.protected:
                raise Conflict("a master password is already set")
            key, content = os.urandom(32), self._content()
            write_private(self.sealed, crypto.dump(key, crypto.lock_key(key, password), content))
            # Nothing plain is deleted before the encrypted file is proven readable.
            raw = self.sealed.read_bytes()
            if crypto.load(crypto.unlock_key(crypto.lock_of(raw), password), raw) != content:
                self.sealed.unlink()
                raise RuntimeError("the encrypted file could not be read back")
            self._key = key
            self._seal_leftovers()
        self.log.add(who, "password set")

    def unlock(self, who, password):
        with self._locked_folder():
            self._key = self._try(password)
            self._seal_leftovers()  # finishes the work if the app stopped while encrypting
            self.log.add(who, "unlocked")

    def lock(self, who):
        with self._locked_folder():  # never in the middle of a change that needs the key
            self._need_protection()
            self.log.add(who, "locked")
            self._key = None

    def change_password(self, who, current, new):
        with self._locked_folder():
            self._need_protection()
            self._key = self._try(current)
            lock = crypto.lock_key(self._key, new)
            write_private(self.sealed, crypto.dump(self._key, lock, self._content()))
            for path in self._backup_files():
                try:
                    old = crypto.load(self._key, path.read_bytes()) if path.suffix == ".enc" else None
                except UNREADABLE:
                    continue  # damaged, or made with another key
                if old is not None:
                    write_private(path, crypto.dump(self._key, lock, old))
        self.log.add(who, "password set")

    def unprotect(self, who, password):
        """Back to plain files. Tokens and questions go, as they need a password."""
        with self._locked_folder():
            self._need_protection()
            self._key = self._try(password)
            content = self._content()
            content["meta"].pop("tokens", None)
            content["meta"].pop("ask", None)
            if self.file.exists():  # someone put a file here meanwhile; it is not ours to overwrite
                self.file.rename(self.file.with_name(f"secrets.md.found-{time.strftime('%Y%m%d-%H%M%S')}"))
            write_private(self.file, secretstore.serialize(content["secrets"]).encode("utf-8"))
            write_private(self.settings, _json(content["meta"]))
            if secretstore.parse(self.file.read_bytes().decode("utf-8")) != content["secrets"]:
                self.file.unlink()
                raise RuntimeError("the plain file could not be read back")
            for path in self._backup_files():
                old = self._open_backup(path) if path.suffix == ".enc" else None
                if old is not None:
                    write_private(path.with_suffix(".md"), secretstore.serialize(old).encode("utf-8"))
                    path.unlink()
            self.log.convert(encrypted=False)
            self.sealed.unlink()  # last, so a crash before this leaves an encrypted vault
            self._key = None
        self.log.add(who, "password removed")

    def plain_copies(self):
        """Files in the folder that still look like readable copies of an encrypted vault."""
        if not self.protected:
            return []
        found = [*self.dir.glob("secrets.md*"), *self.backups.glob("*.md"), *self.dir.glob(self.settings.name)]
        return sorted(p.relative_to(self.dir).as_posix() for p in found if p.is_file())

    def seal(self, data, purpose):
        return crypto.seal(self._open_key(), data, purpose)

    def unseal(self, text, purpose):
        return crypto.unseal(self._open_key(), text, purpose)

    def _open_key(self):
        key = self._key  # read once: another thread may lock the vault at any moment
        if key is None:
            raise Locked
        return key

    def _need_protection(self):
        if not self.protected:
            raise Conflict("set a master password first")

    def _try(self, password):
        """The data key, or WrongPassword."""
        self._need_protection()
        try:
            raw = self.sealed.read_bytes()
            key = crypto.unlock_key(crypto.lock_of(raw), password)
            crypto.load(key, raw)
            return key
        except (WrongPassword, ValueError, KeyError, TypeError):
            self.log.add("someone", "wrong password")
            raise WrongPassword from None

    def _seal_leftovers(self):
        """Encrypt or remove what is still readable. Safe to repeat; what is not ours to delete stays and is reported.

        The vault itself is safe by now, so a full disk or a damaged file only
        leaves work for the next unlock. It must not keep the owner out.
        """
        lock, now = crypto.lock_of(self.sealed.read_bytes()), self._content()
        for path in self._backup_files():
            old = self._open_backup(path) if path.suffix == ".md" else None
            with contextlib.suppress(OSError):
                if old is not None:
                    write_private(path.with_suffix(".enc"), crypto.dump(self._key, lock, {"secrets": old, "meta": {}}))
                    path.unlink()
        with contextlib.suppress(*UNREADABLE):
            if secretstore.parse(self.file.read_bytes().decode("utf-8")) == now["secrets"]:
                self.file.resolve().unlink()
                self.file.unlink(missing_ok=True)  # it may have been a link
        with contextlib.suppress(*UNREADABLE):
            if json.loads(self.settings.read_text(encoding="utf-8")) == now["meta"]:
                self.settings.unlink()
        for path in (*self.dir.glob(".secrets-*.tmp"), *self.backups.glob(".secrets-*.tmp")):
            with contextlib.suppress(OSError):
                if time.time() - path.stat().st_mtime > 60 or path.parent == self.backups:  # a younger one may be the log's
                    path.unlink()
        with contextlib.suppress(OSError):
            self.log.convert(encrypted=True)

    # ------------------------------------------------------------- storage

    def _content(self):
        """{"secrets": {section: {key: value}}, "meta": {...}}"""
        if self.protected:
            return crypto.load(self._open_key(), self.sealed.read_bytes())
        content = {"secrets": {}, "meta": {}}
        with contextlib.suppress(FileNotFoundError):
            content["secrets"] = secretstore.parse(self.file.read_bytes().decode("utf-8"))
        with contextlib.suppress(FileNotFoundError):
            content["meta"] = json.loads(self.settings.read_text(encoding="utf-8"))
        return content

    @staticmethod
    def _find(content, section, key):
        try:
            return content["secrets"][section][key]
        except KeyError:
            raise NotFound from None

    @contextlib.contextmanager
    def _change(self, who, what, ref="", undo=False):
        """Edit the content in place; it is saved and logged when the block ends without an error."""
        with self._locked_folder():
            content = self._content()
            yield content
            self._save(content, undo)
        self.log.add(who, what, ref)

    def _save(self, content, undo):
        _forget_deleted(content)
        before = self._content()
        if content == before:
            return
        changed = content["secrets"] != before["secrets"]
        if self.protected:
            data = crypto.dump(self._key, crypto.lock_of(self.sealed.read_bytes()), content)
            if changed:  # looks and dates alone must not push out older secrets
                self._backup(self.sealed, content, undo)
            write_private(self.sealed, data)
            return
        if changed:
            data = secretstore.serialize(content["secrets"]).encode("utf-8")  # fails before anything is touched
            self._backup(self.file, content, undo)
            write_private(self.file.resolve(), data)
        if content["meta"] != before["meta"]:
            write_private(self.settings, _json(content["meta"]))

    @contextlib.contextmanager
    def _locked_folder(self):
        """Hold the vault for one read-change-write, across threads and processes."""
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        with _thread_lock:
            fd = os.open(self.dir / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
            try:
                if fcntl:
                    fcntl.flock(fd, fcntl.LOCK_EX)
                yield
            finally:
                os.close(fd)  # also releases the lock


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _json(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")


def _refs(secrets):
    return {f"{s}.{k}": v for s, kv in secrets.items() for k, v in kv.items()}


def _forget_deleted(content):
    """Drop dates and looks of sections and keys that no longer exist."""
    secrets, meta = content["secrets"], content["meta"]
    for name in ("style", "expires"):
        kept = {s: v for s, v in meta.get(name, {}).items() if s in secrets}
        if name == "expires":
            kept = {s: {k: d for k, d in v.items() if k in secrets[s]} for s, v in kept.items()}
        kept = {s: v for s, v in kept.items() if v}
        meta.pop(name, None)
        if kept:
            meta[name] = kept
    # "ask" stays: if the section comes back, it should still be guarded.


def write_private(path, data):
    """Replace path in one step, so a crash leaves either the old or the new file."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".secrets-", suffix=".tmp")  # mode 600
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
