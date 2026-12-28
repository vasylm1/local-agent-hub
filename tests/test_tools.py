"""The secret command and the MCP server against a running, protected app."""

import json
import subprocess
import sys
import urllib.request

import pytest

from secrets_webui import client
from server import ROOT, running_app

VALUE = 'p@ss "word" $x'


def call(url, method, path, body=None, cookie=""):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url + path, data, {"Content-Type": "application/json", "Cookie": cookie}, method=method)
    with urllib.request.urlopen(req) as res:
        return res.headers.get("set-cookie", "").split(";")[0], json.load(res)


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    with running_app(tmp_path_factory.mktemp("app")) as (url, folder):
        for section in ("shop", "bank"):
            call(url, "POST", "/api/secret", {"section": section, "key": "token", "value": VALUE})
        cookie, _ = call(url, "POST", "/api/protection", {"password": "a long password"})
        _, made = call(url, "POST", "/api/tokens", {"name": "tool", "sections": ["shop"]}, cookie)
        yield {"SECRETS_URL": url, "SECRETS_TOKEN": made["token"], "PATH": "/usr/bin:/bin", "HOME": str(folder)}


def secret(env, *args, **kw):
    return subprocess.run([sys.executable, "-m", "secrets_webui.cli", *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=30, **kw)


def test_list_shows_names_only(app):
    out = secret(app, "list")
    assert out.stdout.split() == ["shop.token"]


def test_run_hides_the_value_in_the_output(app):
    out = secret(app, "run", "T=shop.token", "--", "sh", "-c", 'printf %s "$T" | wc -c; echo "$T"; echo "$T" >&2; exit 3')
    assert out.returncode == 3
    assert out.stdout.split() == [str(len(VALUE)), "[hidden]"] and out.stderr.strip() == "[hidden]"


def test_run_hides_encoded_forms(app):
    out = secret(app, "run", "T=shop.token", "--", "sh", "-c", 'printf %s "$T" | base64')
    assert out.stdout.strip() == "[hidden]"


def test_file_exists_only_while_the_command_runs(app):
    out = secret(app, "run", "--file", "F=shop.token", "--", "sh", "-c", 'stat -c %a "$F" 2>/dev/null || stat -f %Lp "$F"; echo "$F"')
    mode, path = out.stdout.split()
    assert mode == "600" and subprocess.run(["test", "-e", path]).returncode == 1


def test_exec_passes_everything_through(app):
    out = secret(app, "exec", "T=shop.token", "--", "sh", "-c", 'read line; echo "$line"; printf %s "$T" | wc -c', input="hi\n")
    assert out.stdout.split() == ["hi", str(len(VALUE))]


def test_errors_are_short_and_clear(app):
    for args, text in {("run", "T=bank.token", "--", "true"): "may not read", ("run", "T=shop.none", "--", "true"): "not found",
                       ("run", "T", "--", "true"): "NAME=section.key", ("run", "T=shop.token"): "--"}.items():
        out = secret(app, *args)
        assert out.returncode != 0 and text in out.stderr and "Traceback" not in out.stderr
    assert "not running" in secret({**app, "SECRETS_URL": "http://127.0.0.1:9"}, "list").stderr
    assert "token" in secret({**app, "SECRETS_TOKEN": "wrong"}, "list").stderr


def test_only_local_addresses_get_the_token(app):
    assert "local" in secret({**app, "SECRETS_URL": "http://example.com"}, "list").stderr


def test_hide_covers_values_split_over_chunks():
    hider = client.Hider(["abcdef"])
    assert hider.feed("xxabc") + hider.feed("def yy") + hider.feed("", last=True) == "xx[hidden] yy"


class Mcp:
    def __init__(self, env):
        self.proc = subprocess.Popen([sys.executable, "-m", "secrets_webui.mcp_server"], cwd=ROOT, env=env, text=True,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.id = 0

    def __call__(self, method, **params):
        self.id += 1
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.id, "method": method, "params": params}) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        assert reply["id"] == self.id
        return reply

    def tool(self, name, **arguments):
        result = self("tools/call", name=name, arguments=arguments)["result"]
        return result["isError"], result["content"][0]["text"]


@pytest.fixture
def mcp(app):
    server = Mcp(app)
    server("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "t", "version": "1"})
    yield server
    server.proc.stdin.close()
    assert server.proc.wait(5) == 0


def test_mcp_never_hands_out_a_value(mcp):
    assert {t["name"] for t in mcp("tools/list")["result"]["tools"]} == {"list_secrets", "run_with_secrets"}
    assert mcp.tool("list_secrets") == (False, "shop.token")
    failed, text = mcp.tool("run_with_secrets", command=["sh", "-c", 'echo "$T"; echo done'], env={"T": "shop.token"})
    assert not failed and "[hidden]\ndone" in text and VALUE not in text


def test_mcp_reports_problems(mcp):
    failed, text = mcp.tool("run_with_secrets", command=["true"], env={"T": "bank.token"})
    assert failed and "may not read" in text
    assert mcp.tool("run_with_secrets", command=["sleep", "9"], env={}, timeout=1)[0] is True
    assert mcp.tool("run_with_secrets", command="ls")[0] is True
    assert mcp("nonsense")["error"]["code"] == -32601
