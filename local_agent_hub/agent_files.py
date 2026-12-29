# SPDX-License-Identifier: AGPL-3.0-or-later
"""The texts an AI tool reads about you and your rules, such as CLAUDE.md or SOUL.md.

Only fixed places next to the skills folder of each tool, and what AGENT_FILES
names, can be read or written. A request names one of the places listed by
read(); any other path is unknown. The text before a change is kept, and a
deleted file can be brought back.
"""

import datetime
import hashlib
import json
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
GONE = "deleted.json"  # next to the earlier texts: where the file was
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
    """{"files": what is there, "places": where a new file can go, "deleted": what can come back}"""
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
                          "text": _text(data), "version": _version(data), "earlier": len(_kept(real)), "renamable": folder})
    return {"files": files, "places": places, "deleted": _deleted()}


def save(path, text, version):
    """Change a listed file. version is the one the person was looking at."""
    data = _checked(text)
    with _work:
        _listed(path)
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


def rename(path, name):
    """Give a file in a folder another name. Returns its new path."""
    with _work:
        listed = _listed(path)
        if not listed["renamable"]:
            raise Refused("the tool looks for exactly this file name")
        if not NAME.fullmatch(name):
            raise Refused("a file name ends with .md and has no / in it")
        old, new = _own(path), _own(Path(path).with_name(name))
        same = os.path.lexists(new) and name.lower() == old.name.lower() and new.samefile(old)  # only other capitals
        if os.path.lexists(new) and not same:
            raise Conflict("a file with this name already exists")
        old.rename(new)
        if not new.is_symlink() and old != new:
            _move_kept(old, new)
        return str(Path(path).with_name(name))


def earlier(path):
    """The texts before the last changes, the newest first. "until" is when each was replaced."""
    with _work:
        _listed(path)
        return [{"until": datetime.datetime.fromtimestamp(f.stat().st_mtime, datetime.UTC).isoformat(timespec="seconds"),
                 "text": _text(f.read_bytes())} for f in reversed(_kept(Path(path).resolve()))]


def _listed(path):
    found = next((f for f in read()["files"] if f["path"] == path), None)
    if found is None:
        raise NotFound("unknown file")
    return found


def delete(path, version):
    """Delete a listed file. Its text is kept, so restore() can bring it back."""
    with _work:
        _listed(path)
        file = _own(path)
        old = file.read_bytes()
        if _version(old) != version:
            raise Conflict("the file was changed by somebody else in the meantime")
        note = {"path": path, "deleted": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"), "mode": file.stat().st_mode & 0o777}
        if file.is_symlink():
            note["link"] = os.readlink(file)  # only the link goes, not the file behind it
        else:
            _keep(file, old)
        folder = kept_folder(file)
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        _write(folder / GONE, json.dumps(note).encode("utf-8"), 0o600)
        file.unlink()


def restore(path):
    """Bring a deleted file back to its place. Returns its path."""
    with _work:
        if not any(d["path"] == path for d in _deleted()):
            raise NotFound("unknown file")
        file = _own(path)
        folder = kept_folder(file)
        note = json.loads((folder / GONE).read_bytes())
        file.parent.mkdir(parents=True, exist_ok=True)
        if "link" in note:
            file.symlink_to(note["link"])
        else:
            last = _kept(file)[-1]
            _write(file, last.read_bytes(), note["mode"])
            last.unlink()  # it is the current text again, not an earlier one
        (folder / GONE).unlink()
        return path


def _own(path):
    """The file itself: links on the way to it are followed, a link in its own place is not."""
    return Path(path).parent.resolve() / Path(path).name


def _deleted():
    """Deleted files whose place is still a listed one and empty, the newest first."""
    out = []
    groups = [(group, path, folder) for group, path, folder, _ in _places()]
    for found in (state.catalog.folder / "file-backups").glob("*/" + GONE):
        try:
            note = json.loads(found.read_bytes())
            path = Path(note["path"])
            group = next((g for g, place, folder in groups if place == (path.parent if folder else path)), None)
            if group is None or os.path.lexists(path) or not ("link" in note or any(found.parent.glob("*.md"))):
                continue
            out.append({"group": group, "name": path.name, "path": note["path"], "deleted": note["deleted"]})
        except (OSError, ValueError, KeyError):
            continue
    return sorted(out, key=lambda d: d["deleted"], reverse=True)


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


def _kept(real):
    return sorted(kept_folder(real).glob("*.md"))


def _keep(real, data):
    folder = kept_folder(real)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    kept = _kept(real)
    number = int(kept[-1].stem) + 1 if kept else 1
    _write(folder / f"{number:08}.md", data, 0o600)
    _thin(real)


def _thin(real):
    for old in _kept(real)[:-KEEP]:
        old.unlink(missing_ok=True)


def _move_kept(old, new):
    """The earlier texts go along with a renamed file, after those of a deleted file that had the new name."""
    source, target = kept_folder(old), kept_folder(new)
    kept = _kept(new)
    number = int(kept[-1].stem) + 1 if kept else 1
    for i, text in enumerate(_kept(old)):
        target.mkdir(parents=True, exist_ok=True, mode=0o700)
        text.rename(target / f"{number + i:08}.md")
    _thin(new)
    for folder in (source, target):
        (folder / GONE).unlink(missing_ok=True)  # the name is in use, or its texts are elsewhere now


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
