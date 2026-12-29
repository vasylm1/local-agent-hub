# SPDX-License-Identifier: AGPL-3.0-or-later
"""The skills a person added, what the safety scan says, and where they are installed.

A skill is any directory holding a SKILL.md. Claude Code (~/.claude/skills/<id>/)
and Codex (~/.codex/skills/<id>/) use the same layout, so one copy works for both.

One folder holds everything: sources.json (empty until the person adds
something), sources/<id>/ (git clones and unpacked uploads), removed.json
(hidden from the catalog), installed.json (what this tool put where), backups/
(folders replaced by an import), staging/ and scan-cache.json.

The catalog keeps its index and its scan reports in step with that folder.
Downloads happen in staging/, so reading never waits for them.
"""

import hashlib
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

from . import skills_scan, skills_sync, skills_topics
from .errors import Conflict, NotAllowed, NotFound, Refused, TooLarge

# Mirrors of the real skills, plus fixtures that are not installable skills.
SKIP_DIRS = {".git", ".gemini", ".codex", "assets", "tests", "node_modules"}
GENERIC_DIRS = {"skills", ".claude", ".curated", ".agents"}
OWN_SKILL = Path(__file__).parent / "agent_skill" / "use-my-secrets"
OWN_ID = OWN_SKILL.parent.name.replace("_", "-")  # its source
MAX_FILE_BYTES = 5_000_000
MAX_UPLOAD_BYTES = 50_000_000
MAX_UPLOAD_FILES = 2000
LINK = re.compile(
    r"https://(?P<host>[a-z0-9.-]+(?::\d+)?)/(?P<repo>[\w.-]+(?:/[\w.-]+)+?)(?:\.git)?"
    r"(?:/tree/(?P<branch>[\w.][\w.-]*)(?:/(?P<path>[\w. /-]+))?)?/?", re.IGNORECASE)


class Catalog:
    def __init__(self, folder, targets, read_secret=None):
        """targets: {key: {"label", "dir", "found"}}. read_secret(section, key) gives the token of a private source."""
        self.folder = Path(folder)
        self.targets = targets
        self.read_secret = read_secret
        self.fetch = self._git_fetch  # (entry, repo) -> (ok, detail)
        self._sources = self.folder / "sources"
        self._lock = threading.RLock()  # index and scan; held for moments only
        self._work = threading.Lock()  # one change of the sources, or one import, at a time
        self._index = None
        self._scan = None
        self._adopt_old_clones()

    # ------------------------------------------------------------- reading

    def skills(self, q="", category="", source=""):
        needle = q.lower().strip()
        return [{**s, "risk": self._verdict(s["id"])} for s in self._entries().values()
                if (not category or s["category"] == category) and (not source or s["source"] == source)
                and (not needle or needle in f"{s['id']} {s['description']}".lower())]

    def skill(self, sid):
        entry, root = self._find(sid)
        raw = (root / "SKILL.md").read_bytes()
        return {**entry, "content": raw.decode("utf-8", "replace"), "files": _files(root), "version": _version(raw)}

    def file(self, sid, path):
        """The path on disk of one file in a skill."""
        _, root = self._find(sid)
        target = (root / path).resolve()
        if root.resolve() not in target.parents or not target.is_file():
            raise NotFound
        if target.stat().st_size > MAX_FILE_BYTES:
            raise TooLarge("file too large")
        return target

    def archive(self, sid, allow_blocked=False):
        """The skill as the bytes of a .zip."""
        _, root = self._find(sid)
        report = skills_scan.scan_skill(root)
        if report["verdict"] == "block" and not allow_blocked:
            raise NotAllowed(f"{sid} failed the safety scan ({report['counts']['critical']} critical, {report['counts']['high']} high); "
                             f"review GET /api/skills/{sid}/scan, then retry with ?allow_blocked=true")
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            for rel in _files(root):
                zf.write(root / rel, f"{sid}/{rel}")
        return out.getvalue()

    def report(self, sid):
        return {"id": sid, **skills_scan.scan_skill(self._find(sid)[1])}

    def categories(self):
        counts = {}
        for skill in self._entries().values():
            counts[skill["category"]] = counts.get(skill["category"], 0) + 1
        return counts

    def sources(self):
        entries, out = self._entries().values(), []
        for src in self._config()["sources"]:
            mine = [s for s in entries if s["source"] == src["id"]]
            out.append({
                "id": src["id"],
                "label": src.get("label", src["id"]),
                "homepage": src.get("homepage", ""),
                "license": src.get("license", ""),
                "cloned": (self._sources / src["id"]).is_dir(),
                "kind": "git" if src.get("url") else "upload",
                "skills": len(mine),
                "commit": mine[0]["commit"] if mine else "",
            })
        return out

    def scan_status(self):
        total, scan = len(self._entries()), self._current_scan()
        verdicts = [r["verdict"] for r in list(scan["reports"].values())]
        return {"done": scan["done"], "scanned": len(verdicts), "total": total,
                "verdicts": {v: verdicts.count(v) for v in ("clean", "warn", "block")}}

    def installed(self):
        """Each tool's skills folder, what is in it, and what this app put there."""
        ids, managed = self._entries().keys(), self._read("installed.json")
        return {key: {
            "label": t["label"],
            "dir": str(t["dir"]),
            "found": t.get("found", True),
            "installed": [i for i in ids if (t["dir"] / i / "SKILL.md").exists()],
            "managed": [i for i in managed.get(key, {}) if (t["dir"] / i).exists()],
        } for key, t in self.targets.items()}

    # ------------------------------------------------------------- sources

    def add_link(self, url):
        """Download the skills behind a link to a git repository, or to one folder in it."""
        link = LINK.fullmatch(url.strip())
        if not link or ".." in url:
            raise Refused("use a link such as https://github.com/owner/repository")
        name = link["repo"]
        entry = {"id": _slug(name + "-" + (link["path"] or "")), "label": name + (f"/{link['path']}" if link["path"] else ""),
                 "url": f"https://{link['host']}/{name}.git", "homepage": url.strip()}
        for key in ("branch", "path"):
            if link[key]:
                entry[key] = link[key].strip("/")

        def download(repo):
            ok, detail = self.fetch(entry, repo)
            if not ok:
                raise Refused(f"download failed: {detail}")

        with self._work:
            if self._place_source(entry):
                raise Conflict("this link was already added")
            return self._add(entry, download)

    def add_file(self, filename, data, replace=False):
        """Unpack a .zip or .skill file, or take a single SKILL.md."""
        name = Path(filename).name
        if name.lower().endswith(".md"):
            title = _frontmatter(data.decode("utf-8", "replace")).get("name") or Path(name).stem
            files = {"SKILL.md": data}
        else:
            title, files = Path(name).stem, _unzip(data)
        entry = {"id": _slug(title), "label": title, "added": uuid.uuid4().hex}  # tells the scan that the content is new

        def unpack(repo):
            for rel, content in files.items():
                (repo / rel).parent.mkdir(parents=True, exist_ok=True)
                (repo / rel).write_bytes(content)

        with self._work:
            if self._place_source(entry) and not replace:
                raise Conflict("an upload with this name already exists")
            return self._add(entry, unpack)

    def add_own(self):
        """Add the skill that comes with this app, or bring it to the version of this app."""
        entry = {"id": OWN_ID, "label": "local-agent-hub", "added": uuid.uuid4().hex}
        with self._work:
            self._place_source(entry)
            return self._add(entry, lambda repo: shutil.copytree(OWN_SKILL, repo / OWN_SKILL.name))

    def remove_source(self, source_id):
        """Forget a link or upload. Skills already installed from it stay."""
        with self._work:
            cfg = self._read("sources.json")
            kept = [s for s in cfg.get("sources", []) if s["id"] != source_id]
            if len(kept) == len(cfg.get("sources", [])):
                raise NotFound("unknown source")
            self._write("sources.json", {**cfg, "sources": kept})
            self._unhide_all(source_id)
            folder = self._sources / source_id
            if folder.resolve().parent == self._sources.resolve() and not folder.is_symlink():
                shutil.rmtree(folder, ignore_errors=True)
            self._changed()

    def refresh(self):
        """Clone missing sources and move the rest to their newest commit."""
        report = []
        with self._work:
            for src in self._config()["sources"]:
                if src.get("url"):
                    ok, detail = self.fetch(src, self._sources / src["id"])
                    report.append({"id": src["id"], "ok": ok, "detail": detail})
            self._changed()
        return {"ok": all(r["ok"] for r in report), "skills": len(self._entries()), "sources": report}

    def _place_source(self, entry):
        """Give the entry an id no other source has. True when the same source is already there."""
        have = {s["id"]: s for s in self._config()["sources"]}
        for candidate in (entry["id"], f"{entry['id']}-{hashlib.sha256((entry.get('url') or entry['label']).encode()).hexdigest()[:8]}"):
            entry["id"], other = candidate, have.get(candidate)
            if other is None:
                return False
            if other.get("url") == entry.get("url") and (entry.get("url") or other.get("label", other["id"]) == entry["label"]):
                return True
        raise Conflict("another source has this name")

    def _add(self, entry, fill):
        """Fill a new folder, and use it only when it holds at least one skill."""
        staged, repo = self.folder / "staging" / uuid.uuid4().hex, self._sources / entry["id"]
        try:
            staged.mkdir(parents=True)
            fill(staged)
            count = len(_skill_folders(entry, staged))
            if not count:
                raise Refused("no skills found; a skill is a folder with a SKILL.md file")
            cfg = self._read("sources.json")
            others = [s for s in cfg.get("sources", []) if s["id"] != entry["id"]]
            repo.parent.mkdir(parents=True, exist_ok=True)
            shutil.rmtree(repo, ignore_errors=True)
            staged.rename(repo)
            self._write("sources.json", {**cfg, "sources": [*others, entry]})
            self._unhide_all(entry["id"])  # who adds it again wants to see it
        finally:
            shutil.rmtree(staged, ignore_errors=True)
        self._changed()
        return {"id": entry["id"], "skills": count}

    def _adopt_old_clones(self):
        """Version 1.0 had preset sources that were not written to sources.json. Keep the ones in use."""
        if (self.folder / "sources.json").exists() or not self._sources.is_dir():
            return
        found = []
        for repo in sorted(p for p in self._sources.iterdir() if (p / ".git").exists()):
            url = _git(repo, "remote", "get-url", "origin").stdout.strip()
            if url.startswith("https://"):
                found.append({"id": repo.name, "label": urlsplit(url).path.strip("/").removesuffix(".git"), "url": url,
                              "homepage": url.removesuffix(".git")})
        if found:
            self._write("sources.json", {"sources": found})

    def _git_fetch(self, src, repo):
        """Clone a source, or move its clone to the upstream tip.

        Clones are shallow, so a new tip often has no visible common ancestor and
        "pull --ff-only" refuses it. Fetch and reset instead; a clone holding local
        edits is left alone.
        """
        def run(*args, timeout):
            return subprocess.run(["git", *args], capture_output=True, text=True, timeout=timeout, env=env)

        try:
            env = self._git_env(src)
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
        except (subprocess.TimeoutExpired, OSError, KeyError, NotFound) as err:
            return False, str(err)
        ok = done.returncode == 0
        lines = (done.stdout if ok else done.stderr).strip().splitlines()
        return ok, lines[-1] if lines else ""

    def _git_env(self, src):
        """Environment for git; a source with "token" gets it for its own host only."""
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        ref = src.get("token")
        if ref:
            url = urlsplit(src["url"])
            env.update({
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": f"http.{url.scheme}://{url.netloc}/.extraHeader",
                "GIT_CONFIG_VALUE_0": "Authorization: token " + self.read_secret(ref["section"], ref["key"]),
            })
        return env

    # ------------------------------------------------------- hidden skills

    def hidden(self):
        return self._read("removed.json")

    def hide(self, sid):
        """Take a skill out of the catalog. Does not touch installed copies."""
        entry = self._find(sid)[0]
        with self._lock:
            self._write("removed.json", {**self.hidden(), sid: {
                "source": entry["source"], "path": entry["path"], "verdict": self._verdict(sid), "at": _now()}})
            self._changed()

    def unhide(self, sid):
        with self._lock:
            hidden = self.hidden()
            if hidden.pop(sid, None) is None:
                raise NotFound("not in the removed list")
            self._write("removed.json", hidden)
            self._changed()

    def _unhide_all(self, source_id):
        hidden = self.hidden()
        kept = {sid: h for sid, h in hidden.items() if h.get("source") != source_id}
        if kept != hidden:
            self._write("removed.json", kept)

    # ------------------------------------------------------------- editing

    def edit(self, sid, text, version):
        """Change the SKILL.md of a skill that came from a file, a tool or the page. The earlier folder is kept."""
        with self._work:
            entry, root = self._find(sid)
            if not entry["editable"]:
                raise Refused("this skill comes from a link or from the app, so its next update would undo the change")
            manifest = root / "SKILL.md"
            meta = _frontmatter(text)
            if not text.strip():
                raise Refused("the text is empty")
            if not meta.get("name") or not meta.get("description"):
                raise Refused("SKILL.md needs a name and a description at the top")
            if version != _version(manifest.read_bytes()):
                raise Conflict("the file was changed by somebody else in the meantime")
            shutil.copytree(root, self._backup_place(entry["source"], sid), symlinks=True)
            tmp = manifest.with_name(".SKILL.tmp")
            tmp.write_bytes(text.encode("utf-8"))
            tmp.replace(manifest)
            cfg = self._read("sources.json")
            for src in cfg["sources"]:
                if src["id"] == entry["source"]:
                    src["added"] = uuid.uuid4().hex  # tells the scan that the content is new
            self._write("sources.json", cfg)
            self._changed()

    # ---------------------------------------------------------- installing

    def install(self, ids, targets, replace=False, allow_blocked=()):
        """Scan skills, then copy them into the folders of the chosen tools."""
        wanted = self._tools(targets)
        with self._work:
            manifest = self._read("installed.json")
            results = [self._install(sid, wanted, replace, sid in allow_blocked, manifest) for sid in dict.fromkeys(ids)]
            self._write("installed.json", manifest)
        return {"targets": wanted, "results": results}

    def uninstall(self, ids, targets):
        """Take skills out of the folders of the chosen tools. Each copy goes to backups/."""
        wanted = self._tools(targets)
        with self._work:
            manifest = self._read("installed.json")
            results = [{"id": sid, "targets": {key: self._uninstall(sid, key, manifest) for key in wanted}} for sid in dict.fromkeys(ids)]
            self._write("installed.json", manifest)
        return {"targets": wanted, "results": results}

    def _uninstall(self, sid, target, manifest):
        mine, folder = manifest.get(target, {}), self.targets[target]["dir"] / sid
        if sid not in mine and sid not in self._entries():
            return {"status": "unknown"}  # also keeps "../x" out
        if folder.is_symlink():
            return {"status": "link"}  # it belongs to someone else
        try:
            result = {"status": "missing"}
            if (folder / "SKILL.md").exists():  # without it, it may be a folder in which the tool sorts its skills
                result = {"status": "uninstalled", "backup": self._set_aside(folder, target)}
        except OSError as err:
            return {"status": "error", "detail": str(err)}
        mine.pop(sid, None)
        return result

    def _tools(self, targets):
        wanted = list(dict.fromkeys(targets))
        if not wanted or any(t not in self.targets for t in wanted):
            raise Refused("targets must be a non-empty list of: " + ", ".join(self.targets))
        return wanted

    def _backup_place(self, group, sid):
        place = self.folder / "backups" / group / f"{sid}-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        place.parent.mkdir(parents=True, exist_ok=True)
        return place

    def _set_aside(self, folder, group):
        """Move a folder to backups/ and say where it is."""
        backup = self._backup_place(group, folder.name)
        shutil.move(str(folder), str(backup))
        return str(backup)

    def _install(self, sid, targets, replace, allow_blocked, manifest):
        entry = self._entries().get(sid)
        if not entry:
            return {"id": sid, "status": "unknown"}
        src, staged = self._root(entry), self.folder / "staging" / f"{sid}-{uuid.uuid4().hex[:8]}"
        try:
            # Copy once, scan that copy, and install the very same bytes to every
            # target, so nothing can change between check and use.
            for rel in _files(src):
                out = staged / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src / rel, out)
            report = skills_scan.scan_skill(staged, use_cache=False)
            if report["verdict"] == "block" and not allow_blocked:
                return {"id": sid, "status": "blocked", "report": report}
            meta = _frontmatter((staged / "SKILL.md").read_text(errors="replace"))
            if not meta.get("name") or not meta.get("description"):
                return {"id": sid, "status": "invalid", "detail": "SKILL.md needs name and description in its frontmatter"}
            placed = {}
            for key in targets:
                placed[key] = self._place(staged, key, sid, meta["name"], replace)
                if placed[key]["status"] == "installed":
                    manifest.setdefault(key, {})[sid] = {
                        "source": entry["source"], "commit": entry["commit"], "verdict": report["verdict"], "at": _now(),
                        "print": skills_sync.fingerprint(staged, _files(staged))}
            return {"id": sid, "status": "ok", "targets": placed, "verdict": report["verdict"],
                    "overridden": report["verdict"] == "block", "report": report if report["verdict"] != "clean" else None}
        except OSError as err:
            return {"id": sid, "status": "error", "detail": str(err)}
        finally:
            shutil.rmtree(staged, ignore_errors=True)

    def _place(self, staged, target, sid, name, replace):
        """Copy a scanned, staged skill into one tool's folder."""
        base = self.targets[target]["dir"]
        dest = base / sid
        if dest.exists() and not replace:
            return {"status": "exists"}
        clash = _name_clash(base, sid, name)
        if clash:
            return {"status": "name-conflict", "detail": f"folder '{clash}' already provides a skill named '{name}'"}
        tmp = base / f".{sid}.import-{uuid.uuid4().hex[:8]}"
        try:
            base.mkdir(parents=True, exist_ok=True)
            shutil.copytree(staged, tmp)
            result = {"status": "installed"}
            if dest.exists():
                result["backup"] = self._set_aside(dest, target)
            tmp.rename(dest)
            return result
        except OSError as err:
            shutil.rmtree(tmp, ignore_errors=True)
            return {"status": "error", "detail": str(err)}

    # ---------------------------------------------------- in step with the tools

    def compare(self, targets):
        """Which skills differ between the tools and the catalog; changes nothing."""
        return {"items": skills_sync.Sync(self, targets, _files, _frontmatter, _now).compare()}

    def sync(self, targets):
        """Copy new and changed skills from the tools into the catalog, and newer versions from the catalog into the tools."""
        with self._work:
            return {"items": skills_sync.Sync(self, targets, _files, _frontmatter, _now).run()}

    # ------------------------------------------------------ index and scan

    def _changed(self):
        """The only place where index and scan are renewed."""
        with self._lock:
            self._index = self._scan = None
        self._current_scan()

    def _entries(self):
        with self._lock:
            if self._index is None:
                self._index = self._build_index()
            return self._index

    def _find(self, sid):
        entry = self._entries().get(sid)
        if not entry:
            raise NotFound("unknown skill")
        return entry, self._root(entry)

    def _root(self, entry):
        return self._sources / entry["source"] / entry["path"]

    def _build_index(self):
        cfg, removed, found = self._config(), self._read("removed.json"), []
        for src in cfg["sources"]:
            repo = self._sources / src["id"]
            found += [(src, repo, path) for path in _skill_folders(src, repo)]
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
                "category": next((part for part in rel.parts[:-1] if part not in GENERIC_DIRS), src["id"]),
                "source": src["id"],
                "path": rel.as_posix(),
                "commit": commits[src["id"]],
                "topic": skills_topics.topic(sid, meta.get("description", "")),
                "manual": meta.get("disable-model-invocation", "").lower() == "true",  # starts only when the person types its name
                "recommended": cfg["recommended"].get(f"{src['id']}/{path.name}"),
                "editable": not src.get("url") and src["id"] != OWN_ID,
            })
        return {e["id"]: e for e in entries if e["id"] not in removed}

    def _verdict(self, sid):
        report = self._current_scan()["reports"].get(sid)
        return report["verdict"] if report else None

    def _current_scan(self):
        """{"reports": {id: report}, "done": bool}; starts in the background when there is none for this index."""
        with self._lock:
            if self._scan is None:
                index = self._entries()
                state = ";".join(f"{s['id']}:{_commit(self._sources / s['id'])}{s.get('added', '')}" for s in self._config()["sources"])
                state += f"|{skills_scan.RULES_VERSION}"
                cached = self._read("scan-cache.json")
                if cached.get("head") == state and set(cached.get("reports", {})) >= set(index):
                    self._scan = {"reports": {sid: cached["reports"][sid] for sid in index}, "done": True}
                else:
                    self._scan = {"reports": {}, "done": False}
                    threading.Thread(target=self._scan_all, args=(self._scan, state, index), daemon=True).start()
            return self._scan

    def _scan_all(self, scan, state, index):
        for sid, entry in index.items():
            if self._scan is not scan:
                return  # the catalog changed meanwhile, and another scan runs
            report = skills_scan.scan_skill(self._root(entry))
            with self._lock:
                scan["reports"][sid] = report
        with self._lock:
            if self._scan is scan:
                try:
                    self._write("scan-cache.json", {"head": state, "reports": scan["reports"]})
                except OSError:
                    pass
        scan["done"] = True

    # --------------------------------------------------------------- files

    def _config(self):
        cfg = self._read("sources.json")
        return {"sources": cfg.get("sources", []), "recommended": cfg.get("recommended", {})}

    def _read(self, name):
        try:
            return json.loads((self.folder / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _write(self, name, data):
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = (self.folder / name).with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(self.folder / name)


# -------------------------------------------------------------------- helpers


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _version(raw):
    return hashlib.sha256(raw).hexdigest()[:16]


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "skills"


def _git(repo, *args, timeout=120):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=timeout,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def _commit(repo):
    if not (repo / ".git").exists():
        return ""  # an upload; git would answer for a parent folder
    run = _git(repo, "rev-parse", "HEAD")
    return run.stdout.strip() if run.returncode == 0 else ""


def _skill_folders(src, repo):
    """The skill folders of one source, in a stable order."""
    exclude, only = tuple(src.get("exclude", [])), src.get("path", "")
    found, whole = [], None  # whole: a repository that is itself one skill
    for root, dirs, files in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        if "SKILL.md" not in files or (Path(root) / "SKILL.md").is_symlink():
            continue
        rel = Path(root).relative_to(repo).as_posix()
        if rel == ".":
            whole = repo
        elif only and not (rel == only or rel.startswith(only + "/")):
            continue
        elif not any(rel == e or rel.startswith(e + "/") for e in exclude):
            found.append(Path(root))
    return found or ([whole] if whole and not only else [])


def _files(root):
    out = []
    for dirpath, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in {".git", "__pycache__"})
        for name in sorted(names):
            full = Path(dirpath) / name
            if not full.is_symlink():
                out.append(full.relative_to(root).as_posix())
    return out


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


def _name_clash(base, sid, name):
    """Folder in base (other than sid) that already provides a skill called name.

    Some tools sort skills into category folders, so folders without a skill of
    their own are searched one level deeper.
    """
    wanted = name.strip().lower()
    for manifest in [*base.glob("*/SKILL.md"), *base.glob("*/*/SKILL.md")]:
        folder = manifest.parent
        nested = folder.parent != base and (folder.parent / "SKILL.md").exists()  # belongs to that skill
        if folder == base / sid or nested or not manifest.is_file():
            continue
        try:
            head = manifest.read_text(errors="replace")[:4000]
        except OSError:
            continue
        if _frontmatter(head).get("name", "").strip().lower() == wanted:
            return folder.relative_to(base).as_posix()
    return None


def _unzip(data):
    files, left = {}, MAX_UPLOAD_BYTES
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            members = [m for m in zf.infolist() if not m.is_dir() and not m.filename.startswith("__MACOSX/")]
            if len(members) > MAX_UPLOAD_FILES:
                raise Refused("the archive holds too many files")
            for member in members:
                parts = member.filename.replace("\\", "/").split("/")
                # .GIT is .git on macOS and Windows
                if any(p.lower() in ("", ".", "..", ".git") or ":" in p for p in parts):
                    raise Refused("the archive contains an unsafe path")
                with zf.open(member) as part:  # the size in the header can lie, so count while reading
                    content = part.read(left + 1)
                left -= len(content)
                if left < 0:
                    raise Refused("the archive is too large")
                files["/".join(parts)] = content
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError):
        raise Refused("the file is not a readable .zip") from None
    if any(parent.as_posix() in files for name in files for parent in Path(name).parents):
        raise Refused("the archive uses one name for a file and a folder")
    return files
