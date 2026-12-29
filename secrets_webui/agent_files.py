# SPDX-License-Identifier: AGPL-3.0-or-later
"""The texts an AI tool reads about you and your rules, such as CLAUDE.md or SOUL.md. Read only.

Only fixed places next to the skills folder of each tool, and what AGENT_FILES
names, can be read. A request cannot ask for a path.
"""

import datetime
import os
from pathlib import Path

from . import skills_install

# Below the folder of each tool.
KNOWN = {
    "claude": ("CLAUDE.md",),
    "codex": ("AGENTS.override.md", "AGENTS.md"),
    "hermes": ("SOUL.md", "memories/USER.md", "memories/MEMORY.md"),
    "opencode": ("AGENTS.md",),
    "gemini": ("GEMINI.md",),
    "copilot": ("copilot-instructions.md",),
}
MAX_BYTES = 300_000


def _own():
    """AGENT_FILES="About me=/folder/of/notes:Rules=/home/me/CLAUDE.md", split like PATH."""
    for part in os.environ.get("AGENT_FILES", "").split(os.pathsep):
        label, _, place = part.partition("=")
        if place.strip():
            place = Path(place.strip()).expanduser()
            yield from ((label.strip(), file) for file in (sorted(place.glob("*.md")) if place.is_dir() else [place]))


def _of_tools():
    for key, tool in skills_install.tools().items():
        home = tool["dir"].parent
        if key == "codex" and home.name == ".agents":
            home = home.with_name(".codex")  # its skills moved, its rules did not
        yield from ((tool["label"], home / name) for name in KNOWN.get(key, ()))


def read():
    out, seen = [], set()
    for group, path in [*_own(), *_of_tools()]:
        try:
            real = path.resolve()
            info = real.stat()
            if real in seen or not real.is_file() or info.st_size > MAX_BYTES:
                continue
            text = real.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        seen.add(real)
        if text.strip():
            changed = datetime.datetime.fromtimestamp(info.st_mtime, datetime.UTC).isoformat(timespec="seconds")
            out.append({"group": group, "name": path.name, "path": str(path), "size": info.st_size, "changed": changed, "text": text})
    return out
