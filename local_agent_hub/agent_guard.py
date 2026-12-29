# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keeps saved values out of the chats of AI agents, and out of commits.

In Claude Code it hooks into four moments: the start of a session (the output of
the shell runs through `secret hide`), before a tool runs (commands that would
print values are refused), and after it, whether it worked or failed. The values
stay in the app: this side sends a text there and gets it back without them.

It prevents accidents. It does not stop a program that wants to get around it.
Standard library only.
"""

import contextlib
import json
import os
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from . import client
from .errors import Conflict

STEPS = {"SessionStart": ("start", None), "PreToolUse": ("before", "Bash|Read|Write|Edit|MultiEdit|NotebookEdit"),
         "PostToolUse": ("after", "*"), "PostToolUseFailure": ("failed", "*")}
OURS = re.compile(r"\bsecret['\"]? guard (start|before|after|failed)$")
MARKER = re.compile(r"\[hidden: ([^\]\n]{3,300})\]")
WAIT = 8  # seconds for one question to the app
IDLE = 0.05  # seconds between two looks whether the command has ended
PIPE = 1 << 20  # more does not fit into a pipe
CHUNK = 1 << 20
KEEP = 1 << 16  # of a very long line, as a value can go on in the next piece
PICTURE = re.compile(r"[A-Za-z0-9+/=\s]+")
SHELL_MARK = "# Local Agent Hub: hide saved values in what the commands print"
GIT_MARK = "# local-agent-hub: no saved values in a commit"


def tool():
    """The full path of the secret command, or None."""
    beside = Path(sys.executable).with_name("secret")
    return shutil.which("secret") or (str(beside) if beside.exists() else None)


# ---------------------------------------------------------------- the filter


def _utf8(text):
    return text.encode("utf-8", "replace").decode("utf-8")  # half a surrogate pair can't be sent


def hide(texts):
    """({texts}, names found)"""
    answer = client.call("/api/hide", {"texts": [_utf8(t) for t in texts]}, wait=WAIT)
    if not isinstance(answer, dict) or not isinstance(answer.get("found"), list) or len(answer.get("texts") or ()) != len(texts):
        raise client.Problem("the app gave an unknown answer")
    return answer["texts"], answer["found"]


class _Stream:
    """Passes bytes on, line by line, as a value could arrive in two pieces."""

    def __init__(self, out):
        self.out, self.rest, self.works = out, b"", True

    def feed(self, data, last=False):
        data = self.rest + data
        cut = len(data) if last else data.rfind(b"\n") + 1
        if not cut and len(data) > CHUNK:
            data = self._clean(data)
            self.rest = data[-KEEP:]
            return self._write(data[:-KEEP])
        self.rest = data[cut:]
        if cut:
            self._write(self._clean(data[:cut]))

    def _clean(self, data):
        if not self.works:
            return data
        for code in ("utf-8", "latin-1"):
            with contextlib.suppress(UnicodeDecodeError):
                text = data.decode(code)
                break
        try:
            (clean,), found = hide([text])
        except Exception:  # whatever it is, the command matters more; the hook after it says that nothing was checked
            self.works = False
            return data
        return clean.encode(code, "replace") if found else data

    def _write(self, data):
        while data:
            data = data[os.write(self.out, data):]


def stream(done=None):
    """Copy standard input to standard output without the values.

    done is a file. The shell writes into it when its command has ended, and
    waits until it is gone: then everything has been passed on.
    """
    pipe, passed = sys.stdin.fileno(), _Stream(sys.stdout.fileno())
    if done:  # it ends when nobody writes any more, not when the command is stopped
        for name in ("SIGTERM", "SIGINT", "SIGHUP"):
            signal.signal(getattr(signal, name), signal.SIG_IGN)
    try:
        while True:
            if done and _asked(done):
                left = PIPE  # what is in the pipe now; more comes only from a program in the background
                while left > 0 and select.select([pipe], [], [], 0)[0] and (data := os.read(pipe, 1 << 16)):
                    passed.feed(data)
                    left -= len(data)
                passed.feed(b"", last=True)
                done = _gone(done)
            if done and not select.select([pipe], [], [], IDLE)[0]:
                continue
            data = os.read(pipe, 1 << 16)
            if not data:
                break
            passed.feed(data)
        passed.feed(b"", last=True)
    except BrokenPipeError:
        pass
    finally:
        _gone(done)


def _asked(done):
    with contextlib.suppress(OSError):
        return os.path.getsize(done) > 0
    return True


def _gone(done):
    if done:
        with contextlib.suppress(OSError):
            os.unlink(done)


def _shell_lines(command):
    """Run before every command of the agent, in bash or zsh.

    They start the whole command again in a second shell, whose output runs through
    the filter. The first shell only waits, so traps, exec and wait of the command
    work as usual, and nothing is lost at the end.
    """
    return f"""
{SHELL_MARK}
if [ -n "${{_HUB_INSIDE-}}" ]; then unset _HUB_INSIDE; _hub_inside=1; fi
if [ -z "${{_hub_inside-}}" ] && [ -x {command} ]; then
  if [ -n "${{ZSH_VERSION-}}" ]; then _hub_shell=$(command -v zsh); _hub_run=${{ZSH_EXECUTION_STRING-}}; else _hub_shell=${{BASH-}}; _hub_run=${{BASH_EXECUTION_STRING-}}; fi
  if [ -n "$_hub_shell" ] && [ -n "$_hub_run" ] && _hub_done=$(mktemp 2>/dev/null); then
    _HUB_INSIDE=1 "$_hub_shell" -c "$_hub_run" > >(exec {command} hide --done "$_hub_done") 2>&1
    _hub_code=$?; _hub_filter=${{!:-0}}; echo 1 >| "$_hub_done"; _hub_end=$((SECONDS+9))
    while [ -e "$_hub_done" ] && [ $SECONDS -lt $_hub_end ]; do
      if [ "$_hub_filter" != 0 ] && ! kill -0 "$_hub_filter" 2>/dev/null; then break; fi
      sleep 0.02
    done
    exit $_hub_code
  fi
fi
"""


# ------------------------------------------------------------ the four hooks


def _strings(data, found):
    """Collect every text in a JSON value, except pictures."""
    if isinstance(data, str):
        found.append(data)
    elif isinstance(data, list):
        for item in data:
            _strings(item, found)
    elif isinstance(data, dict):
        for key, item in data.items():
            if not (key in ("base64", "data") and isinstance(item, str) and len(item) > 10_000 and PICTURE.fullmatch(item)):
                _strings(item, found)
    return found


def _replaced(data, new):
    if isinstance(data, str):
        return new.get(data, data)
    if isinstance(data, list):
        return [_replaced(item, new) for item in data]
    if isinstance(data, dict):
        return {key: _replaced(item, new) for key, item in data.items()}
    return data


def on_start(event):
    file, command = os.environ.get("CLAUDE_ENV_FILE"), tool()
    if file and command:
        with contextlib.suppress(OSError):
            if SHELL_MARK in Path(file).read_text(encoding="utf-8", errors="replace"):
                return
        with open(file, "a", encoding="utf-8") as out:
            out.write(_shell_lines(shlex.quote(command)))


def on_before(event):
    name, given = event.get("tool_name"), event.get("tool_input") or {}
    if name == "Bash":
        reason = refusal(given.get("command") or "")
    elif name == "Read":
        reason = VAULT_FILE.search(given.get("file_path") or "") and ADVICE
    else:
        reason = _writes_marker(given)
    if reason:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}
    return None


def _writes_marker(given):
    refs = {ref for text in _strings(given, []) for ref in MARKER.findall(text)}
    if not refs:
        return None
    with contextlib.suppress(client.Problem):
        if refs := refs.intersection(client.names(wait=WAIT)):
            return (f"The text contains the placeholder for {', '.join(sorted(refs))}. Writing it would replace the real value in the file. "
                    "Change only the other lines, or ask the person to change this one.")
    return None


def on_after(event):
    response = event.get("tool_response")
    texts = list(dict.fromkeys(_strings(response, [])))
    if not any(texts):
        return None
    clean, found = hide(texts)
    if not found:
        return None
    note = (f"Local Agent Hub hid saved values here: {', '.join(found)}. Do not try to see them another way and do not write the placeholder into a file. "
            "To use one: secret run NAME=section.key -- command")
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "updatedToolOutput": _replaced(response, dict(zip(texts, clean, strict=True))), "additionalContext": note}}


def on_failed(event):
    """Claude Code does not let anybody change the text of a failed call, so all that is left is to say it."""
    _, found = hide([str(event.get("error") or "")])
    if not found:
        return None
    text = f"Saved values got into this chat through a failed call: {', '.join(found)}. Make a new one at the service, save it under the same name and switch the old one off."
    return {"systemMessage": text, "hookSpecificOutput": {"hookEventName": "PostToolUseFailure", "additionalContext": text + " Tell the person now, and do not repeat the value."}}


HOOKS = {"start": on_start, "before": on_before, "after": on_after, "failed": on_failed}


def hook(step):
    """One hook call: the event arrives as JSON, the answer goes out as JSON. A problem here never stops the agent."""
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        answer = HOOKS[step](event)
    except client.Problem as err:
        answer = step != "before" and _once(event, f"Local Agent Hub can't look for saved values: {err}")
    except (ValueError, TypeError, AttributeError, OSError) as err:
        print(f"secret: guard {step}: {type(err).__name__}", file=sys.stderr)
        return 1
    if answer:
        print(json.dumps(answer))
    return 0


def _once(event, text):
    """The message, the first time in a session."""
    session = re.sub(r"\W", "", str(event.get("session_id")))[:64]
    folder = Path(tempfile.gettempdir()) / f"local-agent-hub-{os.getuid() if hasattr(os, 'getuid') else 'user'}"
    with contextlib.suppress(OSError):
        folder.mkdir(mode=0o700, exist_ok=True)
        os.close(os.open(folder / session, os.O_CREAT | os.O_EXCL, 0o600))
        return {"systemMessage": text}
    return None


# ---------------------------------------------------------- the command check

ADVICE = ("This would show saved values in the chat. Use a secret without seeing it: secret run NAME=section.key -- command, "
          "with the command in single quotes when it needs the variable. secret list shows the names.")
VAULT_FILE = re.compile(r"(^|/)\.secrets/((.*/)?secrets\.(md|enc)$|backups?(-[^/]*)?(/|$)|\*)")
READS = re.compile(r"(127\.0\.0\.1|localhost|\[::1\]|\$\{?\w+\}?)(:\w+)?/api/(secret|section|export|backup)(\?|$)")
SHOWS = {"jq", "cat", "tee", "head", "tail", "less", "more", "grep", "sed", "awk", "cut", "tr", "sort", "strings", "xxd", "od", "base64", "nl", "bat", "rg"}
PASSES_ALL = {"cat", "tee", "less", "more", "sort", "nl", "bat"}
PATTERN_FIRST = {"grep", "rg", "sed", "awk", "jq", "tr"}
FETCHES = {"curl", "wget"}
IN_FRONT = {"sudo", "command", "builtin", "exec", "time", "nohup", "timeout", "then", "do", "else", "{", "!"}
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*\\?(['\"]?)([\w-]+)\1")
NOT_OUTPUT = re.compile(r"(?<![\w-])[2-9]>>?\s*(&\d|[^\s;|&()]+)|1?>&[12](?!\d)|<<<")  # 2>/dev/null, 2>&1, >&2


def _without_heredocs(command):
    lines, out = iter(command.replace("\\\n", " ").split("\n")), []
    for line in lines:
        out.append(HEREDOC.sub("", line))
        for _, end in HEREDOC.findall(line):
            for text in lines:
                if text.strip() == end:
                    break
    return " ; ".join(out)


def _pipelines(command):
    """[([words, ...], goes to a file)] for what the shell runs itself, without $(...) and <(...)."""
    lexer = shlex.shlex(NOT_OUTPUT.sub(" ", _without_heredocs(command)), posix=True, punctuation_chars=True)
    lexer.whitespace_split, lexer.commenters = True, ""
    out, pipe, words, to_file, depth, before = [], [], [], False, [], ""

    def end():
        nonlocal pipe, words, to_file
        if pipe or words:
            out.append(([*pipe, words], to_file))
        pipe, words, to_file = [], [], False

    for token in lexer:
        if not token or token.strip("();<>|&"):
            if not any(depth):
                words.append(token)
            before = token
            continue
        for sign in token.replace("||", ";").replace("&&", ";").replace("&>", ">"):
            if sign == "(":
                depth.append(before.endswith(("$", "<", ">")))
            elif sign == ")":
                if depth:
                    depth.pop()
            elif any(depth):
                pass
            elif sign == "|":
                pipe, words = [*pipe, words], []
            elif sign == ">":
                to_file = True
            elif sign in ";&":
                end()
            before = sign
    end()
    return out


def _program(words):
    words = list(words)
    while words and (words[0] in IN_FRONT or re.match(r"\w+=", words[0])):
        first = words.pop(0)
        while first in ("sudo", "timeout") and words and (words[0].startswith("-") or first == "timeout" and re.fullmatch(r"[\d.]+[smhd]?", words[0])):
            words.pop(0)
    return (os.path.basename(words[0]), words[1:]) if words else ("", [])


def _prints_environment(name, args):
    return (name in ("env", "printenv", "set", "export") and not args or name in ("export", "declare", "typeset") and args in (["-p"], ["-x"])
            or name in ("env", "printenv") and args == ["-0"])


def _reads_values(name, args):
    if name not in FETCHES or not any(READS.search(a) for a in args):
        return False
    text = " ".join(a for a in args if not READS.search(a))
    method = re.search(r"(?:^| )(?:-X|--request)[ =]?(\w+)", text)
    if re.search(r"(^| )(-[a-zA-Z]*[IoO]|--head|--output|--remote-name)", text):
        return False
    if re.search(r"(^| )(-[a-zA-Z]*G\b|--get)", text):
        return True
    return method[1].upper() == "GET" if method else not re.search(r"(^| )(-[a-zA-Z]*[dFT]|--data|--json|--form)", text)


def _shows_vault(name, args):
    files = [a for a in args if not a.startswith("-")]
    return name in SHOWS and any(VAULT_FILE.search(a) for a in files[name in PATTERN_FIRST:])


def refusal(command):
    """Why a shell command must not run, or None. For slips, not for tricks."""
    try:
        pipelines = _pipelines(command)
    except ValueError:  # not closed; the shell will not run it either
        return None
    uses_secrets = bool(re.search(r"\bsecret (run|exec)\b|/api/(secret|section)\b", command))
    for pipe, to_file in pipelines:
        programs = [_program(words) for words in pipe]
        for number, (name, args) in enumerate(programs):
            behind = {p for p, _ in programs[number + 1:]}
            if name == "secret" and args[:1] == ["exec"] and "--" in args and _program(args[args.index("--") + 1:])[0] in ("env", "printenv"):
                return ADVICE
            if not to_file and behind <= PASSES_ALL and _prints_environment(name, args):
                return ADVICE
            if not to_file and all(p in SHOWS or p.startswith("python") for p in behind) and (_reads_values(name, args) or _shows_vault(name, args)):
                return ADVICE
            traces = name == "set" and any(re.fullmatch(r"-\w*x\w*|xtrace", a) for a in args) or name in ("bash", "sh", "zsh") and any(re.fullmatch(r"-\w*x\w*", a) for a in args[:3])
            if uses_secrets and traces:
                return ADVICE
    return None


# ---------------------------------------------------------------- on and off

_settings_lock = threading.Lock()


def _folder():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser()


def _settings():
    file = (_folder() / "settings.json").resolve()  # it may be a link into a folder of dotfiles
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig").strip() or "{}")
        hooks = data.get("hooks", {})
        if not all(isinstance(groups, list) for groups in hooks.values()):
            raise ValueError
    except FileNotFoundError:
        return file, {}
    except (ValueError, AttributeError):
        raise Conflict(f"the settings of Claude Code can't be read: {file}") from None
    return file, data


def _is_ours(entry):
    return isinstance(entry, dict) and bool(OURS.search(str(entry.get("command", ""))))


def _entries(data, name):
    return [entry for group in data.get("hooks", {}).get(name, []) if isinstance(group, dict) for entry in group.get("hooks") or []]


def found():
    return _folder().is_dir()


def is_on():
    try:
        _, data = _settings()
    except (Conflict, OSError):
        return False
    return all(any(map(_is_ours, _entries(data, name))) for name in STEPS)


def switch(on):
    """Add our hooks to the settings of Claude Code, or take them out. Everything else stays."""
    if not found():
        raise Conflict("Claude Code was not found on this computer")
    command = tool()
    if on and not command:
        raise Conflict("the secret command was not found; install the app with pipx or pip")
    with _settings_lock:
        file, data = _settings()
        hooks = {}
        for name, groups in data.get("hooks", {}).items():
            left = []
            for group in groups:
                if isinstance(group, dict) and any(map(_is_ours, group.get("hooks") or [])):
                    if rest := [entry for entry in group["hooks"] if not _is_ours(entry)]:
                        left.append({**group, "hooks": rest})
                else:
                    left.append(group)
            if left or not groups:
                hooks[name] = left
        for name, (step, matcher) in STEPS.items() if on else ():
            entry = {"type": "command", "command": f"{shlex.quote(command)} guard {step}", "timeout": 15}
            hooks.setdefault(name, []).append({**({"matcher": matcher} if matcher else {}), "hooks": [entry]})
        new = {**data, "hooks": hooks}
        if not hooks:
            del new["hooks"]
        if new != data:
            _write(file, new, keep=not any(map(_is_ours, (e for name in STEPS for e in _entries(data, name)))))


def _write(file, data, keep):
    """keep: the file has nothing of ours yet, so save a copy of it."""
    mode = file.stat().st_mode & 0o777 if file.exists() else 0o600
    if keep and file.exists():
        shutil.copy2(file, file.with_name("settings.json.before-local-agent-hub"))
    fd, tmp = tempfile.mkstemp(dir=file.parent, prefix=".settings-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.chmod(tmp, mode)
        os.replace(tmp, file)
    except BaseException:
        os.unlink(tmp)
        raise


# ------------------------------------------------------------ before a commit


def _git(*args, folder="."):
    done = subprocess.run(["git", "-C", folder, *args], capture_output=True)
    if done.returncode:
        raise client.Problem(done.stderr.decode("utf-8", "replace").strip() or "git did not work")
    return done.stdout.decode("utf-8", "replace")


def staged():
    """[(file, line, text)] for every line that the next commit adds."""
    out, file, line = [], "", 0
    diff = _git("-c", "core.quotepath=off", "diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv", "--text", "--no-prefix", "-U0")
    header = False
    for text in diff.split("\n"):
        if text.startswith("diff --git "):
            header = True
        elif header and text.startswith("+++ "):
            file = text[4:].rstrip("\t")
        elif match := re.match(r"@@ -\S+ \+(\d+)", text):
            header, line = False, int(match[1])
        elif not header and text.startswith("+"):
            out.append((file, line, text[1:]))
            line += 1
    return out


def check_commit():
    """1 when the next commit would contain a saved value."""
    lines = staged()
    if not lines:
        return 0
    try:
        clean, found_names = hide([text for _, _, text in lines])
    except client.Problem as err:
        print(f"secret: this commit was not checked for saved values: {err}", file=sys.stderr)
        return 0
    if not found_names:
        return 0
    print("secret: this commit contains saved values, so it was stopped:", file=sys.stderr)
    for (file, line, text), new in zip(lines, clean, strict=True):
        if text != new:
            names = [ref for ref in dict.fromkeys(MARKER.findall(new)) if ref in found_names]
            print(f"  {file}:{line}: {', '.join(names)}", file=sys.stderr)
    print("Take them out and use secret run instead.", file=sys.stderr)
    return 1


def _hook_text(command):
    return (f"#!/bin/sh\n{GIT_MARK}\nif [ -x {command} ]; then {command} guard commit || exit 1\n"
            "else echo 'secret: not found, so this commit was not checked' >&2; fi\n")


def set_repo(folder, on):
    """Check every commit in a git repository, or stop doing it. What others wrote into the hook stays."""
    hooks = Path(folder, _git("rev-parse", "--git-path", "hooks", folder=folder).strip()).resolve()
    own = Path(folder, _git("rev-parse", "--git-common-dir", folder=folder).strip()).resolve()
    file = hooks / "pre-commit"
    have = file.read_text(encoding="utf-8", errors="replace") if file.exists() else ""
    ours = GIT_MARK in have
    as_made = bool(re.fullmatch(re.escape(_hook_text("COMMAND")).replace("COMMAND", ".+"), have))
    if not on:
        if ours and not as_made:
            raise client.Problem(f"{file} has other lines too, so take out the check by hand")
        if ours:
            file.unlink()
        return
    if ours and not as_made:
        return
    line = "secret guard commit || exit 1"
    if (have or file.is_symlink()) and not ours:
        raise client.Problem(f"{file} exists already; add this line to it: {line}")
    if hooks != own / "hooks":
        raise client.Problem(f"{hooks} may serve other repositories too; add this line to a pre-commit hook there if you want: {line}")
    command = tool()
    if not command:
        raise client.Problem("the secret command was not found")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(_hook_text(shlex.quote(command)), encoding="utf-8")
    file.chmod(0o755)
