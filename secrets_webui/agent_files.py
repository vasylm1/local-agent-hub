# SPDX-License-Identifier: AGPL-3.0-or-later
"""The texts an AI tool reads about you and your rules, such as CLAUDE.md or SOUL.md.

Only fixed places next to the skills folder of each tool, and what AGENT_FILES
names, can be read or written. A request names one of the places listed by
read(); any other path is unknown. The text before a change is kept.
"""

import datetime
import hashlib
import os
import re
import tempfile
import threading
from pathlib import Path

from . import skills_install, state
from .errors import Conflict, NotFound, Refused, TooLarge

# Below the folder of each tool. A name with / at the end is a folder of .md files.
KNOWN = {
    "claude": ("CLAUDE.md", "rules/"),
    "codex": ("AGENTS.override.md", "AGENTS.md"),
    "hermes": ("SOUL.md", "memories/USER.md", "memories/MEMORY.md"),
    "opencode": ("AGENTS.md",),
    "gemini": ("GEMINI.md",),
    "copilot": ("copilot-instructions.md",),
}
NOT_OFFERED = {"AGENTS.override.md"}  # it switches AGENTS.md off, so nobody should start it by accident
NAME = re.compile(r"[^\\/:*?\"<>|\x00-\x1f.][^\\/:*?\"<>|\x00-\x1f]{0,79}\.md", re.IGNORECASE)
MAX_BYTES = 300_000
KEEP = 20  # earlier texts of one file
_work = threading.Lock()


def _places():
    """(group, path, is it a folder, name to offer when it is missing)"""
    for part in os.environ.get("AGENT_FILES", "").split(os.pathsep):
        label, _, place = part.partition("=")
        if place.strip():
            place = Path(place.strip()).expanduser()
            yield label.strip(), place, place.is_dir(), place.name if place.suffix == ".md" and place.parent.is_dir() else (place.is_dir() or None)
    for key, tool in skills_install.tools().items():
        home = tool["dir"].parent
        if key == "codex" and home.name == ".agents":
            home = home.with_name(".codex")  # its skills moved, its rules did not
        for name in KNOWN.get(key, ()):
            yield tool["label"], home / name, name.endswith("/"), name if home.is_dir() and name not in NOT_OFFERED else None


def read():
    """{"files": what is there, "places": where a new file can go}"""
    files, places, seen = [], [], set()
    for group, path, folder, offer in _places():
        if folder:
            if offer:
                places.append({"group": group, "name": None, "place": str(path)})
            candidates = sorted(path.glob("*.md"))
        else:
            candidates = [path]
        for file in candidates:
            try:
                real = file.resolve()
                info = real.stat()
                if real in seen or not real.is_file() or info.st_size > MAX_BYTES:
                    continue
                data = real.read_bytes()
            except FileNotFoundError:
                if offer and not folder and not file.is_symlink():
                    places.append({"group": group, "name": offer, "place": str(file)})
                continue
            except OSError:
                continue
            seen.add(real)
            if not data.strip():
                if offer and not folder:
                    places.append({"group": group, "name": offer, "place": str(file)})
                continue
            changed = datetime.datetime.fromtimestamp(info.st_mtime, datetime.UTC).isoformat(timespec="seconds")
            files.append({"group": group, "name": file.name, "path": str(file), "size": info.st_size, "changed": changed,
                          "text": _text(data), "version": _version(data), "previous": _previous(real)})
    return {"files": files, "places": places}


def save(path, text, version):
    """Change a listed file. version is the one the person was looking at."""
    data = _checked(text)
    with _work:
        if not any(f["path"] == path for f in read()["files"]):
            raise NotFound("unknown file")
        real = Path(path).resolve()
        old = real.read_bytes()
        if _version(old) != version:
            raise Conflict("the file was changed by somebody else in the meantime")
        if b"\r\n" in old:
            data = data.replace(b"\n", b"\r\n")
        if data != old:
            _keep(real, old)
            _write(real, data, real.stat().st_mode & 0o777)


def add(place, name, text):
    """A new file in a listed place. Returns its path."""
    data = _checked(text)
    with _work:
        chosen = next((p for p in read()["places"] if p["place"] == place), None)
        if chosen is None:
            raise NotFound("unknown place")
        path = Path(place)
        if chosen["name"] is None:
            if not NAME.fullmatch(name):
                raise Refused("a file name ends with .md and has no / in it")
            path = path / name
            if path.exists() or path.is_symlink():
                raise Conflict("a file with this name already exists")
        path.parent.mkdir(parents=True, exist_ok=True)
        _write(path.resolve(), data, 0o600)
        return str(path)


def kept_folder(real):
    return state.catalog.folder / "file-backups" / hashlib.sha256(str(real).encode()).hexdigest()[:16]


def _checked(text):
    data = text.replace("\r\n", "\n").encode("utf-8")
    if not data.strip():
        raise Refused("the text is empty")
    if len(data) > MAX_BYTES:
        raise TooLarge("the text is too long")
    return data


def _text(data):
    return data.decode("utf-8", "replace").replace("\r\n", "\n")


def _version(data):
    return hashlib.sha256(data).hexdigest()[:16]


def _previous(real):
    kept = sorted(kept_folder(real).glob("*.md"))
    return _text(kept[-1].read_bytes()) if kept else None


def _keep(real, data):
    folder = kept_folder(real)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    kept = sorted(folder.glob("*.md"))
    number = int(kept[-1].stem) + 1 if kept else 1
    _write(folder / f"{number:08}.md", data, 0o600)
    for old in kept[:max(0, len(kept) + 1 - KEEP)]:
        old.unlink(missing_ok=True)


def _write(path, data, mode):
    """All of it or nothing: a tool may read the file at any moment."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".agent-file-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
