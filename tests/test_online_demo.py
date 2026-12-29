"""The online demo: the same pages without a server, opened from a sub folder as on GitHub Pages."""

import functools
import http.server
import os
import re
import subprocess
import sys
import threading

import pytest

from server import ROOT

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    folder = tmp_path_factory.mktemp("pages")
    subprocess.run([sys.executable, ROOT / "demo" / "build.py", folder / "local-agent-hub"], check=True)

    class Quiet(http.server.SimpleHTTPRequestHandler):
        log_message = lambda *a: None

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=folder))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/local-agent-hub/"
    server.shutdown()


def test_the_demo_works_without_a_server(site):
    problems = []
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        page = browser.new_page(locale="en-US")
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.on("response", lambda r: problems.append(f"{r.status} {r.url}") if r.status >= 400 and "favicon" not in r.url else None)
        page.goto(site)
        expect(page.locator("#expiring")).to_contain_text("github.token")
        page.click(".group__head:has-text('github')")
        page.click("[aria-label='Show github.token']")
        expect(page.locator(".val.shown")).to_have_text("example-github-token")
        page.click("a:has-text('Skills')")
        page.locator(".skill", has=page.locator(".id:text-is('meeting-notes')")).locator(".head input").check()
        page.click("#import")
        expect(page.locator("#msg")).to_contain_text("Installed: 3")
        page.click("a:has-text('Protection')")
        page.fill("[name=password]", "a long password")
        page.fill("[name=again]", "a long password")
        page.check("[name=noted]")
        page.click("#pwBtn")
        expect(page.locator(".recovery")).to_have_text(re.compile("([A-Z2-7]{4}-){7}"))
        page.check("dialog [name=kept]")
        page.click("dialog [value=close]")
        expect(page.locator("#recState")).to_have_text("You have a recovery key.")
        page.click("a:has-text('About')")
        expect(page.locator("#version")).to_have_text("demo")
        page.click(".ds-nav:has-text('API')")
        expect(page.locator("#exCode")).to_contain_text("http://127.0.0.1:8766/api/secret")
        assert page.request.get(page.locator("[href='openapi.json']").evaluate("a => a.href")).json()["paths"]
        page.fill("#tokForm [name=name]", "backup job")
        page.locator("#tokForm [value=github]").check()
        page.click("#tokForm button")
        expect(page.locator("#tokNew .once")).to_contain_text("swt_example_")
        page.click("a:has-text('Protection')")
        page.click("#lockBtn")
        page.fill("dialog [name=password]", "a long password")
        page.click("dialog [value=yes]")
        expect(page.locator("#log")).to_contain_text("token created")
        browser.close()
    assert problems == []
