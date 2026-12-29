"""The skill that teaches agents to use the vault: what it says is true, and its commands work."""

import base64
import json
import os
import re
import shutil
import subprocess
import sys

import pytest
from test_skills_api import catalog  # noqa: F401
from test_tools import call

from local_agent_hub import skills_scan
from server import ROOT, running_app

SKILL = ROOT / "local_agent_hub" / "agent_skill" / "use-my-secrets"
PAGES = sorted(SKILL.rglob("*.md"))
VALUE = "geheim-Wert-4711"
SECRETS = {"github": ["token"], "server": ["ssh_key"], "openai": ["api_key"], "shop": ["database_url", "stripe_key", "STRIPE_KEY", "config"]}
# Stands in for the real program: writes down what it got, and prints it, so that the hiding is tested too.
RECORDER = """#!{python}
import json, os, sys
got = {{"program": os.path.basename(sys.argv[0]), "args": sys.argv[1:], "env": dict(os.environ), "in": "" if sys.stdin.isatty() else sys.stdin.read(),
       "files": [open(a).read() for a in sys.argv[1:] if os.path.isfile(a)]}}
open(os.environ["RECORD"], "a").write(json.dumps(got) + "\\n")
print(json.dumps(got))
"""


def blocks(page, language="sh"):
    return re.findall(rf"^ *```{language}\n(.*?)^ *```", page.read_text(encoding="utf-8"), re.M | re.S)


@pytest.fixture(scope="module")
def vault(tmp_path_factory):
    """The environment of an agent with a token that may save, and a project folder with a .env file."""
    folder = tmp_path_factory.mktemp("app")
    with running_app(folder) as (url, _):
        for section, keys in SECRETS.items():
            for key in keys:
                call(url, "POST", "/api/secret", {"section": section, "key": key, "value": VALUE})
        cookie, _ = call(url, "POST", "/api/protection", {"password": "a long password"})
        _, made = call(url, "POST", "/api/tokens", {"name": "agent", "sections": ["*"], "write": True}, cookie)
        tools, project = folder / "bin", folder / "project"
        tools.mkdir()
        project.mkdir()
        for name in ("ssh", "docker", "gh", "git", "npm", "curl", "app", "deploy.sh"):
            place = project if name in ("app", "deploy.sh") else tools
            (place / name).write_text(RECORDER.format(python=sys.executable))
            (place / name).chmod(0o755)
        (tools / "secret").write_text(f'#!/bin/sh\nPYTHONPATH="{ROOT}" exec "{sys.executable}" -m local_agent_hub.cli "$@"\n')
        (tools / "secret").chmod(0o755)
        (project / ".env").write_text(f'# keys\nexport STRIPE_KEY="{VALUE}"\nOTHER={VALUE}\n')
        env = {"PATH": f"{tools}:{os.environ['PATH']}", "HOME": str(folder), "SECRETS_URL": url, "SECRETS_TOKEN": made["token"],
               "RECORD": str(folder / "record")}
        yield env, project


def sh(command, vault):
    env, project = vault
    return subprocess.run(["bash", "-c", command], env=env, cwd=project, capture_output=True, text=True, timeout=30)


def test_the_scan_finds_nothing_in_it():
    report = skills_scan.scan_skill(SKILL, use_cache=False)
    assert report["findings"] == [] and report["verdict"] == "clean"


def test_every_page_is_named_and_there():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert {SKILL / link for link in re.findall(r"\]\(([^)]+\.md)\)", text)} == set(PAGES) - {SKILL / "SKILL.md"}


def test_the_messages_in_the_table_are_the_ones_of_the_app():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    messages = re.findall(r"^\| `([^`]+)`(?: \(\d+\))? \|", text, re.M)
    code = "".join((ROOT / "local_agent_hub" / f"{name}.py").read_text(encoding="utf-8") for name in ("client", "access", "errors"))
    assert len(messages) == 7
    assert [m for m in messages if m not in code] == []


USES = [(page, block) for page in PAGES for block in blocks(page) if re.search(r"^ *secret run .*--(?: |$)", block, re.M)]


@pytest.mark.parametrize("page, block", USES, ids=lambda x: x.stem if hasattr(x, "stem") else re.sub(r"\W+", "-", x)[:50])
def test_every_example_hands_over_the_value_and_hides_it(vault, page, block):
    record = vault[0]["RECORD"]
    open(record, "w").close()
    out = sh(block, vault)
    assert out.returncode == 0, out.stderr
    assert VALUE not in out.stdout + out.stderr
    calls = [json.loads(line) for line in open(record)]
    if not calls:  # the ones that check something themselves
        assert out.stdout.split()[-1] in ("same", str(len(VALUE)))
        return
    [got] = calls
    assert VALUE not in " ".join(got["args"])  # others could see it in the list of programs
    assert VALUE in json.dumps([got["env"], got["in"], got["files"]]) or got["program"] == "git"
    if got["program"] == "git":
        sent = got["env"]["GIT_CONFIG_VALUE_0"].removeprefix("Authorization: Basic ")
        assert base64.b64decode(sent).decode() == "x-access-token:" + VALUE
    assert "SECRETS_TOKEN" not in got["env"]


def test_there_are_examples_for_every_tool():
    assert len(USES) >= 12


def test_a_new_secret_can_be_saved_unseen(vault):
    out = sh("openssl rand -hex 32 | secret set shop.session_key && secret run V=shop.session_key -- sh -c 'printf %s \"$V\" | wc -c'", vault)
    assert out.stdout.strip() == "64"


def test_looking_for_keys_in_a_project_shows_names_only(vault):
    env, project = vault
    steps = blocks(SKILL / "references" / "move-a-project.md")
    real = {**env, "PATH": os.environ["PATH"]}
    (project / "code.py").write_text(f'API_KEY = "{VALUE}"\nconfig = {{"db_password": "{VALUE}"}}\n')
    for command in (["init", "-q"], ["add", "code.py"]):
        subprocess.run(["git", *command], cwd=project, env=real, check=True)
    found = [subprocess.run(["bash", "-c", s], cwd=project, env=real, capture_output=True, text=True, timeout=30).stdout for s in steps[:3]]
    assert found[0].split() == ["./.env"]
    assert found[1].split() == ["STRIPE_KEY", "OTHER"]
    assert "code.py:1:API_KEY" in found[2] and "code.py:2:" in found[2] and ".env:2:STRIPE_KEY" in found[2]
    assert VALUE not in "".join(found)
    move = next(s for s in steps if "secret set" in s)
    sh("printf old | secret set shop.STRIPE_KEY", vault)
    assert sh(move, vault).returncode == 0
    check = next(s for s in steps if '"same"' in s)
    assert sh(check, vault).stdout.strip() == "same"
    assert sh(move.replace("NAME=STRIPE_KEY", "NAME=MISSING"), vault).returncode == 1  # and nothing is saved
    assert sh(check, vault).stdout.strip() == "same"


@pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="needs ssh-keygen")
def test_a_key_file_ends_with_a_line_break(vault, tmp_path):
    """ssh refuses a key without one, and `secret set` or a paste may have cut it."""
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", tmp_path / "key"], check=True)
    assert sh(f"secret set server.real_key < {tmp_path}/key", vault).returncode == 0
    out = sh("secret run --file K=server.real_key -- sh -c 'ssh-keygen -y -f \"$K\"'", vault)
    assert out.returncode == 0, out.stderr
    assert sh("secret run --file K=github.token -- sh -c 'wc -c < \"$K\"'", vault).stdout.strip() == str(len(VALUE))  # one line stays as it is


def test_the_app_adds_its_own_skill_when_asked(client, catalog, tmp_path):  # noqa: F811
    assert client.get("/api/skills").json()["count"] == 0  # nothing is preset
    for _ in range(2):  # the second time brings the version of this app
        assert client.post("/api/skills/own").json()["skills"] == 1
    [skill] = client.get("/api/skills").json()["skills"]
    assert skill["id"] == "use-my-secrets"
    [result] = client.post("/api/skills/import", json={"ids": ["use-my-secrets"], "targets": ["claude"]}).json()["results"]
    assert result["verdict"] == "clean"
    assert (tmp_path / "claude" / "use-my-secrets" / "references" / "recipes.md").is_file()
