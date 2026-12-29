# SPDX-License-Identifier: AGPL-3.0-or-later
"""secret: use a secret in a command without showing it.

  secret list
  secret run TOKEN=github.token -- sh -c 'printf "Authorization: Bearer %s" "$TOKEN" | curl -H @- https://api.github.com/user'
  secret run --section github -- ./deploy.sh
  secret run --file KEY=server.ssh_key -- sh -c 'ssh -i "$KEY" me@server'
  secret exec API_KEY=openai.api_key -- some-interactive-program
  secret set github.token < new-token.txt

--section  passes a whole section in one request; github.token becomes GITHUB_TOKEN
run   hides the values in everything the command prints
exec  replaces itself with the command and hides nothing; for interactive programs
set   saves what it reads, without the last line break; needs a token that may write

SECRETS_TOKEN  token from the API page, needed when a master password is set
SECRETS_URL    address of the app, http://127.0.0.1:8766 by default
"""

import getpass
import os
import sys

from . import client


def _assignments(args):
    env, files, sections, target = {}, {}, [], None
    args = iter(args)
    for arg in args:
        if arg == "--section":
            sections.append(next(args, ""))
            if not sections[-1]:
                raise client.Problem("put the name of a section after --section")
            continue
        if arg == "--file":
            target = files
            continue
        name, equals, ref = arg.partition("=")
        if not equals or not name.isidentifier() or "." not in ref:
            raise client.Problem(f"'{arg}' should look like NAME=section.key")
        (env if target is None else target)[name] = ref
        target = None
    return env, files, sections


def _writer(stream):
    def write(text):
        try:
            stream.write(text)
            stream.flush()
        except BrokenPipeError:
            # The reader is gone. Without this Python complains once more when it ends.
            os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
            raise
    return write


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    try:
        if argv == ["list"]:
            print("\n".join(client.names()))
            return 0
        if argv[0] == "set" and len(argv) == 2:
            text = getpass.getpass(f"{argv[1]}: ") if sys.stdin.isatty() else sys.stdin.read()
            text = text.removesuffix("\n").removesuffix("\r")
            if not text:  # often a command before the pipe that failed
                raise client.Problem("the input is empty, so nothing was saved")
            client.save(argv[1], text)
            return 0
        if argv[0] not in ("run", "exec"):
            raise client.Problem(f"unknown command '{argv[0]}'; see secret --help")
        if "--" not in argv or argv[-1] == "--":
            raise client.Problem("put the command after --")
        cut = argv.index("--")
        env, files, sections = _assignments(argv[1:cut])
        command = argv[cut + 1:]
        if argv[0] == "run":
            with client.tidy_stop():
                return client.run(command, env, files, _writer(sys.stdout), _writer(sys.stderr), sections)
        if files:
            raise client.Problem("--file works only with run, which removes the file afterwards")
        with client.environment(env, {}, sections) as (full_env, _):
            pass
        try:
            os.execvpe(command[0], command, full_env)
        except OSError as err:
            raise client.Problem(f"could not start {command[0]}: {err.strerror}") from None
    except client.Problem as err:
        print(f"secret: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
