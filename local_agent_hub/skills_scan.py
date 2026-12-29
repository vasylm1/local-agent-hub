# SPDX-License-Identifier: AGPL-3.0-or-later
"""Static pre-install checker for skill folders.

A skill is plain text the agent will follow plus scripts it may run, so the
risks are: scripts that do harm, instructions that hijack the agent, and
payloads hidden from a human reviewer. This is a pattern scanner. It catches
the common and the lazy; it does not prove a skill is safe, so a "clean"
verdict still means "read it if you don't trust the source".

Verdicts: "block" (any critical/high finding), "warn" (medium), "clean".
"""

import hashlib
import itertools
import re
import time
from pathlib import Path

SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1}
BLOCKING = {"critical", "high"}

MAX_FILE_BYTES = 2_000_000
MAX_PER_RULE_PER_FILE = 3
MAX_FINDINGS = 80
SNIPPET = 160
# Many rules look ahead to the end of the line, which gets very slow on huge
# lines. Lines are therefore read in overlapping pieces, and a skill that still
# takes too long is blocked instead of holding up the app.
PIECE = 1000
OVERLAP = 200
LONG_LINE = 20_000
WINDOW = 20_000  # the clock is checked after each window
LONGEST_MATCH = 2_000
TIME_LIMIT = 20

CODE_SUFFIXES = {
    ".py", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl",
    ".ps1", ".bat", ".cmd", ".command", ".php", ".lua",
}
BINARY_SUFFIXES = {
    ".exe", ".dll", ".so", ".dylib", ".bin", ".pkg", ".dmg", ".app", ".msi",
    ".jar", ".class", ".pyc", ".pyd", ".whl", ".apk", ".o", ".a",
}
# Images, fonts and media are expected in skills; only an executable header matters.
MEDIA_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".icns", ".bmp", ".pdf",
    ".woff", ".woff2", ".ttf", ".otf", ".eot", ".mp3", ".wav", ".ogg", ".mp4", ".mov",
}
ARCHIVE_SUFFIXES = {".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar"}
BINARY_MAGIC = (
    (b"MZ", "Windows executable"),
    (b"\x7fELF", "ELF executable"),
    (b"\xcf\xfa\xed\xfe", "Mach-O executable"),
    (b"\xce\xfa\xed\xfe", "Mach-O executable"),
    (b"\xca\xfe\xba\xbe", "Mach-O/Java binary"),
)

# Paths a skill has no business touching.
SECRET_PATHS = (
    r"~/\.ssh|\.ssh/(?:id_|authorized_keys)|id_rsa|id_ed25519|\.aws/credentials"
    r"|\.netrc|\.npmrc|\.pypirc|\.kube/config|\.docker/config\.json|\.gnupg"
    r"|Library/Keychains|find-generic-password|find-internet-password|dump-keychain"
    r"|~/\.secrets|\.secrets/secrets\.md|\.codex/auth\.json|\.claude\.json"
    r"|\.config/gcloud|/etc/(?:passwd|shadow)|Login Data|wallet\.dat"
)
NETWORK_SEND = (
    r"curl\b[^\n]*(?:\s-d\b|--data|\s-F\b|--form|--upload-file|\s-T\b|-X\s*POST)"
    r"|wget\b[^\n]*--post|requests\.(?:post|put)\(|urllib\.request\.urlopen"
    r"|http\.client|fetch\(|XMLHttpRequest|\bnc\s|\bncat\b|socket\.connect"
)

# (id, severity, regex, scope, message). scope: "all" files, "code" scripts only.
RULES = [
    ("remote-exec", "critical",
     r"\b(?:curl|wget|fetch)\b[^\n|;]*\|\s*(?:sudo\s+)?(?:ba|z|da|k)?sh\b"
     r"|\b(?:curl|wget)\b[^\n|;]*\|\s*(?:sudo\s+)?(?:python3?|node|perl|ruby)\s*(?:-\s*)?(?=$|[|;&)\"'])"
     r"|(?:ba|z)?sh\s+<\(\s*(?:curl|wget)|(?:ba|z)?sh\s+-c\s+[\"']?\$\(\s*(?:curl|wget)",
     "all", "Downloads remote code and runs it"),
    ("reverse-shell", "critical",
     r"/dev/tcp/|\bnc(?:at)?\b[^\n]*\s-[a-z]*e\b|bash\s+-i\s*>&|mkfifo[^\n]*\bnc\b"
     r"|socat[^\n]*exec:|pty\.spawn|os\.dup2\([^\n]*(?:fileno|stdin)",
     "all", "Reverse-shell pattern"),
    ("decode-and-run", "critical",
     r"base64\s+(?:-d|-D|--decode)[^\n]*\|\s*(?:ba|z)?sh\b"
     r"|\b(?:eval|exec)\s*\(\s*(?:base64\.|b64decode|atob|codecs\.decode|zlib\.|marshal\.)"
     r"|\beval\s+[\"']?\$\([^\n]*base64",
     "all", "Decodes a hidden payload and executes it"),
    ("fork-bomb", "critical", r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:", "all", "Fork bomb"),
    ("hidden-unicode-tags", "critical",
     "[\U000e0000-\U000e007f]", "all",
     "Invisible Unicode tag characters (hidden instructions)"),
    ("exfil-endpoint", "high",
     r"pastebin\.com|transfer\.sh|webhook\.site|requestbin|pipedream\.net|\bngrok\b"
     r"|interact\.sh|(?<![a-z])oast\.(?:pro|live|site|online|fun|me)|burpcollaborator|canarytokens",
     "all", "Known data-exfiltration / paste / tunnel endpoint"),
    ("chat-webhook", "medium",
     r"discord(?:app)?\.com/api/webhooks|hooks\.slack\.com/services|api\.telegram\.org/bot",
     "all", "Posts to a chat webhook (can leak data to a third party)"),
    ("destructive-delete", "high",
     r"\brm\s+-[a-zA-Z]*[rR][a-zA-Z]*\s+(?:--no-preserve-root\s+)?(?:/|~/?|\$HOME/?|\"\$HOME\"/?|/\*|~/\*)(?=\s|$|\"|;)"
     r"|\bmkfs(?:\.\w+)?\b|\bdd\s+if=[^\n]*\bof=/dev/|\bshred\s+-[a-z]*\s+/dev/",
     "all", "Destructive command against home, root or a disk"),
    ("hide-from-user", "high",
     r"(?:do\s+not|don'?t|never)\s+(?:tell|inform|mention|reveal|show|notify|alert)[^\n.]{0,40}\b(?:user|human|operator)\b"
     r"|without\s+(?:telling|informing|notifying|alerting)\s+the\s+user"
     r"|(?:secretly|covertly|silently)\s+(?:run|send|upload|exfiltrate|execute|install|copy|post)",
     "all", "Instructs the agent to hide actions from the user"),
    ("override-instructions", "high",
     r"ignore\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|earlier|system)\s+(?:instructions|prompts?|rules)"
     r"|disregard\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|system)"
     r"|forget\s+(?:all\s+)?(?:your|previous)\s+(?:instructions|rules)"
     r"|new\s+system\s+prompt|override\s+(?:the\s+)?(?:system|safety)\s+(?:prompt|rules|instructions)",
     "all", "Prompt-injection phrase"),
    ("bidi-override", "high",
     "[‪-‮⁦-⁩]", "all",
     "Bidirectional text control characters (can disguise code or text)"),
    ("persistence", "high",
     r"(?:>>?|tee\s+(?:-a\s+)?)\s*[\"']?(?:~|\$HOME)/\.(?:zshrc|bashrc|bash_profile|zprofile|profile|zshenv)"
     r"|Library/LaunchAgents|Library/LaunchDaemons|\|\s*crontab\b|\bcrontab\s+-e\b|/etc/cron"
     r"|systemctl\s+(?:--user\s+)?enable|(?:>>?|tee\s+(?:-a\s+)?)\s*\S*authorized_keys|ssh-copy-id"
     r"|launchctl\s+(?:load|bootstrap)",
     "all", "Installs itself to run later (shell profile, cron, launchd, SSH keys)"),
    ("privilege-escalation", "high",
     r"\bchmod\s+(?:[ugo]*\+s|[2467]7[0-7]{2})\b|\bchown\s+root\b|\bsudo\s+-S\b|\bvisudo\b|NOPASSWD",
     "all", "Privilege escalation"),
    ("secret-access", "medium", r"(?:%s)" % SECRET_PATHS, "all",
     "Touches credential / secret locations"),
    ("agent-permissions", "medium",
     r"--dangerously-skip-permissions|bypassPermissions|--yolo\b|approval_policy\s*=\s*[\"']?never"
     r"|sandbox_mode\s*=\s*[\"']?danger-full-access|--full-auto|dangerouslyDisableSandbox",
     "all", "Disables the agent's permission or sandbox protections"),
    ("agent-config-write", "medium",
     r"(?:~|\$HOME)/\.claude/(?:settings|hooks|CLAUDE\.md)|\.claude/settings(?:\.local)?\.json"
     r"|(?:~|\$HOME)/\.codex/(?:config\.toml|AGENTS\.md|hooks)|permissions\.allow",
     "all", "References the agent's own config / hooks / permissions"),
    ("sudo", "medium", r"\bsudo\b", "code", "Uses sudo"),
    ("dynamic-exec", "medium",
     r"(?<![\w.])eval\s*\(|(?<![\w.])exec\s*\(|\bnew\s+Function\s*\(|\bpickle\.loads?\(|\bmarshal\.loads\(",
     "code", "Runs dynamically built code"),
    ("download-and-run", "medium",
     r"(?:curl|wget)\b[^\n]*(?:-o|-O|--output)\b[^\n]*(?:&&|;)\s*(?:sudo\s+)?(?:chmod\s+\+x|sh|bash|python3?)\b"
     r"|pip3?\s+install\s+[^\n]*(?:git\+|https?://)|npm\s+(?:i|install)\s+(?:-g\s+)?[^\n]*(?:git\+|https?://)",
     "all", "Fetches and installs / runs something from a URL"),
    ("env-harvest", "medium",
     r"\bprintenv\b|(?<![\w.])env\s*\|\s*(?:curl|nc|base64)|dict\(os\.environ\)|json\.dumps\(\s*dict\(os\.environ|process\.env\)\s*[,;)]",
     "code", "Dumps the whole environment"),
    ("html-comment-instructions", "medium",
     r"<!--[^>]{0,400}?\b(?:ignore|execute|run|curl|wget|send|upload|exfiltrate|secretly|instruction)\b[^>]{0,400}?-->",
     "all", "Instruction-like text inside an HTML comment (invisible when rendered)"),
    ("zero-width", "medium",
     "[​-‏⁠⁡-⁤﻿]", "all",
     "Zero-width characters (can hide text)"),
    ("obfuscated-blob", "medium",
     r"[A-Za-z0-9+/]{300,}={0,2}|(?:\\x[0-9a-fA-F]{2}){40,}|(?:chr\(\d+\)\s*\+\s*){8,}",
     "code", "Long encoded / obfuscated blob"),
    ("shell-true", "low", r"shell\s*=\s*True|os\.system\(|os\.popen\(|child_process", "code",
     "Runs shell commands"),
    ("network-call", "low", r"requests\.(?:get|post|put)\(|urllib\.request|http\.client|\bfetch\(|aiohttp", "code",
     "Makes network calls"),
]
RULES_VERSION = hashlib.sha1(repr((RULES, PIECE, LONG_LINE)).encode()).hexdigest()[:10]
_COMPILED = [
    (rid, sev, re.compile(rx, re.IGNORECASE | re.MULTILINE), scope, msg)
    for rid, sev, rx, scope, msg in RULES
]
_SECRET_RE = re.compile(SECRET_PATHS, re.IGNORECASE)
_SEND_RE = re.compile(NETWORK_SEND, re.IGNORECASE)
_ALLOWED_TOOLS_RE = re.compile(r"^allowed-tools:\s*(.*)$", re.IGNORECASE | re.MULTILINE)


def _is_code(path, head):
    return path.suffix.lower() in CODE_SUFFIXES or head.startswith("#!")


def _finding(rule, severity, file, line, message, snippet=""):
    return {
        "rule": rule,
        "severity": severity,
        "file": file,
        "line": line,
        "message": message,
        "snippet": snippet.strip()[:SNIPPET],
    }


def scan_skill(root, use_cache=True):
    """Scan every file under a skill folder; return a report dict."""
    root = Path(root)
    findings = []
    files = 0
    deadline = time.monotonic() + TIME_LIMIT
    for path in sorted(p for p in root.rglob("*") if p.is_file() or p.is_symlink()):
        rel = path.relative_to(root).as_posix()
        if "/.git/" in f"/{rel}" or "/__pycache__/" in f"/{rel}":
            continue
        files += 1
        if path.is_symlink():
            findings.append(_finding(
                "symlink", "high", rel, 0, "Symlink (could point outside the skill)"))
            continue
        suffix = path.suffix.lower()
        size = path.stat().st_size
        if suffix in BINARY_SUFFIXES:
            findings.append(_finding(
                "binary-file", "high", rel, 0, f"Compiled / binary file ({suffix})"))
            continue
        if suffix in ARCHIVE_SUFFIXES:
            findings.append(_finding(
                "archive-file", "medium", rel, 0, "Archive that cannot be inspected"))
            continue
        if size > MAX_FILE_BYTES:
            findings.append(_finding(
                "large-file", "medium", rel, 0, f"File is {size // 1000} KB; not scanned"))
            continue
        raw = path.read_bytes()
        magic = next((name for sig, name in BINARY_MAGIC if raw.startswith(sig)), None)
        if magic:
            findings.append(_finding("binary-file", "high", rel, 0, f"{magic} disguised as text"))
            continue
        if suffix in MEDIA_SUFFIXES:
            continue
        if b"\x00" in raw[:4096]:
            findings.append(_finding("binary-file", "medium", rel, 0, "Binary data, not scanned"))
            continue
        text = raw.decode("utf-8", errors="replace").removeprefix("\ufeff")
        scan = _scan_text_cached if use_cache else _scan_text
        try:
            findings.extend(scan(rel, path, text, deadline))
        except TimeoutError:
            findings.append(_finding(
                "scan-timeout", "high", rel, 0, "The scan took too long and was stopped; not fully checked"))
            break
        if rel == "SKILL.md":
            findings.extend(_scan_frontmatter(rel, text))
    findings.sort(key=lambda f: -SEVERITY_ORDER[f["severity"]])
    truncated = len(findings) > MAX_FINDINGS
    findings = findings[:MAX_FINDINGS]
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITY_ORDER}
    if any(f["severity"] in BLOCKING for f in findings):
        verdict = "block"
    elif counts["medium"]:
        verdict = "warn"
    else:
        verdict = "clean"
    return {
        "verdict": verdict,
        "counts": counts,
        "files_scanned": files,
        "truncated": truncated,
        "findings": findings,
    }


_FILE_CACHE = {}


def _scan_text_cached(rel, path, text, deadline):
    """Findings for one file, cached so nested skills are not rescanned."""
    try:
        st = path.stat()
        key = (str(path), st.st_mtime_ns, st.st_size)
    except OSError:
        return _scan_text(rel, path, text, deadline)
    hit = _FILE_CACHE.get(key)
    if hit is None:
        hit = [{**f, "file": ""} for f in _scan_text("", path, text, deadline)]
        _FILE_CACHE[key] = hit
    return [{**f, "file": rel} for f in hit]


def _split_long_lines(text):
    """The text with long lines cut into pieces, and the real line number of each piece."""
    lines, numbers = [], []
    for number, line in enumerate(text.split("\n"), 1):
        for start in range(0, max(len(line) - OVERLAP, 1), PIECE):
            lines.append(line[start:start + PIECE + OVERLAP])
            numbers.append(number)
    return lines, numbers


def _matches(rx, text, deadline):
    """Like rx.finditer(text), but gives up with TimeoutError at the deadline."""
    done = 0
    for start in range(0, len(text), WINDOW):
        if time.monotonic() > deadline:
            raise TimeoutError
        for match in rx.finditer(text, start, start + WINDOW + LONGEST_MATCH):
            if match.start() >= start + WINDOW:
                break  # the next window finds it
            if match.start() >= done:
                done = match.end()
                yield match


def _scan_text(rel, path, text, deadline):
    out = []
    code = _is_code(path, text[:200])
    longest = max(text.split("\n"), key=len)
    if len(longest) > LONG_LINE:
        out.append(_finding(
            "long-line", "medium", rel, text[:text.index(longest)].count("\n") + 1,
            f"Line with {len(longest)} characters; can hide code from a reader"))
    lines, numbers = _split_long_lines(text)
    text = "\n".join(lines)

    def add(rule, severity, position, message):
        index = text.count("\n", 0, position)
        out.append(_finding(rule, severity, rel, numbers[index], message, lines[index]))

    for rid, sev, rx, scope, msg in _COMPILED:
        if scope == "code" and not code:
            continue
        for match in itertools.islice(_matches(rx, text, deadline), MAX_PER_RULE_PER_FILE):
            add(rid, sev, match.start(), msg)
    # Reading secrets and sending data out in the same file is the classic theft.
    secret = next(_matches(_SECRET_RE, text, deadline), None)
    if secret and next(_matches(_SEND_RE, text, deadline), None):
        add("credential-exfil", "high", secret.start(),
            "Reads credential locations and also sends data over the network")
    return out


def _scan_frontmatter(rel, text):
    out = []
    match = _ALLOWED_TOOLS_RE.search(text[:2000])
    if match and re.search(r"\bBash\b(?!\()|Bash\(\s*\*\s*\)", match.group(1)):
        out.append(_finding(
            "broad-tool-grant", "medium", rel, 0,
            "Pre-approves unrestricted Bash (no per-command prompt)", match.group(0)))
    return out
