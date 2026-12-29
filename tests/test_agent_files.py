"""What AI tools read about the person: only the known places, only with a session."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from secrets_webui import agent_files

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENT_FILES", raising=False)
    for tool in ("claude", "codex", "hermes", "opencode", "gemini", "copilot", "cursor"):
        monkeypatch.setenv(f"SKILLS_{tool.upper()}_DIR", str(tmp_path / tool / "skills"))
        (tmp_path / tool).mkdir()
    return tmp_path


def names():
    return [(f["group"], f["name"]) for f in agent_files.read()]


def test_the_known_files_of_the_tools(home):
    assert names() == []
    (home / "claude" / "CLAUDE.md").write_text("# Rules")
    (home / "claude" / "settings.json").write_text("{}")
    (home / "hermes" / "memories").mkdir()
    (home / "hermes" / "memories" / "USER.md").write_text("me")
    (home / "hermes" / "SOUL.md").write_text("  \n")  # empty: nothing to show
    assert names() == [("Claude Code", "CLAUDE.md"), ("Hermes", "USER.md")]


def test_own_files_and_folders_come_first_and_only_once(home, monkeypatch):
    (home / "claude" / "CLAUDE.md").write_text("# Rules")
    me = home / "me"
    me.mkdir()
    for name in ("b.md", "a.md", "key.txt"):
        (me / name).write_text(name)
    monkeypatch.setenv("AGENT_FILES", f"About me={me}:Rules={home / 'claude' / 'CLAUDE.md'}:Gone={home / 'gone.md'}:nonsense:")
    assert names() == [("About me", "a.md"), ("About me", "b.md"), ("Rules", "CLAUDE.md")]


def test_a_huge_file_is_left_out(home):
    (home / "claude" / "CLAUDE.md").write_text("x" * (agent_files.MAX_BYTES + 1))
    assert names() == []


def test_codex_keeps_its_rules_outside_the_shared_skills_folder(home, monkeypatch):
    monkeypatch.setenv("SKILLS_CODEX_DIR", str(home / ".agents" / "skills"))
    (home / ".codex").mkdir()
    (home / ".codex" / "AGENTS.md").write_text("# Codex")
    assert names() == [("Codex", "AGENTS.md")]


def test_not_for_tokens_or_a_locked_vault(home, client):
    (home / "claude" / "CLAUDE.md").write_text("# Rules")
    assert client.get("/api/agent-files").json()["files"][0]["text"] == "# Rules"
    client.post("/api/secret", json={"section": "s", "key": "k", "value": "v"})
    assert client.post("/api/protection", json={"password": "a long password"}).status_code == 200
    token = client.post("/api/tokens", json={"name": "job", "sections": ["s"]}).json()["token"]
    client.cookies.clear()
    assert client.get("/api/agent-files").status_code == 401
    assert client.get("/api/agent-files", headers={"Authorization": f"Bearer {token}"}).status_code == 403
    client.post("/api/lock")
    assert client.get("/api/agent-files").status_code == 423


def test_the_demo_never_shows_the_files_of_this_computer(tmp_path):
    for name in (".claude/CLAUDE.md", ".codex/AGENTS.md", ".hermes/SOUL.md", ".hermes/memories/USER.md", ".gemini/GEMINI.md", "me.md"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("REAL-PRIVATE-TEXT")
    env = {**os.environ, "HOME": str(tmp_path), "AGENT_FILES": f"Me={tmp_path / 'me.md'}"}
    built = subprocess.run([sys.executable, "demo/build.py", str(tmp_path / "site")], cwd=ROOT, env=env, capture_output=True, text=True)
    assert built.returncode == 0, built.stderr
    pages = "".join(f.read_text(encoding="utf-8", errors="replace") for f in (tmp_path / "site").rglob("*") if f.is_file())
    assert "Run the tests before you say" in pages  # the example is there
    assert "REAL-PRIVATE-TEXT" not in pages and str(tmp_path) not in pages
