# SPDX-License-Identifier: AGPL-3.0-or-later
"""The activity log: one line per event, never a value. Encrypted together with the vault."""

import contextlib
import json
import os
import threading
import time

LINES = 5000


class Log:
    """The vault owns its log and writes to it as part of every read and change."""

    def __init__(self, vault):
        self.vault = vault
        self.file = vault.dir / "activity.log"
        self._lock = threading.RLock()

    def add(self, who, what, ref=""):
        if self.vault.locked:
            ref = ""  # no key to encrypt it with, so leave names out
        line = self._encode({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "who": who, "what": what, "ref": ref})
        with self._lock, contextlib.suppress(OSError):
            self.vault.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(self.file, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as out:
                out.write(line + "\n")
            if self.file.stat().st_size > LINES * 400:
                self._write(self._lines()[-LINES // 2:])

    def read(self, limit=500):
        """Newest first. Lines that cannot be read are left out."""
        out = []
        for line in reversed(self._lines()[-limit:]):
            with contextlib.suppress(Exception):
                out.append(json.loads(self._plain(line)))
        return out

    def convert(self, encrypted):
        """Bring every line into the form that fits the vault. Lines that cannot be read stay."""
        with self._lock:
            lines, new = self._lines(), []
            for line in lines:
                if line.startswith("enc:") != encrypted:
                    with contextlib.suppress(Exception):
                        line = self._sealed(line) if encrypted else self._plain(line)
                new.append(line)
            if new != lines:
                self._write(new)

    def _encode(self, entry):
        line = json.dumps(entry, ensure_ascii=False)
        return self._sealed(line) if self.vault.protected and not self.vault.locked else line

    def _sealed(self, line):
        return "enc:" + self.vault.seal(line.encode("utf-8"), b"log")

    def _plain(self, line):
        return self.vault.unseal(line[4:], b"log").decode("utf-8") if line.startswith("enc:") else line

    def _lines(self):
        try:
            return self.file.read_text(encoding="utf-8", errors="replace").splitlines()
        except FileNotFoundError:
            return []

    def _write(self, lines):
        from .vault import write_private

        write_private(self.file, "".join(line + "\n" for line in lines).encode("utf-8"))
