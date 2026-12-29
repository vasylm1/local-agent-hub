import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Never touch a real vault or real skill folders: point everything at a temp dir
# before the app is imported.
_tmp = Path(tempfile.mkdtemp(prefix="local-agent-hub-test-"))
os.environ["SECRETS_DIR"] = str(_tmp / "secrets")
os.environ["SKILLS_DATA_DIR"] = str(_tmp / "data")
os.environ["CLAUDE_CONFIG_DIR"] = str(_tmp / "claude-settings")
for _tool in ("claude", "codex", "hermes", "opencode", "gemini", "copilot", "cursor"):
    os.environ[f"SKILLS_{_tool.upper()}_DIR"] = str(_tmp / _tool)

# A stand-in for the installed command, so that the filter for chats can be switched on.
_command = _tmp / "bin" / "secret"
_command.parent.mkdir()
_command.write_text("#!/bin/sh\nexit 0\n")
_command.chmod(0o755)
os.environ["PATH"] = f"{_command.parent}{os.pathsep}{os.environ['PATH']}"

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def fast_password_hash(monkeypatch):
    from local_agent_hub import crypto

    monkeypatch.setattr(crypto, "SCRYPT_N", 2**10)


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from local_agent_hub import access, app, state, vault

    monkeypatch.setattr(state, "store", vault.Vault(tmp_path / "secrets"))
    monkeypatch.setattr(state, "gate", access.Gate())
    return TestClient(app.app, base_url="http://127.0.0.1:8766", raise_server_exceptions=False)
