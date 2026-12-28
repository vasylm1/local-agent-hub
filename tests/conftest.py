import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Never touch a real vault or real skill folders: point everything at a temp dir
# before the app is imported.
_tmp = Path(tempfile.mkdtemp(prefix="secrets-webui-test-"))
os.environ["SECRETS_DIR"] = str(_tmp / "secrets")
os.environ["SKILLS_DATA_DIR"] = str(_tmp / "data")
os.environ["SKILLS_CLAUDE_DIR"] = str(_tmp / "claude")
os.environ["SKILLS_CODEX_DIR"] = str(_tmp / "codex")

import pytest  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    import app
    import vault

    monkeypatch.setattr(app, "store", vault.Vault(tmp_path / "secrets"))
    return TestClient(app.app, base_url="http://127.0.0.1:8766", raise_server_exceptions=False)
