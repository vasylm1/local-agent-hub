# SPDX-License-Identifier: AGPL-3.0-or-later
"""local-agent-hub: start the app, then open http://127.0.0.1:8766

  local-agent-hub          your own vault, in ~/.secrets
  local-agent-hub --demo   made-up data in a temporary folder, gone when you stop it

PORT            another port
SECRETS_HOST    another address to listen on; keep 127.0.0.1 unless you know why
ALLOWED_HOSTS   names or addresses the browser may use, besides 127.0.0.1 and localhost
SECRETS_DIR     where the vault is kept
"""

import os
import signal
import sys
import tempfile


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv not in ([], ["--demo"]):
        print(__doc__.strip())
        return 0 if argv[0] in ("-h", "--help") else 2
    if not argv:
        return serve()
    from . import demo

    # Without this a plain stop signal would end the process before the folder is removed.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    with tempfile.TemporaryDirectory(prefix="local-agent-hub-demo-") as folder:
        demo.fill(folder)
        return serve(demo=True)


def serve(demo=False):
    import uvicorn

    host, port = os.environ.get("SECRETS_HOST", "127.0.0.1"), int(os.environ.get("PORT", "8766"))
    from . import app, guard, state

    print(f"Open http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}  (vault: {state.SECRETS_DIR}, stop: Ctrl+C)", flush=True)
    if host not in guard.LOCAL_HOSTS and not demo and not state.store.protected:
        print("Warning: without a master password, everyone who can reach this address can read the vault.", file=sys.stderr, flush=True)
    uvicorn.run(app.app, host=host, port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
