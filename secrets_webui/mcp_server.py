# SPDX-License-Identifier: AGPL-3.0-or-later
"""MCP server (stdio): lets an AI tool use secrets without seeing them.

There is deliberately no tool that returns a value. Commands run on this
machine with the values in environment variables, and the values are hidden in
the output. A command chosen by the AI can still send a value somewhere, so
give the token few sections and mark sensitive ones as "ask me first".
"""

import json
import subprocess
import sys

from . import __version__, client

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_OUTPUT = 100_000
REFS = {"type": "object", "additionalProperties": {"type": "string"}}

TOOLS = [
    {
        "name": "list_secrets",
        "description": "List the names of the secrets you may use, as section.key. Values are never returned.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "run_with_secrets",
        "description": (
            "Run a command on this machine with secrets in environment variables. The values are replaced by [hidden] in "
            "the output. No shell is used, so for $NAME to work call one: [\"sh\", \"-c\", \"curl -H \\\"Authorization: "
            "Bearer $TOKEN\\\" https://...\"]. The person may be asked to approve a secret first."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "command": {"type": "array", "items": {"type": "string"}, "minItems": 1, "description": "Program and arguments"},
                "env": {**REFS, "description": "Variable name to section.key, for example {\"TOKEN\": \"github.token\"}"},
                "files": {**REFS, "description": "Like env, but the variable holds the path of a temporary file with the value"},
                "cwd": {"type": "string", "description": "Folder to run in"},
                "timeout": {"type": "integer", "minimum": 1, "maximum": 600, "description": "Seconds, 60 by default"},
            },
            "required": ["command"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": True},
    },
]


def list_secrets(_):
    return "\n".join(client.names()) or "There are no secrets you may use."


def run_with_secrets(args):
    command, env, files = args.get("command"), args.get("env") or {}, args.get("files") or {}
    timeout, cwd = args.get("timeout", 60), args.get("cwd")
    if not (isinstance(command, list) and command and all(isinstance(c, str) for c in command)):
        raise client.Problem("command must be a list of texts")
    for refs in (env, files):
        if not isinstance(refs, dict) or not all(k.isidentifier() and isinstance(v, str) for k, v in refs.items()):
            raise client.Problem("env and files must map variable names to section.key")
    if cwd is not None and not isinstance(cwd, str):
        raise client.Problem("cwd must be a folder")
    if type(timeout) is not int or not 1 <= timeout <= 600:
        raise client.Problem("timeout must be between 1 and 600 seconds")
    out = []
    code = client.run(command, env, files, out.append, out.append, timeout=timeout, stdin=subprocess.DEVNULL, cwd=cwd)
    text = "".join(out)
    if len(text) > MAX_OUTPUT:
        text = text[:MAX_OUTPUT] + "\n(output shortened)"
    return f"exit code {code}\n{text}"


def answer(message):
    method, params = message.get("method"), message.get("params") or {}
    if method == "initialize":
        wanted = params.get("protocolVersion")
        return {"protocolVersion": wanted if wanted in PROTOCOLS else PROTOCOLS[0], "capabilities": {"tools": {}},
                "serverInfo": {"name": "secrets-webui", "version": __version__}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        tool = {"list_secrets": list_secrets, "run_with_secrets": run_with_secrets}.get(params.get("name"))
        try:
            if not tool:
                raise client.Problem(f"unknown tool {params.get('name')}")
            text, failed = tool(params.get("arguments") or {}), False
        except client.Problem as err:
            text, failed = str(err), True
        except Exception as err:  # one strange request must not end the server
            text, failed = f"the request could not be handled ({type(err).__name__})", True
        return {"content": [{"type": "text", "text": text}], "isError": failed}
    return None


def main():
    with client.tidy_stop():
        serve()


def serve():
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
            number = message.get("id")
        except (ValueError, AttributeError):
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "not valid JSON"}}
        else:
            if number is None:
                continue  # a notification needs no answer
            result = answer(message)
            reply = {"jsonrpc": "2.0", "id": number}
            reply.update({"result": result} if result is not None else {"error": {"code": -32601, "message": "unknown method"}})
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
