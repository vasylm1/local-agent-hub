"""Where the vault and its backups are, how big they are, and when a copy was downloaded."""

import datetime
import errno

import pytest
from test_protection import PASSWORD, protected, put, tool  # noqa: F401

from local_agent_hub import state


def storage(client):
    res = client.get("/api/storage")
    assert res.status_code == 200, res.text
    return res.json()


def test_an_empty_vault_has_nothing_stored(client):
    assert storage(client) == {"folder": str(state.store.backups), "versions": 0, "size": 0, "downloaded": None}


def test_versions_and_their_size_are_counted(client):
    for value in ("one", "two", "three"):
        put(client, "shop", "token", value)
    (state.store.backups / "my own notes.txt").write_text("not a version")
    files = list(state.store.backups.glob("secrets-*"))
    found = storage(client)
    assert found["versions"] == len(files) == 2
    assert found["size"] == sum(f.stat().st_size for f in files) > 0


def test_the_home_folder_is_not_spelled_out(client, monkeypatch):
    monkeypatch.setenv("HOME", str(state.store.dir.parent))
    monkeypatch.setenv("USERPROFILE", str(state.store.dir.parent))
    assert storage(client)["folder"].replace("\\", "/") == "~/secrets/backups"


@pytest.mark.parametrize("who", ["client", "protected"])
def test_a_download_is_remembered(who, request):
    client = request.getfixturevalue(who)
    put(client, "shop", "token", "one")
    before = storage(client)
    assert client.get("/api/backup").status_code == 200
    after = storage(client)
    assert after["downloaded"].startswith(datetime.date.today().isoformat())
    assert after["versions"] == before["versions"]  # the date alone makes no new version
    assert [e["what"] for e in client.get("/api/log").json()].count("exported") == 1


def test_a_full_disk_does_not_stop_a_download(client, monkeypatch):
    from local_agent_hub import vault

    put(client, "shop", "token", "one")

    def full(*_):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(vault, "write_private", full)
    res = client.get("/api/backup")
    assert res.status_code == 200 and b"one" in res.content
    assert storage(client)["downloaded"] is None


def test_storage_is_for_the_person_only(protected, tool):  # noqa: F811
    token = protected.post("/api/tokens", json={"name": "job", "sections": ["*"]}).json()["token"]
    assert tool.get("/api/storage", headers={"Authorization": f"Bearer {token}"}).status_code == 403
    assert tool.get("/api/storage").status_code == 401
    protected.post("/api/lock")
    assert protected.get("/api/storage").status_code == 423
