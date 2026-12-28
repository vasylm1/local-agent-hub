# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one vault and gate this process works with."""

import os
from pathlib import Path

from . import access, vault

SECRETS_DIR = Path(os.environ.get("SECRETS_DIR", "~/.secrets")).expanduser()

store = vault.Vault(SECRETS_DIR, keep=int(os.environ.get("SECRETS_BACKUPS", "20")))
gate = access.Gate()
