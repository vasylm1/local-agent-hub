"""What a person wants to do after the first time: rename, bring one secret back, change a token, use a downloaded copy."""

import base64

import pytest
from test_protection import PASSWORD, protected, put, read, tool  # noqa: F401
from test_tokens import day, headers, listed, new

from local_agent_hub import state

RENAME, RENAME_SECTION, COPY = "/api/secret/rename", "/api/section/rename", "/api/backup/restore"


def rename(client, section, key, name, **kw):
    return client.post(RENAME, json={"section": section, "key": key, "name": name}, **kw)


def rename_section(client, section, name, **kw):
    return client.post(RENAME_SECTION, json={"section": section, "name": name}, **kw)


def names(client):
    return client.get("/api/sections").json()


def meta(client):
    return client.get("/api/meta").json()


# ---------------------------------------------------------------------- names


def test_a_key_keeps_its_value_place_and_date(client):
    for key in ("one", "tokn", "three"):
        put(client, "shop", key, f"value of {key}")
    client.put("/api/meta/key", json={"section": "shop", "key": "tokn", "expires": "2099-01-02"})
    assert rename(client, "shop", "tokn", " token ").status_code == 200
    assert names(client) == {"shop": ["one", "token", "three"]}
    assert read(client, "shop", "token").json()["value"] == "value of tokn"
    assert read(client, "shop", "tokn").status_code == 404
    assert meta(client)["expires"] == {"shop": {"token": "2099-01-02"}}
    assert ("renamed", "shop.tokn > token") in [(e["what"], e["ref"]) for e in client.get("/api/log").json()]


@pytest.mark.parametrize("name, code", [("two", 409), ("a:b", 400), (" ", 400), ("#x", 400)])
def test_a_key_cannot_take_a_used_or_impossible_name(client, name, code):
    put(client, "shop", "one", "1")
    put(client, "shop", "two", "2")
    assert rename(client, "shop", "one", name).status_code == code
    assert names(client) == {"shop": ["one", "two"]}
    assert read(client, "shop", "two").json()["value"] == "2"


def test_what_does_not_exist_cannot_be_renamed(client):
    put(client, "shop", "one", "1")
    assert rename(client, "shop", "none", "x").status_code == 404
    assert rename(client, "none", "one", "x").status_code == 404
    assert rename_section(client, "none", "x").status_code == 404


def test_a_section_takes_everything_along(protected, tool):
    h, other = headers(new(protected, sections=("shop",))), headers(new(protected, name="other", sections=("bank",)))
    protected.put("/api/meta/key", json={"section": "shop", "key": "token", "expires": "2099-01-02"})
    protected.put("/api/meta/section", json={"section": "shop", "hue": "pink", "ask": True})
    assert rename_section(protected, "shop", "store").status_code == 200
    assert list(names(protected)) == ["store", "bank"]
    facts = meta(protected)
    assert facts["expires"] == {"store": {"token": "2099-01-02"}} and facts["style"] == {"store": {"hue": "pink"}}
    assert "store" in facts["ask"]
    assert listed(protected)["sections"] == ["store"] and listed(protected, "other")["sections"] == ["bank"]
    protected.put("/api/meta/section", json={"section": "store", "ask": False})
    assert read(tool, "store", "token", headers=h).json()["value"] == "PLAINTEXT-1"
    assert read(tool, "store", "token", headers=other).status_code == 403


def test_an_old_name_that_comes_back_still_asks_first(protected):
    """An earlier version holds the section under its old name."""
    protected.put("/api/meta/section", json={"section": "shop", "ask": True})
    rename_section(protected, "shop", "store")
    protected.post(f"/api/backups/{protected.get('/api/backups').json()[0]['id']}/restore")
    assert "shop" in names(protected) and "shop" in meta(protected)["ask"]


def test_a_new_name_opens_nothing_for_a_token_that_had_it_from_before(protected, tool):
    put(protected, "old", "k", "harmless")
    h = headers(new(protected, sections=("old", "bank")))
    protected.delete("/api/section", params={"section": "old"})
    rename_section(protected, "shop", "old")
    assert listed(protected)["sections"] == ["bank"]
    assert read(tool, "old", "token", headers=h).status_code == 403


def test_a_token_is_never_left_without_sections_by_accident(protected, tool):
    put(protected, "old", "k", "harmless")
    h = headers(new(protected, sections=("old",)))
    protected.delete("/api/section", params={"section": "old"})
    rename_section(protected, "shop", "old")
    assert listed(protected)["sections"] == []
    assert tool.get("/api/sections", headers=h).json() == {}


@pytest.mark.parametrize("name, code", [("bank", 409), ("a.b", 400), ("", 400), (" * ", 400)])
def test_a_section_cannot_take_a_used_or_impossible_name(client, name, code):
    put(client, "shop", "one", "1")
    put(client, "bank", "pin", "2")
    assert rename_section(client, "shop", name).status_code == code
    assert names(client) == {"shop": ["one"], "bank": ["pin"]}


def test_no_section_can_be_called_like_all_sections(protected, tool):
    """In the rights of a token the star means every section."""
    h = headers(new(protected, sections=("shop",)))
    assert put(protected, "*", "k", "v").status_code == 400
    state.store.import_("browser", {"*": {"k": "v"}})  # from an older version
    assert rename_section(protected, "*", "star").status_code == 200
    everything = headers(new(protected, name="all", sections=("*",)))
    assert listed(protected)["sections"] == ["shop"] and listed(protected, "all")["sections"] == ["*"]
    assert read(tool, "bank", "pin", headers=h).status_code == 403
    assert read(tool, "bank", "pin", headers=everything).status_code == 200


def test_a_right_to_everything_stays_one_when_a_section_was_called_like_it(protected):
    new(protected, sections=("*",))
    state.store.import_("browser", {"*": {"k": "v"}})
    rename_section(protected, "*", "star")
    assert listed(protected)["sections"] == ["*"]


# ------------------------------------------------------- one secret from before


def test_one_secret_comes_back_and_the_rest_stays(client):
    put(client, "shop", "token", "first")
    put(client, "shop", "other", "old")
    client.delete("/api/secret", params={"section": "shop", "key": "token"})
    put(client, "shop", "other", "new")
    put(client, "shop", "added", "later")
    version = next(b for b in client.get("/api/backups").json() if "shop.token" in b["holds"])
    assert "shop.added" in version["differs"] and "shop.added" not in version["holds"]
    res = client.post(f"/api/backups/{version['id']}/secret", json={"section": "shop", "key": "token"})
    assert res.status_code == 200
    assert read(client, "shop", "token").json()["value"] == "first"
    assert read(client, "shop", "other").json()["value"] == "new" and read(client, "shop", "added").status_code == 200
    assert ("restored", "shop.token") in [(e["what"], e["ref"]) for e in client.get("/api/log").json()]


def test_one_secret_that_the_version_does_not_hold(client):
    put(client, "shop", "token", "first")
    put(client, "shop", "added", "later")
    number = client.get("/api/backups").json()[0]["id"]
    for body in ({"section": "shop", "key": "added"}, {"section": "none", "key": "x"}):
        assert client.post(f"/api/backups/{number}/secret", json=body).status_code == 404
    assert client.post(f"/api/backups/{number}/secret", json={"section": "shop"}).status_code == 422
    assert client.post("/api/backups/unknown/secret", json={"section": "shop", "key": "token"}).status_code == 404
    assert names(client) == {"shop": ["token", "added"]}


def test_bringing_one_back_can_be_undone_without_backups(client):
    put(client, "shop", "token", "first")
    put(client, "shop", "token", "second")
    client.put("/api/meta/prefs", json={"backups": 0})
    number = client.get("/api/backups").json()[0]["id"]
    client.post(f"/api/backups/{number}/secret", json={"section": "shop", "key": "token"})
    assert len(client.get("/api/backups").json()) == 2


# --------------------------------------------------------------------- tokens


def change(client, number, **rights):
    return client.put(f"/api/tokens/{number}", json={"sections": ["shop"], **rights})


def test_a_token_gets_other_rights_and_stays_the_same_token(protected, tool):
    h = headers(new(protected, sections=("shop",)))
    number = listed(protected)["id"]
    assert change(protected, number, sections=["bank", "bank"], write=True, expires=day(5)).status_code == 200
    now = listed(protected)
    assert (now["sections"], now["write"], now["expires"]) == (["bank"], True, day(5))
    assert read(tool, "bank", "pin", headers=h).status_code == 200
    assert read(tool, "shop", "token", headers=h).status_code == 403
    assert put(tool, "bank", "pin", "2", headers=h).status_code == 200
    change(protected, number)
    assert put(tool, "shop", "token", "2", headers=h).status_code == 403
    assert listed(protected)["expires"] is None
    assert "token changed" in [e["what"] for e in protected.get("/api/log").json()]


def test_an_ended_token_can_be_extended(protected, tool, monkeypatch):
    from local_agent_hub import vault

    h = headers(new(protected, expires=day(0)))
    monkeypatch.setattr(vault, "_today", lambda: day(1))
    assert read(tool, "shop", "token", headers=h).status_code == 401
    assert change(protected, listed(protected)["id"], expires=day(0)).status_code == 400
    assert change(protected, listed(protected)["id"], expires=day(9)).status_code == 200
    assert read(tool, "shop", "token", headers=h).status_code == 200


def test_a_changed_token_is_asked_for_again(protected):
    new(protected)
    number = listed(protected)["id"]
    state.gate._granted[(number, "shop", False)] = 10**12
    change(protected, number)
    assert state.gate._granted == {}


def test_changing_a_token_needs_a_valid_one_and_a_session(protected, tool):
    h = headers(new(protected, write=True))
    number = listed(protected)["id"]
    assert change(protected, "unknown").status_code == 404
    assert protected.put(f"/api/tokens/{number}", json={"sections": []}).status_code == 422
    assert tool.put(f"/api/tokens/{number}", json={"sections": ["*"]}, headers=h).status_code == 403


def test_a_token_can_do_none_of_this(protected, tool):
    h = headers(new(protected, sections=("*",), write=True))
    number = protected.get("/api/backups").json()[0]["id"]
    assert rename(tool, "shop", "token", "x", headers=h).status_code == 403
    assert rename_section(tool, "shop", "x", headers=h).status_code == 403
    assert tool.post(f"/api/backups/{number}/secret", json={"section": "shop", "key": "token"}, headers=h).status_code == 403
    assert tool.post(COPY, json={"filename": "x.md", "data": ""}, headers=h).status_code == 403


# ----------------------------------------------------------- a downloaded copy


def use_copy(client, data, password="", name="secrets-20260101.md"):
    return client.post(COPY, json={"filename": name, "data": base64.b64encode(data).decode(), "password": password})


def test_a_plain_copy_replaces_the_secrets_and_can_be_undone(client):
    put(client, "shop", "token", "from the copy")
    data = client.get("/api/backup").content
    put(client, "shop", "token", "newer")
    put(client, "more", "k", "v")
    assert use_copy(client, data).json() == {"secrets": 1}
    assert names(client) == {"shop": ["token"]} and read(client, "shop", "token").json()["value"] == "from the copy"
    assert ("restored", "secrets-20260101.md") in [(e["what"], e["ref"]) for e in client.get("/api/log").json()]
    client.post(f"/api/backups/{client.get('/api/backups').json()[0]['id']}/restore")
    assert names(client) == {"shop": ["token"], "more": ["k"]}


@pytest.fixture
def sealed_copy(protected):
    """(bytes, recovery key) of an encrypted copy with a date, a look and a section that asks first."""
    protected.put("/api/meta/key", json={"section": "shop", "key": "token", "expires": "2099-01-02"})
    protected.put("/api/meta/section", json={"section": "shop", "hue": "pink", "ask": True})
    new(protected)
    code = protected.post("/api/recovery", json={"password": PASSWORD}).json()["recovery"]
    return protected.get("/api/backup").content, code


def test_an_encrypted_copy_opens_on_a_new_computer(sealed_copy, client, tmp_path, monkeypatch):
    from local_agent_hub import vault

    data, code = sealed_copy
    for number, typed in enumerate((PASSWORD, code.lower())):
        monkeypatch.setattr(state, "store", vault.Vault(tmp_path / f"new{number}"))
        assert use_copy(client, data).status_code == 400  # says that it needs a password
        assert use_copy(client, data, typed).json() == {"secrets": 2}
        assert read(client, "shop", "token").json()["value"] == "PLAINTEXT-1"
        facts = meta(client)
        assert facts["expires"] == {"shop": {"token": "2099-01-02"}} and facts["style"] == {"shop": {"hue": "pink"}}
        assert facts["ask"] == [] and not state.store.protected  # both need a master password, and that one is not set here


def test_a_copy_with_another_password_keeps_the_password_of_now(sealed_copy, client, tmp_path, monkeypatch):
    from local_agent_hub import vault

    monkeypatch.setattr(state, "store", vault.Vault(tmp_path / "new"))
    client.post("/api/protection", json={"password": "a different password"})
    assert use_copy(client, sealed_copy[0], PASSWORD).status_code == 200
    assert meta(client)["ask"] == ["shop"] and client.get("/api/tokens").json() == []
    client.post("/api/lock")
    assert client.post("/api/unlock", json={"password": "a different password"}).status_code == 200


def test_a_copy_of_this_vault_needs_no_password(sealed_copy, protected):
    put(protected, "shop", "token", "newer")
    assert use_copy(protected, sealed_copy[0]).status_code == 200
    assert read(protected, "shop", "token").json()["value"] == "PLAINTEXT-1"
    assert len(protected.get("/api/tokens").json()) == 1  # those of now stay


def test_a_wrong_password_changes_nothing(sealed_copy, client, tmp_path, monkeypatch):
    from local_agent_hub import app, vault

    monkeypatch.setattr(app.time, "sleep", lambda s: None)
    monkeypatch.setattr(state, "store", vault.Vault(tmp_path / "new"))
    put(client, "a", "k", "v")
    assert use_copy(client, sealed_copy[0], "wrong password").status_code == 403
    assert names(client) == {"a": ["k"]}


@pytest.mark.parametrize("data", [b"", b"just a letter\n", b"\xff\xfe\x00", b"{}", b"[1]", b'{"lock": 3}', b'{"lock": {"n": 4}, "data": "x"}',
                                  b'{"lock": {"kdf": "scrypt", "n": 1024, "salt": 5, "key": 5}, "data": 5}', b"## only\n\n## headers\n",
                                  b'{"lock":' + b"[" * 200_000])
def test_a_file_that_is_no_copy_changes_nothing(client, data):
    put(client, "a", "k", "v")
    res = use_copy(client, data, "some password")
    assert res.status_code in (400, 403), res.text
    assert names(client) == {"a": ["k"]}


def made_by_somebody(password, content):
    from local_agent_hub import crypto

    return crypto.dump(b"k" * 32, crypto.lock_key(b"k" * 32, password), content)


def test_a_file_made_by_somebody_else_brings_no_markup(client):
    """Colours, icons and dates go into the page as they are, so only what the app itself writes may pass."""
    meta_ = {"style": {"a": {"hue": '"><img src=x>', "icon": "star", "category": "Mine"}, "b": 5},
             "expires": {"a": {"k": "<b>", "l": "2099-01-02", "m": "٢٠٩٩-٠١-٠٢", "n": "2099-99-99"}}, "ask": [5, "a"], "tokens": [{"id": "x"}]}
    data = made_by_somebody("some password", {"secrets": {"a": dict.fromkeys("klmn", "v")}, "meta": meta_})
    assert use_copy(client, data, "some password").status_code == 200
    assert meta(client)["style"] == {"a": {"icon": "star", "category": "Mine"}}
    assert meta(client)["expires"] == {"a": {"l": "2099-01-02"}}
    assert client.get("/api/tokens").json() == []
    for odd in ({"ask": 5, "style": 5, "expires": []}, 5):
        assert use_copy(client, made_by_somebody("some password", {"secrets": {"a": {"k": "v"}}, "meta": odd}), "some password").status_code == 200


@pytest.mark.parametrize("secrets", [{"a": {"k": 5}}, {"a": 5}, [], {"a": {"k:l": "v"}}, {"a\n## b": {"k": "v"}}])
def test_a_file_made_by_somebody_else_with_impossible_secrets(client, secrets):
    put(client, "a", "k", "v")
    for content in ({"secrets": secrets, "meta": {}}, secrets):
        assert use_copy(client, made_by_somebody("some password", content), "some password").status_code == 400
    assert names(client) == {"a": ["k"]}


def test_a_vault_written_by_hand_can_use_its_own_copy(client):
    """The app itself refuses a dot in the name of a section, but it reads a file that has one."""
    state.store.dir.mkdir(exist_ok=True)
    state.store.file.write_text("## my.host\nuser: me\n")
    assert use_copy(client, client.get("/api/backup").content).json() == {"secrets": 1}
