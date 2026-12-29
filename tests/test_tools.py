"""The secret command against a running, protected app."""

import json
import subprocess
import sys
import urllib.request

import pytest

from local_agent_hub import client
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
        _, writer = call(url, "POST", "/api/tokens", {"name": "writer", "sections": ["shop"], "write": True}, cookie)
        yield {"WRITER": writer["token"], "SECRETS_URL": url, "SECRETS_TOKEN": made["token"], "PATH": "/usr/bin:/bin", "HOME": str(folder)}


def secret(env, *args, **kw):
    return subprocess.run([sys.executable, "-m", "local_agent_hub.cli", *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=30, **kw)


def test_list_shows_names_only(app):
    out = secret(app, "list")
    assert out.stdout.split() == ["shop.token"]


def test_list_says_when_there_is_nothing(tmp_path):
    with running_app(tmp_path) as (url, folder):
        out = secret({"SECRETS_URL": url, "PATH": "/usr/bin:/bin", "HOME": str(folder)}, "list")
    assert out.returncode == 0 and out.stdout == "" and f"no secrets yet; add one at {url}" in out.stderr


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


def test_a_whole_section_becomes_variables(app):
    out = secret(app, "run", "--section", "shop", "--", "sh", "-c", 'printf %s "$SHOP_TOKEN" | wc -c; echo "$SHOP_TOKEN"')
    assert out.stdout.split() == [str(len(VALUE)), "[hidden]"]
    assert "may not read" in secret(app, "run", "--section", "bank", "--", "true").stderr
    assert "section" in secret(app, "run", "--section", "--", "true").stderr


def test_set_needs_a_token_that_may_write(app):
    assert "only read" in secret(app, "set", "shop.token", input="new\n").stderr
    writer = {**app, "SECRETS_TOKEN": app["WRITER"]}
    assert secret(writer, "set", "shop.other", input="line 1\nline 2\n").returncode == 0
    out = secret(writer, "exec", "T=shop.other", "--", "sh", "-c", 'printf "%s|" "$T"')
    assert out.stdout == "line 1\nline 2|"
    assert "section.key" in secret(writer, "set", "shop", input="x").stderr


def test_an_empty_input_does_not_wipe_a_secret(app):
    out = secret({**app, "SECRETS_TOKEN": app["WRITER"]}, "set", "shop.token", input="\n")
    assert out.returncode == 1 and "empty" in out.stderr
    assert secret(app, "run", "T=shop.token", "--", "sh", "-c", 'printf %s "$T" | wc -c').stdout.strip() != "0"


def test_sections_that_make_the_same_variable_are_refused(monkeypatch):
    values = {"a.b": {"c": "1"}, "a_b": {"c": "2"}}
    monkeypatch.setattr(client, "call", lambda path, body=None, **query: values[query["section"]])
    with pytest.raises(client.Problem, match="A_B_C"), client.environment({}, {}, ["a.b", "a_b"]):
        pass
