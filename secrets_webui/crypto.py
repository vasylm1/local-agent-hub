# SPDX-License-Identifier: AGPL-3.0-or-later
"""Encrypted vault files.

A random data key encrypts the content (AES-256-GCM). The master password,
stretched with scrypt, only encrypts that data key, so the password can change
without touching the content. A recovery key, when there is one, locks a second
copy of the data key in the same way. Every file carries its own locked keys and
can be opened alone, which is what makes backups usable.
"""

import base64
import json
import os
import re

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

SCRYPT_N = 2**17
MAX_SCRYPT_N = 2**20


class WrongPassword(Exception):
    """The password does not fit, or the file is damaged."""


def _b64(data):
    return base64.b64encode(data).decode("ascii")


def _stretch(password, salt, n):
    return Scrypt(salt=salt, length=32, n=n, r=8, p=1).derive(password.encode("utf-8"))


def seal(key, data, purpose):
    nonce = os.urandom(12)
    return _b64(nonce + AESGCM(key).encrypt(nonce, data, purpose))


def unseal(key, text, purpose):
    raw = base64.b64decode(text)
    try:
        return AESGCM(key).decrypt(raw[:12], raw[12:], purpose)
    except (InvalidTag, ValueError):
        raise WrongPassword from None


def lock_key(key, password):
    """The part of a file header that lets the password recover the data key."""
    salt = os.urandom(16)
    n = SCRYPT_N
    return {"kdf": "scrypt", "n": n, "salt": _b64(salt), "key": seal(_stretch(password, salt, n), key, b"key")}


def unlock_key(lock, password):
    if lock.get("kdf") != "scrypt" or not 2 <= lock["n"] <= MAX_SCRYPT_N:
        raise WrongPassword
    stretched = _stretch(password, base64.b64decode(lock["salt"]), lock["n"])
    return unseal(stretched, lock["key"], b"key")


def new_recovery():
    """160 random bits, in letters and digits that are hard to confuse on paper."""
    text = base64.b32encode(os.urandom(20)).decode("ascii")
    return "-".join(re.findall("....", text))


def recovery_text(typed):
    """What a person typed from paper: spaces, dashes, case and look-alikes do not matter."""
    return re.sub(r"[^A-Z0-9]", "", typed.upper()).translate(str.maketrans("018", "OIB"))


def dump(key, lock, content):
    data = json.dumps(content, ensure_ascii=False).encode("utf-8")
    return json.dumps({"format": "secrets-webui-1", "lock": lock, "data": seal(key, data, b"vault")}).encode("ascii")


def load(key, raw):
    return json.loads(unseal(key, json.loads(raw)["data"], b"vault"))


def lock_of(raw):
    return json.loads(raw)["lock"]
