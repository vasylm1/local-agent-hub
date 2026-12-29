"""Import, export, expiry dates and custom looks."""

import base64
import io
import json
import zipfile

import pytest

from local_agent_hub import transfer

ENV = b'''# comment
export TOKEN=abc
EMPTY=
QUOTED="line one\\nline \\"two\\" \\$HOME"
SINGLE='raw $x \\n'
INLINE=value # note
HASH=a#b
MULTI="first
second"
'''
BITWARDEN = json.dumps({"encrypted": False, "folders": [], "items": [
    {"type": 1, "name": "GitHub.com", "notes": "my note", "login": {"username": "me", "password": "pw", "totp": "otp",
     "uris": [{"uri": "https://github.com"}]}, "fields": [{"name": "api: key", "value": "k1", "type": 1}]},
    {"type": 1, "name": "GitHub.com", "login": {"username": "second", "password": "pw2"}},
    {"type": 2, "name": "Note", "notes": "text"}]}).encode()
ONEPASSWORD = b'Title,Url,Username,Password,OTPAuth,Notes\nBank,https://b.example,me,"p,w",,hello\n'


def onepux():
    data = {"accounts": [{"vaults": [{"items": [{"overview": {"title": "Shop", "url": "https://s.example"}, "details": {
        "loginFields": [{"designation": "username", "value": "u"}, {"designation": "password", "value": "p"}],
        "notesPlain": "n", "sections": [{"title": "x", "fields": [{"title": "pin", "value": {"concealed": "42"}}]}]}}]}]}]}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("export.data", json.dumps(data))
    return buf.getvalue()


def test_env():
    assert transfer.read("app.env", ENV) == {"app": {
        "TOKEN": "abc", "EMPTY": "", "QUOTED": 'line one\nline "two" $HOME', "SINGLE": "raw $x \\n", "INLINE": "value",
        "HASH": "a#b", "MULTI": "first\nsecond"}}
    assert list(transfer.read(".env", b"A=1")) == ["env"]


def test_bitwarden_json():
    got = transfer.read("bitwarden.json", BITWARDEN)
    assert got["GitHub_com"] == {"username": "me", "password": "pw", "totp": "otp", "url": "https://github.com",
                                 "notes": "my note", "api_ key": "k1"}
    assert got["GitHub_com 2"]["username"] == "second" and got["Note"] == {"notes": "text"}


def test_encrypted_bitwarden_export_is_explained():
    with pytest.raises(transfer.Unreadable, match="encrypted"):
        transfer.read("b.json", b'{"encrypted": true}')


def test_bitwarden_csv():
    data = b"folder,favorite,type,name,notes,fields,reprompt,login_uri,login_username,login_password,login_totp\n" \
           b"f,,login,Mail,,,0,https://m.example,me,pw,\n"
    assert transfer.read("b.csv", data) == {"Mail": {"username": "me", "password": "pw", "url": "https://m.example"}}


def test_onepassword_csv_and_1pux():
    assert transfer.read("1p.csv", ONEPASSWORD)["Bank"] == {
        "username": "me", "password": "p,w", "url": "https://b.example", "notes": "hello"}
    assert transfer.read("e.1pux", onepux()) == {"Shop": {
        "username": "u", "password": "p", "url": "https://s.example", "notes": "n", "pin": "42"}}


@pytest.mark.parametrize("name,data", [("x.json", b"[]"), ("x.csv", b"a,b\n1,2\n"), ("x.1pux", b"no zip"), ("x.env", b"\xff\xfe"), ("x.env", b"")])
def test_unknown_files_are_refused(name, data):
    with pytest.raises(transfer.Unreadable):
        transfer.read(name, data)


def test_env_export_comes_back_the_same():
    values = {"TOKEN": 'a "b" $c `d` \\ e', "KEY": "one\ntwo\n", "EMPTY": "", "HASH": "a #b", "CR": "a\r\nb"}
    assert transfer.read("x.env", transfer.to_env(values).encode())["x"] == values


def test_env_export_is_safe_for_a_shell(tmp_path):
    import subprocess

    values = {"api key": "$(touch hacked) `touch hacked` \"q\" 'z' \\ end", "api-key": "2", "1st": "3"}
    (tmp_path / "x.env").write_text(transfer.to_env(values))
    out = subprocess.run(["bash", "-c", 'set -a; . ./x.env; printf %s "$API_KEY|$API_KEY_2|$_1ST"'], cwd=tmp_path,
                         capture_output=True, text=True)
    assert out.stdout == values["api key"] + "|2|3" and not (tmp_path / "hacked").exists()


def upload(client, path, data, name="app.env", **extra):
    return client.post(path, json={"filename": name, "data": base64.b64encode(data).decode(), **extra})


def test_import_shows_names_first_and_keeps_existing_values(client):
    client.post("/api/secret", json={"section": "app", "key": "TOKEN", "value": "mine"})
    preview = upload(client, "/api/import/preview", ENV)
    assert {"section": "app", "key": "TOKEN", "exists": True} in preview.json() and "abc" not in preview.text
    assert upload(client, "/api/import", ENV).json() == {"added": 6, "replaced": 0, "skipped": 1}
    assert client.get("/api/secret?section=app&key=TOKEN").json() == {"value": "mine"}
    assert upload(client, "/api/import", ENV, replace=True).json()["replaced"] == 7
    assert client.get("/api/secret?section=app&key=TOKEN").json() == {"value": "abc"}


def test_export(client):
    client.post("/api/secret", json={"section": "app", "key": "api key", "value": "v 1"})
    res = client.get("/api/export", params={"section": "app"})
    assert res.text == 'API_KEY="v 1"\n' and "attachment" in res.headers["content-disposition"]
    assert client.get("/api/export", params={"section": "none"}).status_code == 404


def test_expiry_date(client):
    client.post("/api/secret", json={"section": "app", "key": "a.b", "value": "v"})
    body = {"section": "app", "key": "a.b", "expires": "2027-01-31"}
    assert client.put("/api/meta/key", json=body).status_code == 200
    assert client.get("/api/meta").json()["expires"] == {"app": {"a.b": "2027-01-31"}}
    assert client.put("/api/meta/key", json={**body, "expires": "31.01.2027"}).status_code == 422
    assert client.put("/api/meta/key", json={**body, "key": "none"}).status_code == 404
    client.delete("/api/secret", params={"section": "app", "key": "a.b"})
    assert client.get("/api/meta").json()["expires"] == {}


def test_section_look(client):
    client.post("/api/secret", json={"section": "app", "key": "k", "value": "v"})
    look = {"section": "app", "category": "Side projects", "hue": "pink", "icon": "star"}
    assert client.put("/api/meta/section", json=look).status_code == 200
    assert client.get("/api/meta").json()["style"] == {"app": {"category": "Side projects", "hue": "pink", "icon": "star"}}
    assert client.put("/api/meta/section", json={**look, "hue": "red; }"}).status_code == 422
    assert client.put("/api/meta/section", json={**look, "icon": "../x"}).status_code == 422
    client.put("/api/meta/section", json={"section": "app", "category": "", "hue": "", "icon": ""})
    assert client.get("/api/meta").json()["style"] == {}
