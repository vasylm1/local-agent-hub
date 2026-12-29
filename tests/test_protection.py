"""Master password, tokens, approvals and the activity log."""

import json
import stat
import threading
import time

import pytest

PASSWORD = "correct horse battery"


def put(client, section, key, value, **kw):
    return client.post("/api/secret", json={"section": section, "key": key, "value": value}, **kw)


def read(client, section, key, **kw):
    return client.get("/api/secret", params={"section": section, "key": key}, **kw)


@pytest.fixture
def protected(client):
    put(client, "shop", "token", "PLAINTEXT-1")
    put(client, "bank", "pin", "PLAINTEXT-2")
    assert client.post("/api/protection", json={"password": PASSWORD}).status_code == 200
    return client


@pytest.fixture
def tool(protected):
    """A second client without the browser session, like a script."""
    from fastapi.testclient import TestClient

    return TestClient(protected.app, base_url="http://127.0.0.1:8766")


def token(protected, *sections, name="script"):
    res = protected.post("/api/tokens", json={"name": name, "sections": list(sections)})
    assert res.status_code == 200
    return {"Authorization": "Bearer " + res.json()["token"]}


def folder():
    from local_agent_hub import state

    return state.store.dir


def test_nothing_readable_is_left_on_disk(protected):
    assert not (folder() / "secrets.md").exists()
    for path in folder().rglob("*"):
        if path.is_file():
            assert b"PLAINTEXT" not in path.read_bytes() and b"shop" not in path.read_bytes(), path
            assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert list((folder() / "backups").glob("*.enc"))
    assert read(protected, "shop", "token").json() == {"value": "PLAINTEXT-1"}


def test_other_plain_copies_are_reported(client):
    put(client, "a", "k", "v")
    (folder() / "secrets.md.bak-old").write_text("## a\nk: v\n")
    client.post("/api/protection", json={"password": PASSWORD})
    assert client.get("/api/status").json()["plain_copies"] == ["secrets.md.bak-old"]


def test_short_password_is_refused(client):
    assert client.post("/api/protection", json={"password": "short"}).status_code == 400
    assert client.get("/api/status").json()["protected"] is False


def test_without_session_or_token_nothing_works(protected, tool):
    assert read(tool, "shop", "token").status_code == 401
    assert tool.get("/api/sections").status_code == 401
    assert put(tool, "x", "y", "z").status_code == 401
    assert tool.delete("/api/section", params={"section": "shop"}).status_code == 401
    for path in ("/api/tokens", "/api/log", "/api/approvals", "/api/meta", "/api/export?section=shop"):
        assert tool.get(path).status_code == 401, path
    assert tool.post("/api/skills/import", json={"ids": []}).status_code == 401


def test_lock_and_unlock(protected, tool):
    headers = token(protected, "shop")
    protected.post("/api/lock")
    assert read(protected, "shop", "token").status_code == 423
    assert read(tool, "shop", "token", headers=headers).status_code == 423
    assert protected.post("/api/unlock", json={"password": "wrong password"}).status_code == 403
    assert protected.post("/api/unlock", json={"password": PASSWORD}).status_code == 200
    assert read(protected, "shop", "token").json() == {"value": "PLAINTEXT-1"}
    assert read(tool, "shop", "token", headers=headers).status_code == 200


def test_a_restart_locks_the_vault(protected):
    from local_agent_hub import errors, vault

    again = vault.Vault(folder())
    with pytest.raises(errors.Locked):
        again.names()
    again.unlock("test", PASSWORD)
    assert again.read("test", "bank", "pin") == "PLAINTEXT-2"


def test_damaged_file_is_noticed(protected):
    from local_agent_hub import vault

    path = folder() / "secrets.enc"
    doc = json.loads(path.read_text())
    doc["data"] = doc["data"][:-6] + ("AAAA" if doc["data"][-6:-2] != "AAAA" else "BBBB") + doc["data"][-2:]
    path.write_text(json.dumps(doc))
    with pytest.raises(vault.WrongPassword):
        vault.Vault(folder()).unlock("test", PASSWORD)


def test_session_cookie_is_strict(client):
    put(client, "a", "k", "v")
    cookie = client.post("/api/protection", json={"password": PASSWORD}).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_change_password_also_covers_backups(protected):
    from local_agent_hub import vault

    put(protected, "shop", "token", "PLAINTEXT-3")
    body = {"current": PASSWORD, "password": "another long password"}
    assert protected.post("/api/protection", json={**body, "current": "nope nope nope"}).status_code == 403
    assert protected.post("/api/protection", json=body).status_code == 200
    with pytest.raises(vault.WrongPassword):
        vault.Vault(folder()).unlock("test", PASSWORD)
    for backup in (folder() / "backups").glob("*.enc"):
        (folder() / "secrets.enc").write_bytes(backup.read_bytes())
        vault.Vault(folder()).unlock("test", "another long password")


def test_turning_protection_off_restores_the_plain_file(protected, tool):
    token(protected, "shop")
    assert protected.request("DELETE", "/api/protection", json={"password": "wrong password"}).status_code == 403
    assert protected.request("DELETE", "/api/protection", json={"password": PASSWORD}).status_code == 200
    assert "token: PLAINTEXT-1" in (folder() / "secrets.md").read_text()
    assert not list(folder().rglob("*.enc"))
    assert read(tool, "shop", "token").status_code == 200
    assert tool.get("/api/tokens").json() == []


def test_token_sees_only_its_sections_and_cannot_change_anything(protected, tool):
    headers = token(protected, "shop")
    assert tool.get("/api/sections", headers=headers).json() == {"shop": ["token"]}
    assert read(tool, "shop", "token", headers=headers).json() == {"value": "PLAINTEXT-1"}
    assert read(tool, "bank", "pin", headers=headers).status_code == 403
    assert read(tool, "missing", "pin", headers=headers).status_code == 403
    assert put(tool, "shop", "token", "x", headers=headers).status_code == 403
    assert tool.get("/api/export", params={"section": "shop"}, headers=headers).status_code == 403
    assert tool.post("/api/tokens", json={"name": "x", "sections": ["*"]}, headers=headers).status_code == 403


def test_token_is_shown_once_and_can_be_revoked(protected, tool):
    headers = token(protected, "*")
    listed = protected.get("/api/tokens").json()
    assert headers["Authorization"].split()[1] not in json.dumps(listed)
    assert read(tool, "bank", "pin", headers=headers).status_code == 200
    protected.delete("/api/tokens/" + listed[0]["id"])
    assert read(tool, "bank", "pin", headers=headers).status_code == 401


def test_tokens_need_protection(client):
    assert client.post("/api/tokens", json={"name": "x", "sections": ["*"]}).status_code == 409
    assert client.put("/api/meta/section", json={"section": "a", "ask": True}).status_code == 409


def ask(protected, tool, answer, minutes=0):
    headers = token(protected, "*", name="robot")
    protected.put("/api/meta/section", json={"section": "bank", "ask": True})
    out = []
    thread = threading.Thread(target=lambda: out.append(read(tool, "bank", "pin", headers=headers)))
    thread.start()
    for _ in range(100):
        waiting = protected.get("/api/approvals").json()
        if waiting:
            break
        time.sleep(0.02)
    assert waiting[0]["who"] == "robot" and waiting[0]["ref"] == "bank.pin"
    protected.post("/api/approvals/" + waiting[0]["id"], json={"allow": answer, "minutes": minutes})
    thread.join(5)
    return out[0], headers


def test_sensitive_section_waits_for_a_yes(protected, tool):
    res, _ = ask(protected, tool, True)
    assert res.json() == {"value": "PLAINTEXT-2"}


def test_sensitive_section_refused(protected, tool):
    res, _ = ask(protected, tool, False)
    assert res.status_code == 403 and "PLAINTEXT" not in res.text


def test_approval_can_last_some_minutes(protected, tool, monkeypatch):
    from local_agent_hub import access

    monkeypatch.setattr(access, "ASK_SECONDS", 0.2)
    _, headers = ask(protected, tool, True, minutes=15)
    assert read(tool, "bank", "pin", headers=headers).status_code == 200


def test_no_answer_means_no(protected, tool, monkeypatch):
    from local_agent_hub import access

    monkeypatch.setattr(access, "ASK_SECONDS", 0.1)
    headers = token(protected, "*")
    protected.put("/api/meta/section", json={"section": "bank", "ask": True})
    assert read(tool, "bank", "pin", headers=headers).status_code == 403


def test_log_says_who_did_what_without_values(protected, tool):
    headers = token(protected, "shop", name="robot")
    read(tool, "shop", "token", headers=headers)
    read(tool, "bank", "pin", headers=headers)
    read(protected, "bank", "pin")
    log = protected.get("/api/log").json()
    seen = {(e["who"], e["what"], e["ref"]) for e in log}
    assert {("robot", "read", "shop.token"), ("robot", "denied", "bank.pin"), ("browser", "read", "bank.pin")} <= seen
    assert "PLAINTEXT" not in json.dumps(log)


def test_log_works_without_protection(client):
    put(client, "a", "k", "SECRETVALUE")
    read(client, "a", "k", headers={"Sec-Fetch-Site": "same-origin"})
    read(client, "a", "k")
    assert [(e["who"], e["what"]) for e in client.get("/api/log").json()][:2] == [("local program", "read"), ("browser", "read")]
    assert "SECRETVALUE" not in (folder() / "activity.log").read_text()
