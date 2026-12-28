# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fetch secrets from the running app and hand them to a program. Standard library only."""

import base64
import codecs
import contextlib
import json
import os
import subprocess
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request

HIDDEN = "[hidden]"
WAIT_SECONDS = 75  # longer than the browser question stays open


class Problem(Exception):
    """Something the user can fix; the message says what."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


# No proxy and no redirects: the token must not leave this machine.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def _get(path, **params):
    base = os.environ.get("SECRETS_URL", "http://127.0.0.1:8766").rstrip("/")
    if urllib.parse.urlsplit(base).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise Problem("SECRETS_URL must be a local address")
    headers = {}
    if os.environ.get("SECRETS_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["SECRETS_TOKEN"]
    request = urllib.request.Request(f"{base}{path}?{urllib.parse.urlencode(params)}", headers=headers)
    try:
        with _opener.open(request, timeout=WAIT_SECONDS) as res:
            return json.load(res)
    except urllib.error.HTTPError as err:
        try:
            detail = json.load(err)["detail"]
        except (ValueError, KeyError):
            detail = err.reason
        if err.code == 401:
            detail = "set SECRETS_TOKEN to a valid token; create one on the Protection page"
        raise Problem(detail) from None
    except OSError:
        raise Problem(f"the app is not running at {base}") from None


def names():
    return [f"{section}.{key}" for section, keys in _get("/api/sections").items() for key in keys]


def value(ref):
    section, dot, key = ref.partition(".")
    if not (section and dot and key):
        raise Problem(f"'{ref}' should look like section.key")
    try:
        return _get("/api/secret", section=section, key=key)["value"]
    except Problem as err:
        raise Problem(f"{ref}: {err}") from None


@contextlib.contextmanager
def environment(env, files):
    """The process environment plus the secrets. Files are removed at the end."""
    values = {name: value(ref) for name, ref in {**env, **files}.items()}
    if any("\0" in values[name] for name in env):
        raise Problem("a value contains a NUL character and can only be passed as a file")
    with tempfile.TemporaryDirectory(prefix="secret-") as folder:  # mode 700
        extra = {name: values[name] for name in env}
        for number, name in enumerate(files):
            path = os.path.join(folder, str(number))
            with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", newline="") as out:
                out.write(values[name])
            extra[name] = path
        child = {k: v for k, v in os.environ.items() if k != "SECRETS_TOKEN"}
        yield {**child, **extra}, list(values.values())


class Hider:
    """Replaces values, and their common encodings, in text that arrives in pieces."""

    def __init__(self, values):
        found = set()
        for v in values:
            if not v.strip():
                continue
            raw = v.encode("utf-8")
            found |= {v, v.strip(), json.dumps(v)[1:-1], json.dumps(v, ensure_ascii=False)[1:-1], urllib.parse.quote(v, safe=""),
                      urllib.parse.quote_plus(v), base64.b64encode(raw).decode(), base64.urlsafe_b64encode(raw).decode(), raw.hex()}
            found |= {line for line in v.splitlines() if len(line) >= 8}  # parts of a key file
        self.words = sorted(found, key=len, reverse=True)
        self.rest = ""

    def feed(self, text, last=False):
        text = self.rest + text
        for word in self.words:
            text = text.replace(word, HIDDEN)
        # Hold back an ending that could be the start of a value.
        hold = 0 if last else max((n for w in self.words for n in range(min(len(w) - 1, len(text)), 0, -1)
                                   if text.endswith(w[:n])), default=0)
        self.rest = text[len(text) - hold:]
        return text[:len(text) - hold]


def run(command, env, files, write_out, write_err, timeout=None, stdin=None, cwd=None):
    """Run command, passing its output on with the values hidden. Returns the exit code."""
    with environment(env, files) as (full_env, values):
        try:
            proc = subprocess.Popen(command, env=full_env, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    cwd=cwd, start_new_session=timeout is not None)
        except (OSError, ValueError) as err:
            raise Problem(f"could not start {command[0]}: {getattr(err, 'strerror', None) or err}") from None

        def pump(pipe, write):
            hider, decode = Hider(values), codecs.getincrementaldecoder("utf-8")("replace")
            while chunk := pipe.read1(65536):
                write(hider.feed(decode.decode(chunk)))
            write(hider.feed(decode.decode(b"", True), last=True))

        threads = [threading.Thread(target=pump, args=a, daemon=True) for a in ((proc.stdout, write_out), (proc.stderr, write_err))]
        for thread in threads:
            thread.start()
        try:
            code = proc.wait(timeout)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(OSError):
                os.killpg(proc.pid, 9)
            proc.wait()
            raise Problem(f"stopped after {timeout} seconds") from None
        except KeyboardInterrupt:
            code = proc.wait()
        for thread in threads:
            thread.join(5)
        return code
