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
import datetime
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
LOOKS = {"category": r".{1,40}", "hue": r"[a-z]{1,10}", "icon": r"[a-z]{1,20}"}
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

    def all(self):
        """{section: {key: value}} for the search for leaks. Not logged, as nothing of it leaves the app."""
        return self._content()["secrets"]

    def read(self, who, section, key):
        value = self._find(self._content(), section, key)
        self.log.add(who, "read", f"{section}.{key}")
        return value

    def read_section(self, who, section):
        """{key: value} of one section, logged as one read."""
        values = self._section(section)
        self.log.add(who, "read", section)
        return values

    @staticmethod
    def check(section, key, value):
        """True, or an error that says why this can't be saved."""
        if not secretstore.valid_section(section):
            raise Refused(SECTION_MSG)
        if section == "*":
            raise Refused("'*' means all sections for a token; choose another name")
        if not secretstore.valid_key(key):
            raise Refused(KEY_MSG)
        f"{section}{key}{value}".encode("utf-8")
        return True

    def set(self, who, section, key, value):
        section, key = section.strip(), key.strip()
        self.check(section, key, value)
        with self._change(who, "saved", f"{section}.{key}") as content:
            content["secrets"].setdefault(section, {})[key] = value

    def rename(self, who, section, key, name):
        """Give a key another name. Its value, place and date stay."""
        name = name.strip()
        self.check("section", name, "")
        with self._change(who, "renamed", f"{section}.{key} > {name}") as content:
            self._find(content, section, key)
            if name in content["secrets"][section]:
                raise Conflict("a key with this name already exists")
            for all_ in (content["secrets"], content["meta"].get("expires", {})):
                if section in all_:
                    all_[section] = _renamed(all_[section], key, name)

    def rename_section(self, who, section, name):
        """Give a section another name. Dates, looks, questions and the rights of tokens go along."""
        name = name.strip()
        self.check(name, "key", "")
        with self._change(who, "renamed", f"{section} > {name}") as content:
            meta = content["meta"]
            if section not in content["secrets"]:
                raise NotFound
            if name in content["secrets"]:
                raise Conflict("a section with this name already exists")
            content["secrets"] = _renamed(content["secrets"], section, name)
            for part in ("expires", "style"):
                if part in meta:
                    meta[part] = _renamed(meta[part], section, name)
            if section in meta.get("ask", []):  # the old name stays guarded too: an earlier version can bring it back
                meta["ask"] = sorted({*meta["ask"], name})
            for token in meta.get("tokens", []):
                # A token may still list the new name from a section that is gone. That must not open this one.
                if "*" in token["sections"]:
                    continue
                rights = set(token["sections"]) - {name}
                token["sections"] = sorted(rights - {section} | {name} if section in rights else rights)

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
        values = self._section(section)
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
        with self._change(who, "preferences", ", ".join(f"{k}: {json.dumps(v)}" for k, v in choices.items())) as content:
            content["meta"].setdefault("prefs", {}).update(choices)

    # -------------------------------------------------------------- tokens

    def tokens(self):
        """What is known about each token, with its last and any unusual use. Never the token itself."""
        tokens = [_about(t) for t in self._content()["meta"].get("tokens", [])]
        use = self.log.use([t["name"] for t in tokens], _today())
        return [{**t, **use[t["name"]]} for t in tokens]

    def add_token(self, who, name, sections, expires=None, write=False):
        """(id, token). The token itself is not stored, only its hash. It works through the day `expires`."""
        self._need_protection()
        name = name.strip() or "token"
        if name.lower() in RESERVED_NAMES:
            raise Refused("choose another name; the activity log uses this one itself")
        if expires and expires < _today():
            raise Refused("the end date is in the past")
        token, number = "swt_" + random.token_urlsafe(32), random.token_hex(6)
        with self._change(who, "token created", name) as content:
            tokens = content["meta"].setdefault("tokens", [])
            if any(t["name"].lower() == name.lower() for t in tokens):
                raise Conflict("another token has this name")  # the log tells them apart by name
            tokens.append({"id": number, "name": name, "sections": sorted(set(sections)), "created": _today(),
                           "expires": expires, "write": write, "hash": _hash(token)})
        return number, token

    def find_token(self, token):
        """What is known about it, or None when it does not exist or has ended."""
        for entry in self._content()["meta"].get("tokens", []):
            if hmac.compare_digest(entry["hash"], _hash(token)):
                return _about(entry) if _works(entry) else None
        return None

    def has_token(self, number):
        """Whether the token with this id still exists and has not ended."""
        return any(t["id"] == number and _works(t) for t in self._content()["meta"].get("tokens", []))

    def change_token(self, who, number, sections, expires=None, write=False):
        """Other rights for the same token. The name stays, as the log knows the token by it."""
        if expires and expires < _today():
            raise Refused("the end date is in the past")
        name = next((t["name"] for t in self._content()["meta"].get("tokens", []) if t["id"] == number), None)
        if name is None:
            raise NotFound
        with self._change(who, "token changed", name) as content:
            for token in content["meta"].get("tokens", []):
                if token["id"] == number:
                    token.update(sections=sorted(set(sections)), expires=expires, write=write)

    def delete_token(self, who, number):
        name = next((t["name"] for t in self._content()["meta"].get("tokens", []) if t["id"] == number), "")
        with self._change(who, "token deleted", name) as content:
            content["meta"]["tokens"] = [t for t in content["meta"].get("tokens", []) if t["id"] != number]

    # ------------------------------------------------------------- backups

    def versions(self):
        """Earlier versions, newest first, with the names that differ from now and which of them it holds. No values."""
        now, out = _refs(self._content()["secrets"]), []
        for path in reversed(self._backup_files()):
            old = self._open_backup(path)
            if old is not None:
                then = _refs(old)
                at = time.strptime(BACKUP.fullmatch(path.name)[1], "%Y%m%d-%H%M%S")
                differs = sorted(r for r in now.keys() | then.keys() if now.get(r) != then.get(r))
                out.append({"id": path.stem, "at": time.strftime("%Y-%m-%dT%H:%M:%S", at), "keys": len(then),
                            "differs": differs, "holds": [r for r in differs if r in then]})
        return out

    def restore(self, who, number):
        """Bring back the secrets of an earlier version. Tokens and preferences stay as they are."""
        old = self._version(number)
        with self._change(who, "restored", number, undo=True) as content:
            content["secrets"] = old

    def restore_one(self, who, number, section, key):
        """Bring back one secret of an earlier version. Everything else stays."""
        value = self._find({"secrets": self._version(number)}, section, key)
        with self._change(who, "restored", f"{section}.{key}", undo=True) as content:
            content["secrets"].setdefault(section, {})[key] = value

    def restore_copy(self, who, name, raw, typed=""):
        """Use a downloaded copy: its secrets, dates and looks. Tokens, preferences and the password stay. Returns how many secrets."""
        copy = self._open_copy(raw, typed)
        with self._change(who, "restored", name, undo=True) as content:
            content["secrets"], meta = copy["secrets"], content["meta"]
            for part in ("expires", "style"):
                meta[part] = {**meta.get(part, {}), **copy["meta"][part]}
            if self.protected:
                meta["ask"] = sorted({*meta.get("ask", []), *copy["meta"]["ask"]})
        return len(_refs(copy["secrets"]))

    def _open_copy(self, raw, typed):
        """The content of a downloaded file. typed is the password or the recovery key it had then."""
        try:
            if raw.lstrip().startswith(b"{"):
                copy = crypto.load(self._key_of(raw, typed), raw)
            else:
                copy = {"secrets": secretstore.parse(raw.decode("utf-8")), "meta": {}}
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, MemoryError):
            raise Refused("the file is not a copy of a vault") from None
        secrets = copy.get("secrets") if isinstance(copy, dict) else None
        if not (isinstance(secrets, dict) and all(isinstance(kv, dict) for kv in secrets.values())
                and all(isinstance(v, str) and secretstore.valid_section(s.replace(".", "")) and secretstore.valid_key(k)  # a file written by hand can have a dot
                        for s, kv in secrets.items() for k, v in kv.items())
                and any(secrets.values())):  # an empty one would only empty this vault
            raise Refused("the file is not a copy of a vault")
        return {"secrets": secrets, "meta": _trusted(copy.get("meta"))}

    def _key_of(self, raw, typed):
        lock, mine = crypto.lock_of(raw), self._key
        if mine:
            with contextlib.suppress(WrongPassword):
                crypto.load(mine, raw)
                return mine  # a copy of this very vault
        if not typed:
            raise Refused("the copy is encrypted; enter its password or recovery key")
        try:
            return crypto.unlock_key(lock, typed)
        except WrongPassword:
            if "recovery" not in lock:
                raise
        return crypto.unlock_key(lock["recovery"], crypto.recovery_text(typed))

    def _version(self, number):
        path = next((p for p in self._backup_files() if p.stem == number), None)
        old = path and self._open_backup(path)
        if old is None:
            raise NotFound
        return old

    def download(self, who):
        """(file name, bytes) of the vault file: encrypted when a master password is set."""
        file = self.sealed if self.protected else self.file
        if not file.exists():
            raise NotFound
        name, data = f"{file.stem}-{time.strftime('%Y%m%d')}{file.suffix}", file.read_bytes()
        try:
            with self._change(who, "exported") as content:
                content["meta"]["downloaded"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        except OSError:  # a full disk is a good reason to take a copy, so it must not stop one
            self.log.add(who, "exported")
        return name, data

    def storage(self):
        """Where the earlier versions are, how much they take, and when a copy was last downloaded."""
        files, folder = self._backup_files(), self.backups
        with contextlib.suppress(ValueError):  # not in the home folder
            folder = "~" / folder.relative_to(Path.home())
        return {"folder": str(folder), "versions": len(files), "size": sum(f.stat().st_size for f in files),
                "downloaded": self._content()["meta"].get("downloaded")}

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

    @property
    def recoverable(self):
        """Whether a recovery key exists."""
        with contextlib.suppress(*UNREADABLE):
            return "recovery" in crypto.lock_of(self.sealed.read_bytes())
        return False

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
            before = crypto.lock_of(self.sealed.read_bytes())
            if "recovery" in before:
                lock["recovery"] = before["recovery"]
            self._relock(lock)
        self.log.add(who, "password set")

    def add_recovery(self, who, password):
        """A new recovery key, returned once. An earlier one stops working."""
        with self._locked_folder():
            self._need_protection()
            self._key = self._try(password)
            code = self._relock(crypto.lock_of(self.sealed.read_bytes()), with_recovery=True)
        self.log.add(who, "recovery key made")
        return code

    def recover(self, who, code, new):
        """Set a new password with the recovery key. Returns the next recovery key, as this one is used up."""
        with self._locked_folder():
            self._need_protection()
            before, self._key = self._key, self._try(code, "recovery")
            try:
                code = self._relock(crypto.lock_key(self._key, new), with_recovery=True)
            except BaseException:
                self._key = before  # nothing was changed, so a locked vault stays locked
                raise
            self._seal_leftovers()
        self.log.add(who, "recovered")
        return code

    def _relock(self, lock, with_recovery=False):
        """Put new locks on the vault and every backup, or on none of them. The vault comes last."""
        code, files = None, []
        if with_recovery:
            code = crypto.new_recovery()
            lock = {**lock, "recovery": crypto.lock_key(self._key, crypto.recovery_text(code))}
        for path in self._backup_files():
            try:
                old = crypto.load(self._key, path.read_bytes()) if path.suffix == ".enc" else None
            except UNREADABLE:
                continue  # damaged, or made with another key
            if old is not None:
                files.append((path, crypto.dump(self._key, lock, old)))
        write_all([*files, (self.sealed, crypto.dump(self._key, lock, self._content()))])
        return code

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

    def _try(self, typed, what="password"):
        """The data key, or WrongPassword. What was typed is the password or the recovery key."""
        self._need_protection()
        try:
            raw = self.sealed.read_bytes()
            lock = crypto.lock_of(raw)
            if what == "recovery":
                key = crypto.unlock_key(lock["recovery"], crypto.recovery_text(typed))
            else:
                key = crypto.unlock_key(lock, typed)
            crypto.load(key, raw)
            return key
        except (WrongPassword, ValueError, KeyError, TypeError):
            self.log.add("someone", "wrong recovery key" if what == "recovery" else "wrong password")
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

    def _section(self, section):
        values = self._content()["secrets"].get(section)
        if values is None:
            raise NotFound
        return values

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


def _today():
    return time.strftime("%Y-%m-%d")


def _about(token):
    """A stored token without its hash. Tokens made before 1.4 have no end date and only read."""
    return {**{k: token[k] for k in ("id", "name", "sections", "created")},
            "expires": token.get("expires"), "write": token.get("write", False)}


def _works(token):
    return not token.get("expires") or token["expires"] >= _today()


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _json(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")


def _trusted(meta):
    """Dates, looks and questions of a file somebody else may have made: only what this app would write itself."""
    meta = meta if isinstance(meta, dict) else {}
    out = {}
    for part, fits in (("expires", lambda name, value: _is_day(value)), ("style", lambda name, value: re.fullmatch(LOOKS.get(name, "(?!)"), value))):
        found = meta.get(part) if isinstance(meta.get(part), dict) else {}
        out[part] = {s: {k: v for k, v in kv.items() if isinstance(v, str) and fits(k, v)}
                     for s, kv in found.items() if isinstance(kv, dict)}
    out["ask"] = [s for s in meta["ask"] if isinstance(s, str)] if isinstance(meta.get("ask"), list) else []
    return out


def _is_day(text):
    try:
        return datetime.date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _renamed(values, old, new):
    """The same dict in the same order, with one name changed."""
    return {new if name == old else name: value for name, value in values.items()}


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
    write_all([(path, data)])


def write_all(files):
    """Replace every (path, data). All are on the disk before the first one is replaced, so a full disk changes nothing."""
    ready = []
    try:
        for path, data in files:
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".secrets-", suffix=".tmp")  # mode 600
            ready.append((tmp, path))
            with os.fdopen(fd, "wb") as out:
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
        for tmp, path in ready:
            os.replace(tmp, path)
    except BaseException:
        for tmp, _ in ready:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
        raise
