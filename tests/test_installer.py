"""The command line installer against a running app."""

import io
import subprocess
import sys
import zipfile

import pytest

from local_agent_hub import skills_install
from server import ROOT, running_app


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    with running_app(tmp_path_factory.mktemp("app")) as started:
        yield started


def install(url, *args):
    return subprocess.run([sys.executable, str(ROOT / "local_agent_hub" / "skills_install.py"), "--base", url, *args],
                          capture_output=True, text=True, timeout=30)


def test_list(app):
    out = install(app[0], "--list")
    assert out.returncode == 0 and "good" in out.stdout and "bad" in out.stdout


def test_installs_good_and_refuses_blocked(app, tmp_path):
    out = install(app[0], "--target", str(tmp_path), "good", "bad")
    assert (tmp_path / "good" / "SKILL.md").exists()
    assert "BLOCKED bad" in out.stderr and not (tmp_path / "bad").exists()


def test_keeps_existing_skill_unless_forced(app, tmp_path):
    (tmp_path / "good").mkdir()
    (tmp_path / "good" / "mine.txt").write_text("x")
    assert "skip" in install(app[0], "--target", str(tmp_path), "good").stdout
    assert (tmp_path / "good" / "mine.txt").exists()
    install(app[0], "--target", str(tmp_path), "--force", "good")
    assert not (tmp_path / "good" / "mine.txt").exists() and (tmp_path / "good" / "SKILL.md").exists()


def test_archive_cannot_write_outside_its_folder(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../escaped.txt", "x")
    with pytest.raises(SystemExit):
        skills_install.safe_extract(buf.getvalue(), tmp_path / "in")
    assert not (tmp_path / "escaped.txt").exists()


def run_in(home, url, *args, **env):
    return subprocess.run([sys.executable, str(ROOT / "local_agent_hub" / "skills_install.py"), "--base", url, *args], cwd=home,
                          env={"HOME": str(home), "PATH": "/usr/bin:/bin", **env}, capture_output=True, text=True, timeout=30)


@pytest.mark.parametrize("target, env, places", [
    ("claude, hermes", {}, {".claude/skills", ".hermes/skills"}),
    (None, {}, {".claude/skills", ".agents/skills"}),
    (None, {"SKILLS_TOOLS": "claude"}, {".claude/skills"}),
    ("both", {"SKILLS_TOOLS": "claude"}, {".claude/skills"}),
    ("./here", {}, {"here"}),
])
def test_targets(app, tmp_path, target, env, places):
    out = run_in(tmp_path, app[0], *(["--target", target] if target else []), "good", **env)
    assert out.returncode == 0, out.stderr
    assert {str(p.parent.parent.relative_to(tmp_path)) for p in tmp_path.rglob("SKILL.md")} == places


@pytest.mark.parametrize("target, env", [("claude,hermez", {}), ("hermez", {}), ("", {}), ("hermes", {"SKILLS_TOOLS": "claude"})])
def test_an_unknown_tool_is_no_folder(app, tmp_path, target, env):
    out = run_in(tmp_path, app[0], "--target", target, "good", **env)
    assert out.returncode != 0 and "unknown tool" in out.stderr and not list(tmp_path.iterdir())
