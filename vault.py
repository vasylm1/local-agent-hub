# SPDX-License-Identifier: AGPL-3.0-or-later
"""The secrets file on disk: locked, atomic writes, with a backup of each previous version."""

import contextlib
import os
import tempfile
import threading
import time
from pathlib import Path

import secretstore

try:
    import fcntl
except ImportError:  # Windows: only the in-process lock is available
    fcntl = None

_thread_lock = threading.Lock()


class Vault:
    def __init__(self, folder, keep=20):
        self.dir = Path(folder)
        self.file = self.dir / "secrets.md"
        self.backups = self.dir / "backups"
        self.keep = keep

    def load(self):
        try:
            data = self.file.read_bytes()
        except FileNotFoundError:
            return {}
        return secretstore.parse(data.decode("utf-8"))

    def set(self, section, key, value):
        with self._locked():
            sections = self.load()
            sections.setdefault(section, {})[key] = value
            self._save(sections)

    def delete(self, section, key):
        with self._locked():
            sections = self.load()
            if key not in sections.get(section, {}):
                return
            del sections[section][key]
            if not sections[section]:
                del sections[section]
            self._save(sections)

    def delete_section(self, section):
        with self._locked():
            sections = self.load()
            if section in sections:
                del sections[section]
                self._save(sections)

    @contextlib.contextmanager
    def _locked(self):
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

    def _save(self, sections):
        data = secretstore.serialize(sections).encode("utf-8")  # fails before anything is touched
        self._backup()
        _write_private(self.file.resolve(), data)

    def _backup(self):
        if self.keep <= 0 or not self.file.exists():
            return
        self.backups.mkdir(exist_ok=True, mode=0o700)
        now = time.time_ns()
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now // 10**9))
        _write_private(self.backups / f"secrets-{stamp}-{now % 10**9:09d}.md", self.file.read_bytes())
        for old in sorted(self.backups.glob("secrets-*.md"))[: -self.keep]:
            old.unlink()


def _write_private(path, data):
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
