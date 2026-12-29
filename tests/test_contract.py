"""One list of requests, sent to the real server and to the online demo's stand-in.

Both must give the same status and the same answer. A new or changed route that
the pages use belongs in STEPS; otherwise the online demo drifts away unnoticed.
"""

import base64
import json
import os
import re
import socket
import subprocess
import sys

import pytest

from server import ROOT
from test_online_demo import site  # noqa: F401  (a fixture)

sync_api = pytest.importorskip("playwright.sync_api")

PASSWORD, OTHER = "a long password", "another password"


def env(name, text, **more):
    return {"filename": name, "data": base64.b64encode(text.encode()).decode(), **more}


ENV = env("my.shop.env", "# comment\nexport A=1\nB=\"two \\\"words\\\"\\nline\"\nC='x # y'\nD=bare # note\nE=\nnot a line\n")
LIST, META, LOG, BACKUPS = [("GET", p, None, 200) for p in ("/api/sections", "/api/meta", "/api/log", "/api/backups")]
STATUS, STORAGE, TARGETS = ("GET", "/api/status", None, 200), ("GET", "/api/storage", None, 200), ("GET", "/api/skills/targets", None, 200)


def secret(section, key, value="v"):
    return {"section": section, "key": key, "value": value}


# (method, path, body, status). $backup and $token are the newest ones the server listed, $recovery is the last recovery key.
FILES = ("GET", "/api/agent-files", None, 200)
STEPS = [
    STATUS, LIST, META, LOG, BACKUPS, STORAGE, ("GET", "/api/tokens", None, 200), ("GET", "/api/approvals", None, 200),
    # the filter for chats
    ("GET", "/api/guard", None, 200), ("PUT", "/api/guard", {"on": True}, 200), ("GET", "/api/guard", None, 200),
    ("PUT", "/api/guard", {"on": False}, 200), ("GET", "/api/guard", None, 200), LOG,
    # secrets
    ("GET", "/api/secret?section=github&key=token", None, 200),
    ("GET", "/api/secret?section=github&key=nothing", None, 404),
    ("GET", "/api/section?section=github", None, 200), ("GET", "/api/section?section=nowhere", None, 404),
    ("POST", "/api/secret", secret(" new one ", " a key ", "line\nline"), 200),
    ("GET", "/api/secret?section=new+one&key=a+key", None, 200),
    ("POST", "/api/secret", secret("new one", "a key", "line\nline"), 200),  # the same again keeps no version
    ("POST", "/api/secret", secret("a.b", "k"), 400), ("POST", "/api/secret", secret("", "k"), 400),
    ("POST", "/api/secret", secret("s", "a:b"), 400), ("POST", "/api/secret", secret("s", "#a"), 400),
    ("POST", "/api/secret", secret("s", " "), 400),
    LIST, BACKUPS, LOG,
    # dates and looks, and that they go with their secret
    ("PUT", "/api/meta/key", {"section": "new one", "key": "a key", "expires": "2031-01-02"}, 200),
    ("PUT", "/api/meta/key", {"section": "new one", "key": "no key", "expires": "2031-01-02"}, 404),
    ("PUT", "/api/meta/key", {"section": "github", "key": "token", "expires": None}, 200),
    ("PUT", "/api/meta/section", {"section": "new one", "category": " Mine ", "hue": "pink", "icon": "star"}, 200),
    META,
    ("PUT", "/api/meta/section", {"section": "new one", "hue": "", "icon": ""}, 200),
    ("PUT", "/api/meta/section", {"section": "nowhere", "hue": "pink"}, 404), META, BACKUPS,
    ("DELETE", "/api/secret?section=new+one&key=a+key", None, 200),
    ("DELETE", "/api/secret?section=new+one&key=a+key", None, 200), LIST, META,
    ("DELETE", "/api/section?section=web+shop", None, 200), LIST, META, BACKUPS, LOG,
    # earlier versions
    ("POST", "/api/backups/$backup/restore", {}, 200), LIST, META, BACKUPS,
    ("POST", "/api/backups/unknown/restore", {}, 404),
    ("PUT", "/api/meta/prefs", {"backups": 5, "hide_seconds": 120}, 200), META,
    *[("POST", "/api/secret", secret("many", "k", str(n)), 200) for n in range(6)], BACKUPS,
    ("PUT", "/api/meta/prefs", {"backups": 0}, 200), ("POST", "/api/secret", secret("many", "k", "last"), 200), BACKUPS,
    ("POST", "/api/backups/$backup/restore", {}, 200), BACKUPS, LOG,
    ("PUT", "/api/meta/prefs", {"backups": 20}, 200), ("PUT", "/api/meta/prefs", {"skills": False}, 200), META, LOG,
    ("PUT", "/api/meta/prefs", {"skills": True}, 200),
    # other names, and one secret from before
    ("POST", "/api/secret", secret("shelf", "one"), 200), ("POST", "/api/secret", secret("shelf", "two"), 200),
    ("PUT", "/api/meta/key", {"section": "shelf", "key": "one", "expires": "2031-01-02"}, 200),
    ("PUT", "/api/meta/section", {"section": "shelf", "hue": "teal"}, 200),
    ("POST", "/api/secret/rename", {"section": "shelf", "key": "one", "name": " first "}, 200),
    ("POST", "/api/secret/rename", {"section": "shelf", "key": "first", "name": "two"}, 409),
    ("POST", "/api/secret/rename", {"section": "shelf", "key": "first", "name": "a:b"}, 400),
    ("POST", "/api/secret/rename", {"section": "shelf", "key": "none", "name": "x"}, 404),
    ("POST", "/api/secret/rename", {"section": "none", "key": "first", "name": "x"}, 404), LIST, META, LOG,
    ("POST", "/api/section/rename", {"section": "shelf", "name": "rack"}, 200),
    ("POST", "/api/section/rename", {"section": "rack", "name": "github"}, 409),
    ("POST", "/api/section/rename", {"section": "rack", "name": "a.b"}, 400), ("POST", "/api/section/rename", {"section": "rack", "name": "*"}, 400),
    ("POST", "/api/secret", secret("*", "k"), 400),
    ("POST", "/api/section/rename", {"section": "shelf", "name": "x"}, 404), LIST, META, BACKUPS, LOG,
    ("DELETE", "/api/secret?section=rack&key=two", None, 200), BACKUPS,
    ("POST", "/api/backups/$backup/secret", {"section": "rack", "key": "two"}, 200),
    ("POST", "/api/backups/$backup/secret", {"section": "rack", "key": "none"}, 404),
    ("POST", "/api/backups/unknown/secret", {"section": "rack", "key": "two"}, 404), LIST, BACKUPS, LOG,
    ("POST", "/api/backup/restore", env("letter.md", "Dear Alex"), 400), ("DELETE", "/api/section?section=rack", None, 200),
    # import and export
    ("POST", "/api/import/preview", ENV, 200), ("POST", "/api/import", ENV, 200), ("POST", "/api/import", ENV, 200),
    ("POST", "/api/import/preview", ENV, 200),
    ("POST", "/api/import", env("my.shop.env", "A=changed\nNEW=1\n", replace=True), 200),
    ("POST", "/api/import", env(".env", "A=1\n"), 200),
    ("POST", "/api/import/preview", env("x.env", "nothing here"), 400), ("POST", "/api/import", env("x.env", ""), 400),
    LIST, ("GET", "/api/export?section=my.shop", None, 404), ("GET", "/api/export?section=my_shop", None, 200),
    ("GET", "/api/export?section=home+assistant", None, 200), ("GET", "/api/export?section=nowhere", None, 404), LOG,
    # what needs a password
    ("POST", "/api/lock", {}, 409), ("POST", "/api/unlock", {"password": PASSWORD}, 409),
    ("DELETE", "/api/protection", {"password": PASSWORD}, 409),
    ("PUT", "/api/meta/section", {"section": "github", "ask": True}, 409),
    ("POST", "/api/tokens", {"name": "job", "sections": ["github"]}, 409),
    ("POST", "/api/recovery", {"password": PASSWORD}, 409), ("POST", "/api/recover", {"recovery": "AAAA", "password": PASSWORD}, 409),
    ("POST", "/api/protection", {"password": "short"}, 400), ("POST", "/api/protection", {"password": PASSWORD}, 200),
    STATUS, LIST, META,
    ("PUT", "/api/meta/section", {"section": "github", "ask": True}, 200),
    ("PUT", "/api/meta/section", {"section": "nowhere", "ask": True}, 404),
    ("PUT", "/api/meta/section", {"section": "smtp", "ask": True, "hue": "teal"}, 200), META,
    ("PUT", "/api/meta/section", {"section": "smtp", "ask": False}, 200), META,
    ("POST", "/api/tokens", {"name": " job ", "sections": ["openai", "github", "openai"]}, 200),
    ("POST", "/api/tokens", {"name": "Browser", "sections": ["*"]}, 400), ("GET", "/api/tokens", None, 200),
    ("POST", "/api/tokens", {"name": "JOB", "sections": ["*"]}, 409),
    ("POST", "/api/tokens", {"name": "old", "sections": ["*"], "expires": "2020-01-01"}, 400),
    ("POST", "/api/tokens", {"name": "writer", "sections": ["smtp"], "expires": "2099-12-31", "write": True}, 200), ("GET", "/api/tokens", None, 200),
    ("PUT", "/api/tokens/$token", {"sections": ["smtp", "github", "smtp"], "expires": "2098-01-01"}, 200), ("GET", "/api/tokens", None, 200),
    ("PUT", "/api/tokens/$token", {"sections": ["*"], "expires": "2020-01-01"}, 400), ("PUT", "/api/tokens/unknown", {"sections": ["*"]}, 404),
    ("POST", "/api/section/rename", {"section": "github", "name": "forge"}, 200), ("GET", "/api/tokens", None, 200), META,
    ("POST", "/api/section/rename", {"section": "forge", "name": "github"}, 200), ("GET", "/api/tokens", None, 200), META,
    ("DELETE", "/api/tokens/$token", None, 200), ("DELETE", "/api/tokens/unknown", None, 200), ("GET", "/api/tokens", None, 200),
    ("POST", "/api/protection", {"password": OTHER, "current": "wrong"}, 403),
    ("POST", "/api/protection", {"password": OTHER, "current": PASSWORD}, 200),
    ("POST", "/api/recover", {"recovery": "AAAA", "password": PASSWORD}, 403), STATUS,
    ("POST", "/api/recovery", {"password": "wrong"}, 403), ("POST", "/api/recovery", {"password": OTHER}, 200), STATUS,
    ("GET", "/api/backup", None, 200), STORAGE, ("POST", "/api/approvals/unknown", {"allow": True, "minutes": 0}, 404),
    ("POST", "/api/lock", {}, 200), STATUS,
    *[("GET", p, None, 423) for p in ("/api/sections", "/api/log", "/api/storage", "/api/secret?section=github&key=token")],
    ("POST", "/api/secret", secret("s", "k"), 423), ("GET", "/api/skills", None, 200),
    ("POST", "/api/unlock", {"password": PASSWORD}, 403), ("POST", "/api/unlock", {"password": OTHER}, 200), LOG,
    ("POST", "/api/lock", {}, 200), ("POST", "/api/recover", {"recovery": "$recovery", "password": "short"}, 400),
    ("POST", "/api/recover", {"recovery": "AAAA-BBBB", "password": OTHER}, 403),
    ("POST", "/api/recover", {"recovery": "$recovery", "password": OTHER}, 200), LIST, LOG,
    ("DELETE", "/api/protection", {"password": "wrong"}, 403), ("DELETE", "/api/protection", {"password": OTHER}, 200),
    STATUS, LIST, META, LOG, ("GET", "/api/tokens", None, 200),
    # skills
    *[("GET", "/api/skills" + p, None, 200) for p in ("", "/categories", "/sources", "/scan/status", "/release-notes", "/release-notes/scan")],
    TARGETS, FILES, ("GET", "/api/skills/unknown", None, 404),
    ("PUT", "/api/agent-files", {"path": "$file", "text": "# New rules", "version": "$version"}, 200),
    ("PUT", "/api/agent-files", {"path": "$file", "text": "# Late", "version": "$version"}, 409), FILES,
    ("PUT", "/api/agent-files", {"path": "$file", "text": " ", "version": "$version"}, 400),
    ("PUT", "/api/agent-files", {"path": "unknown", "text": "x", "version": ""}, 404),
    ("POST", "/api/agent-files", {"place": "$folder", "name": "tests.md", "text": "Run them."}, 200),
    ("POST", "/api/agent-files", {"place": "$folder", "name": "tests.md", "text": "Again."}, 409),
    ("POST", "/api/agent-files", {"place": "$folder", "name": "../tests.md", "text": "Out."}, 400),
    ("POST", "/api/agent-files", {"place": "$known", "text": "# Codex"}, 200), ("POST", "/api/agent-files", {"place": "unknown", "text": "x"}, 404), FILES,
    ("DELETE", "/api/agent-files", {"path": "$file", "version": "old"}, 409), ("GET", "/api/agent-files/earlier?path=$file", None, 200),
    ("GET", "/api/agent-files/earlier?path=unknown", None, 404), ("POST", "/api/agent-files/rename", {"path": "unknown", "name": "a.md"}, 404),
    ("POST", "/api/agent-files/rename", {"path": "$file", "name": "a/b.md"}, 400), ("POST", "/api/agent-files/rename", {"path": "$file", "name": "decisions.md"}, 409),
    ("POST", "/api/agent-files/rename", {"path": "$fixed", "name": "a.md"}, 400), ("POST", "/api/agent-files/rename", {"path": "$file", "name": "a-first.md"}, 200), FILES,
    ("DELETE", "/api/agent-files", {"path": "$file", "version": "old"}, 409), ("DELETE", "/api/agent-files", {"path": "unknown", "version": ""}, 404),
    ("DELETE", "/api/agent-files", {"path": "$file", "version": "$version"}, 200), ("POST", "/api/agent-files/restore", {"path": "$file"}, 200), FILES,
    ("POST", "/api/agent-files/restore", {"path": "$file"}, 404),
    ("POST", "/api/skills/import", {"ids": ["meeting-notes", "unknown"], "targets": ["claude"]}, 200), TARGETS,
    ("POST", "/api/skills/import", {"ids": ["meeting-notes"], "targets": ["claude", "codex"]}, 200),
    ("POST", "/api/skills/import", {"ids": ["release-notes"], "targets": ["hermes", "cursor"]}, 200), TARGETS,
    ("POST", "/api/skills/import", {"ids": ["meeting-notes"], "targets": []}, 400),
    ("GET", "/api/skills/sync?targets=claude,codex,hermes", None, 200), ("GET", "/api/skills/sync?targets=nothing", None, 400),
    ("POST", "/api/skills/sync", {"targets": ["claude", "hermes"]}, 200), ("POST", "/api/skills/sync", {"targets": []}, 400), TARGETS,
    # changing, uninstalling and removing skills
    ("POST", "/api/skills/uninstall", {"ids": ["meeting-notes", "release-notes", "unknown"], "targets": ["claude"]}, 200),
    ("POST", "/api/skills/uninstall", {"ids": ["meeting-notes"], "targets": []}, 400), TARGETS,
    ("GET", "/api/skills/customer-reply", None, 200),
    ("PUT", "/api/skills/customer-reply", {"text": "---\nname: customer-reply\ndescription: >-\n  Shorter\n---\n\nBe short.\n", "version": "$skill"}, 200),
    ("PUT", "/api/skills/customer-reply", {"text": "---\nname: a\ndescription: b\n---\n", "version": "$skill"}, 409),
    ("PUT", "/api/skills/customer-reply", {"text": " ", "version": "$skill"}, 400), ("PUT", "/api/skills/customer-reply", {"text": "no", "version": "$skill"}, 400),
    ("PUT", "/api/skills/unknown", {"text": "---\nname: a\ndescription: b\n---\n", "version": ""}, 404),
    ("GET", "/api/skills/customer-reply", None, 200), ("GET", "/api/skills/removed", None, 200),
    ("DELETE", "/api/skills/release-notes", None, 200), ("DELETE", "/api/skills/release-notes", None, 404),
    ("GET", "/api/skills/removed", None, 200), ("GET", "/api/skills/categories", None, 200), ("GET", "/api/skills/sources", None, 200),
    ("GET", "/api/skills/release-notes", None, 404), ("GET", "/api/skills/sync?targets=hermes", None, 200),
    ("POST", "/api/skills/removed/release-notes/restore", {}, 200), ("POST", "/api/skills/removed/release-notes/restore", {}, 404),
    ("GET", "/api/skills/removed", None, 200),
]
SEND = """async ([method, path, body]) => {
  const options = { method };
  if (body) Object.assign(options, { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const res = await fetch(path, options);
  return [res.status, await res.text()];
}"""


def plain(answer):
    """Without what differs from run to run: ids, times, folders, sizes and the version."""
    if isinstance(answer, dict):
        return {k: plain(v) for k, v in answer.items() if k not in ("version", "dir", "commit", "folder", "size", "path", "place", "backup")}
    if isinstance(answer, list):
        return [plain(v) for v in answer]
    if isinstance(answer, str):
        return re.sub(r"^(secrets-\d{8}-\d{6}-\d{9}|[0-9a-f]{12}|([A-Z2-7]{4}-){7}[A-Z2-7]{4}|swt_\S+|\d{4}-\d\d-\d\dT\S+)$", "*", answer)
    return answer


def answers(page):
    out, newest = [], {}
    for method, path, body, _ in STEPS:
        path = re.sub(r"\$(\w+)", lambda m: newest[m[1]], path)
        if body and body.get("recovery") == "$recovery":
            body = {**body, "recovery": newest["recovery"].lower()}
        if body and body.get("version") == "$skill":
            body = {**body, "version": newest["skill"]}
        if path.startswith("/api/agent-files") and body:
            body = {k: newest.get(v[1:], v) if v.startswith("$") else v for k, v in body.items()}
        status, text = page.evaluate(SEND, [method, path, body])
        if path == "/api/backup":
            text = ""  # the vault file itself; the stand-in has none
        try:
            answer = json.loads(text)
        except ValueError:
            answer = text
        if path.startswith("/api/recover") and status == 200:
            newest["recovery"] = answer["recovery"]
        if path == "/api/skills/customer-reply" and method == "GET":
            newest["skill"] = answer["version"]
        if path == "/api/agent-files" and method == "GET":
            newest |= {"file": answer["files"][0]["path"], "fixed": next(f["path"] for f in answer["files"] if not f["renamable"]), "version": answer["files"][0]["version"],
                       "folder": next(p["place"] for p in answer["places"] if p["name"] is None),
                       "known": next((p["place"] for p in answer["places"] if p["name"] == "AGENTS.md"), "")}
        for name, listed in (("backup", "/api/backups"), ("token", "/api/tokens")):
            if path == listed and method == "GET" and answer:
                newest[name] = answer[0]["id"]
        out.append((status, plain(answer)))
    return out


def test_the_online_demo_answers_like_the_server(site):  # noqa: F811
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    app = subprocess.Popen([sys.executable, "-m", "local_agent_hub", "--demo"], cwd=ROOT, env={**os.environ, "PORT": str(port)},
                           stdout=subprocess.PIPE, text=True)
    try:
        app.stdout.readline()
        with sync_api.sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
            page = browser.new_page()
            for _ in range(50):
                try:
                    page.goto(f"http://127.0.0.1:{port}/access")
                    break
                except sync_api.Error:
                    page.wait_for_timeout(100)
            page.wait_for_function("async () => (await (await fetch('/api/skills/scan/status')).json()).done")
            real = answers(page)
            page.goto(site + "access.html")
            pretend = answers(page)
            browser.close()
    finally:
        app.terminate()
        app.wait(10)
    wrong = []
    for (method, path, body, status), theirs, ours in zip(STEPS, real, pretend):
        if theirs[0] != status or theirs != ours:
            wrong.append(f"{method} {path} {json.dumps(body)} should be {status}\n  server: {theirs}\n  demo:   {ours}")
    assert not wrong, "\n".join(wrong)
