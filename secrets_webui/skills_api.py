# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serve skills from git repositories to Claude Code and Codex.

Mounted by app.py under /api/skills; guard.py checks every request first. A
skill is any directory holding a SKILL.md. Claude Code (~/.claude/skills/<id>/) and Codex (~/.codex/skills/<id>/)
use the same layout, so one copy of a skill works for both and the importer
installs into both by default.

Data lives in ./data: sources.json (what to serve; empty until the user adds
something), sources/<id>/ (git clones and
unpacked uploads),
removed.json (hidden from the catalog), installed.json (what this tool put
where), backups/ (folders replaced by an import), scan-cache.json.
"""

import base64
import binascii
import io
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel

from . import skills_scan, state

def _data_dir():
    if os.environ.get("SKILLS_DATA_DIR"):
        return Path(os.environ["SKILLS_DATA_DIR"]).expanduser()
    beside_code = Path(__file__).parent.parent / "data"  # where a git checkout kept it before 1.1
    return beside_code if beside_code.is_dir() else state.SECRETS_DIR / "skills"


DATA_DIR = _data_dir()
SOURCES_FILE = DATA_DIR / "sources.json"
SOURCES_DIR = DATA_DIR / "sources"
REMOVED_FILE = DATA_DIR / "removed.json"
MANIFEST_FILE = DATA_DIR / "installed.json"
BACKUP_DIR = DATA_DIR / "backups"
STAGING_DIR = DATA_DIR / "staging"
SCAN_CACHE = DATA_DIR / "scan-cache.json"
INSTALLER = Path(__file__).parent / "skills_install.py"

# Where each tool looks for skills. Both VS Code extensions read these.
TARGETS = {
    "claude": {
        "label": "Claude Code",
        "dir": Path(os.environ.get("SKILLS_CLAUDE_DIR", Path.home() / ".claude" / "skills")),
    },
    "codex": {
        "label": "Codex",
        "dir": Path(os.environ.get("SKILLS_CODEX_DIR", Path.home() / ".codex" / "skills")),
    },
}

# Mirrors of the real skills, plus fixtures that are not installable skills.
SKIP_DIRS = {".git", ".gemini", ".codex", "assets", "tests", "node_modules"}
GENERIC_DIRS = {"skills", ".claude", ".curated", ".agents"}
MAX_FILE_BYTES = 5_000_000
MAX_UPLOAD_BYTES = 50_000_000
MAX_UPLOAD_FILES = 2000

router = APIRouter(prefix="/api/skills")
_lock = threading.Lock()
_import_lock = threading.Lock()
_index = None
# Reports for every skill in the catalog, filled by a background thread.
_scan = {"head": None, "reports": {}, "done": False, "gen": 0}


# ---------------------------------------------------------------- small helpers


def _read_json(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True))
    tmp.replace(path)


def _config():
    cfg = _read_json(SOURCES_FILE, {})
    return {"sources": cfg.get("sources", []), "recommended": cfg.get("recommended", {})}


def _frontmatter(text):
    """Parse the top-level scalar keys of a SKILL.md YAML header."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta, key, block = {}, None, False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        top = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if top:
            key, value = top.group(1), top.group(2).strip()
            block = value in (">", "|", ">-", "|-")
            if block:
                value = ""
            elif len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            meta[key] = value
        elif block and line.strip():
            meta[key] = (meta[key] + " " + line.strip()).strip()
    return meta


def _git(repo, *args, timeout=120):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )


def _secret(section, key):
    return state.store.load()[section][key]


def _git_env(src, secret=_secret):
    """Environment for git; a source with "token" gets it for its own host only."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    ref = src.get("token")
    if ref:
        url = urlsplit(src["url"])
        env.update({
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": f"http.{url.scheme}://{url.netloc}/.extraHeader",
            "GIT_CONFIG_VALUE_0": "Authorization: token " + secret(ref["section"], ref["key"]),
        })
    return env


def _update_source(src, repo):
    """Clone a source, or move its cache clone to the upstream tip.

    Clones are shallow, so a new tip often has no visible common ancestor and
    "pull --ff-only" refuses it. Fetch and reset instead; a clone holding local
    edits is left alone.
    """
    try:
        env = _git_env(src)
        run = lambda *args, timeout: subprocess.run(
            ["git", *args], capture_output=True, text=True, timeout=timeout, env=env)
        if not (repo / ".git").exists():
            repo.parent.mkdir(parents=True, exist_ok=True)
            branch = ["--branch", src["branch"]] if src.get("branch") else []
            done = run("clone", "--depth", "1", *branch, "--", src["url"], str(repo), timeout=600)
        else:
            if _git(repo, "status", "--porcelain").stdout.strip():
                return False, "local changes in the clone, not updated"
            done = run("-C", str(repo), "fetch", "--depth", "1", "origin", src.get("branch", "HEAD"), timeout=300)
            if done.returncode == 0:
                done = run("-C", str(repo), "reset", "--hard", "FETCH_HEAD", timeout=120)
    except (subprocess.TimeoutExpired, OSError, KeyError) as err:
        return False, str(err)
    ok = done.returncode == 0
    lines = (done.stdout if ok else done.stderr).strip().splitlines()
    return ok, lines[-1] if lines else ""


def _commit(repo):
    if not (repo / ".git").exists():
        return ""  # an upload; git would answer for a parent folder
    run = _git(repo, "rev-parse", "HEAD")
    return run.stdout.strip() if run.returncode == 0 else ""


# ---------------------------------------------------------------------- catalog


def _category(rel_parts, source_id):
    """Group by the first folder that is not a generic container."""
    for part in rel_parts[:-1]:
        if part not in GENERIC_DIRS:
            return part
    return source_id


def _build_index():
    cfg = _config()
    removed = _read_json(REMOVED_FILE, {})
    found = []  # (source dict, repo path, skill path)
    for src in cfg["sources"]:
        repo = SOURCES_DIR / src["id"]
        if not repo.is_dir():
            continue
        exclude = tuple(src.get("exclude", []))
        only = src.get("path", "")
        whole = None  # a repository that is itself one skill
        before = len(found)
        for root, dirs, files in os.walk(repo):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            if "SKILL.md" not in files or (Path(root) / "SKILL.md").is_symlink():
                continue
            rel = Path(root).relative_to(repo).as_posix()
            if rel == ".":
                whole = (src, repo, repo)
                continue
            if only and not (rel == only or rel.startswith(only + "/")):
                continue
            if any(rel == e or rel.startswith(e + "/") for e in exclude):
                continue
            found.append((src, repo, Path(root)))
        if whole and not only and len(found) == before:
            found.append(whole)

    # Ids: folder name; plugin sub-skills (init, run, ...) get their plugin
    # prefixed; a clash across sources keeps the earlier source's id.
    in_source = {}
    for src, _, path in found:
        key = (src["id"], path.name)
        in_source[key] = in_source.get(key, 0) + 1
    commits = {src["id"]: _commit(repo)[:7] for src, repo, _ in found}
    entries, taken = [], set()
    for src, repo, path in found:
        rel = path.relative_to(repo)
        sid = path.name
        if in_source[(src["id"], sid)] > 1:
            parents = [p for p in rel.parts[:-1] if p not in GENERIC_DIRS]
            sid = f"{parents[-1]}-{sid}" if parents else sid
        if sid in taken:
            sid = f"{src['id']}-{sid}"
        while sid in taken:
            sid += "-2"
        taken.add(sid)
        meta = _frontmatter((path / "SKILL.md").read_text(errors="replace"))
        entries.append({
            "id": sid,
            "name": meta.get("name") or path.name,
            "description": meta.get("description", ""),
            "category": _category(rel.parts, src["id"]),
            "source": src["id"],
            "path": rel.as_posix(),
            "commit": commits[src["id"]],
            "recommended": cfg["recommended"].get(f"{src['id']}/{path.name}"),
        })
    return {e["id"]: e for e in entries if e["id"] not in removed}


def get_index():
    global _index
    with _lock:
        if _index is None:
            _index = _build_index()
        return _index


def _root(entry):
    return SOURCES_DIR / entry["source"] / entry["path"]


def _skill(sid):
    entry = get_index().get(sid)
    if not entry:
        raise HTTPException(404, "unknown skill")
    return entry, _root(entry)


def _files(root):
    out = []
    for dirpath, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in {".git", "__pycache__"})
        for name in sorted(names):
            full = Path(dirpath) / name
            if full.is_symlink():
                continue
            out.append(full.relative_to(root).as_posix())
    return out


# ------------------------------------------------------------------ safety scan


def _heads():
    parts = [f"{s['id']}:{_commit(SOURCES_DIR / s['id'])}" for s in _config()["sources"]]
    return ";".join(parts) + f"|{skills_scan.RULES_VERSION}"


def _scan_all(gen, head, index):
    reports = {}
    for sid, entry in index.items():
        if _scan["gen"] != gen:
            return  # superseded by a refresh
        reports[sid] = skills_scan.scan_skill(_root(entry))
        _scan["reports"][sid] = reports[sid]
    if _scan["gen"] == gen:
        _scan["done"] = True
        try:
            _write_json(SCAN_CACHE, {"head": head, "reports": reports})
        except OSError:
            pass


def start_scan():
    """(Re)build every skill's scan report, from disk cache when nothing changed."""
    head = _heads()
    index = get_index()
    _scan.update(head=head, reports={}, done=False, gen=_scan["gen"] + 1)
    cached = _read_json(SCAN_CACHE, {})
    if cached.get("head") == head and set(cached.get("reports", {})) >= set(index):
        _scan.update(reports=cached["reports"], done=True)
        return
    threading.Thread(
        target=_scan_all, args=(_scan["gen"], head, index), daemon=True
    ).start()


def _verdict(sid):
    report = _scan["reports"].get(sid)
    return report["verdict"] if report else None


def startup():
    """Begin scanning in the background."""
    start_scan()


# -------------------------------------------------------------------- read API


@router.get("")
def list_skills(q: str = "", category: str = "", source: str = ""):
    needle = q.lower().strip()
    items = [
        {**s, "risk": _verdict(s["id"])}
        for s in get_index().values()
        if (not category or s["category"] == category)
        and (not source or s["source"] == source)
        and (not needle or needle in f"{s['id']} {s['description']}".lower())
    ]
    return {"count": len(items), "skills": items}


@router.get("/categories")
def categories():
    counts = {}
    for skill in get_index().values():
        counts[skill["category"]] = counts.get(skill["category"], 0) + 1
    return counts


@router.get("/sources")
def sources():
    index = get_index()
    out = []
    for src in _config()["sources"]:
        mine = [s for s in index.values() if s["source"] == src["id"]]
        out.append({
            "id": src["id"],
            "label": src.get("label", src["id"]),
            "homepage": src.get("homepage", ""),
            "license": src.get("license", ""),
            "cloned": (SOURCES_DIR / src["id"]).is_dir(),
            "kind": "git" if src.get("url") else "upload",
            "skills": len(mine),
            "commit": mine[0]["commit"] if mine else "",
        })
    return out


@router.get("/scan/status")
def scan_status():
    total = len(get_index())
    reports = list(_scan["reports"].values())
    return {
        "done": _scan["done"],
        "scanned": len(reports),
        "total": total,
        "verdicts": {
            v: sum(1 for r in reports if r["verdict"] == v)
            for v in ("clean", "warn", "block")
        },
    }


@router.get("/install.py", response_class=PlainTextResponse)
def installer():
    return INSTALLER.read_text()


def _manifest():
    return _read_json(MANIFEST_FILE, {})


@router.get("/targets")
def targets():
    """Each tool's skills folder, what is in it, and what this tool put there."""
    ids = get_index().keys()
    managed = _manifest()
    return {
        key: {
            "label": t["label"],
            "dir": str(t["dir"]),
            "installed": [i for i in ids if (t["dir"] / i / "SKILL.md").exists()],
            "managed": [i for i in managed.get(key, {}) if (t["dir"] / i).exists()],
        }
        for key, t in TARGETS.items()
    }


# ------------------------------------------------------------ catalog edits


@router.get("/removed")
def removed():
    return _read_json(REMOVED_FILE, {})


@router.delete("/{sid}")
def remove_from_catalog(sid: str):
    """Hide a skill from the catalog. Does not touch installed copies."""
    global _index
    entry = get_index().get(sid)
    if not entry:
        raise HTTPException(404, "unknown skill")
    data = _read_json(REMOVED_FILE, {})
    data[sid] = {
        "source": entry["source"],
        "path": entry["path"],
        "verdict": _verdict(sid),
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    _write_json(REMOVED_FILE, data)
    with _lock:
        _index = None
    return {"ok": True, "removed": sid}


@router.post("/removed/{sid}/restore")
def restore_to_catalog(sid: str):
    global _index
    data = _read_json(REMOVED_FILE, {})
    if sid not in data:
        raise HTTPException(404, "not in the removed list")
    del data[sid]
    _write_json(REMOVED_FILE, data)
    with _lock:
        _index = None
    return {"ok": True, "restored": sid}


# ------------------------------------------------------------------- importing


class ImportIn(BaseModel):
    ids: list[str]
    targets: list[str] = ["claude", "codex"]
    replace: bool = False
    # Skills the user reviewed and explicitly accepts despite a "block" verdict.
    allow_blocked: list[str] = []


def _name_clash(base, sid, name):
    """Folder in base (other than sid) that already provides a skill called name."""
    wanted = name.strip().lower()
    candidates = list(base.glob("*")) + list((base / ".system").glob("*"))
    for folder in candidates:
        manifest = folder / "SKILL.md"
        if folder.name in (sid, ".system") or not manifest.is_file():
            continue
        try:
            head = manifest.read_text(errors="replace")[:4000]
        except OSError:
            continue
        if _frontmatter(head).get("name", "").strip().lower() == wanted:
            return folder.name
    return None


def _place(staged, target_key, sid, name, replace):
    """Copy a scanned, staged skill into one tool's folder."""
    base = TARGETS[target_key]["dir"]
    dest = base / sid
    if dest.exists() and not replace:
        return {"status": "exists"}
    clash = _name_clash(base, sid, name)
    if clash:
        return {
            "status": "name-conflict",
            "detail": f"folder '{clash}' already provides a skill named '{name}'",
        }
    tmp = base / f".{sid}.import-{uuid.uuid4().hex[:8]}"
    try:
        base.mkdir(parents=True, exist_ok=True)
        shutil.copytree(staged, tmp)
        result = {"status": "installed"}
        if dest.exists():
            backup = BACKUP_DIR / target_key / f"{sid}-{time.strftime('%Y%m%d-%H%M%S')}"
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dest), str(backup))
            result["backup"] = str(backup)
        tmp.rename(dest)
        return result
    except OSError as err:
        shutil.rmtree(tmp, ignore_errors=True)
        return {"status": "error", "detail": str(err)}


@router.post("/import")
def import_skills(item: ImportIn):
    """Scan skills, then copy them into Claude Code's and/or Codex's folder."""
    wanted = list(dict.fromkeys(item.targets))
    if not wanted or any(t not in TARGETS for t in wanted):
        raise HTTPException(400, "targets must be a non-empty list of: " + ", ".join(TARGETS))
    index = get_index()
    results = []
    with _import_lock:
        manifest = _manifest()
        for sid in dict.fromkeys(item.ids):
            entry = index.get(sid)
            if not entry:
                results.append({"id": sid, "status": "unknown"})
                continue
            src = _root(entry)
            staged = STAGING_DIR / f"{sid}-{uuid.uuid4().hex[:8]}"
            try:
                # Copy once, scan that copy, and install the very same bytes
                # to every target, so nothing can change between check and use.
                for rel in _files(src):
                    out = staged / rel
                    out.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src / rel, out)
                report = skills_scan.scan_skill(staged, use_cache=False)
                if report["verdict"] == "block" and sid not in item.allow_blocked:
                    results.append({"id": sid, "status": "blocked", "report": report})
                    continue
                meta = _frontmatter((staged / "SKILL.md").read_text(errors="replace"))
                if not meta.get("name") or not meta.get("description"):
                    results.append({
                        "id": sid,
                        "status": "invalid",
                        "detail": "SKILL.md needs name and description in its frontmatter",
                    })
                    continue
                placed = {}
                for key in wanted:
                    placed[key] = _place(staged, key, sid, meta["name"], item.replace)
                    if placed[key]["status"] == "installed":
                        manifest.setdefault(key, {})[sid] = {
                            "source": entry["source"],
                            "commit": entry["commit"],
                            "verdict": report["verdict"],
                            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        }
                results.append({
                    "id": sid,
                    "status": "ok",
                    "targets": placed,
                    "verdict": report["verdict"],
                    "overridden": report["verdict"] == "block",
                    "report": report if report["verdict"] != "clean" else None,
                })
            except OSError as err:
                results.append({"id": sid, "status": "error", "detail": str(err)})
            finally:
                shutil.rmtree(staged, ignore_errors=True)
        _write_json(MANIFEST_FILE, manifest)
    return {"targets": wanted, "results": results}


# --------------------------------------------------------------------- refresh


@router.post("/refresh")
def refresh():
    """Clone missing sources and move the rest to their newest commit."""
    global _index
    report = []
    with _lock:
        for src in _config()["sources"]:
            if not src.get("url"):
                continue
            ok, detail = _update_source(src, SOURCES_DIR / src["id"])
            report.append({"id": src["id"], "ok": ok, "detail": detail})
        _index = None
    count = len(get_index())
    start_scan()
    return {"ok": all(r["ok"] for r in report), "skills": count, "sources": report}


# ------------------------------------------------------- skills the user adds


class LinkIn(BaseModel):
    url: str


class UploadIn(BaseModel):
    filename: str
    data: str  # base64


_LINK = re.compile(
    r"https://(?P<host>[a-z0-9.-]+(?::\d+)?)/(?P<repo>[\w.-]+(?:/[\w.-]+)+?)(?:\.git)?"
    r"(?:/tree/(?P<branch>[\w.][\w.-]*)(?:/(?P<path>[\w. /-]+))?)?/?", re.IGNORECASE)


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "skills"


def _add_source(entry, fill):
    """Fill the source's folder, and keep it only when it holds at least one skill."""
    global _index
    repo = SOURCES_DIR / entry["id"]
    with _lock:
        cfg = _read_json(SOURCES_FILE, {})
        others = [s for s in cfg.get("sources", []) if s["id"] != entry["id"]]
        shutil.rmtree(repo, ignore_errors=True)
        problem = fill(repo)
        if not problem:
            _write_json(SOURCES_FILE, {**cfg, "sources": [*others, entry]})
            count = sum(1 for s in _build_index().values() if s["source"] == entry["id"])
            problem = "" if count else "no skills found; a skill is a folder with a SKILL.md file"
        if problem:
            shutil.rmtree(repo, ignore_errors=True)
            _write_json(SOURCES_FILE, {**cfg, "sources": others})
        _index = None
    start_scan()
    if problem:
        raise HTTPException(400, problem)
    return {"id": entry["id"], "skills": count}


@router.post("/sources")
def add_link(item: LinkIn):
    """Download the skills behind a link to a git repository, or to one folder in it."""
    link = _LINK.fullmatch(item.url.strip())
    if not link or ".." in item.url:
        raise HTTPException(400, "use a link such as https://github.com/owner/repository")
    name = link["repo"]
    entry = {"id": _slug(name + "-" + (link["path"] or "")), "label": name + (f"/{link['path']}" if link["path"] else ""),
             "url": f"https://{link['host']}/{name}.git", "homepage": item.url.strip()}
    for key in ("branch", "path"):
        if link[key]:
            entry[key] = link[key].strip("/")
    if any(s["id"] == entry["id"] for s in _config()["sources"]):
        raise HTTPException(409, "this link was already added")

    def download(repo):
        ok, detail = _update_source(entry, repo)
        return "" if ok else f"download failed: {detail}"

    return _add_source(entry, download)


@router.post("/upload")
def add_file(item: UploadIn):
    """Unpack a .zip or .skill file, or take a single SKILL.md."""
    try:
        data = base64.b64decode(item.data, validate=True)
    except binascii.Error:
        raise HTTPException(400, "the file could not be read") from None
    name = Path(item.filename).name
    if name.lower().endswith(".md"):
        title = _frontmatter(data.decode("utf-8", "replace")).get("name") or Path(name).stem
        files = {"SKILL.md": data}
    else:
        title, files = Path(name).stem, _unzip(data)

    def unpack(repo):
        for rel, content in files.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_bytes(content)

    entry = {"id": _slug(title), "label": title}
    if any(s["id"] == entry["id"] and s.get("url") for s in _config()["sources"]):
        raise HTTPException(409, "a link with this name was already added")
    return _add_source(entry, unpack)


def _unzip(data):
    files, left = {}, MAX_UPLOAD_BYTES
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            members = [m for m in zf.infolist() if not m.is_dir() and not m.filename.startswith("__MACOSX/")]
            if len(members) > MAX_UPLOAD_FILES:
                raise HTTPException(400, "the archive holds too many files")
            for member in members:
                parts = member.filename.replace("\\", "/").split("/")
                if any(p in ("", ".", "..", ".git") or ":" in p for p in parts):
                    raise HTTPException(400, "the archive contains an unsafe path")
                with zf.open(member) as part:  # the size in the header can lie, so count while reading
                    content = part.read(left + 1)
                left -= len(content)
                if left < 0:
                    raise HTTPException(400, "the archive is too large")
                files["/".join(parts)] = content
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError):
        raise HTTPException(400, "the file is not a readable .zip") from None
    return files


@router.delete("/sources/{source_id}")
def remove_source(source_id: str):
    """Forget a link or upload. Skills already installed from it stay."""
    global _index
    with _lock:
        cfg = _read_json(SOURCES_FILE, {})
        kept = [s for s in cfg.get("sources", []) if s["id"] != source_id]
        if len(kept) == len(cfg.get("sources", [])):
            raise HTTPException(404, "unknown source")
        _write_json(SOURCES_FILE, {**cfg, "sources": kept})
        folder = SOURCES_DIR / source_id
        if folder.resolve().parent == SOURCES_DIR.resolve() and not folder.is_symlink():
            shutil.rmtree(folder, ignore_errors=True)
        _index = None
    start_scan()
    return {"ok": True}


# ------------------------------------------------------------ per-skill reads


@router.get("/{sid}")
def get_skill(sid: str):
    entry, root = _skill(sid)
    return {
        **entry,
        "content": (root / "SKILL.md").read_text(errors="replace"),
        "files": _files(root),
    }


@router.get("/{sid}/scan")
def scan_one(sid: str):
    _, root = _skill(sid)
    return {"id": sid, **skills_scan.scan_skill(root)}


@router.get("/{sid}/files/{path:path}")
def get_file(sid: str, path: str):
    _, root = _skill(sid)
    target = (root / path).resolve()
    if root.resolve() not in target.parents or not target.is_file():
        raise HTTPException(404, "not found")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise HTTPException(413, "file too large")
    # A skill is untrusted. Served as HTML or a script it would run with access to
    # the secrets API, so it always goes out as a plain text download.
    return FileResponse(target, media_type="text/plain", filename=target.name)


@router.get("/{sid}/archive.zip")
def get_archive(sid: str, allow_blocked: bool = False):
    _, root = _skill(sid)
    report = skills_scan.scan_skill(root)
    if report["verdict"] == "block" and not allow_blocked:
        raise HTTPException(
            403,
            f"{sid} failed the safety scan ({report['counts']['critical']} critical, "
            f"{report['counts']['high']} high); review GET /api/skills/{sid}/scan, "
            "then retry with ?allow_blocked=true",
        )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in _files(root):
            zf.write(root / rel, f"{sid}/{rel}")
    return Response(
        buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{sid}.zip"'},
    )
