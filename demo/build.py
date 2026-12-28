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
    """Real answers of the app in demo mode, for everything that never changes."""
    from secrets_webui import demo

    with tempfile.TemporaryDirectory() as folder:
        demo.fill(folder)
        from fastapi.testclient import TestClient

        from secrets_webui import app, state

        client = TestClient(app.app, base_url="http://127.0.0.1")

        def get(path):
            answer = client.get(path)
            answer.raise_for_status()
            return answer.json()

        for _ in range(100):
            if get("/api/skills/scan/status")["done"]:
                break
            time.sleep(0.1)
        paths = ["/api/skills" + p for p in ("", "/categories", "/sources", "/targets", "/scan/status")]
        for skill in get("/api/skills")["skills"]:
            paths += [f"/api/skills/{skill['id']}", f"/api/skills/{skill['id']}/scan"]
        answers = {path: get(path) for path in paths}
        for name, target in answers["/api/skills/targets"].items():
            target["dir"] = f"~/.{name}/skills"
        # What the vault holds, read through its own interface: now, and before the examples were filled in.
        vault, me = state.store, "browser"
        log = vault.log.read()

        def secrets():
            return {section: {key: vault.read(me, section, key) for key in keys} for section, keys in vault.names().items()}

        now, meta, versions, backups = secrets(), get("/api/meta"), vault.versions(), []
        for version in versions:
            vault.restore(me, version["id"])
            backups.append({"id": version["id"], "at": version["at"], "secrets": secrets()})
        return {"state": {"secrets": now, "meta": meta, "log": log, "backups": backups}, "get": answers}


def build(out):
    static = HERE.parent / "secrets_webui" / "static"
    data = "const FAKE_DATA = " + json.dumps(fixtures(), ensure_ascii=False) + ";\n"
    shutil.copytree(static, out)
    for page in out.glob("*.html"):
        text = page.read_text(encoding="utf-8").replace('"/assets/', '"assets/').replace('href="/"', 'href="index.html"')
        text = re.sub(r'href="/(skills|access)"', r'href="\1.html"', text)
        page.write_text(text.replace("<script", '<script src="assets/fake-api.js"></script>\n<script', 1), encoding="utf-8")
    for script in (out / "assets").glob("*.js"):
        script.write_text(re.sub(r"(['\"`])/assets/", r"\1assets/", script.read_text(encoding="utf-8")), encoding="utf-8")
    (out / "assets" / "fake-api.js").write_text(data + (HERE / "fake-api.js").read_text(encoding="utf-8"), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2 or Path(sys.argv[1]).exists():
        sys.exit("usage: python demo/build.py NEW_FOLDER")
    build(Path(sys.argv[1]))
