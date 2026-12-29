"""What AI tools read about the person: only the known places, only with a session."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from local_agent_hub import agent_files

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENT_FILES", raising=False)
    for tool in ("claude", "codex", "hermes", "opencode", "gemini", "copilot", "cursor"):
        monkeypatch.setenv(f"SKILLS_{tool.upper()}_DIR", str(tmp_path / tool / "skills"))
        (tmp_path / tool).mkdir()
    return tmp_path


def names():
    return [(f["group"], f["name"]) for f in agent_files.read()["files"]]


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


def earlier(client, path):
    return [e["text"] for e in client.get("/api/agent-files/earlier", params={"path": str(path)}).json()]


def rename(client, path, name):
    return client.post("/api/agent-files/rename", json={"path": str(path), "name": name})


def listed(client):
    return client.get("/api/agent-files").json()


def test_a_text_is_changed_and_the_old_one_is_kept(home, client):
    path = home / "claude" / "CLAUDE.md"
    path.write_text("# Rules\n")
    path.chmod(0o640)
    file = listed(client)["files"][0]
    assert file["earlier"] == 0 and earlier(client, path) == []
    change = {"path": file["path"], "text": "# New rules\n", "version": file["version"]}
    assert client.put("/api/agent-files", json=change).status_code == 200
    assert path.read_text() == "# New rules\n" and path.stat().st_mode & 0o777 == 0o640
    file = listed(client)["files"][0]
    assert file["earlier"] == 1 and earlier(client, path) == ["# Rules\n"]
    # somebody else changed it since the page was loaded: nothing is overwritten
    assert client.put("/api/agent-files", json={**change, "text": "late"}).status_code == 409
    assert path.read_text() == "# New rules\n"


def test_only_the_listed_places_can_be_written(home, client):
    (home / "claude" / "CLAUDE.md").write_text("# Rules")
    other = home / "claude" / "settings.json"
    other.write_text("{}")
    for path in (str(other), str(home / "claude" / "rules" / ".." / "settings.json"), "/etc/passwd", ""):
        assert client.put("/api/agent-files", json={"path": path, "text": "x", "version": ""}).status_code == 404
        assert client.post("/api/agent-files", json={"place": path, "name": "a.md", "text": "x"}).status_code == 404
    rules = str(home / "claude" / "rules")
    for name in ("../CLAUDE.md", "a/b.md", "a\\b.md", ".hidden.md", "a.txt", ".md", "", "a\n.md", "x" * 100 + ".md"):
        assert client.post("/api/agent-files", json={"place": rules, "name": name, "text": "x"}).status_code == 400, name
    assert other.read_text() == "{}" and (home / "claude" / "CLAUDE.md").read_text() == "# Rules"


def test_a_new_file_in_a_known_place_or_an_own_folder(home, client, monkeypatch):
    me = home / "me"
    me.mkdir()
    monkeypatch.setenv("AGENT_FILES", f"About me={me}")
    places = {(p["group"], p["name"]): p["place"] for p in listed(client)["places"]}
    assert places["About me", None] == str(me) and ("Hermes", "SOUL.md") in places
    new = {"place": str(me), "name": "work.md", "text": "I sell lamps."}
    assert client.post("/api/agent-files", json=new).json() == {"path": str(me / "work.md")}
    assert client.post("/api/agent-files", json={**new, "text": "other"}).status_code == 409
    assert (me / "work.md").read_text() == "I sell lamps."
    # a known file: its name is fixed, and its folder is made when it is missing
    user = places["Hermes", "memories/USER.md"]
    assert client.post("/api/agent-files", json={"place": user, "name": "ignored", "text": "me"}).status_code == 200
    assert (home / "hermes" / "memories" / "USER.md").read_text() == "me"
    assert client.post("/api/agent-files", json={"place": places["Claude Code", None], "name": "tests.md", "text": "Run them."}).status_code == 200
    assert (home / "claude" / "rules" / "tests.md").read_text() == "Run them."
    left = {(p["group"], p["name"]) for p in listed(client)["places"]}
    assert ("Hermes", "memories/USER.md") not in left and ("About me", None) in left


def test_a_tool_that_is_not_here_gets_no_files(home, client):
    (home / "gemini").rmdir()
    assert "Gemini CLI" not in {p["group"] for p in listed(client)["places"]}


def test_windows_line_ends_stay(home, client):
    path = home / "claude" / "CLAUDE.md"
    path.write_bytes(b"one\r\ntwo\r\n")
    file = listed(client)["files"][0]
    assert file["text"] == "one\ntwo\n"
    assert client.put("/api/agent-files", json={"path": file["path"], "text": "one\nthree\n", "version": file["version"]}).status_code == 200
    assert path.read_bytes() == b"one\r\nthree\r\n"


def test_an_empty_or_huge_text_is_refused(home, client):
    (home / "claude" / "CLAUDE.md").write_text("# Rules")
    file = listed(client)["files"][0]
    for text, code in ((" \n", 400), ("x" * (agent_files.MAX_BYTES + 1), 413)):
        assert client.put("/api/agent-files", json={"path": file["path"], "text": text, "version": file["version"]}).status_code == code
        assert client.post("/api/agent-files", json={"place": str(home / "claude" / "rules"), "name": "a.md", "text": text}).status_code == code


def test_a_link_stays_a_link_and_old_texts_are_limited(home, client):
    real = home / "dotfiles.md"
    real.write_text("0")
    (home / "claude" / "CLAUDE.md").symlink_to(real)
    for n in range(1, agent_files.KEEP + 5):
        file = listed(client)["files"][0]
        assert client.put("/api/agent-files", json={"path": file["path"], "text": str(n), "version": file["version"]}).status_code == 200
    assert (home / "claude" / "CLAUDE.md").is_symlink() and real.read_text() == str(n)
    old = [f for f in agent_files.kept_folder(real).iterdir()]
    assert len(old) == agent_files.KEEP and {f.stat().st_mode & 0o777 for f in old} == {0o600}


def test_writing_needs_a_session_too(home, client):
    (home / "claude" / "CLAUDE.md").write_text("# Rules")
    file = listed(client)["files"][0]
    client.post("/api/secret", json={"section": "s", "key": "k", "value": "v"})
    assert client.post("/api/protection", json={"password": "a long password"}).status_code == 200
    token = client.post("/api/tokens", json={"name": "job", "sections": ["s"], "write": True}).json()["token"]
    client.cookies.clear()
    change = {"path": file["path"], "text": "x", "version": file["version"]}
    assert client.put("/api/agent-files", json=change).status_code == 401
    assert client.put("/api/agent-files", json=change, headers={"Authorization": f"Bearer {token}"}).status_code == 403
    assert client.post("/api/agent-files", json={"place": "x", "name": "a.md", "text": "x"}, headers={"Authorization": f"Bearer {token}"}).status_code == 403


def remove(client, file):
    return client.request("DELETE", "/api/agent-files", json={"path": file["path"], "version": file["version"]})


def restore(client, path):
    return client.post("/api/agent-files/restore", json={"path": str(path)})


def test_a_file_is_deleted_and_comes_back(home, client):
    path = home / "claude" / "rules" / "tests.md"
    path.parent.mkdir()
    path.write_text("first")
    path.chmod(0o640)
    file = listed(client)["files"][0]
    client.put("/api/agent-files", json={"path": str(path), "text": "second", "version": file["version"]})
    assert remove(client, file).status_code == 409 and path.exists()  # changed since the page was loaded
    assert remove(client, listed(client)["files"][0]).status_code == 200
    assert not path.exists()
    now = listed(client)
    assert now["files"] == [] and [(d["group"], d["name"], d["path"]) for d in now["deleted"]] == [("Claude Code", "tests.md", str(path))]
    assert restore(client, path).json() == {"path": str(path)}
    assert path.read_text() == "second" and path.stat().st_mode & 0o777 == 0o640
    now = listed(client)
    assert now["deleted"] == [] and earlier(client, path) == ["first"]
    assert restore(client, path).status_code == 404


def test_a_deleted_known_file_can_be_started_again(home, client):
    path = home / "claude" / "CLAUDE.md"
    path.write_text("# Rules")
    assert remove(client, listed(client)["files"][0]).status_code == 200
    now = listed(client)
    assert str(path) in {p["place"] for p in now["places"]} and len(now["deleted"]) == 1
    assert client.post("/api/agent-files", json={"place": str(path), "text": "# New"}).status_code == 200
    assert listed(client)["deleted"] == [] and restore(client, path).status_code == 404
    assert path.read_text() == "# New"


def test_only_listed_files_can_be_deleted_or_restored(home, client, monkeypatch):
    other = home / "claude" / "settings.json"
    other.write_text("{}")
    (home / "claude" / "CLAUDE.md").write_text("# Rules")
    version = agent_files._version(b"{}")
    for path in (str(other), str(home / "claude" / "rules" / ".." / "settings.json"), "/etc/passwd", ""):
        assert remove(client, {"path": path, "version": version}).status_code == 404
        assert restore(client, path).status_code == 404
    assert other.read_text() == "{}"
    # a folder that is no longer in AGENT_FILES: nothing is written there any more
    me = home / "me"
    me.mkdir()
    (me / "a.md").write_text("me")
    monkeypatch.setenv("AGENT_FILES", f"About me={me}")
    assert remove(client, listed(client)["files"][0]).status_code == 200
    monkeypatch.delenv("AGENT_FILES")
    assert listed(client)["deleted"] == [] and restore(client, me / "a.md").status_code == 404
    assert list(me.iterdir()) == []


def test_deleting_a_link_leaves_the_file_behind_it(home, client):
    real, link = home / "dotfiles.md", home / "claude" / "CLAUDE.md"
    real.write_text("mine")
    link.symlink_to(real)
    assert remove(client, listed(client)["files"][0]).status_code == 200
    assert not link.is_symlink() and real.read_text() == "mine"
    assert restore(client, link).status_code == 200
    assert link.is_symlink() and link.read_text() == "mine"


def test_deleting_needs_a_session_too(home, client):
    (home / "claude" / "CLAUDE.md").write_text("# Rules")
    file = listed(client)["files"][0]
    client.post("/api/secret", json={"section": "s", "key": "k", "value": "v"})
    assert client.post("/api/protection", json={"password": "a long password"}).status_code == 200
    token = client.post("/api/tokens", json={"name": "job", "sections": ["s"], "write": True}).json()["token"]
    client.cookies.clear()
    assert remove(client, file).status_code == 401 and restore(client, file["path"]).status_code == 401
    client.headers["Authorization"] = f"Bearer {token}"
    assert remove(client, file).status_code == 403 and restore(client, file["path"]).status_code == 403
    assert (home / "claude" / "CLAUDE.md").exists()


def change(client, path, text):
    version = next(f["version"] for f in listed(client)["files"] if f["path"] == str(path))
    assert client.put("/api/agent-files", json={"path": str(path), "text": text, "version": version}).status_code == 200


def test_a_renamed_file_takes_its_earlier_texts_along(home, client):
    rules = home / "claude" / "rules"
    rules.mkdir()
    old, new = rules / "a.md", rules / "b.md"
    old.write_text("1")
    for text in ("2", "3"):
        change(client, old, text)
    assert rename(client, old, "b.md").json() == {"path": str(new)}
    assert not old.exists() and new.read_text() == "3" and earlier(client, new) == ["2", "1"]
    # a new file with the first name starts without them
    client.post("/api/agent-files", json={"place": str(rules), "name": "a.md", "text": "other"})
    assert earlier(client, old) == []


def test_a_name_that_had_a_deleted_file_can_be_used(home, client):
    rules = home / "claude" / "rules"
    rules.mkdir()
    (rules / "a.md").write_text("old a")
    (rules / "b.md").write_text("old b")
    assert remove(client, next(f for f in listed(client)["files"] if f["name"] == "b.md")).status_code == 200
    change(client, rules / "a.md", "new a")
    assert rename(client, rules / "a.md", "b.md").status_code == 200
    assert listed(client)["deleted"] == [] and earlier(client, rules / "b.md") == ["old a", "old b"]
    assert rename(client, rules / "b.md", "c.md").status_code == 200
    assert listed(client)["deleted"] == []  # nothing comes up as deleted that only moved


def test_what_cannot_be_renamed(home, client):
    rules = home / "claude" / "rules"
    rules.mkdir()
    known = home / "claude" / "CLAUDE.md"
    for path in (known, rules / "a.md", rules / "b.md"):
        path.write_text(path.name)
    assert {f["name"]: f["renamable"] for f in listed(client)["files"]} == {"CLAUDE.md": False, "a.md": True, "b.md": True}
    assert rename(client, known, "x.md").status_code == 400  # the tool looks for exactly this name
    assert rename(client, rules / "a.md", "b.md").status_code == 409
    for name in ("../x.md", "x.txt", ".x.md", "", "a/b.md"):
        assert rename(client, rules / "a.md", name).status_code == 400, name
    assert rename(client, "/etc/passwd", "x.md").status_code == 404
    assert client.get("/api/agent-files/earlier", params={"path": "/etc/passwd"}).status_code == 404
    assert sorted(p.name for p in rules.iterdir()) == ["a.md", "b.md"] and (rules / "b.md").read_text() == "b.md"


def test_a_renamed_link_still_points_to_its_file(home, client):
    real, rules = home / "dotfiles.md", home / "claude" / "rules"
    rules.mkdir()
    real.write_text("one")
    (rules / "a.md").symlink_to(real)
    change(client, rules / "a.md", "two")
    assert rename(client, rules / "a.md", "b.md").status_code == 200
    assert (rules / "b.md").is_symlink() and real.read_text() == "two" and earlier(client, rules / "b.md") == ["one"]


def test_renaming_and_earlier_texts_need_a_session_too(home, client):
    (home / "claude" / "rules").mkdir()
    path = home / "claude" / "rules" / "a.md"
    path.write_text("x")
    client.post("/api/secret", json={"section": "s", "key": "k", "value": "v"})
    assert client.post("/api/protection", json={"password": "a long password"}).status_code == 200
    token = client.post("/api/tokens", json={"name": "job", "sections": ["s"], "write": True}).json()["token"]
    client.cookies.clear()
    for code in (401, 403):
        assert rename(client, path, "b.md").status_code == code
        assert client.get("/api/agent-files/earlier", params={"path": str(path)}).status_code == code
        client.headers["Authorization"] = f"Bearer {token}"
    assert path.exists()
