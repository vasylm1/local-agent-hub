"""The filter and the command check for Claude Code, and the check before a commit."""

import json
import os
import stat
import subprocess
import sys
import time

import pytest

from local_agent_hub import agent_guard
from server import ROOT, running_app
from test_tools import call

TOKEN = "ghp_4fK29xQmZ81LpT7w"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    with running_app(tmp_path_factory.mktemp("guard")) as (url, folder):
        call(url, "POST", "/api/secret", {"section": "shop", "key": "token", "value": TOKEN})
        tool = folder / "bin" / "secret"
        tool.parent.mkdir()
        tool.write_text(f'#!/bin/sh\nPYTHONPATH="{ROOT}" exec "{sys.executable}" -m local_agent_hub.cli "$@"\n')
        tool.chmod(0o755)
        yield {"SECRETS_URL": url, "PATH": f"{tool.parent}:/usr/bin:/bin", "HOME": str(folder), "TMPDIR": str(folder)}


def secret(env, *args, text="", **kw):
    return subprocess.run(["secret", *args], env=env, input=text, capture_output=True, text=True, timeout=30, **{"cwd": env["HOME"], **kw})


def hook(env, step, **event):
    out = secret(env, "guard", step, text=json.dumps({"session_id": "s1", **event}))
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout) if out.stdout.strip() else None


# ------------------------------------------------------------------ the filter

def test_hide_passes_text_on_without_the_values(app):
    out = secret(app, "hide", text=f"one\n{TOKEN}\nthree")
    assert (out.returncode, out.stdout) == (0, "one\n[hidden: shop.token]\nthree")


def test_hide_finds_a_value_that_arrives_in_two_pieces(app):
    out = subprocess.run(["sh", "-c", f"(printf '{TOKEN[:9]}'; sleep 0.4; echo '{TOKEN[9:]}') | secret hide"], env=app, capture_output=True, text=True)
    assert out.stdout == "[hidden: shop.token]\n"


def test_hide_keeps_bytes_that_are_no_text(app):
    data = b"\xff\xfe\x00 raw\n" + TOKEN.encode() + b"\n\xc3"
    out = subprocess.run(["secret", "hide"], env=app, input=data, capture_output=True)
    assert out.stdout == b"\xff\xfe\x00 raw\n[hidden: shop.token]\n\xc3"


def test_hide_passes_everything_on_when_the_app_is_not_running(app):
    assert secret({**app, "SECRETS_URL": "http://127.0.0.1:9"}, "hide", text="hello\n").stdout == "hello\n"


def test_the_answer_of_a_tool_keeps_its_shape(app):
    response = {"stdout": f"x={TOKEN}", "stderr": "", "interrupted": False, "more": [{"n": 1, "t": TOKEN}]}
    out = hook(app, "after", hook_event_name="PostToolUse", tool_name="Bash", tool_response=response)["hookSpecificOutput"]
    assert out["updatedToolOutput"] == {"stdout": "x=[hidden: shop.token]", "stderr": "", "interrupted": False, "more": [{"n": 1, "t": "[hidden: shop.token]"}]}
    assert "shop.token" in out["additionalContext"] and TOKEN not in json.dumps(out)
    assert hook(app, "after", hook_event_name="PostToolUse", tool_name="Bash", tool_response={"stdout": "fine"}) is None


def test_long_text_is_searched_and_pictures_are_not(app):
    out = hook(app, "after", hook_event_name="PostToolUse", tool_name="mcp__x", tool_response={"data": "word, " * 3000 + TOKEN})
    assert out["hookSpecificOutput"]["updatedToolOutput"]["data"].endswith("word, [hidden: shop.token]")
    assert agent_guard._strings({"base64": "iVBOR" * 4000, "type": "image"}, []) == ["image"]


def test_a_failed_call_that_shows_a_value_is_reported(app):
    out = hook(app, "failed", hook_event_name="PostToolUseFailure", tool_name="mcp__x", error=f"bad {TOKEN}")
    assert "shop.token" in out["systemMessage"] and "new" in out["systemMessage"] and TOKEN not in json.dumps(out)


def test_it_says_once_that_nothing_can_be_checked(app):
    env = {**app, "SECRETS_URL": "http://127.0.0.1:9"}
    event = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_response": {"stdout": "x"}, "session_id": "alone/../x"}
    assert "not running" in hook(env, "after", **event)["systemMessage"] and hook(env, "after", **event) is None


@pytest.fixture
def shell(app, tmp_path):
    """Runs a command the way Claude Code does: with the lines of the session start in front."""
    lines = tmp_path / "env.sh"
    assert secret({**app, "CLAUDE_ENV_FILE": str(lines)}, "guard", "start", text="{}").returncode == 0

    def run(command, **env):
        started = time.monotonic()
        with open(tmp_path / "out", "w+b") as out:  # a file, as a pipe would wait for background programs
            done = subprocess.run(["bash", "-c", f". {lines}\neval {agent_guard.shlex.quote(command)}"], env={**app, **env}, stdout=out, stderr=out, cwd=tmp_path, timeout=40)
            out.seek(0)
            return done.returncode, out.read().decode(), time.monotonic() - started
    return run


def test_a_failing_command_is_filtered_too(shell):
    code, out, _ = shell(f"echo {TOKEN}; echo {TOKEN} >&2; exit 3")
    assert (code, out) == (3, "[hidden: shop.token]\n" * 2)


def test_long_output_arrives_completely(shell):
    code, out, _ = shell("seq 1 400000; printf end")
    assert code == 0 and out.endswith("400000\nend") and out.count("\n") == 400000


def test_a_program_in_the_background_does_not_hold_it_up(shell):
    code, out, seconds = shell("sleep 25 & echo started")
    assert (code, out) == (0, "started\n") and seconds < 10


@pytest.mark.parametrize("command,code,expected", [
    ("sleep 0.3 & wait; echo w", 0, "w\n"), ("for i in 1 2; do (sleep 0.2; echo x) & done; wait", 0, "x\nx\n"),
    ("trap 'echo mine' EXIT; echo hello", 0, "hello\nmine\n"), ("exec echo replaced", 0, "replaced\n"),
    ("exec bash -c 'echo sub; exit 4'", 4, "sub\n"), ("set -o noclobber; echo x", 0, "x\n"), ("set -eu; echo a; false; echo b", 1, "a\n"),
    ("echo out; echo err >&2; echo out", 0, "out\nerr\nout\n"), ("cat <<'X'\none $HOME\nX", 0, "one $HOME\n"), ("echo before; kill -KILL $$", 137, None),
    ("exec 8>&1; echo one >&8; exec 8>&-; echo two", 0, "one\ntwo\n"), ("echo a b | while read x y; do echo $y; done", 0, "b\n"),
])
def test_ordinary_shell_work_stays_as_it_is(shell, command, code, expected):
    got, out, seconds = shell(command)
    assert seconds < 8 and got == code and expected in (None, out)


def test_a_talking_program_in_the_background_does_not_hold_it_up(shell):
    code, out, seconds = shell("(for i in $(seq 60); do echo tick; sleep .2; done) & sleep 0.5; echo now")
    assert code == 0 and "now\n" in out and seconds < 6


def test_a_dead_filter_does_not_hold_it_up(shell):
    code, _, seconds = shell("echo before; pkill -KILL -f 'hide --done '$TMPDIR; sleep 0.3; exit 4")
    assert code in (4, 141) and seconds < 14


def test_the_lines_can_stand_there_twice(app, tmp_path):
    lines = tmp_path / "env.sh"
    for _ in range(2):
        secret({**app, "CLAUDE_ENV_FILE": str(lines)}, "guard", "start", text="{}")
    lines.write_text(lines.read_text() * 2)
    done = subprocess.run(["bash", "-c", f". {lines}\neval 'echo {TOKEN}; exit 3'"], env=app, capture_output=True, text=True, timeout=20)
    assert (done.returncode, done.stdout) == (3, "[hidden: shop.token]\n")


@pytest.mark.parametrize("answer", [b"HTTP/1.1 200 OK\r\nContent-Length: 500\r\n\r\n{", b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\n\r\n<html>",
                                    b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n[]", b"HTTP/1.1 200 OK\r\nContent-Length: 13\r\n\r\n{\"texts\": []}", b"nonsense\r\n\r\n"])
def test_a_broken_answer_loses_nothing(app, answer):
    import socket
    import threading
    with socket.create_server(("127.0.0.1", 0)) as server:
        def serve():
            while True:
                try:
                    conn, _ = server.accept()
                except OSError:
                    return
                conn.recv(65536)
                conn.sendall(answer)
                conn.close()
        threading.Thread(target=serve, daemon=True).start()
        env = {**app, "SECRETS_URL": f"http://127.0.0.1:{server.getsockname()[1]}"}
        out = secret(env, "hide", text="1\n2\n3")
        assert (out.returncode, out.stdout) == (0, "1\n2\n3"), out.stderr
        assert "can't look" in hook(env, "after", session_id=answer.hex()[-60:], tool_name="Bash", tool_response={"stdout": "x"})["systemMessage"]


@pytest.mark.parametrize("before", [(1 << 20) - 10, (1 << 20) + (1 << 16) - 10, (1 << 20) - (1 << 16) - 10])
def test_a_value_in_one_very_long_line(app, before):
    out = secret(app, "hide", text="x" * before + TOKEN + "y" * 300_000)
    assert out.stdout == "x" * before + "[hidden: shop.token]" + "y" * 300_000


def test_the_shell_works_without_the_tool(shell, app):
    os.rename(app["HOME"] + "/bin/secret", app["HOME"] + "/bin/away")
    try:
        assert shell("echo hello; exit 2")[:2] == (2, "hello\n")
    finally:
        os.rename(app["HOME"] + "/bin/away", app["HOME"] + "/bin/secret")


# ------------------------------------------------------------ the command check

URL = "http://127.0.0.1:8766/api/secret?section=a&key=b"


@pytest.mark.parametrize("command", [
    "env", "printenv", "cd /x && env", "export -p", "set", "sudo env", f"curl -s '{URL}'", f"curl -s '{URL}' | jq -r .value",
    f"curl -s '{URL}' | python3 -c 'print(1)'", f"cd /x; curl -s '{URL}'\necho", "curl -sG 127.0.0.1:8766/api/secret -d section=a",
    "curl http://127.0.0.1:8766/api/export?section=a", "cat ~/.secrets/secrets.md", "grep -r token /home/alex/.secrets/backups/", "head -5 .secrets/secrets.md | cat",
    "set -x; secret run T=a.b -- ls", "bash -x -c 'secret run T=a.b -- ls'", "secret exec T=a.b -- env",
    "env 2>/dev/null", "env 2>&1", f"curl -s '{URL}' 2>/dev/null", "cat ~/.secrets/secrets.md 2>/dev/null", f"curl -X GET '{URL}'", f"curl --request GET '{URL}'",
    "env | cat", "env | sort", "sudo -E env", "timeout 5 env", "cat ~/.secrets/*.md", "secret exec T=a.b -- printenv T", f"set -x; T=$(curl -s '{URL}')",
    "cat /home/alex/.secrets/backup-before-update/secrets.md",
])
def test_commands_that_would_show_values_are_refused(command):
    assert "secret run" in (agent_guard.refusal(command) or "")


@pytest.mark.parametrize("command", [
    "env FOO=1 make", "env -i sh -c true", "env | grep PATH", "set -euo pipefail", "set -x; make", "export A=1", "printenv PATH",
    f"T=$(curl -s '{URL}' | jq -r .value)", f"curl -s '{URL}' > /dev/null", f"curl -s -o /dev/null '{URL}'", f"curl -s '{URL}' | jq -r .value | docker login --password-stdin",
    f"use <(curl -s '{URL}')", "curl -s 127.0.0.1:8766/api/sections", "curl -X POST 127.0.0.1:8766/api/secret -d '{}'",
    "secret run T=a.b -- sh -c 'curl x'", "git commit -m 'never run env or cat ~/.secrets/secrets.md'", "cat > notes.md <<'EOF'\nenv\nset\nEOF\nls",
    "cp ~/.secrets/secrets.md /mnt/copy", "echo env", "it's not closed", "", "docker exec x env FOO=1 ls",
    f"curl -I '{URL}'", f"curl --head '{URL}'", f"curl --request=DELETE '{URL}'", "curl -sd '{}' 127.0.0.1:8766/api/secret", f"curl -s -o/dev/null '{URL}'",
    "curl https://api.other.example/api/section", "cat docs/.secrets/backup.md", "grep -r '.secrets/secrets.md' src", "cat <<\\EOF\nenv\nEOF", "cat <<'END-X'\nenv\nEND-X",
    "cat <<A - <<B\nenv\nA\nset\nB\nls", "cat <<< env", "make 2>&1 | tail -5",
])
def test_ordinary_commands_are_left_alone(command):
    assert agent_guard.refusal(command) is None


def test_the_check_before_a_tool_runs(app):
    denied = hook(app, "before", tool_name="Bash", tool_input={"command": "env"})["hookSpecificOutput"]
    assert denied["permissionDecision"] == "deny" and denied["hookEventName"] == "PreToolUse"
    assert hook(app, "before", tool_name="Bash", tool_input={"command": "ls"}) is None
    assert hook(app, "before", tool_name="Read", tool_input={"file_path": "/home/alex/.secrets/secrets.md"})["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert hook(app, "before", tool_name="Read", tool_input={"file_path": "/x/secrets.md"}) is None


def test_the_replacement_is_not_written_over_a_real_value(app):
    write = {"tool_name": "Write", "tool_input": {"file_path": "/x/.env", "content": "T=[hidden: shop.token]"}}
    assert "real value" in hook(app, "before", **write)["hookSpecificOutput"]["permissionDecisionReason"]
    write["tool_input"]["content"] = "an example: [hidden: github.token]"
    assert hook(app, "before", **write) is None


# ---------------------------------------------------------------- on and off

def test_switching_it_on_and_off_keeps_all_other_settings(app, tmp_path):
    file = tmp_path / "settings.json"
    mine = {"theme": "dark", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "my-check"}]}]}}
    file.write_text(json.dumps(mine))
    file.chmod(0o600)
    env = {**app, "CLAUDE_CONFIG_DIR": str(tmp_path)}
    assert secret(env, "guard", "on").returncode == 0 and secret(env, "guard", "on").returncode == 0
    now = json.loads(file.read_text())
    assert set(now["hooks"]) == {"SessionStart", "PreToolUse", "PostToolUse", "PostToolUseFailure"} and now["theme"] == "dark"
    assert len(now["hooks"]["PreToolUse"]) == 2 and now["hooks"]["PreToolUse"][0] == mine["hooks"]["PreToolUse"][0]
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    out = secret(env, "guard", "status").stdout
    assert "on" in out and "1" in out
    assert secret(env, "guard", "off").returncode == 0 and json.loads(file.read_text()) == mine
    assert "off" in secret(env, "guard", "status").stdout


def test_settings_that_cannot_be_read_are_left_alone(app, tmp_path):
    (tmp_path / "settings.json").write_text("{ // mine\n}")
    out = secret({**app, "CLAUDE_CONFIG_DIR": str(tmp_path)}, "guard", "on")
    assert out.returncode == 1 and "settings.json" in out.stderr and (tmp_path / "settings.json").read_text() == "{ // mine\n}"


@pytest.mark.parametrize("hooks", [{"PreToolUse": [{"matcher": "Bash", "hooks": None}]}, {"PostToolUse": [{"hooks": [{"type": "command", "command": "/opt/mine/guard after"}]}]},
                                   {"Stop": []}, {"PreToolUse": ["odd"]}])
def test_odd_settings_of_others_stay(app, tmp_path, hooks):
    file, env = tmp_path / "settings.json", {**app, "CLAUDE_CONFIG_DIR": str(tmp_path)}
    file.write_text(json.dumps({"hooks": hooks}))
    for step in ("on", "on", "off"):
        out = secret(env, "guard", step)
        assert out.returncode == 0, out.stderr
    assert json.loads(file.read_text()) == {"hooks": hooks}
    assert json.loads((tmp_path / "settings.json.before-local-agent-hub").read_text()) == {"hooks": hooks}


@pytest.mark.parametrize("text", ["", "\ufeff{}"])
def test_empty_settings_are_no_problem(app, tmp_path, text):
    (tmp_path / "settings.json").write_text(text, encoding="utf-8")
    env = {**app, "CLAUDE_CONFIG_DIR": str(tmp_path)}
    assert secret(env, "guard", "on").returncode == 0 and "Claude Code: on" in secret(env, "guard", "status").stdout


def test_the_page_can_switch_it(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setattr(agent_guard, "tool", lambda: "/opt/x/secret")
    client.post("/api/secret", json={"section": "shop", "key": "token", "value": TOKEN})
    client.post("/api/secret", json={"section": "shop", "key": "user", "value": "alexander"})
    assert client.get("/api/guard").json() == {"found": False, "on": False, "watched": ["shop.token"], "skipped": ["shop.user"]}
    assert client.put("/api/guard", json={"on": True}).status_code == 409
    (tmp_path / "claude").mkdir()
    assert client.put("/api/guard", json={"on": True}).status_code == 200 and client.get("/api/guard").json()["on"]
    assert client.put("/api/guard", json={"on": False}).status_code == 200 and not client.get("/api/guard").json()["on"]
    monkeypatch.setattr(agent_guard, "tool", lambda: None)
    answer = client.put("/api/guard", json={"on": True})
    assert answer.status_code == 409 and answer.json()["detail"].startswith("the secret command")


# --------------------------------------------------------------- before a commit

@pytest.fixture
def repo(app, tmp_path):
    def git(*args):
        env = {**app, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@b", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@b"}
        return subprocess.run(["git", *args], cwd=tmp_path, env=env, capture_output=True, text=True)
    git("init", "-q")
    return git


def test_a_commit_with_a_saved_value_is_refused(app, repo, tmp_path):
    assert secret(app, "guard", "repo", str(tmp_path)).returncode == 0
    (tmp_path / "a.txt").write_text(f"one\ntoken = {TOKEN}\n")
    repo("add", "-A")
    out = repo("commit", "-m", "x")
    assert out.returncode != 0 and "a.txt:2: shop.token" in out.stderr and TOKEN not in out.stderr
    (tmp_path / "a.txt").write_text("clean\n")
    repo("add", "-A")
    assert repo("commit", "-m", "x").returncode == 0
    assert secret(app, "guard", "repo", str(tmp_path), "--off").returncode == 0 and not (tmp_path / ".git/hooks/pre-commit").exists()


def test_a_hook_that_is_already_there_stays(app, repo, tmp_path):
    hook_file = tmp_path / ".git/hooks/pre-commit"
    hook_file.write_text("#!/bin/sh\nexit 0\n")
    out = secret(app, "guard", "repo", str(tmp_path))
    assert out.returncode == 1 and "secret guard commit" in out.stderr and hook_file.read_text() == "#!/bin/sh\nexit 0\n"
    assert secret(app, "guard", "repo", str(tmp_path), "--off").returncode == 0 and hook_file.exists()


def test_a_commit_is_possible_when_the_app_is_not_running(app, repo, tmp_path):
    secret(app, "guard", "repo", str(tmp_path))
    (tmp_path / "a.txt").write_text("x\n")
    repo("add", "-A")
    app = {**app, "SECRETS_URL": "http://127.0.0.1:9"}
    out = secret(app, "guard", "commit", cwd=tmp_path)
    assert out.returncode == 0 and "not checked" in out.stderr


def test_a_commit_is_also_checked_where_git_shows_no_text(app, repo, tmp_path):
    secret(app, "guard", "repo", str(tmp_path))
    (tmp_path / ".gitattributes").write_text(".env -diff\n")
    (tmp_path / ".env").write_text(f"T={TOKEN}\n")
    (tmp_path / "data.bin").write_bytes(b"\0\1" + TOKEN.encode() + b"\0")
    repo("add", "-A")
    out = repo("commit", "-m", "x")
    assert out.returncode != 0 and ".env:1" in out.stderr and "data.bin:1" in out.stderr


def test_lines_added_to_our_hook_run_and_stay(app, repo, tmp_path):
    secret(app, "guard", "repo", str(tmp_path))
    hook_file = tmp_path / ".git/hooks/pre-commit"
    hook_file.write_text(hook_file.read_text() + "echo my-own-check >&2\n")
    mine = hook_file.read_text()
    (tmp_path / "a.txt").write_text("x\n")
    repo("add", "-A")
    assert "my-own-check" in repo("commit", "-m", "x").stderr
    assert secret(app, "guard", "repo", str(tmp_path)).returncode == 0 and hook_file.read_text() == mine
    out = secret(app, "guard", "repo", str(tmp_path), "--off")
    assert out.returncode == 1 and "other lines" in out.stderr and hook_file.read_text() == mine


def test_a_hooks_folder_for_all_repositories_is_left_alone(app, repo, tmp_path):
    (tmp_path / "shared").mkdir()
    repo("init", "-q", "one")
    repo("-C", "one", "config", "core.hooksPath", str(tmp_path / "shared"))
    out = secret(app, "guard", "repo", str(tmp_path / "one"))
    assert out.returncode == 1 and "other repositories" in out.stderr and not list((tmp_path / "shared").iterdir())


def test_a_link_to_nothing_is_left_alone(app, repo, tmp_path):
    (tmp_path / ".git/hooks/pre-commit").symlink_to(tmp_path / "gone")
    out = secret(app, "guard", "repo", str(tmp_path))
    assert out.returncode == 1 and "Traceback" not in out.stderr
