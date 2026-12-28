# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one vault, gate and skills catalog this process works with."""

import os
from pathlib import Path

from . import access, skills_catalog, vault

SECRETS_DIR = Path(os.environ.get("SECRETS_DIR", "~/.secrets")).expanduser()


def _skills_dir():
    if os.environ.get("SKILLS_DATA_DIR"):
        return Path(os.environ["SKILLS_DATA_DIR"]).expanduser()
    beside_code = Path(__file__).parent.parent / "data"  # where a git checkout kept it before 1.1
    return beside_code if beside_code.is_dir() else SECRETS_DIR / "skills"


store = vault.Vault(SECRETS_DIR, keep=int(os.environ.get("SECRETS_BACKUPS", "20")))
gate = access.Gate()
# Where each tool looks for skills. Both VS Code extensions read these.
catalog = skills_catalog.Catalog(
    _skills_dir(),
    {"claude": {"label": "Claude Code", "dir": Path(os.environ.get("SKILLS_CLAUDE_DIR", Path.home() / ".claude" / "skills"))},
     "codex": {"label": "Codex", "dir": Path(os.environ.get("SKILLS_CODEX_DIR", Path.home() / ".codex" / "skills"))}},
    read_secret=lambda section, key: store.read("this app", section, key))
