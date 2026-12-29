# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build the online demo: the real pages with a pretend server inside them.

  python demo/build.py site     then open site/index.html through any web server
"""

import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))


def fixtures():
    """Real answers of the app in demo mode, for everything that never changes, and the description of the API."""
    from local_agent_hub import demo

    with tempfile.TemporaryDirectory() as folder:
        demo.fill(folder)
        from fastapi.testclient import TestClient

        from local_agent_hub import app, skills_install, state

        client = TestClient(app.app, base_url="http://127.0.0.1")

        def get(path):
            answer = client.get(path)
            answer.raise_for_status()
            return answer.json()

        for _ in range(100):
            if get("/api/skills/scan/status")["done"]:
                break
            time.sleep(0.1)
        paths = ["/api/skills" + p for p in ("", "/categories", "/sources", "/targets", "/scan/status")] + ["/api/agent-files", "/api/guard"]
        for skill in get("/api/skills")["skills"]:
            paths += [f"/api/skills/{skill['id']}", f"/api/skills/{skill['id']}/scan"]
        answers = {path: get(path) for path in paths}
        for name, target in answers["/api/skills/targets"].items():
            target["dir"] = "~/" + skills_install.TOOLS[name][1]
        # The folders of the example, as they would look at home.
        texts = json.dumps(answers["/api/agent-files"])
        for name, home in {"persona": "~/persona", "claude": "~/.claude", "codex": "~/.codex", "hermes": "~/.hermes"}.items():
            texts = texts.replace(json.dumps(str(Path(folder) / name))[1:-1], home)
        answers["/api/agent-files"] = json.loads(texts)
        # What the vault holds, read through its own interface: now, and before the examples were filled in.
        vault, me = state.store, "browser"
        log = vault.log.read()

        def secrets():
            return {section: {key: vault.read(me, section, key) for key in keys} for section, keys in vault.names().items()}

        now, meta, versions, backups = secrets(), get("/api/meta"), vault.versions(), []
        for version in versions:
            vault.restore(me, version["id"])
            backups.append({"id": version["id"], "at": version["at"], "secrets": secrets()})
        return {"state": {"secrets": now, "meta": meta, "log": log, "backups": backups}, "get": answers}, app.app.openapi()


PAGE_LINK = re.compile(r'href="/([a-z]*)"')


def page_link(match):
    return f'href="{match[1] or "index"}.html"'


def build(out):
    static = HERE.parent / "local_agent_hub" / "static"
    answers, description = fixtures()
    data = "const FAKE_DATA = " + json.dumps(answers, ensure_ascii=False) + ";\n"
    shutil.copytree(static, out)
    (out / "openapi.json").write_text(json.dumps(description, ensure_ascii=False), encoding="utf-8")
    for page in out.glob("*.html"):
        text = page.read_text(encoding="utf-8").replace('"/assets/', '"assets/').replace("<html", "<html data-demo")
        text = PAGE_LINK.sub(page_link, text).replace('"/openapi.json"', '"openapi.json"')
        page.write_text(text.replace("<script", '<script src="assets/fake-api.js"></script>\n<script', 1), encoding="utf-8")
    for script in (out / "assets").glob("*.js"):
        text = re.sub(r"(['\"`])/assets/", r"\1assets/", script.read_text(encoding="utf-8"))
        script.write_text(PAGE_LINK.sub(page_link, text), encoding="utf-8")
    (out / "assets" / "fake-api.js").write_text(data + (HERE / "fake-api.js").read_text(encoding="utf-8"), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2 or Path(sys.argv[1]).exists():
        sys.exit("usage: python demo/build.py NEW_FOLDER")
    build(Path(sys.argv[1]))
