"""Preferences and restoring an earlier version."""

import pytest

PASSWORD = "a long password"


def put(client, section, key, value):
    assert client.post("/api/secret", json={"section": section, "key": key, "value": value}).status_code == 200


@pytest.mark.parametrize("protected", [False, True])
def test_restore_brings_secrets_back_and_can_itself_be_undone(client, protected):
    if protected:
        assert client.post("/api/protection", json={"password": PASSWORD}).status_code == 200
    put(client, "shop", "key", "first")
    put(client, "shop", "key", "second")
    put(client, "other", "k", "v")
    token = client.post("/api/tokens", json={"name": "job", "sections": ["*"]}).json() if protected else None
    listed = client.get("/api/backups").json()
    old = next(b for b in listed if b["differs"] == ["other.k", "shop.key"])
    assert old["keys"] == 1 and "first" not in str(listed) and "second" not in str(listed)
    assert client.post(f"/api/backups/{old['id']}/restore").status_code == 200
    assert client.get("/api/sections").json() == {"shop": ["key"]}
    assert client.get("/api/secret?section=shop&key=key").json()["value"] == "first"
    if protected:
        assert client.get("/api/tokens").json()[0]["id"] == token["id"]
    newest = client.get("/api/backups").json()[0]
    assert client.post(f"/api/backups/{newest['id']}/restore").status_code == 200
    assert client.get("/api/secret?section=other&key=k").json()["value"] == "v"
    assert client.get("/api/log").json()[1]["what"] == "restored"


@pytest.mark.parametrize("name", ["nope", "..%2F..%2Fsecrets.md", "secrets.md"])
def test_only_listed_backups_can_be_restored(client, name):
    put(client, "a", "b", "c")
    assert client.post(f"/api/backups/{name}/restore").status_code in (404, 405)


def test_download_is_the_vault_file_and_needs_the_owner(client):
    put(client, "a", "b", "readable")
    assert b"readable" in client.get("/api/backup").content
    client.post("/api/protection", json={"password": PASSWORD})
    answer = client.get("/api/backup")
    assert b"readable" not in answer.content and ".enc" in answer.headers["content-disposition"]
    token = client.post("/api/tokens", json={"name": "job", "sections": ["*"]}).json()["token"]
    client.cookies.clear()
    for path in ("/api/backup", "/api/backups"):
        assert client.get(path, headers={"Authorization": f"Bearer {token}"}).status_code == 403


def test_preferences_have_defaults_and_accept_known_choices_only(client):
    assert client.get("/api/meta").json()["prefs"] == {
        "allow_minutes": 0, "clipboard_seconds": 30, "hide_seconds": 45, "remind_days": 14, "backups": 20, "skills": False}
    assert client.put("/api/meta/prefs", json={"allow_minutes": 60, "backups": 5}).status_code == 200
    prefs = client.get("/api/meta").json()["prefs"]
    assert (prefs["allow_minutes"], prefs["backups"], prefs["hide_seconds"]) == (60, 5, 45)
    assert client.put("/api/meta/prefs", json={"hide_seconds": 10**9}).status_code == 422


def test_the_number_of_backups_follows_the_preference(client):
    client.put("/api/meta/prefs", json={"backups": 5})
    for n in range(9):
        put(client, "a", "b", str(n))
    assert len(client.get("/api/backups").json()) == 5


def test_skills_are_off_until_there_are_some_or_the_person_says_so(client, monkeypatch, tmp_path):
    from local_agent_hub import skills_catalog, state

    monkeypatch.setattr(state, "catalog", skills_catalog.Catalog(tmp_path / "data", {}))
    shown = lambda: client.get("/api/meta").json()["prefs"]["skills"]  # noqa: E731
    assert shown() is False
    client.put("/api/meta/prefs", json={"skills": True})
    assert shown() is True
    client.put("/api/meta/prefs", json={"skills": False})
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "sources.json").write_text('{"sources": [{"id": "x", "label": "X"}]}')
    assert shown() is False
    monkeypatch.setattr(state, "store", type(state.store)(tmp_path / "new"))
    assert shown() is True


def test_every_page_opens(client):
    for path in ("/", "/connect", "/access", "/skills", "/about"):
        assert client.get(path).status_code == 200, path
