"""Tokens that end, tokens that write, whole sections, and noticing unusual use."""

import datetime
import json
import threading
import time

import pytest
from test_protection import PASSWORD, folder, protected, put, read, token, tool  # noqa: F401

TODAY = datetime.date.today()


def day(n):
    return (TODAY + datetime.timedelta(days=n)).isoformat()


def new(client, name="script", sections=("shop",), **more):
    return client.post("/api/tokens", json={"name": name, "sections": list(sections), **more})


def headers(res):
    assert res.status_code == 200, res.text
    return {"Authorization": "Bearer " + res.json()["token"]}


def listed(client, name="script"):
    return next(t for t in client.get("/api/tokens").json() if t["name"] == name)


# ---------------------------------------------------------------------- expiry


def test_a_token_works_through_its_last_day(protected, tool, monkeypatch):
    from local_agent_hub import vault

    h = headers(new(protected, expires=day(0)))
    assert listed(protected)["expires"] == day(0)
    assert read(tool, "shop", "token", headers=h).status_code == 200
    monkeypatch.setattr(vault, "_today", lambda: day(1))
    assert read(tool, "shop", "token", headers=h).status_code == 401
    assert listed(protected)["expires"] == day(0)  # still in the list, so the person sees why it stopped


def test_a_token_cannot_start_expired(protected):
    assert new(protected, expires=day(-1)).status_code == 400
    assert new(protected, expires="soon").status_code == 422


def test_tokens_from_older_versions_still_work(protected, tool):
    from local_agent_hub import state

    h = headers(new(protected))
    with state.store._change("test", "x") as content:
        for name in ("expires", "write"):
            content["meta"]["tokens"][0].pop(name, None)
    assert read(tool, "shop", "token", headers=h).status_code == 200
    assert put(tool, "shop", "token", "x", headers=h).status_code == 403
    assert listed(protected)["expires"] is None and listed(protected)["write"] is False


def test_names_are_unique(protected):
    new(protected, "Backup")
    assert new(protected, "backup ").status_code == 409


# --------------------------------------------------------------------- writing


def test_a_token_that_may_write_changes_only_its_sections(protected, tool):
    h = headers(new(protected, write=True))
    assert put(tool, "shop", "token", "NEW", headers=h).status_code == 200
    assert put(tool, " shop ", "other", "NEW", headers=h).status_code == 200
    assert put(tool, "bank", "pin", "NEW", headers=h).status_code == 403
    assert put(tool, " bank", "pin", "NEW", headers=h).status_code == 403
    assert read(protected, "shop", "token").json() == {"value": "NEW"}
    assert read(protected, "bank", "pin").json() == {"value": "PLAINTEXT-2"}
    for path in ("/api/secret?section=shop&key=token", "/api/section?section=shop"):
        assert tool.delete(path, headers=h).status_code == 403
    seen = [(e["who"], e["what"], e["ref"]) for e in protected.get("/api/log").json()]
    assert ("script", "saved", "shop.token") in seen and ("script", "denied", "bank.pin") in seen


def test_other_tokens_only_read(protected, tool):
    assert put(tool, "shop", "token", "NEW", headers=headers(new(protected))).status_code == 403
    assert read(protected, "shop", "token").json() == {"value": "PLAINTEXT-1"}


def answered(protected, allow, minutes, action):
    """Run action in the background, answer its question and return (question, result)."""
    out = []
    thread = threading.Thread(target=lambda: out.append(action()))
    thread.start()
    for _ in range(200):
        waiting = protected.get("/api/approvals").json()
        if waiting:
            break
        time.sleep(0.02)
    protected.post("/api/approvals/" + waiting[0]["id"], json={"allow": allow, "minutes": minutes})
    thread.join(5)
    return waiting[0], out[0]


def test_permission_to_read_is_not_permission_to_write(protected, tool, monkeypatch):
    from local_agent_hub import access

    h = headers(new(protected, "robot", ["*"], write=True))
    protected.put("/api/meta/section", json={"section": "bank", "ask": True})
    question, res = answered(protected, True, 15, lambda: read(tool, "bank", "pin", headers=h))
    assert question["action"] == "read" and res.status_code == 200
    question, res = answered(protected, False, 0, lambda: put(tool, "bank", "pin", "EVIL", headers=h))
    assert question["action"] == "write" and question["ref"] == "bank.pin" and res.status_code == 403
    monkeypatch.setattr(access, "ASK_SECONDS", 0.1)
    assert put(tool, " bank ", "new", "EVIL", headers=h).status_code == 403
    assert protected.get("/api/section", params={"section": "bank"}).json() == {"pin": "PLAINTEXT-2"}


# --------------------------------------------------------------- whole section


def test_one_request_reads_a_whole_section(protected, tool):
    put(protected, "shop", "url", "PLAINTEXT-3")
    h = headers(new(protected))
    res = tool.get("/api/section", params={"section": "shop"}, headers=h)
    assert res.json() == {"token": "PLAINTEXT-1", "url": "PLAINTEXT-3"}
    assert {e["ref"] for e in protected.get("/api/log").json() if e["who"] == "script" and e["what"] == "read"} == {"shop"}
    assert tool.get("/api/section", params={"section": "bank"}, headers=h).status_code == 403
    assert tool.get("/api/section", params={"section": "shop"}).status_code == 401
    assert protected.get("/api/section", params={"section": "none"}).status_code == 404


def test_a_whole_section_is_asked_for_once(protected, tool):
    put(protected, "bank", "user", "PLAINTEXT-4")
    h = headers(new(protected, sections=["*"]))
    protected.put("/api/meta/section", json={"section": "bank", "ask": True})
    question, res = answered(protected, True, 0, lambda: tool.get("/api/section", params={"section": "bank"}, headers=h))
    assert question["action"] == "section" and question["ref"] == "bank" and len(res.json()) == 2


# ---------------------------------------------------------- last and unusual use


def history(who, *days):
    """Replace the log with `count` reads on each (days ago, count)."""
    from local_agent_hub import state

    log = state.store.log
    entries = [{"at": f"{day(-ago)}T10:00:00+0000", "who": who, "what": "read", "ref": "shop.token"} for ago, count in days for _ in range(count)]
    log._write([log._sealed(json.dumps(entry)) for entry in entries])


def test_last_use_is_shown(protected, tool):
    h = headers(new(protected))
    assert listed(protected)["last_used"] is None
    read(tool, "shop", "token", headers=h)
    assert listed(protected)["last_used"].startswith(TODAY.isoformat())


def test_a_new_token_does_not_inherit_the_use_of_a_deleted_one(protected, tool):
    read(tool, "shop", "token", headers=headers(new(protected)))
    protected.delete("/api/tokens/" + listed(protected)["id"])
    new(protected)
    assert listed(protected)["last_used"] is None


@pytest.mark.parametrize("days, unusual", [
    ([(1, 5), (0, 30)], True),
    ([(1, 5), (0, 20)], False),  # small numbers say nothing
    ([(3, 40), (1, 2), (0, 100)], False),  # it has been this busy before
    ([(3, 40), (0, 121)], True),
    ([(0, 500)], False),  # a new token has no usual amount yet
])
def test_unusual_use(protected, days, unusual):
    new(protected)
    history("script", *days)
    assert listed(protected)["unusual"] is unusual


def test_trimming_the_log_forgets_neither_the_last_use_nor_the_usual_amount(protected, monkeypatch):
    from local_agent_hub import activity, state

    monkeypatch.setattr(activity, "MAX_BYTES", 60_000)
    for name in ("quiet", "steady", "sudden"):
        new(protected, name)
    log = state.store.log
    entry = lambda who, ago: log._sealed(json.dumps({"at": f"{day(-ago)}T10:00:00+0000", "who": who, "what": "read", "ref": "shop.token"}))  # noqa: E731
    log._write([entry("quiet", 9), *[entry("steady", 2)] * 150, *[entry("sudden", 1)] * 5])
    for _ in range(400):
        log.add("steady", "read", "shop.token")
        log.add("sudden", "read", "shop.token")
    assert log.file.stat().st_size <= 61_000
    assert listed(protected, "quiet")["last_used"].startswith(day(-9))
    assert listed(protected, "steady")["unusual"] is False  # 400 is less than three times 150
    assert listed(protected, "sudden")["unusual"] is True
    assert {e["what"] for e in protected.get("/api/log").json()} == {"read"}  # the counts are not events


def test_the_requests_of_the_last_14_days_are_counted(protected):
    new(protected)
    assert listed(protected)["days"] == [0] * 14
    history("script", (14, 7), (13, 2), (5, 4), (0, 3))
    assert listed(protected)["days"] == [2, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 3]  # oldest first, today last


def test_trimming_the_log_keeps_the_last_14_days(protected, monkeypatch):
    from local_agent_hub import activity, state

    monkeypatch.setattr(activity, "MAX_BYTES", 60_000)
    new(protected)
    history("script", (40, 90), (30, 1), *((ago, ago + 1) for ago in range(13, 0, -1)))
    for _ in range(600):
        state.store.log.add("script", "read", "shop.token")
    assert state.store.log.file.stat().st_size <= 62_000
    assert listed(protected)["days"] == [*range(14, 1, -1), 600]
    assert listed(protected)["unusual"] is True  # 600 against 90, the busiest day, 40 days ago


def test_a_whole_section_counts_as_one_request(protected, tool):
    for n in range(30):
        put(protected, "shop", f"k{n}", "x")
    h = headers(new(protected))
    history("script", (1, 3))
    assert len(tool.get("/api/section", params={"section": "shop"}, headers=h).json()) == 31
    assert listed(protected)["unusual"] is False


def test_long_names_cannot_fill_the_log(protected, tool):
    from local_agent_hub import state

    h, size = headers(new(protected)), state.store.log.file.stat().st_size
    assert put(tool, "shop", "k" * 100_000, "x", headers=h).status_code == 422
    assert read(tool, "bank", "k" * 50_000, headers=h).status_code == 403
    assert state.store.log.file.stat().st_size - size < 1500


def test_text_that_cannot_be_saved_is_refused_without_a_question(protected, tool, monkeypatch):
    """A question about it could not even be shown, and would hide all others."""
    from local_agent_hub import access

    h = headers(new(protected, write=True))
    protected.put("/api/meta/section", json={"section": "shop", "ask": True})
    monkeypatch.setattr(access, "ASK_SECONDS", 0.1)
    for body in ('{"section": "shop", "key": "\\ud800", "value": ""}', '{"section": "shop", "key": "a:b", "value": ""}',
                 '{"section": "shop", "key": "a", "value": "\\ud800"}'):
        assert tool.post("/api/secret", content=body, headers={**h, "Content-Type": "application/json"}).status_code == 400


def test_a_refused_change_is_logged_whatever_its_name(protected, tool):
    from local_agent_hub import state

    assert put(tool, "shop", "a:b", "x", headers=headers(new(protected))).status_code == 403
    assert protected.get("/api/log").json()[0]["ref"] == "shop.a:b"
    state.store.log.add("script", "denied", "t\ud800")  # must not fail, whatever a tool sends
    assert protected.get("/api/log").json()[0]["ref"] == "t?"


def test_a_token_deleted_while_it_waits_gets_nothing(protected, tool):
    from local_agent_hub import state

    h = headers(new(protected, sections=["*"]))
    protected.put("/api/meta/section", json={"section": "bank", "ask": True})

    def forget_then_ask():  # the token goes between the check of the request and its question
        real = state.gate.identify
        def identify(request, vault):
            caller = real(request, vault)
            if caller and not caller.owner:
                vault.delete_token("browser", caller.token)
            return caller
        state.gate.identify = identify
        try:
            return read(tool, "bank", "pin", headers=h)
        finally:
            del state.gate.identify
    _, res = answered(protected, True, 0, forget_then_ask)
    assert res.status_code == 403


def test_refused_attempts_count_as_use(protected, tool):
    h = headers(new(protected))
    history("script", (2, 1))
    for _ in range(21):
        read(tool, "bank", "pin", headers=h)
    assert listed(protected)["unusual"] is True


def test_damaged_log_lines_do_not_get_in_the_way(protected, tool, monkeypatch):
    from local_agent_hub import activity, state

    h = headers(new(protected))
    with open(state.store.log.file, "a") as log:
        log.write('5\n{"who": "script"}\n' + "x" * 3000 + "\n")
    monkeypatch.setattr(activity, "MAX_BYTES", 2000)
    for _ in range(3):
        assert read(tool, "shop", "token", headers=h).status_code == 200
    assert listed(protected)["last_used"] and protected.get("/api/log").status_code == 200
