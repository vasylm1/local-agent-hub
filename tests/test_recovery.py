"""The printed recovery key: a second way in when the master password is forgotten."""

import re

import pytest
from test_protection import PASSWORD, folder, protected, put, read, token, tool  # noqa: F401

NEW = "a completely new password"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    from local_agent_hub import app

    monkeypatch.setattr(app.time, "sleep", lambda seconds: None)


def create(client, password=PASSWORD):
    res = client.post("/api/recovery", json={"password": password})
    assert res.status_code == 200, res.text
    return res.json()["recovery"]


def recover(client, code, password=NEW):
    return client.post("/api/recover", json={"recovery": code, "password": password})


def test_the_key_is_long_and_easy_to_type(protected):
    assert protected.get("/api/status").json()["recovery"] is False
    code = create(protected)
    assert re.fullmatch(r"([A-Z2-7]{4}-){7}[A-Z2-7]{4}", code)
    assert protected.get("/api/status").json()["recovery"] is True
    assert code not in protected.get("/api/log").text


def test_making_one_needs_the_password_and_a_session(client, protected, tool):
    assert protected.post("/api/recovery", json={"password": "wrong password"}).status_code == 403
    assert tool.post("/api/recovery", json={"password": PASSWORD}).status_code == 401
    assert tool.post("/api/recovery", json={"password": PASSWORD}, headers=token(protected, "*")).status_code == 403


def test_it_needs_a_master_password_first(client):
    assert client.post("/api/recovery", json={"password": PASSWORD}).status_code == 409
    assert recover(client, "AAAA").status_code == 409


@pytest.mark.parametrize("typed", [str, str.lower, lambda c: c.replace("-", " "), lambda c: c.replace("O", "0").replace("I", "1").replace("B", "8")])
def test_it_opens_a_locked_vault_and_sets_a_new_password(protected, tool, typed):
    code = create(protected)
    protected.post("/api/lock")
    res = recover(tool, typed(code))
    assert res.status_code == 200
    assert read(tool, "shop", "token").json() == {"value": "PLAINTEXT-1"}  # the answer opened a session
    tool.post("/api/lock")
    assert tool.post("/api/unlock", json={"password": PASSWORD}).status_code == 403
    assert tool.post("/api/unlock", json={"password": NEW}).status_code == 200


def test_a_used_key_is_replaced_by_the_next_one(protected, tool):
    old = create(protected)
    new = recover(tool, old).json()["recovery"]
    assert new != old and recover(tool, old).status_code == 403
    assert recover(tool, new).status_code == 200


def test_using_it_ends_other_sessions(protected, tool):
    code = create(protected)
    assert recover(tool, code).status_code == 200
    assert read(protected, "shop", "token").status_code == 401


def test_a_new_key_replaces_the_old_one_also_in_backups(protected):
    from local_agent_hub import vault

    old, new = create(protected), create(protected)
    for file in [folder() / "secrets.enc", *(folder() / "backups").glob("*.enc")]:
        again = vault.Vault(folder())
        again.sealed = file
        with pytest.raises(vault.WrongPassword):
            again._try(old, "recovery")
        assert again._try(new, "recovery")


def test_it_survives_a_password_change_and_later_saves(protected, tool):
    code = create(protected)
    protected.post("/api/protection", json={"current": PASSWORD, "password": "the second password"})
    put(protected, "shop", "token", "PLAINTEXT-9")
    assert recover(tool, code).status_code == 200
    assert read(tool, "shop", "token").json() == {"value": "PLAINTEXT-9"}


@pytest.mark.parametrize("code", ["", "AAAA-BBBB", PASSWORD])
def test_a_wrong_key_is_refused_and_logged(protected, tool, code):
    create(protected)
    assert recover(tool, code).status_code == 403
    assert protected.get("/api/log").json()[0]["what"] == "wrong recovery key"
    assert protected.post("/api/unlock", json={"password": PASSWORD}).status_code == 200


def test_without_a_key_nothing_can_be_recovered(protected, tool):
    assert recover(tool, "AAAA-BBBB").status_code == 403


def test_the_new_password_must_be_long_enough(protected, tool):
    code = create(protected)
    assert recover(tool, code, "short").status_code == 400
    assert recover(tool, code).status_code == 200  # the key was not used up


def test_the_key_goes_with_the_master_password(protected):
    create(protected)
    protected.request("DELETE", "/api/protection", json={"password": PASSWORD})
    assert protected.get("/api/status").json()["recovery"] is False
    protected.post("/api/protection", json={"password": PASSWORD})
    assert protected.get("/api/status").json()["recovery"] is False


def test_a_damaged_file_does_not_break_the_status(protected):
    (folder() / "secrets.enc").write_text("{")
    assert protected.get("/api/status").json()["recovery"] is False


@pytest.mark.parametrize("action", ["password", "recovery", "recover"])
def test_a_full_disk_changes_nothing(protected, tool, monkeypatch, action):
    """Every file still opens with what the person has, and a vault that was locked stays locked."""
    import errno
    import tempfile

    from local_agent_hub import vault

    put(protected, "shop", "token", "PLAINTEXT-5")
    put(protected, "shop", "token", "PLAINTEXT-6")
    code, h = create(protected), token(protected, "*")
    files = [folder() / "secrets.enc", *(folder() / "backups").glob("*.enc")]
    assert len(files) > 2
    if action == "recover":
        protected.post("/api/lock")
    real, left = tempfile.mkstemp, [len(files) - 1]

    def full(*args, **kw):
        if left[0] == 0:
            raise OSError(errno.ENOSPC, "No space left on device")
        left[0] -= 1
        return real(*args, **kw)
    with monkeypatch.context() as m:
        m.setattr(vault.tempfile, "mkstemp", full)
        if action == "password":
            res = protected.post("/api/protection", json={"current": PASSWORD, "password": NEW})
        elif action == "recovery":
            res = protected.post("/api/recovery", json={"password": PASSWORD})
        else:
            res = recover(tool, code)
    assert res.status_code == 507 and "No space left" in res.json()["detail"]
    if action == "recover":
        assert read(tool, "shop", "token", headers=h).status_code == 423
    for file in files:
        again = vault.Vault(folder())
        again.sealed = file
        assert again._try(PASSWORD) and again._try(code, "recovery")
    assert not list(folder().rglob("*.tmp"))
