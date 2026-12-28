# SPDX-License-Identifier: AGPL-3.0-or-later
"""The vault on disk: locked, atomic writes, with a backup of each previous version.

Without a master password: secrets.md (plain text) and settings.json (dates,
looks). With one: a single encrypted secrets.enc holding both.
"""

import contextlib
import json
import os
import tempfile
import threading
import time
from pathlib import Path

from . import crypto, secretstore
from .crypto import WrongPassword  # noqa: F401  (part of this module's interface)

try:
    import fcntl
except ImportError:  # Windows: only the in-process lock is available
    fcntl = None

_thread_lock = threading.RLock()


class Locked(Exception):
    """The vault is encrypted and the password was not entered yet."""


class Vault:
    def __init__(self, folder, keep=20):
        self.dir = Path(folder)
        self.file = self.dir / "secrets.md"
        self.settings = self.dir / "settings.json"
        self.sealed = self.dir / "secrets.enc"
        self.backups = self.dir / "backups"
        self.keep = keep
        self._key = None

    # ------------------------------------------------------------- reading

    @property
    def protected(self):
        return self.sealed.exists()

    @property
    def locked(self):
        return self.protected and self._key is None

    def content(self):
        """{"secrets": {section: {key: value}}, "meta": {...}}"""
        if self.protected:
            if self._key is None:
                raise Locked
            return crypto.load(self._key, self.sealed.read_bytes())
        content = {"secrets": {}, "meta": {}}
        with contextlib.suppress(FileNotFoundError):
            content["secrets"] = secretstore.parse(self.file.read_bytes().decode("utf-8"))
        with contextlib.suppress(FileNotFoundError):
            content["meta"] = json.loads(self.settings.read_text(encoding="utf-8"))
        return content

    def load(self):
        return self.content()["secrets"]

    def meta(self):
        return self.content()["meta"]

    # ------------------------------------------------------------- changing

    @contextlib.contextmanager
    def change(self):
        """Edit the content in place; it is saved when the block ends without an error."""
        with self._locked_folder():
            content = self.content()
            yield content
            self._save(content)

    def set(self, section, key, value):
        with self.change() as content:
            content["secrets"].setdefault(section, {})[key] = value

    def delete(self, section, key):
        with self.change() as content:
            secrets = content["secrets"]
            secrets.get(section, {}).pop(key, None)
            if not secrets.get(section, True):
                del secrets[section]

    def delete_section(self, section):
        with self.change() as content:
            content["secrets"].pop(section, None)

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

    def _save(self, content):
        _forget_deleted(content)
        before = self.content()
        if content == before:
            return
        if self.protected:
            raw = self.sealed.read_bytes()
            self._backup(self.sealed, content)
            write_private(self.sealed, crypto.dump(self._key, crypto.lock_of(raw), content))
            return
        if content["secrets"] != before["secrets"]:
            data = secretstore.serialize(content["secrets"]).encode("utf-8")  # fails before anything is touched
            self._backup(self.file, content)
            write_private(self.file.resolve(), data)
        if content["meta"] != before["meta"]:
            write_private(self.settings, json.dumps(content["meta"], ensure_ascii=False, indent=2).encode("utf-8"))

    def _backup(self, source, content):
        keep = content["meta"].get("prefs", {}).get("backups", self.keep)
        if keep <= 0 or not source.exists():
            return
        self.backups.mkdir(exist_ok=True, mode=0o700)
        now = time.time_ns()
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now // 10**9))
        write_private(self.backups / f"secrets-{stamp}-{now % 10**9:09d}{source.suffix}", source.read_bytes())
        for old in self._backup_files()[:-keep]:
            old.unlink()

    def _backup_files(self):
        return sorted(p for p in self.backups.glob("secrets-*") if p.suffix in (".md", ".enc"))

    def earlier(self):
        """[(name, secrets)] of the backups, newest first. Unreadable ones are left out."""
        out = []
        for path in reversed(self._backup_files()):
            with contextlib.suppress(OSError, ValueError, WrongPassword):
                raw = path.read_bytes()
                secrets = crypto.load(self._key, raw)["secrets"] if path.suffix == ".enc" else secretstore.parse(raw.decode("utf-8"))
                out.append((path.stem, secrets))
        return out

    # ------------------------------------------------------------- password

    def protect(self, password):
        """Encrypt the vault and its backups, then remove the plain files."""
        with self._locked_folder():
            key, content = os.urandom(32), self.content()
            lock = crypto.lock_key(key, password)
            write_private(self.sealed, crypto.dump(key, lock, content))
            # Nothing plain is deleted before the encrypted file is proven readable.
            raw = self.sealed.read_bytes()
            if crypto.load(crypto.unlock_key(crypto.lock_of(raw), password), raw) != content:
                self.sealed.unlink()
                raise RuntimeError("the encrypted file could not be read back")
            self._key = key
            for old in self.backups.glob("secrets-*.md"):
                past = {"secrets": secretstore.parse(old.read_bytes().decode("utf-8")), "meta": {}}
                write_private(old.with_suffix(".enc"), crypto.dump(key, lock, past))
                old.unlink()
            for plain in (self.file.resolve(), self.file, self.settings):
                plain.unlink(missing_ok=True)

    def unlock(self, password):
        key = crypto.unlock_key(crypto.lock_of(self.sealed.read_bytes()), password)
        crypto.load(key, self.sealed.read_bytes())
        self._key = key

    def lock(self):
        self._key = None

    def change_password(self, current, new):
        with self._locked_folder():
            self.unlock(current)
            lock = crypto.lock_key(self._key, new)
            for path in [self.sealed, *self.backups.glob("secrets-*.enc")]:
                with contextlib.suppress(WrongPassword):
                    write_private(path, crypto.dump(self._key, lock, crypto.load(self._key, path.read_bytes())))

    def unprotect(self, password):
        with self._locked_folder():
            self.unlock(password)
            content = self.content()
            content["meta"].pop("tokens", None)
            content["meta"].pop("ask", None)
            write_private(self.file, secretstore.serialize(content["secrets"]).encode("utf-8"))
            write_private(self.settings, json.dumps(content["meta"], ensure_ascii=False, indent=2).encode("utf-8"))
            if secretstore.parse(self.file.read_bytes().decode("utf-8")) != content["secrets"]:
                self.file.unlink()
                raise RuntimeError("the plain file could not be read back")
            for old in self.backups.glob("secrets-*.enc"):
                with contextlib.suppress(WrongPassword):
                    past = crypto.load(self._key, old.read_bytes())["secrets"]
                    write_private(old.with_suffix(".md"), secretstore.serialize(past).encode("utf-8"))
                    old.unlink()
            self.sealed.unlink()
            self._key = None

    def seal(self, data, purpose):
        return crypto.seal(self._key, data, purpose)

    def unseal(self, text, purpose):
        return crypto.unseal(self._key, text, purpose)

    def plain_copies(self):
        """Files next to an encrypted vault that still look like readable copies of it."""
        if not self.protected:
            return []
        return sorted(p.name for p in self.dir.glob("secrets.md*") if p.is_file())


def _forget_deleted(content):
    """Drop dates, looks and rules of sections and keys that no longer exist."""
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
