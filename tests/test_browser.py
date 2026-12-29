"""The pages in a real browser. Skipped when Playwright is not installed."""

import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile

import pytest

from server import ROOT, running_app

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

    def make(path="/", locale="en-US", base=None, **options):
        base = base or app[0]
        context = browser.new_context(locale=locale, **options)
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.on("console", lambda m: problems.append(m.text) if "Content Security Policy" in m.text else None)
        page.on("request", lambda r: problems.append("outside request " + r.url) if not r.url.startswith((base, 'blob:' + base)) else None)
        page.goto(base + path)
        return page

    yield make
    for context in contexts:
        context.close()
    assert problems == []


def call(url, method, path, body=None, token=None):
    headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
    data = None if body is None else json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url + path, data, headers, method=method), timeout=70) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as err:
        return err.code, json.load(err)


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
def test_every_language_fits_the_screen(open_page, app, locale, width):
    page = open_page("/", locale, viewport={"width": width, "height": 800})
    expect(page.locator("h1")).to_have_text(LANGS[locale])
    for path in ("/", "/connect", "/access", "/skills", "/about"):
        page.goto(app[0] + path)
        expect(page.locator("#langSelect option")).to_have_count(7)
        page.wait_for_load_state("networkidle")
        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
        box = page.locator("#langSelect").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width


def test_language_choice_is_remembered(open_page):
    page = open_page()
    page.select_option("#langSelect", "pl")
    expect(page.locator("h1")).to_have_text("Sekrety")
    page.click("a[href='/skills']")
    expect(page.locator("h1")).to_have_text("Umiejętności")


def test_expiry_date_shows_a_badge_and_a_reminder(open_page, app):
    put(app[0], "renew", "cert", "v")
    page = open_page()
    page.click(".group__head:has-text('renew')")
    page.click("[aria-label='Edit renew.cert']")
    page.fill(".edit-fields input[type=date]", (datetime.date.today() + datetime.timedelta(days=3)).isoformat())
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.locator("#expiring")).to_contain_text("renew.cert: valid until")
    expect(page.locator(".key .ds-badge--warning")).to_be_visible()
    page.click("[aria-label='Edit renew.cert']")
    page.fill(".edit-fields input[type=date]", "2020-01-31")
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.locator("#expiring")).to_contain_text("expired on Jan 31, 2020")
    call(app[0], "DELETE", "/api/section?section=renew")


def test_own_category_colour_and_icon(open_page, app):
    put(app[0], "looks", "k", "v")
    page = open_page()
    page.click(".group__head:has-text('looks')")
    page.click("[aria-label='Appearance looks']")
    page.fill("dialog [name=category]", "Garden <b>")
    page.select_option("dialog [name=hue]", "yellow")
    page.locator("dialog [name=icon][value=star]").check()
    page.click("dialog [value=yes]")
    expect(page.locator(".cat-h", has_text="Garden <b>")).to_be_visible()
    expect(page.locator(".group.open .tile--yellow use")).to_have_attribute("href", "/assets/sprite.svg#i-star")


def test_import_from_a_file_and_export_again(open_page, app):
    page = open_page()
    page.click("#importBox summary")
    page.set_input_files("#importFile", {"name": "backup.env", "mimeType": "text/plain", "buffer": b"API_KEY=abc\nPORT=\"80 80\"\n"})
    expect(page.locator("#importList")).to_have_text("backup.API_KEY\nbackup.PORT")
    assert "abc" not in page.locator("#importFound").inner_text()
    page.click("#importFound button")
    page.click(".group__head:has-text('backup')")
    page.click("[aria-label='Export .env backup']")
    with page.expect_download() as download:
        page.click("dialog [value=yes]")
    assert download.value.suggested_filename == "backup.env"
    text = open(download.value.path(), encoding="utf-8").read()
    assert text.splitlines()[-2:] == ['API_KEY="abc"', 'PORT="80 80"']
    page.click("#importBox summary")
    page.set_input_files("#importFile", {"name": "x.json", "mimeType": "text/plain", "buffer": b"{broken"})
    expect(page.locator("#importErr")).to_be_visible()


def test_the_clipboard_is_cleared(open_page, app):
    put(app[0], "clip", "k", "copied-value")
    page = open_page(permissions=["clipboard-read", "clipboard-write"])
    page.click(".group__head:has-text('clip')")
    page.clock.install()
    page.click("[aria-label='Copy clip.k']")
    expect(page.locator("#toast")).to_contain_text("Copied")
    read = "navigator.clipboard.readText()"
    assert page.evaluate(read) == "copied-value"
    page.clock.run_for(29000)
    assert page.evaluate(read) == "copied-value"
    page.clock.run_for(2000)
    assert page.evaluate(read).strip() == ""


def test_add_and_remove_a_skill_from_a_file(open_page, app):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("tidy/SKILL.md", "---\nname: tidy\ndescription: Keeps things tidy\n---\nTidy up.\n")
    page = open_page("/skills")
    page.click("#addBox summary")
    page.set_input_files("#skillFile", {"name": "tools.zip", "mimeType": "application/zip", "buffer": data.getvalue()})
    expect(page.locator("#addMsg")).to_contain_text("Skills added: 1")
    expect(page.locator(".id:text-is('tidy')")).to_be_visible()
    page.set_input_files("#skillFile", {"name": "bad.zip", "mimeType": "application/zip", "buffer": b"no zip"})
    expect(page.locator("#addMsg")).to_contain_text("Not added")
    page.click("[aria-label='Remove tools']")
    page.click("dialog [value=yes]")
    expect(page.locator(".id:text-is('tidy')")).to_have_count(0)


def test_password_token_question_and_lock(open_page, tmp_path):
    """The whole path: encrypt, give a tool a token, answer its question, lock and unlock."""
    with running_app(tmp_path) as (url, _):
        put(url, "bank", "pin", "1234")
        page = open_page("/access", base=url)
        page.fill("[name=password]", "a long password")
        page.fill("[name=again]", "a long passwort")
        page.check("[name=noted]")
        page.click("#pwBtn")
        expect(page.locator("#pwErr")).to_have_text("The passwords are not the same.")
        page.fill("[name=again]", "a long password")
        page.uncheck("#pwForm [name=recovery]")
        page.click("#pwBtn")
        expect(page.locator("#lockBtn")).to_be_visible()
        assert call(url, "GET", "/api/sections")[0] == 401

        page.goto(url + "/connect")
        page.fill("#tokForm [name=name]", "backup job")
        page.locator("#tokForm [value=bank]").check()
        page.click("#tokForm button")
        token = page.locator("#tokNew .once").inner_text()
        assert call(url, "GET", "/api/secret?section=bank&key=pin", token=token) == (200, {"value": "1234"})

        page.goto(url + "/")
        page.click(".group__head:has-text('bank')")
        page.click("[aria-label='Appearance bank']")
        page.check("dialog [name=ask]")
        page.click("dialog [value=yes]")
        expect(page.locator(".group__count")).to_contain_text("asks first")
        for button, status in (("deny", 403), ("allow", 200)):
            answers = []
            tool = threading.Thread(target=lambda: answers.append(call(url, "GET", "/api/secret?section=bank&key=pin", token=token)))
            tool.start()
            expect(page.locator("dialog[data-question] h2")).to_have_text("backup job wants to read bank.pin")
            page.click(f"dialog[data-question] [value='{button}']")
            tool.join(10)
            assert answers[0][0] == status

        page.goto(url + "/access")
        expect(page.locator("#log")).to_contain_text("refused by you")
        assert "1234" not in page.content()
        page.click("#lockBtn")
        page.fill("dialog [name=password]", "wrong password")
        page.click("dialog [value=yes]")
        expect(page.locator("dialog .ds-error")).to_have_text("Wrong password.")
        assert call(url, "GET", "/api/secret?section=bank&key=pin", token=token)[0] == 423
        page.fill("dialog [name=password]", "a long password")
        page.click("dialog [value=yes]")
        expect(page.locator("#log")).to_contain_text("unlocked")
        page.click("#pwOff")
        page.fill("dialog [name=password]", "a long password")
        page.click("dialog [value=yes]")
        expect(page.locator("#pwState")).to_contain_text("not encrypted")
        page.goto(url + "/connect")
        expect(page.locator("#tokIntro")).to_contain_text("only with a master password")
        assert call(url, "GET", "/api/secret?section=bank&key=pin")[1] == {"value": "1234"}


def test_wide_screens_are_used_and_opening_moves_one_column_only(open_page, app):
    for name in ("github", "telegram", "proxmox", "ssh", "notion", "zebra"):
        put(app[0], name, "k", "v")
    page = open_page(viewport={"width": 2200, "height": 1000})
    expect(page.locator(".col")).to_have_count(4)
    box = page.locator("#sections").bounding_box()
    assert box["width"] > 1500
    places = "els => els.map(e => [Math.round(e.getBoundingClientRect().x), Math.round(e.getBoundingClientRect().y)])"
    before = page.locator(".group").evaluate_all(places)
    head = page.locator(".group__head", has_text="github")
    x = round(page.locator(".group", has=head).bounding_box()["x"])
    head.click()
    page.wait_for_timeout(400)
    after = page.locator(".group").evaluate_all(places)
    assert [b for b in before if b[0] != x] == [a for a in after if a[0] != x]
    assert head.evaluate("e => e === document.activeElement")
    head.click()
    expect(page.locator(".srow")).to_have_count(0)


def test_hidden_labels_stay_hidden_and_there_is_an_icon(open_page):
    page = open_page(viewport={"width": 2600, "height": 1000})
    for path in ("/", "/skills"):
        page.goto(page.url.split("/skills")[0].rstrip("/") + path)
        for label in page.locator(".sr-only").all():
            assert label.bounding_box()["width"] <= 1
        icon = page.locator("link[rel=icon]").get_attribute("href")
        assert page.request.get(page.url.split("/skills")[0].rstrip("/") + icon).headers["content-type"].startswith("image/svg")


def test_preferences_and_restore(open_page, tmp_path):
    with running_app(tmp_path) as (url, _):
        put(url, "shop", "key", "old value")
        put(url, "shop", "key", "new value")
        page = open_page("/access", base=url)
        expect(page.locator("#bakList")).to_contain_text("Different from now: shop.key")
        page.click("#bakList button")
        page.click("dialog [value=yes]")
        expect(page.locator("#log")).to_contain_text("restored")
        assert call(url, "GET", "/api/secret?section=shop&key=key")[1] == {"value": "old value"}
        page.select_option("[name=hide_seconds]", "15")
        page.select_option("[name=allow_minutes]", "60")
        expect(page.locator("#toast")).to_have_text("Saved")
        page.clock.install()
        page.goto(url + "/")
        page.click(".group__head")
        page.click("[aria-label='Show shop.key']")
        expect(page.locator(".val")).to_have_text("old value")
        page.clock.run_for(16000)
        expect(page.locator(".val")).to_have_text("•" * 8)


@pytest.mark.parametrize("path", ["/", "/skills"])
def test_closed_panels_are_as_wide_as_their_text(open_page, path):
    page = open_page(path, viewport={"width": 1500, "height": 1000})
    page.wait_for_selector("#addBox")
    page.evaluate("document.querySelectorAll('.add-box').forEach(e => { e.open = false; })")
    for box in page.locator(".add-box").all():
        assert box.bounding_box()["width"] < box.locator("summary span").bounding_box()["width"] + 80
        box.locator("summary").click()
        assert 400 < box.bounding_box()["width"] <= 640


def test_the_look_of_a_section_follows_from_its_name(open_page):
    page = open_page()

    def look(name, own=None, brands=()):
        return page.evaluate("([name, own, brands]) => looks.of(name, own, new Set(brands))", [name, own or {}, list(brands)])

    assert look("Telegram bot") == {"category": "messaging", "categoryHue": "purple", "hue": "purple", "icon": "send"}
    assert look("Proxmox", brands=["proxmox"]) == {"category": "homelab", "categoryHue": "green", "hue": "green", "brand": "proxmox"}
    assert look("home assistant") == look("Home_Assistant") == look("homeassistant") == {
        "category": "homelab", "categoryHue": "green", "hue": "green", "icon": "home"}
    assert look("zebra") == {"category": "other", "categoryHue": "teal", "hue": "teal", "letter": "Z"}
    assert look("\U0001d400lpha")["letter"] == "\U0001d400"  # one character, though two units in JavaScript
    own = look("Proxmox", {"category": "Work", "hue": "pink", "icon": "star"}, ["proxmox"])
    assert (own["category"], own["hue"], own["icon"]) == ("Work", "pink", "star") and "brand" not in own
    assert look("a", {"category": "Work"})["categoryHue"] == look("b", {"category": "Work"})["categoryHue"]
    assert page.evaluate("looks.order(['other', 'Work', 'keys', 'Alpha', 'messaging'])") == ["messaging", "keys", "other", "Alpha", "Work"]


def test_refusals_are_shown_in_the_language_of_the_page(open_page):
    page = open_page("/skills", locale="de-DE")
    page.click("#addBox summary")
    page.fill("#link", "https://example.com/not-a-repository")
    page.click("#linkBtn")
    expect(page.locator("#addMsg")).to_contain_text("Verwenden Sie einen Link")
    page.set_input_files("#skillFile", {"name": "x.zip", "mimeType": "application/zip", "buffer": b"not an archive"})
    expect(page.locator("#addMsg")).to_contain_text("Das Archiv ist nicht verwendbar")


def test_an_upload_with_the_same_name_asks_before_it_replaces(open_page):
    page = open_page("/skills")

    def upload(text):
        skill = f"---\nname: twice\ndescription: {text}\n---\nHello.\n"
        page.set_input_files("#skillFile", {"name": "twice.md", "mimeType": "text/markdown", "buffer": skill.encode()})

    about = page.locator(".skill", has=page.locator(".id:text-is('twice')")).locator(".desc")
    page.click("#addBox summary")
    upload("first")
    expect(about).to_have_text("first")
    upload("second")
    expect(page.locator("dialog")).to_contain_text("twice.md")
    page.click("dialog [value=no]")
    expect(page.locator("#skillFile")).to_be_enabled()
    expect(about).to_have_text("first")
    upload("second")
    page.click("dialog [value=yes]")
    expect(about).to_have_text("second")


def test_a_deleted_section_that_comes_back_starts_closed(open_page, app):
    put(app[0], "returning", "k", "v")
    page = open_page()
    page.click(".group__head:has-text('returning')")
    page.click("[aria-label='Delete section returning']")
    page.click("dialog [value=yes]")
    expect(page.locator(".group__head:has-text('returning')")).to_have_count(0)
    put(app[0], "returning", "k", "v")
    page.reload()
    expect(page.locator(".group__head:has-text('returning')")).to_have_attribute("aria-expanded", "false")


def test_controls_are_named_and_large_enough_for_a_finger(open_page, app):
    put(app[0], "touch", "k", "v")
    page = open_page("/", viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    add, first = page.locator("#addBox").bounding_box(), page.locator(".group").first.bounding_box()
    assert add["y"] < first["y"]  # adding comes before a list that may be long
    page.click(".group__head:has-text('touch')")
    sizes = page.locator(".srow .acts button").evaluate_all("all => all.map(b => [b.offsetWidth, b.offsetHeight])")
    assert len(sizes) >= 5 and min(min(s) for s in sizes) >= 44
    page.goto(app[0] + "/skills")
    box = page.get_by_role("checkbox", name="good", exact=True)
    expect(box).to_have_count(1)
    page.locator(".skill .id", has_text="good").click()
    expect(box).to_be_checked()
    assert min(page.locator(".filters select").evaluate_all("all => all.map(s => s.offsetHeight)")) >= 44


def test_a_password_can_be_shown_while_typing(open_page):
    page = open_page("/access")
    page.fill("#pwForm [name=password]", "typed blind")
    page.check("#pwForm [name=show]")
    assert page.locator("#pwForm input[type=text]").count() == 3
    page.uncheck("#pwForm [name=show]")
    assert page.locator("#pwForm input[type=password]").count() == 3


def test_every_page_has_the_same_menu():
    menus = set()
    for page in sorted((ROOT / "local_agent_hub" / "static").glob("*.html")):
        text = page.read_text(encoding="utf-8")
        assert text.count('aria-current="page"') == 1, page.name
        links = re.findall(r'<a class="ds-nav.*?</a>', text.replace(' aria-current="page"', "").replace('<span class="ds-nav__count" id="navCount"></span>', ""))
        menus.add(tuple(links))
    assert len(menus) == 1 and len(menus.pop()) == 5


def protect(page, url, recovery=True):
    page.goto(url + "/access")
    page.fill("[name=password]", "a long password")
    page.fill("[name=again]", "a long password")
    page.check("[name=noted]")
    page.set_checked("#pwForm [name=recovery]", recovery)
    page.click("#pwBtn")


def test_the_recovery_key_is_shown_printed_and_used(open_page, tmp_path):
    with running_app(tmp_path) as (url, _):
        put(url, "bank", "pin", "1234")
        page = open_page("/access", base=url)
        protect(page, url)
        code = page.locator(".recovery").inner_text()
        assert re.fullmatch("([A-Z2-7]{4}-){7}[A-Z2-7]{4}", code)
        expect(page.locator("dialog [value=close]")).to_be_disabled()
        page.keyboard.press("Escape")
        expect(page.locator(".recovery")).to_be_visible()  # it cannot be shown again, so it does not close by accident
        page.evaluate("document.documentElement.dataset.theme = 'dark'")
        page.emulate_media(media="print")
        ink = page.locator(".recovery").evaluate("e => [getComputedStyle(e).color, getComputedStyle(e).backgroundColor]")
        assert ink == ["rgb(0, 0, 0)", "rgb(255, 255, 255)"]  # readable on paper
        expect(page.locator(".recovery")).to_be_visible()
        expect(page.locator("#log")).to_be_hidden()
        expect(page.locator("dialog [value=print]")).to_be_hidden()
        page.emulate_media(media="screen")
        page.check("dialog [name=kept]")
        page.click("dialog [value=close]")
        expect(page.locator("#recState")).to_have_text("You have a recovery key.")

        page.click("#lockBtn")
        page.click("dialog [value=forgot]")
        page.click("dialog [value=no]")  # back to the password
        page.click("dialog [value=forgot]")
        page.fill("dialog [name=recovery]", "AAAA-BBBB")
        page.fill("dialog [name=password]", "a new password")
        page.fill("dialog [name=again]", "a new passwort")
        page.click("dialog [value=yes]")
        expect(page.locator("dialog .ds-error")).to_have_text("The passwords are not the same.")
        page.fill("dialog [name=again]", "a new password")
        page.click("dialog [value=yes]")
        expect(page.locator("dialog .ds-error")).to_have_text("Wrong recovery key.")
        page.fill("dialog [name=recovery]", code.lower().replace("-", " "))
        page.click("dialog [value=yes]")
        assert page.locator(".recovery").inner_text() != code
        page.check("dialog [name=kept]")
        page.click("dialog [value=close]")
        expect(page.locator("#log")).to_contain_text("opened with the recovery key")
        assert call(url, "POST", "/api/unlock", {"password": "a long password"})[0] == 403
        assert call(url, "POST", "/api/unlock", {"password": "a new password"})[0] == 200


def test_the_examples_work(open_page, tmp_path):
    """Runs what the page tells people to copy, for a name that needs quoting."""
    with running_app(tmp_path) as (url, _):
        put(url, "it's $HOME", "my key", "right value")
        page = open_page("/connect", base=url)

        def example(way):
            page.select_option("#exWith", way)
            return page.locator("#exCode").inner_text()

        def run(command, text=None, **more):
            env = {**os.environ, "SECRETS_URL": url, **more}
            return subprocess.run(command, input=text, env=env, cwd=ROOT, capture_output=True, text=True, timeout=30).stdout

        script = tmp_path / "bin"
        script.mkdir()
        (script / "secret").write_text(f'#!/bin/sh\nexec "{sys.executable}" -m local_agent_hub.cli "$@"\n')
        (script / "secret").chmod(0o755)
        path = f"{script}:{os.environ['PATH']}"

        def check(token):
            assert run(["sh"], example("curl"), SECRETS_TOKEN=token).count("right value") == 2
            shown = example("secret").replace("./my-script.sh", "sh -c 'printf %s \"$IT_S__HOME_MY_KEY\" | wc -c'")
            assert run(["sh"], shown, SECRETS_TOKEN=token, PATH=path).split() == ["11", "11"]
            assert run([sys.executable, "-c", example("Python") + "\nprint(value)"], SECRETS_TOKEN=token) == "right value\n"
            node = shutil.which("node") or os.environ.get("NODE_PATH_FOR_TESTS")
            if node:
                assert run([node, "--input-type=module", "-e", example("JavaScript") + "\nconsole.log(value)"], SECRETS_TOKEN=token) == "right value\n"
            assert "right value" in run(["sh"], example("n8n").replace("swt_...", token))

        expect(page.locator("#apiState")).to_contain_text("no master password")
        assert "SECRETS_TOKEN" not in example("curl")
        check("")
        protect(page, url, recovery=False)
        expect(page.locator("#lockBtn")).to_be_visible()
        page.goto(url + "/connect")
        expect(page.locator("#apiState")).to_contain_text("encrypted")
        page.fill("#tokForm [name=name]", "job")
        page.locator("#tokSections input").nth(1).check()
        page.select_option("#tokForm [name=days]", "30")
        page.check("#tokForm [name=write]")
        page.click("#tokForm button")
        check(page.locator("#tokNew .once").inner_text())
        page.reload()
        for text in ("reads and saves", "valid until", "Last used"):
            expect(page.locator("#tokList")).to_contain_text(text)
        assert "Authorization: Bearer" in page.locator("#agText").inner_text()


def test_the_skills_page_is_optional(open_page, tmp_path):
    with running_app(tmp_path) as (url, folder):
        (folder / "data" / "sources.json").write_text('{"sources": []}')
        page = open_page("/access", base=url)
        expect(page.locator("#log")).to_contain_text("Nothing")
        expect(page.locator(".nav-skills")).to_be_visible()
        page.uncheck("[name=skills]")
        expect(page.locator(".nav-skills")).to_be_hidden()
        page.goto(url + "/")
        expect(page.locator(".nav-skills")).to_be_hidden()  # from the first moment, so it does not blink
        page.goto(url + "/access")
        page.check("[name=skills]")
        expect(page.locator(".nav-skills")).to_be_visible()
        page.route("**/api/meta", lambda route: (time.sleep(0.5), route.continue_()))
        page.goto(url + "/access")
        expect(page.locator("[name=skills]")).to_be_disabled()  # until the page knows whether it is on
        expect(page.locator("[name=skills]")).to_be_checked()
        page.uncheck("[name=skills]")
        expect(page.locator(".nav-skills")).to_be_hidden()


def test_unusual_use_and_ending_tokens_are_shown_on_the_first_page(open_page):
    page = open_page()
    soon = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
    status = {"version": "x", "protected": True, "locked": False, "session": True, "recovery": False, "plain_copies": []}
    tokens = [{"name": "robot <b>", "unusual": True, "expires": soon}, {"name": "quiet", "unusual": False, "expires": None}]
    page.route("**/api/status", lambda route: route.fulfill(json=status))
    page.route("**/api/tokens", lambda route: route.fulfill(json=tokens))
    page.reload()
    expect(page.locator("#unusual")).to_contain_text("Unusually many requests today: robot <b>")
    expect(page.locator("#expiring")).to_contain_text("Token robot <b>: valid until")


@pytest.mark.parametrize("password", [False, True])
def test_cards_in_a_row_start_and_end_at_the_same_line(open_page, tmp_path, password):
    with running_app(tmp_path) as (url, _):
        for section in ("github", "smtp", "proxmox", "openai"):
            put(url, section, "token", "x")
        page = open_page("/access", base=url, viewport={"width": 1440, "height": 900})
        if password:
            for name in ("password", "again"):
                page.fill(f"#pwForm [name={name}]", "a long password")
            page.check("#pwForm [name=noted]")
            page.uncheck("#pwForm [name=recovery]")
            page.click("#pwBtn")
            expect(page.locator("#pwOff")).to_be_visible()
        for path, ready in {"/connect": "#agText:not(:empty)", "/access": "#log table", "/about": "#version:not(:empty)"}.items():
            page.goto(url + path)
            page.wait_for_selector(ready)
            for width in (1440, 2000):
                page.set_viewport_size({"width": width, "height": 900})
                boxes = page.evaluate("[...document.querySelectorAll('.parts > *')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); })")
                rows = {}
                for left, top, right, bottom in boxes:
                    rows.setdefault(top, []).append((left, right, bottom))
                edges = {(min(c[0] for c in row), max(c[1] for c in row)) for row in rows.values()}
                assert len(edges) == 1, (path, width, boxes)  # every row is full
                assert all(len({c[2] for c in row}) == 1 and len(row) <= 2 for row in rows.values()), (path, width, boxes)


def test_the_page_does_not_call_a_network_address_local(open_page, app):
    page = open_page("/connect")
    expect(page.locator("#addrLocal")).to_be_visible()
    page.evaluate("showAddress('http://192.0.2.1:3010')")
    expect(page.locator("#addrLocal")).to_be_hidden()


def test_try_it_reads_the_secret_and_does_not_show_it(open_page, tmp_path):
    with running_app(tmp_path) as (url, _):
        put(url, "shop", "token", "Zauberwort")
        page = open_page("/connect", base=url)
        page.click("#exTry")
        expect(page.locator("#exResult")).to_have_text("It works Characters: 10. The value stays hidden.")
        assert "Zauberwort" not in page.content()
        page.select_option("#exWith", "Python")
        expect(page.locator("#exResult")).to_be_empty()  # it belonged to the earlier choice
        call(url, "DELETE", "/api/secret?section=shop&key=token")
        page.click("#exTry")
        expect(page.locator("#exResult")).to_contain_text("Could not read the value")
        page.reload()
        expect(page.locator("#apiState")).to_contain_text("no master password")
        expect(page.locator("#exTry")).to_be_disabled()


def test_the_check_says_what_is_missing(open_page, tmp_path):
    def states(page):
        expect(page.locator("#checks li")).to_have_count(4)
        return [c.split("--")[1] for c in page.locator("#checks li").evaluate_all("all => all.map(e => e.className)")]

    def in_days(n):
        return (datetime.date.today() + datetime.timedelta(days=n)).isoformat()

    with running_app(tmp_path) as (url, _):
        put(url, "shop", "token", "x")
        page = open_page("/access", base=url)
        assert states(page) == ["bad", "warn", "warn", "ok"]
        call(url, "PUT", "/api/meta/key", {"section": "shop", "key": "token", "expires": in_days(3)})
        page.reload()
        assert states(page) == ["bad", "warn", "warn", "warn"]
        expect(page.locator("#checks")).to_contain_text("Ended or ending soon: shop.token")
        call(url, "PUT", "/api/meta/key", {"section": "shop", "key": "token", "expires": in_days(-1)})
        expect(page.locator("#bakInfo")).to_contain_text("Last downloadNever")
        page.click("#bakGet")
        with page.expect_download():
            page.click("dialog [value=yes]")
        expect(page.locator("#checks li").nth(2)).to_have_class("check check--ok")
        assert states(page) == ["bad", "warn", "ok", "bad"]
        expect(page.locator("#bakInfo")).not_to_contain_text("Never")
        call(url, "PUT", "/api/meta/key", {"section": "shop", "key": "token", "expires": None})
        protect(page, url)
        page.check("dialog [name=kept]")
        page.click("dialog [value=close]")
        expect(page.locator("#pwOff")).to_be_visible()
        assert states(page) == ["ok", "ok", "ok", "ok"]


def test_an_old_copy_needs_a_new_one(open_page, tmp_path):
    long_ago = (datetime.datetime.now().astimezone() - datetime.timedelta(days=31)).isoformat()
    with running_app(tmp_path) as (url, _):
        page = open_page("/about", base=url)
        page.route("**/api/storage", lambda route: route.fulfill(json={**route.fetch().json(), "downloaded": long_ago}))
        page.goto(url + "/access")
        expect(page.locator("#checks li").nth(2)).to_have_class("check check--warn")
        expect(page.locator("#checks li").nth(2)).to_contain_text("Time for a new one")


def test_activity_can_be_filtered(open_page, tmp_path):
    with running_app(tmp_path) as (url, _):
        for section in ("shop", "bank"):
            put(url, section, "token", "x")
        page = open_page("/", base=url)
        page.evaluate("fetch('/api/secret?section=shop&key=token').then(r => r.text())")
        page.goto(url + "/access")
        rows = page.locator("#log tr")
        expect(rows).to_have_count(3)
        page.fill("#logRef", " SHOP ")
        expect(rows).to_have_count(2)
        page.select_option("#logWho", label="you, in the browser")
        expect(rows).to_have_count(1)
        page.select_option("#prefForm [name=remind_days]", "30")  # reads the log again
        expect(page.locator("#toast")).to_have_text("Saved")
        page.wait_for_load_state("networkidle")
        expect(rows).to_have_count(1)
        page.fill("#logRef", "nothing like this")
        expect(page.locator("#log")).to_have_text("No match")


def test_the_use_of_a_token_is_drawn_day_by_day(open_page, tmp_path):
    with running_app(tmp_path) as (url, _):
        page = open_page("/access", base=url)
        protect(page, url, recovery=False)
        expect(page.locator("#pwOff")).to_be_visible()
        made = {"id": "0" * 12, "sections": ["*"], "created": "2026-01-01", "expires": None, "write": False, "unusual": False}
        tokens = [{**made, "name": "busy", "last_used": "2026-01-01T10:00:00", "days": [0] * 11 + [5, 0, 10]},
                  {**made, "name": "idle", "last_used": None, "days": [0] * 14}]
        page.route("**/api/tokens", lambda route: route.fulfill(json=tokens))
        page.goto(url + "/connect")
        chart = page.locator("#tokList svg.use")
        expect(chart).to_have_count(1)
        assert chart.locator("path").count() == 2 and chart.locator("title").count() == 14
        assert chart.get_attribute("aria-label").startswith("Requests in 14 days: 15, on the busiest day: 10")
        heights = chart.locator("path").evaluate_all("all => all.map(e => e.getBBox().height)")
        assert heights == [14, 28]
        expect(page.locator("#tokList .token").first).to_contain_text("Requests in 14 days: 15")


NOTE = """---
name: x
---
# About me
<!-- a note
for the tool -->

Text with **bold**, `code` and a [link](https://example.org/a).
<img src=x onerror=alert(1)> [bad](javascript:alert(1))

- one
  - inside
- two

| A | B |
|---|---|
| 1 | 2 |

```
# not a heading
```
"""


def test_my_files_are_shown_as_pages_and_never_run(open_page, tmp_path):
    (tmp_path / "me").mkdir()
    (tmp_path / "me" / "about.md").write_text(NOTE)
    (tmp_path / "me" / "tone.md").write_text("Short.")
    with running_app(tmp_path / "app", AGENT_FILES=f"Me={tmp_path / 'me'}") as (url, _):
        page = open_page("/skills", base=url)
        page.click("#viewFiles")
        text = page.locator(".md")
        expect(text.locator("h3")).to_have_text("About me")
        assert text.locator("strong, code, ul ul li, td").all_text_contents() == ["bold", "code", "inside", "1", "2"]
        assert text.locator("a").evaluate_all("list => list.map(a => a.href)") == ["https://example.org/a"]
        assert text.locator("img").count() == 0
        expect(text).to_contain_text("<img src=x")
        expect(text).not_to_contain_text("for the tool")
        for hidden in ("#list", "#dest", "#import", "#search"):
            expect(page.locator(hidden)).to_be_hidden()
        page.click(".files__item:has-text('tone.md')")
        expect(text).to_have_text("Short.")
        page.reload()
        expect(page.locator(".files__item")).to_have_count(2)  # the view is remembered
        page.set_viewport_size({"width": 360, "height": 740})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click("#viewList")
        expect(page.locator("#list")).to_be_visible()
        expect(page.locator("#files")).to_be_hidden()


def test_a_text_is_edited_and_nothing_is_lost(open_page, tmp_path):
    (tmp_path / "me").mkdir()
    about = tmp_path / "me" / "about.md"
    about.write_text("# Me\n\n<b>one</b>\n")
    with running_app(tmp_path / "app", AGENT_FILES=f"Me={tmp_path / 'me'}") as (url, _):
        page = open_page("/skills", base=url)
        page.click("#viewFiles")
        page.click(".files__about button:has-text('Edit')")
        field = page.locator(".files__field")
        expect(field).to_have_value("# Me\n\n<b>one</b>\n")
        field.fill("mine")
        # looking at the list and coming back keeps what was typed
        page.click("#viewMap")
        page.click("#viewFiles")
        expect(field).to_have_value("mine")
        # an agent wrote to the file in the meantime
        about.write_text("theirs")
        page.click(".files__about button:has-text('Save')")
        expect(page.locator("#toast")).to_contain_text("changed in the meantime")
        expect(field).to_have_value("mine")
        assert about.read_text() == "theirs"
        page.set_viewport_size({"width": 360, "height": 740})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_a_file_is_renamed_and_an_earlier_text_comes_back(open_page, tmp_path):
    me = tmp_path / "me"
    me.mkdir()
    (me / "a.md").write_text("one")
    (me / "b.md").write_text("other")
    with running_app(tmp_path / "app", AGENT_FILES=f"Me={me}") as (url, _):
        page = open_page("/skills", base=url)
        page.click("#viewFiles")
        field, pick = page.locator(".files__field"), page.locator(".files__earlier")

        def act(name):
            page.click(f".files__about button:has-text('{name}')")

        for text in ("two", "three"):
            act("Edit")
            field.fill(text)
            act("Save")
            expect(page.locator(".md")).to_have_text(text)
        act("Rename")
        page.fill("dialog [name=file]", "b.md")
        page.click("dialog [value=yes]")
        expect(page.locator("dialog [role=alert]")).to_contain_text("already exists")
        page.fill("dialog [name=file]", "c")
        page.click("dialog [value=yes]")
        expect(page.locator(".files__path")).to_contain_text("c.md")
        act("Edit")
        field.fill("typed")
        page.set_viewport_size({"width": 360, "height": 740})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        expect(pick.locator("option")).to_have_count(3)
        expect(pick.locator("option:checked")).to_have_text("Earlier texts (2)")
        pick.select_option(index=2)
        expect(field).to_have_value("one")
        pick.select_option(index=0)
        expect(field).to_have_value("typed")  # looking at an earlier text loses nothing
        pick.select_option(index=2)
        assert (me / "c.md").read_text() == "three"
        act("Save")
        expect(page.locator(".md")).to_have_text("one")
        assert (me / "c.md").read_text() == "one" and not (me / "a.md").exists()


def test_the_last_file_is_deleted_and_comes_back(open_page, tmp_path):
    (tmp_path / "me").mkdir()
    about = tmp_path / "me" / "about.md"
    about.write_text("# Me")
    with running_app(tmp_path / "app", AGENT_FILES=f"Me={tmp_path / 'me'}") as (url, _):
        page = open_page("/skills", base=url)
        page.click("#viewFiles")
        delete = page.locator(".files__about button:has-text('Delete')")
        delete.click()
        page.click("dialog [value=no]")
        assert about.exists()
        delete.click()
        page.click("dialog [value=yes]")
        expect(page.locator("#files")).to_contain_text("No files found")
        assert not about.exists()
        page.set_viewport_size({"width": 360, "height": 740})
        page.reload()  # the way back is still there later
        page.click(".files__trash summary")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click(".files__trash button")
        expect(page.locator(".md")).to_contain_text("Me")
        assert about.read_text() == "# Me"


def test_a_written_skill_is_a_valid_one(open_page, tmp_path):
    with running_app(tmp_path / "app") as (url, _):
        page = open_page("/skills", base=url)
        page.click("#newSkill")
        page.fill("dialog [name=skill]", "my-notes")
        page.fill("dialog [name=about]", 'Notes: "short" # and\nclear')
        page.fill("dialog [name=steps]", "Write them.")
        page.click("dialog [value=yes]")
        expect(page.locator("#msg")).to_contain_text("my-notes is in the list")
        made = next((tmp_path / "app").rglob("sources/my-notes/SKILL.md")).read_text()
        assert made == '---\nname: my-notes\ndescription: >-\n  Notes: "short" # and clear\n---\n\nWrite them.\n'
        page.click("#newSkill")  # the same name again: the text stays, nothing is replaced
        page.fill("dialog [name=skill]", "my-notes")
        page.fill("dialog [name=about]", "x")
        page.fill("dialog [name=steps]", "Other.")
        page.click("dialog [value=yes]")
        expect(page.locator("dialog .ds-error")).to_contain_text("already added")
        expect(page.locator("dialog [name=steps]")).to_have_value("Other.")


def test_a_long_source_name_fits_on_a_phone(open_page, tmp_path):
    with running_app(tmp_path / "app") as (url, _):
        page = open_page("/skills", base=url)
        page.click("#newSkill")
        page.fill("dialog [name=skill]", "knowledge-work-plugins-for-data-skills-to-validate-data-well")
        page.fill("dialog [name=about]", "x")
        page.fill("dialog [name=steps]", "y")
        page.click("dialog [value=yes]")
        expect(page.locator(".skill.selected .pill").first).to_contain_text("knowledge-work")
        page.set_viewport_size({"width": 360, "height": 740})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
