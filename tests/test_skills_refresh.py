"""Checks for updating skill sources."""

import subprocess
import tempfile
from pathlib import Path

from local_agent_hub.skills_catalog import Catalog


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


def commit(repo, text):
    (repo / "SKILL.md").write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-m", text)


def upstream():
    root = Path(tempfile.mkdtemp())
    repo = root / "up"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    commit(repo, "one")
    return root, {"id": "demo", "url": repo.as_uri()}, repo


def test_shallow_clone_follows_new_commits():
    root, src, up = upstream()
    dest = root / "clone"
    assert Catalog(root / "catalog", {}).fetch(src, dest)[0]
    commit(up, "two")
    commit(up, "three")
    ok, detail = Catalog(root / "catalog", {}).fetch(src, dest)
    assert ok, detail
    assert (dest / "SKILL.md").read_text() == "three"


def test_rewritten_history_is_followed():
    root, src, up = upstream()
    dest = root / "clone"
    Catalog(root / "catalog", {}).fetch(src, dest)
    git(up, "commit", "--amend", "-m", "rewritten", "--allow-empty")
    (up / "SKILL.md").write_text("new")
    git(up, "commit", "-am", "new")
    assert Catalog(root / "catalog", {}).fetch(src, dest)[0]
    assert (dest / "SKILL.md").read_text() == "new"


def test_token_header_is_scoped_to_the_source_host():
    src = {"id": "x", "url": "http://host.lan:3000/a/b.git", "token": {"section": "s", "key": "k"}}
    env = Catalog("unused", {}, lambda section, key: "abc")._git_env(src)
    assert env["GIT_CONFIG_KEY_0"] == "http.http://host.lan:3000/.extraHeader"
    assert env["GIT_CONFIG_VALUE_0"] == "Authorization: token abc"
    assert "GIT_CONFIG_KEY_0" not in Catalog("unused", {})._git_env({"id": "y", "url": src["url"]})
