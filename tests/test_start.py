"""The start command and its demo mode."""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

from server import ROOT


def test_demo_has_only_examples_and_leaves_nothing_behind(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PORT": str(port), "TMPDIR": str(tmp_path), "HOME": str(tmp_path / "home")}
    env.pop("SECRETS_DIR", None)
    app = subprocess.Popen([sys.executable, "-m", "secrets_webui", "--demo"], cwd=ROOT, env=env)
    url = f"http://127.0.0.1:{port}/api/"
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(url + "status", timeout=2).close()
                break
            except OSError:
                time.sleep(0.1)
        sections = json.load(urllib.request.urlopen(url + "sections"))
        assert len(sections) == 10 and "github" in sections
        assert json.load(urllib.request.urlopen(url + "secret?section=github&key=token"))["value"] == "example-github-token"
        assert len(json.load(urllib.request.urlopen(url + "skills"))["skills"]) == 3
    finally:
        app.terminate()
        app.wait(10)
    assert not (tmp_path / "home").exists()
    assert list(tmp_path.glob("secrets-webui-demo-*")) == []


def test_help_and_unknown_options():
    run = lambda *a: subprocess.run([sys.executable, "-m", "secrets_webui", *a], cwd=ROOT, capture_output=True, text=True)
    assert run("--help").returncode == 0 and "--demo" in run("--help").stdout
    assert run("--nope").returncode == 2
