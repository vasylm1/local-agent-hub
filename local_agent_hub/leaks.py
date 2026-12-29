# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finds saved values in a text and puts their names there instead."""

import base64
import html
import json
import re
import urllib.parse

MIN_LENGTH = 8  # shorter values are also part of ordinary words
LONG = 16  # so long a word with letters and digits is no ordinary word
SECRET_WORDS = {"password", "passwd", "pass", "pwd", "passphrase", "secret", "token", "tocken", "key", "keys", "apikey", "api", "auth",
                "credential", "credentials", "pin", "code", "codes", "jwt"}
OPEN_WORDS = {"url", "uri", "host", "hostname", "server", "domain", "address", "ip", "port", "region", "endpoint", "database", "db",
              "user", "username", "login", "email", "mail", "name", "id", "uuid", "path", "folder", "point", "mount", "engine", "model",
              "provider", "profile", "environment", "env", "timezone", "type", "version", "image"}
ADDRESS = re.compile(r"[a-z][a-z0-9+.-]*://\S+", re.IGNORECASE)
PLAIN = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+|[~.]{0,2}/[\w./ -]+|[\d.:]+|[a-z _./-]+", re.ASCII)  # mail address, path, number or IP, words
MIXED = re.compile(r"(?=.*\d)(?=.*[A-Za-z])", re.DOTALL)


def marker(ref):
    return f"[hidden: {ref}]"


def _words(name):
    return [w for w in re.split(r"[^a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", name).lower()) if w]


def _address_parts(address):
    """The parts of an address that open something: a password, a token in front of the @, a long random part, ?token=..."""
    try:
        parts = urllib.parse.urlsplit(address)
        user, password = parts.username or "", parts.password or ""
        asked = [pair for text in (parts.query, parts.fragment) for pair in urllib.parse.parse_qsl(text)]
    except ValueError:
        return []
    out = [password, user if MIXED.match(user) and not password else ""]
    out += [value for name, value in asked if SECRET_WORDS.intersection(_words(name)) or _is_long(value)]
    out += [part for part in parts.path.split("/") if _is_long(part)]
    return [form for part in out if len(part) >= MIN_LENGTH for form in {part, urllib.parse.unquote(part)}]


def _is_long(word):
    return len(word) >= LONG and bool(MIXED.match(word)) and "." not in word or len(word) >= 40


def _pieces(section, key, value, names):
    """What to look for: the whole value, and the parts that open something. Nothing when it is no secret."""
    value, words = value.strip(), _words(key)
    lines = [line.strip() for line in value.splitlines()]
    secret = bool(SECRET_WORDS.intersection(words + _words(section)))
    if len(lines) > 1 or len(value) > 60 and re.search(r"[\s{]", value):  # a key file, a config file or a list
        found = [part for line in lines for part in re.split(r"""[\s"'=:,;{}\[\]]+|\\n""", line) if _is_long(part) and not part.startswith("//")]
        if not found and secret:
            found = [line for line in lines if len(line) >= MIN_LENGTH and not line.startswith("-----")]
        return found if len(lines) > 1 or not (secret or found) else [value, *found]
    if len(value) < MIN_LENGTH or value.casefold() in names:
        return []
    if ADDRESS.fullmatch(value):
        found = _address_parts(value)
        return [value, *found] if found else []
    if SECRET_WORDS.intersection(words):
        return [] if words[-1] in OPEN_WORDS and ("@" in value or PLAIN.fullmatch(value)) else [value]
    if words and words[-1] in OPEN_WORDS:
        return []
    return [value] if (secret or MIXED.match(value) or len(value) >= LONG) and (secret or not PLAIN.fullmatch(value)) else []


def _base64(raw):
    """How the bytes look inside a longer base64 text: there are three ways, by what stands before them."""
    for before in range(3):
        text = base64.b64encode(b"\0" * before + raw).decode()
        end = len(text.rstrip("=")) - ((before + len(raw)) % 3 != 0)  # the last character also depends on what follows
        part = text[(0, 2, 3)[before]:end]
        if len(part) >= MIN_LENGTH:
            yield from (part, part.replace("+", "-").replace("/", "_"))


def _forms(text):
    raw = text.encode("utf-8")
    in_json = [json.dumps(text)[1:-1], json.dumps(text, ensure_ascii=False)[1:-1]]
    in_json += [form.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e") for form in in_json]  # as Go writes it
    in_json += [form.replace("/", "\\/") for form in in_json]  # as PHP writes it
    in_url = [urllib.parse.quote(text, safe=safe) for safe in ("", "/", "!'()*")] + [urllib.parse.quote_plus(text)]
    yield from (text, *in_json, *in_url, *(re.sub(r"%..", lambda m: m[0].lower(), form) for form in in_url),
                html.escape(text), html.escape(text, quote=False), raw.hex(), raw.hex().upper())
    yield from _base64(raw)


class Shield:
    """Knows the values worth hiding. watched and skipped are names."""

    def __init__(self, secrets):
        self.secrets = secrets
        self.watched, self.skipped = [], []
        names = {name.casefold() for section, values in secrets.items() for name in (section, *values)}
        forms = {}
        for section, values in secrets.items():
            for key, value in values.items():
                ref = f"{section}.{key}"
                pieces = _pieces(section, key, value, names)
                (self.watched if pieces else self.skipped).append(ref)
                for piece in pieces:
                    for form in _forms(piece):
                        forms.setdefault(form, ref)
        self._forms = sorted(forms.items(), key=lambda item: len(item[0]), reverse=True)

    def hide(self, *texts):
        """(text, names found), or with several texts ([text, ...], names found)."""
        found, out = {}, []
        for text in texts:
            for form, ref in self._forms:
                if form in text:
                    text = text.replace(form, marker(ref))
                    found[ref] = True
            out.append(text)
        return (out if len(texts) != 1 else out[0]), list(found)
