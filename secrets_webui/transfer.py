# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read exports of other tools, and write one section as a .env file."""

import csv
import io
import json
import re
import zipfile
from pathlib import PurePath

MAX_BYTES = 10_000_000
ESCAPES = {"n": "\n", "r": "\r", "t": "\t"}


class Unreadable(Exception):
    """The file is not one of the known formats; the message says why."""


def read(filename, data):
    """{section: {key: value}} from a .env, Bitwarden or 1Password file."""
    suffix = PurePath(filename).suffix.lower()
    if len(data) > MAX_BYTES:
        raise Unreadable("the file is larger than 10 MB")
    try:
        if suffix == ".1pux" or data[:2] == b"PK":
            items = _onepux(data)
        elif suffix == ".json":
            items = _bitwarden(json.loads(data.decode("utf-8-sig")))
        elif suffix == ".csv":
            items = _csv(data.decode("utf-8-sig"))
        else:
            name = PurePath(filename).name
            section = name.removesuffix(".env").strip(".") or "env"
            items = [(section, _env(data.decode("utf-8-sig")))]
    except Unreadable:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile, csv.Error):
        raise Unreadable("the file could not be read") from None
    out = {}
    for title, values in items:
        values = {_key_name(k): v for k, v in values.items() if isinstance(v, str) and (v or suffix not in (".csv", ".json", ".1pux"))}
        if not values:
            continue
        name = base = re.sub(r"[.\r\n]", "_", title or "").strip() or "import"
        count = 1
        while name in out:
            count += 1
            name = f"{base} {count}"
        out[name] = values
    if not out:
        raise Unreadable("no secrets found in the file")
    return out


def _key_name(name):
    return re.sub(r"[:\r\n]", "_", name).strip().lstrip("#").strip() or "value"


# ------------------------------------------------------------------------ .env

_ENV_LINE = re.compile(
    r"""^[ \t]*(?:export[ \t]+)?([A-Za-z_][\w.-]*)[ \t]*=[ \t]*
        (?:"((?:[^"\\]|\\.)*)"|'([^']*)'|([^\r\n]*?))(?:[ \t]+\#[^\r\n]*)?[ \t]*\r?$""",
    re.MULTILINE | re.VERBOSE | re.DOTALL)


def _env(text):
    out = {}
    for name, double, single, bare in _ENV_LINE.findall(text):
        if double:
            out[name] = re.sub(r"\\(.)", lambda m: ESCAPES.get(m[1], m[1]), double, flags=re.DOTALL)
        else:
            out[name] = single or bare
    return out


def env_names(keys):
    """A valid, unique variable name for every key."""
    out, used = {}, set()
    for key in keys:
        name = base = re.sub(r"[^A-Za-z0-9_]", "_", key).upper()
        if not name or name[0].isdigit():
            name = base = "_" + name
        count = 1
        while name in used:
            count += 1
            name = f"{base}_{count}"
        used.add(name)
        out[key] = name
    return out


def to_env(values):
    """Text that both this module and a shell read back unchanged."""
    lines = []
    for key, name in env_names(values).items():
        quoted = re.sub(r'([\\"$`])', r"\\\1", values[key]).replace("\r", "\\r")
        lines.append(f'{name}="{quoted}"\n')
    return "".join(lines)


# ---------------------------------------------------------- password managers


def _bitwarden(doc):
    if not isinstance(doc, dict) or "items" not in doc and not doc.get("encrypted"):
        raise Unreadable("this JSON file is not a Bitwarden export")
    if doc.get("encrypted"):
        raise Unreadable("this Bitwarden export is encrypted; export it again as plain .json")
    out = []
    for item in doc["items"]:
        login = item.get("login") or {}
        uris = login.get("uris") or []
        values = {"username": login.get("username"), "password": login.get("password"), "totp": login.get("totp"),
                  "url": uris[0].get("uri") if uris else None, "notes": item.get("notes")}
        for part in ("card", "identity", "sshKey"):
            values.update(item.get(part) or {})
        for extra in item.get("fields") or []:
            values[extra.get("name") or "field"] = extra.get("value")
        out.append((item.get("name"), values))
    return out


CSV_COLUMNS = {
    "bitwarden": {"title": "name", "username": "login_username", "password": "login_password", "totp": "login_totp",
                  "url": "login_uri", "notes": "notes"},
    "1password": {"title": "title", "username": "username", "password": "password", "totp": "otpauth", "url": "url",
                  "notes": "notes"},
}


def _csv(text):
    rows = [{(k or "").strip().lower(): v for k, v in row.items()} for row in csv.DictReader(io.StringIO(text, newline=""))]
    columns = next((c for c in CSV_COLUMNS.values() if rows and c["title"] in rows[0] and c["password"] in rows[0]), None)
    if not columns:
        raise Unreadable("this CSV file is not a Bitwarden or 1Password export")
    return [(row[columns["title"]], {k: row.get(c) for k, c in columns.items() if k != "title"}) for row in rows]


def _onepux(data):
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        with zf.open("export.data") as part:
            raw = part.read(MAX_BYTES * 5 + 1)
    if len(raw) > MAX_BYTES * 5:
        raise Unreadable("the file is too large")
    out = []
    for account in json.loads(raw)["accounts"]:
        for vault in account["vaults"]:
            for item in vault["items"]:
                item = item.get("item", item)
                details, overview = item.get("details") or {}, item.get("overview") or {}
                values = {f["designation"]: f.get("value") for f in details.get("loginFields") or [] if f.get("designation")}
                values.update(password=values.get("password") or details.get("password"),
                              url=overview.get("url"), notes=details.get("notesPlain"))
                for section in details.get("sections") or []:
                    for f in section.get("fields") or []:
                        value = next(iter((f.get("value") or {}).values()), None)
                        if isinstance(value, dict):  # for example an SSH key
                            value = value.get("privateKey")
                        values[f.get("title") or f.get("id") or "field"] = str(value) if isinstance(value, (int, float)) else value
                out.append((overview.get("title"), values))
    return out
