"""Saved values must not reach a chat: which values are watched, and how they are found."""

import base64
import json
import urllib.parse

import pytest

from local_agent_hub import leaks

TOKEN = "ghp_4fK29xQmZ81LpT/w+7"


def shield(**secrets):
    return leaks.Shield({"shop": secrets})


def test_the_name_takes_the_place_of_the_value():
    text, found = shield(token=TOKEN).hide(f"token={TOKEN}; again {TOKEN}")
    assert text == "token=[hidden: shop.token]; again [hidden: shop.token]" and found == ["shop.token"]


@pytest.mark.parametrize("form", [
    lambda v: json.dumps(v)[1:-1], lambda v: urllib.parse.quote(v, safe=""), urllib.parse.quote_plus,
    lambda v: v.encode().hex(), lambda v: base64.b64encode(v.encode()).decode(), lambda v: base64.urlsafe_b64encode(v.encode()).decode(),
])
def test_common_encodings_are_found(form):
    value = 'a/b+c "quoted" ä-12345'
    text, found = shield(token=value).hide("x " + form(value) + " y")
    assert found == ["shop.token"] and form(value).rstrip("=")[:-2] not in text


@pytest.mark.parametrize("before", ["", "u", "me", "x-access-token:", "user:"])
@pytest.mark.parametrize("after", ["", "\n", "ab"])
def test_a_value_inside_a_longer_base64_text(before, after):
    encoded = base64.b64encode((before + TOKEN + after).encode()).decode()
    assert shield(token=TOKEN).hide(encoded)[1] == ["shop.token"]


def test_the_longer_of_two_values_wins():
    text, _ = shield(token=TOKEN, long_token=TOKEN + "-more-1").hide(TOKEN + "-more-1")
    assert text == "[hidden: shop.long_token]"


def test_a_key_file_is_hidden_line_by_line_but_not_its_first_line():
    line = "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQ"
    key = f"-----BEGIN OPENSSH PRIVATE KEY-----\n{line}\n-----END OPENSSH PRIVATE KEY-----\n"
    text, found = shield(key=key).hide(f"-----BEGIN OPENSSH PRIVATE KEY-----\n  {line}")
    assert text == "-----BEGIN OPENSSH PRIVATE KEY-----\n  [hidden: shop.key]" and found == ["shop.key"]


def test_the_codes_of_a_list_are_watched():
    assert shield(recovery_codes="abcd-1234\nefgh-5678").hide("try efgh-5678")[1] == ["shop.recovery_codes"]


LONG = "eyJhbGciOiJSUzI1NiIsImtpZCI6"


@pytest.mark.parametrize("text", [
    f"[Interface]\nPrivateKey = {LONG}\nAddress = 10.0.0.2/24", f"apiVersion: v1\nusers:\n  - token: {LONG}\n", f"{LONG}xx\nAPI_TOKEN={LONG}",
    f'{{\n  "type": "service_account",\n  "private_key": "-----BEGIN PRIVATE KEY-----\\n{LONG}\\n-----END PRIVATE KEY-----"\n}}',
    f'{{"auth_uri": "https://accounts.example.com/o/oauth2/auth", "private_key": "-----BEGIN PRIVATE KEY-----\\n{LONG}\\n-----END"}}',
])
def test_the_secret_part_of_a_config_file_is_watched_and_the_rest_is_not(text):
    guard = shield(config=text)
    assert guard.hide(f"x {LONG} y")[0] == "x [hidden: shop.config] y"
    for word in ("[Interface]", "apiVersion: v1", "service_account", "https://accounts.example.com/o/oauth2/auth"):
        assert guard.hide(word)[1] == []


@pytest.mark.parametrize("address,part", [
    (f"https://{TOKEN.replace('/', '_')}@git.example/a/b.git", TOKEN.replace("/", "_")), ("https://x.example/hook?token=abcd1234", "abcd1234"),
    ("https://x.example/a#access_token=abcd1234", "abcd1234"), ("postgres://app:s3cret-pass@db/shop", "s3cret-pass"),
])
def test_the_secret_part_of_an_address_is_found_alone(address, part):
    guard = shield(url=address)
    assert guard.hide(f"see {part}")[1] == ["shop.url"] and guard.hide(f"see {address}")[0] == "see [hidden: shop.url]"


@pytest.mark.parametrize("key,value", [
    ("database", "postgres"), ("engine", "postgresql"), ("model", "claude-opus-9"), ("environment", "production"), ("provider", "keycloak"),
    ("profile", "personal"), ("timezone", "Europe/Warsaw"), ("encryption", "starttls"), ("something", "a-few-lowercase-words"),
])
def test_ordinary_words_are_not_watched(key, value):
    assert shield(**{key: value}).watched == []


@pytest.mark.parametrize("form", ["Zq7!mv\\u0026Lk2\\u003cx/p", "Zq7!mv&Lk2<x\\/p", "Zq7!mv%26Lk2%3Cx%2Fp", "Zq7%21mv%26Lk2%3Cx/p", "Zq7!mv&amp;Lk2&lt;x/p",
                                  "Zq7!mv&Lk2<x/p".encode().hex().upper()])
def test_encodings_of_other_languages(form):
    assert shield(password="Zq7!mv&Lk2<x/p").hide(form)[0] == "[hidden: shop.password]"


@pytest.mark.parametrize("key,value", [
    ("password", "short"), ("user", "alexander.shop"), ("url", "http://192.168.0.5:8123"), ("email", "alex@example.com"),
    ("chat_id", "123456789012"), ("anything", "https://example.com/path"), ("anything", "/home/alex/config"), ("contact", "alex@example.com"),
    ("password", "shop"), ("password", "        "), ("password", "Webserver"),
])
def test_values_that_are_no_secret_or_too_common_are_left_out(key, value):
    guard = leaks.Shield({"shop": {key: value}, "webserver": {"token": TOKEN}})
    assert f"shop.{key}" in guard.skipped and guard.hide(f"see {value}")[1] == []


@pytest.mark.parametrize("key,value", [
    ("url", "postgres://app:s3cret-pass@db/shop"), ("url", "https://hooks.example.com/services/T0AB12/B0CD34/x8Kq29LmPz71QwErTy55"),
    ("password", "alex@example.com"), ("api", "sk-123456789"), ("password", "letters-only"), ("password_host", "S3cretPass99"),
])
def test_what_can_open_something_is_watched(key, value):
    assert shield(**{key: value}).hide(value)[1] == [f"shop.{key}"]


def test_the_name_of_the_section_counts_too():
    assert leaks.Shield({"wifi_pass": {"home": "4829105573"}}).watched == ["wifi_pass.home"]


def test_the_api_hides_and_logs_once_without_values(client):
    client.post("/api/secret", json={"section": "shop", "key": "token", "value": TOKEN})
    for _ in range(2):
        answer = client.post("/api/hide", json={"texts": ["nothing", f"a {TOKEN}"]})
        assert answer.json() == {"texts": ["nothing", "a [hidden: shop.token]"], "found": ["shop.token"]}
    events = [e for e in client.get("/api/log").json() if e["what"] == "hidden"]
    assert [e["ref"] for e in events] == ["shop.token"]
    client.post("/api/secret", json={"section": "shop", "key": "token", "value": "a-new-value-77"})
    assert client.post("/api/hide", json={"texts": ["a-new-value-77"]}).json()["found"] == ["shop.token"]


def test_a_token_hides_only_the_sections_it_may_read(client):
    for section, value in (("shop", TOKEN), ("bank", "bank-value-12345")):
        client.post("/api/secret", json={"section": section, "key": "token", "value": value})
    client.post("/api/protection", json={"password": "a long password"})
    made = client.post("/api/tokens", json={"name": "job", "sections": ["shop"]}).json()["token"]
    client.cookies.clear()
    assert client.post("/api/hide", json={"texts": ["x"]}).status_code == 401
    head = {"Authorization": f"Bearer {made}"}
    answer = client.post("/api/hide", json={"texts": [TOKEN, "bank-value-12345"]}, headers=head).json()
    assert answer["texts"] == ["[hidden: shop.token]", "bank-value-12345"]
    assert client.get("/api/guard", headers=head).json()["watched"] == ["shop.token"]
    assert client.put("/api/guard", json={"on": True}, headers=head).status_code == 403
