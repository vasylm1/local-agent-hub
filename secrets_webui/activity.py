# SPDX-License-Identifier: AGPL-3.0-or-later
"""The activity log: one line per event, never a value. Encrypted together with the vault."""

import contextlib
import json
import os
import threading
import time

MAX_BYTES = 2_000_000  # then the older half goes, except for the counts
MAX_REF = 300
USE = {"read", "saved", "denied", "refused"}
ALWAYS_USUAL = 20  # requests a day that never look strange


class Log:
    """The vault owns its log and writes to it as part of every read and change."""

    def __init__(self, vault):
        self.vault = vault
        self.file = vault.dir / "activity.log"
        self._lock = threading.RLock()

    def add(self, who, what, ref=""):
        if self.vault.locked:
            ref = ""  # no key to encrypt it with, so leave names out
        ref = ref[:MAX_REF].encode("utf-8", "replace").decode("utf-8")  # what a tool asked for can be anything
        line = self._encode({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "who": who, "what": what, "ref": ref})
        with self._lock, contextlib.suppress(OSError):
            self.vault.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(self.file, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as out:
                out.write(line + "\n")
            size = self.file.stat().st_size
            if size > MAX_BYTES and not self.vault.locked or size > 10 * MAX_BYTES:  # locked: the old lines can't be counted
                self._trim()

    def read(self, limit=500):
        """Newest first. Lines that cannot be read are left out."""
        return [{k: e[k] for k in ("at", "who", "what", "ref")} for e in self._entries(reversed(self._lines()[-limit:])) if e["what"] != "used"]

    def use(self, names, today):
        """{name: {"last_used", "unusual"}} for the names of tokens.

        Unusual means: three times more requests today than on the busiest day
        before. A token without a day before has no usual amount yet.
        """
        used, out = _count(self._entries(self._lines())) if names else {}, {}
        for name in names:
            days = used.get(name, {})
            now, before = days.get(today, {"count": 0})["count"], [d["count"] for day, d in days.items() if day != today]
            out[name] = {"last_used": max((d["at"] for d in days.values()), default=None),
                         "unusual": bool(before) and now > max(ALWAYS_USUAL, 3 * max(before))}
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

    def _trim(self):
        """Keep the newest lines, and for each token its last day of the rest and the busiest one before."""
        lines, size = self._lines(), 0
        cut = len(lines)
        while cut and size + len(lines[cut - 1]) < MAX_BYTES // 2:
            cut -= 1
            size += len(lines[cut])
        kept = []
        for who, days in _count(self._entries(lines[:cut])).items():
            last = days.pop(max(days))
            busiest = [max(days.values(), key=lambda d: d["count"])] if days else []
            kept += [self._encode({"who": who, "what": "used", "ref": "", **day}) for day in (*busiest, last)]
        self._write(kept + lines[cut:])

    def _entries(self, lines):
        for line in lines:
            with contextlib.suppress(Exception):
                entry = json.loads(self._plain(line))
                yield {"at": entry["at"], "who": entry["who"], "what": entry["what"], "ref": entry["ref"], "count": int(entry.get("count", 1))}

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


def _count(entries):
    """{who: {day: {"at": last time, "count": requests}}}, from the oldest entry to the newest."""
    out = {}
    for entry in entries:
        if entry["what"] == "token created":
            out.pop(entry["ref"], None)  # an older token had the same name
        elif entry["what"] in USE or entry["what"] == "used":  # "used" is a day that was counted before
            day = out.setdefault(entry["who"], {}).setdefault(entry["at"][:10], {"count": 0})
            day.update(at=entry["at"], count=day["count"] + entry["count"])
    return out
