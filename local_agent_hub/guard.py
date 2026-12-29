# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keeps other websites away from the API.

Without a master password the app trusts whoever can reach 127.0.0.1. A browser
can be tricked into reaching it for a hostile site, so every request is checked:

- Host must be a local name. Stops DNS rebinding, where a site points its own
  domain at 127.0.0.1 to read answers.
- Origin and Sec-Fetch-Site must be this app. Stops other sites from sending
  writes. Command line tools send neither header and are not affected.
"""

import os
import re
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
HOST = re.compile(r"(?:\[([0-9a-f:.]+)\]|([a-z0-9._-]+))(?::\d+)?", re.IGNORECASE)

PAGE_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; "
        "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def allowed_hosts():
    extra = os.environ.get("ALLOWED_HOSTS", "")
    return LOCAL_HOSTS | {h.strip().lower() for h in extra.split(",") if h.strip()}


def _hostname(header):
    """The host in a Host header, or None when the header holds anything else as well."""
    match = HOST.fullmatch(header)
    return (match[1] or match[2]).lower() if match else None


def refusal(path, headers, hosts):
    """Why a request must be refused, or None."""
    host = headers.get("host", "")
    if _hostname(host) not in hosts:
        return "unknown host name; see ALLOWED_HOSTS in the README"
    origin = headers.get("origin")
    if origin is not None and urlsplit(origin).netloc.lower() != host.lower():
        return "cross-origin request refused"
    if path.startswith("/api/") and headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        return "cross-site request refused"
    return None


class LocalOnly:
    def __init__(self, app):
        self.app = app
        self.hosts = allowed_hosts()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in PAGE_HEADERS.items():
                    headers.setdefault(name, value)
                if scope["path"].startswith("/api/"):
                    headers["Cache-Control"] = "no-store"
                else:
                    headers.setdefault("Cache-Control", "no-cache")
            await send(message)

        reason = refusal(scope["path"], Headers(scope=scope), self.hosts)
        target = JSONResponse({"detail": reason}, 403) if reason else self.app
        await target(scope, receive, send_with_headers)
