import pytest

SECRET = {"section": "demo", "key": "k", "value": "FAKE"}


def test_secret_life_cycle(client):
    assert client.post("/api/secret", json=SECRET).status_code == 200
    assert client.get("/api/sections").json() == {"demo": ["k"]}
    assert client.get("/api/secret", params={"section": "demo", "key": "k"}).json() == {"value": "FAKE"}
    assert client.delete("/api/secret", params={"section": "demo", "key": "k"}).status_code == 200
    assert client.get("/api/sections").json() == {}
    assert client.get("/api/secret", params={"section": "demo", "key": "k"}).status_code == 404


def test_delete_section(client):
    client.post("/api/secret", json=SECRET)
    client.delete("/api/section", params={"section": "demo"})
    assert client.get("/api/sections").json() == {}


@pytest.mark.parametrize("change", [{"section": "a.b"}, {"section": " "}, {"key": "a:b"}, {"key": "#a"}, {"value": "\ud800"}])
def test_invalid_input_is_refused(client, change):
    import json

    body = json.dumps({**SECRET, **change})
    assert client.post("/api/secret", content=body, headers={"Content-Type": "application/json"}).status_code in (400, 422)
    assert client.get("/api/sections").json() == {}


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8766", "127.0.0.1.evil.example", "", "192.168.1.5:8766"])
def test_foreign_host_cannot_read(client, host):
    client.post("/api/secret", json=SECRET)
    res = client.get("/api/secret", params={"section": "demo", "key": "k"}, headers={"Host": host})
    assert res.status_code == 403 and "FAKE" not in res.text


@pytest.mark.parametrize("host", ["127.0.0.1:8766", "localhost:8766", "LOCALHOST", "[::1]:8766"])
def test_local_hosts_are_accepted(client, host):
    assert client.get("/api/sections", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize("headers", [
    {"Origin": "http://evil.example"},
    {"Origin": "null"},
    {"Origin": "http://127.0.0.1:3000"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
])
def test_other_websites_cannot_write_or_delete(client, headers):
    client.post("/api/secret", json=SECRET)
    body = '{"section":"demo","key":"k","value":"OVERWRITTEN"}'
    assert client.post("/api/secret", content=body, headers=headers).status_code == 403
    assert client.delete("/api/section", params={"section": "demo"}, headers=headers).status_code == 403
    assert client.post("/api/skills/refresh", headers=headers).status_code == 403
    assert client.get("/api/secret", params={"section": "demo", "key": "k"}).json() == {"value": "FAKE"}


def test_the_own_page_can_write(client):
    headers = {"Origin": "http://127.0.0.1:8766", "Sec-Fetch-Site": "same-origin"}
    assert client.post("/api/secret", json=SECRET, headers=headers).status_code == 200


def test_a_link_from_another_site_can_open_the_page(client):
    assert client.get("/", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200


def test_security_headers(client):
    page = client.get("/")
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert page.headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/sections").headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", ["/", "/skills"])
def test_pages_have_no_inline_scripts_or_outside_requests(client, path):
    import re

    html = client.get(path).text
    assert not re.search(r"<script(?![^>]*\bsrc=)", html)
    assert not re.search(r"""<(?!a )[^>]*(?:src|href)=["'](?:https?:)?//""", html)
