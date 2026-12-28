"""The two pages in a real browser. Skipped when Playwright is not installed."""

import json
import os
import urllib.request

import pytest

from server import running_app

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect
LANGS = {"en-US": "Secrets", "de-DE": "Secrets", "zh-CN": "密钥", "uk-UA": "Секрети", "pl-PL": "Sekrety",
         "fr-FR": "Secrets", "es-ES": "Secretos"}


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    with running_app(tmp_path_factory.mktemp("app")) as started:
        yield started


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        yield browser
        browser.close()


@pytest.fixture
def open_page(browser, app):
    contexts, problems = [], []

    def make(path="/", locale="en-US", **options):
        context = browser.new_context(locale=locale, **options)
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.on("console", lambda m: problems.append(m.text) if "Content Security Policy" in m.text else None)
        page.on("request", lambda r: problems.append("outside request " + r.url) if not r.url.startswith(app[0]) else None)
        page.goto(app[0] + path)
        return page

    yield make
    for context in contexts:
        context.close()
    assert problems == []


def put(url, section, key, value):
    body = json.dumps({"section": section, "key": key, "value": value}).encode()
    urllib.request.urlopen(urllib.request.Request(url + "/api/secret", body, {"Content-Type": "application/json"})).close()


def test_add_show_edit_and_delete_a_secret(open_page):
    page = open_page()
    page.click("#addBox summary")
    page.fill("#section", "shop")
    page.fill("#key", "token")
    page.fill("#value", "first\nsecond\n")
    page.click("#addForm button")
    page.click(".group__head:has-text('shop')")
    expect(page.locator(".val")).to_have_text("••••••••")
    page.click("[aria-label='Show shop.token']")
    expect(page.locator(".val")).to_contain_text("second")
    page.click("[aria-label='Edit shop.token']")
    page.fill("[aria-label='Value of shop.token']", "changed")
    page.get_by_role("button", name="Save", exact=True).click()
    page.click("[aria-label='Show shop.token']")
    expect(page.locator(".val")).to_have_text("changed")
    page.click("[aria-label='Delete shop.token']")
    page.click("dialog [value=no]")
    expect(page.locator(".group__name", has_text="shop")).to_be_visible()
    page.click("[aria-label='Delete shop.token']")
    page.click("dialog [value=yes]")
    expect(page.locator(".group__name", has_text="shop")).to_have_count(0)


def test_names_and_values_cannot_inject_html(open_page, app):
    attack = "<img src=x onerror=alert(1)>"
    put(app[0], attack, attack, attack)
    page = open_page()
    page.click(".group__head:has-text('onerror')")
    page.click(".srow button >> nth=0")
    expect(page.locator(".val")).to_have_text(attack)
    assert page.locator("img").count() == 0


def test_a_failed_delete_is_reported_as_failed(open_page, app):
    put(app[0], "keep", "k", "v")
    page = open_page()
    page.route("**/api/secret?*", lambda r: r.fulfill(status=500, json={"detail": "disk full"}))
    page.click(".group__head:has-text('keep')")
    page.click("[aria-label='Delete keep.k']")
    page.click("dialog [value=yes]")
    expect(page.locator("#toast")).to_have_text("Not deleted: disk full")


def test_import_a_skill_and_block_a_bad_one(open_page, app):
    page = open_page("/skills")
    for name in ("good", "bad"):
        page.locator(".skill", has=page.locator(f".id:text-is('{name}')")).locator(".head input").check()
    page.click("#import")
    expect(page.locator("#msg")).to_contain_text("bad: blocked by the safety scan")
    assert (app[1] / "claude" / "good" / "SKILL.md").exists()
    assert not (app[1] / "claude" / "bad").exists()


@pytest.mark.parametrize("locale", LANGS)
@pytest.mark.parametrize("width", [375, 1280])
def test_every_language_fits_the_screen(open_page, locale, width):
    page = open_page("/", locale, viewport={"width": width, "height": 800})
    expect(page.locator("h1")).to_have_text(LANGS[locale])
    for path in ("/", "/skills"):
        page.goto(page.url.split("/skills")[0].rstrip("/") + path)
        expect(page.locator("#langSelect option")).to_have_count(7)
        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
        box = page.locator("#langSelect").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width


def test_language_choice_is_remembered(open_page):
    page = open_page()
    page.select_option("#langSelect", "pl")
    expect(page.locator("h1")).to_have_text("Sekrety")
    page.click("a[href='/skills']")
    expect(page.locator("h1")).to_have_text("Umiejętności")
