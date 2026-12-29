# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fetch secrets from the running app and hand them to a program. Standard library only."""

import base64
import codecs
import contextlib
import http.client
import json
import os
import signal
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .transfer import env_names

HIDDEN = "[hidden]"
WAIT_SECONDS = 75  # longer than the browser question stays open


class Problem(Exception):
    """Something the user can fix; the message says what."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


# No proxy and no redirects: the token must not leave this machine.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def address():
    return os.environ.get("SECRETS_URL", "http://127.0.0.1:8766").rstrip("/")


def call(path, body=None, wait=WAIT_SECONDS, **params):
    base = address()
    if urllib.parse.urlsplit(base).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise Problem("SECRETS_URL must be a local address")
    headers = {"Content-Type": "application/json"} if body else {}
    if os.environ.get("SECRETS_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["SECRETS_TOKEN"]
    data = json.dumps(body).encode("utf-8", "surrogatepass") if body else None
    request = urllib.request.Request(f"{base}{path}?{urllib.parse.urlencode(params)}", data, headers)
    try:
        with _opener.open(request, timeout=wait) as res:
            return json.load(res)
    except urllib.error.HTTPError as err:
        try:
            detail = json.load(err)["detail"]
            if not isinstance(detail, str):  # a list for programs
                detail = "the app does not accept this name or value"
        except (ValueError, KeyError):
            detail = err.reason
        if err.code == 401:
            detail = "set SECRETS_TOKEN to a valid token; create one on the API page"
        raise Problem(detail) from None
    except OSError:
        raise Problem(f"the app is not running at {base}") from None
    except (http.client.HTTPException, ValueError):
        raise Problem(f"the answer from {base} is broken") from None


def names(wait=WAIT_SECONDS):
    return [f"{section}.{key}" for section, keys in call("/api/sections", wait=wait).items() for key in keys]


def _parts(ref):
    section, dot, key = ref.partition(".")
    if not (section and dot and key):
        raise Problem(f"'{ref}' should look like section.key")
    return {"section": section, "key": key}


@contextlib.contextmanager
def _about(ref):
    """Say which secret or section a problem is about."""
    try:
        yield
    except Problem as err:
        raise Problem(f"{ref}: {err}") from None


def value(ref):
    with _about(ref):
        return call("/api/secret", **_parts(ref))["value"]


def section(name):
    """{variable: value} of a whole section, in one request. Section github, key token: GITHUB_TOKEN."""
    with _about(name):
        values = call("/api/section", section=name)
    names = env_names(f"{name}_{key}" for key in values)
    return dict(zip(names.values(), values.values(), strict=True))


def save(ref, text):
    with _about(ref):
        call("/api/secret", {**_parts(ref), "value": text})


@contextlib.contextmanager
def tidy_stop():
    """Turn the usual stop signals into a normal end, so temporary files are removed first."""
    def stop(number, _):
        raise SystemExit(128 + number)

    signals = [s for s in (getattr(signal, name, None) for name in ("SIGTERM", "SIGHUP")) if s]
    # One that is ignored stays ignored: that is how nohup works.
    before = {s: signal.signal(s, stop) for s in signals if signal.getsignal(s) != signal.SIG_IGN}
    try:
        yield
    finally:
        for s, handler in before.items():
            signal.signal(s, handler)


@contextlib.contextmanager
def environment(env, files, sections=()):
    """The process environment plus the secrets. Files are removed at the end."""
    values = {}
    for name in sections:
        found = section(name)
        if double := values.keys() & found.keys():
            raise Problem(f"two of the sections make the same variable: {', '.join(sorted(double))}")
        values.update(found)
    env = {**dict.fromkeys(values), **env}  # what is named by hand wins
    values.update({name: value(ref) for name, ref in {**env, **files}.items() if ref})
    if any("\0" in values[name] for name in env):
        raise Problem("a value contains a NUL character and can only be passed as a file")
    with tempfile.TemporaryDirectory(prefix="secret-") as folder:  # mode 700
        extra = {name: values[name] for name in env}
        for number, name in enumerate(files):
            path = os.path.join(folder, str(number))
            with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", newline="") as out:
                text = values[name]
                out.write(text if "\n" not in text.strip() or text.endswith("\n") else text + "\n")  # ssh refuses a key without the last one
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


class _Pump(threading.Thread):
    """Passes one output of the command on, with the values hidden."""

    def __init__(self, pipe, write, values):
        super().__init__(daemon=True)
        self.pipe, self.write, self.values = pipe, write, values
        self.waiting_since = None  # set while the command has nothing to say
        self.start()

    def run(self):
        hider, decode = Hider(self.values), codecs.getincrementaldecoder("utf-8")("replace")
        try:
            while chunk := self._read():
                self.write(hider.feed(decode.decode(chunk)))
            self.write(hider.feed(decode.decode(b"", True), last=True))
        except (OSError, ValueError):  # nobody reads our output any more
            self.pipe.close()  # so the command notices, as in a normal pipe

    def _read(self):
        self.waiting_since = time.monotonic()
        try:
            return self.pipe.read1(65536)
        finally:
            self.waiting_since = None

    def finish(self):
        """Wait until everything is passed on, but not for a background process that keeps the pipe open."""
        while self.is_alive():
            self.join(0.2)
            since = self.waiting_since
            if since is not None and time.monotonic() - since > 5:
                return


def run(command, env, files, write_out, write_err, sections=()):
    """Run command, passing its output on with the values hidden. Returns the exit code."""
    with environment(env, files, sections) as (full_env, values):
        try:
            proc = subprocess.Popen(command, env=full_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except (OSError, ValueError) as err:
            raise Problem(f"could not start {command[0]}: {getattr(err, 'strerror', None) or err}") from None
        pumps = [_Pump(proc.stdout, write_out, values), _Pump(proc.stderr, write_err, values)]
        try:
            code = proc.wait()
        except KeyboardInterrupt:
            code = proc.wait()
        except SystemExit:  # we were told to stop, so the command stops too
            _end(proc)
            raise
        for pump in pumps:
            pump.finish()
        return 128 - code if code < 0 else code  # as a shell reports a command that was killed


def _end(proc):
    proc.terminate()
    try:
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(3)
    finally:  # also when a second signal arrives while we wait
        proc.kill()
    proc.wait()
