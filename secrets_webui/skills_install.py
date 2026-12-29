#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Install skills from the local skills API into Claude Code, Codex, Hermes and other tools.

  curl -s http://127.0.0.1:8766/api/skills/install.py | python3 - --list
  curl -s http://127.0.0.1:8766/api/skills/install.py | python3 - --target claude seo-audit
  python3 skills_install.py --target claude,hermes --category marketing-skill
  python3 skills_install.py --target codex --all --force

Every tool reads <dir>/<skill-id>/SKILL.md, so the same archive serves all of them.
Existing skills are skipped unless --force is given.
"""

import argparse
import io
import json
import os
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

# The personal skills folder of each tool, below the home folder.
TOOLS = {
    "claude": ("Claude Code", ".claude/skills"),
    "codex": ("Codex", ".agents/skills"),
    "hermes": ("Hermes", ".hermes/skills"),
    "opencode": ("OpenCode", ".config/opencode/skills"),
    "gemini": ("Gemini CLI", ".gemini/skills"),
    "copilot": ("GitHub Copilot", ".copilot/skills"),
    "cursor": ("Cursor", ".cursor/skills"),
}


def tools():
    """{key: {"label", "dir", "found"}}. SKILLS_<KEY>_DIR moves a folder, SKILLS_TOOLS limits the list."""
    only = [k.strip() for k in os.environ.get("SKILLS_TOOLS", "").split(",") if k.strip()] or TOOLS
    out = {}
    for key, (label, place) in TOOLS.items():
        own, folder = os.environ.get(f"SKILLS_{key.upper()}_DIR"), Path.home() / place
        found = folder.parent.is_dir()
        if key == "codex":
            old = Path.home() / ".codex"
            found = found or old.is_dir()
            folder = old / "skills" if (old / "skills").is_dir() else folder  # what it read before .agents
        if own:
            folder = Path(own).expanduser()
            found = folder.parent.is_dir()
        if key in only:
            out[key] = {"label": label, "dir": folder, "found": found}
    return out


def usual(known):
    """The tools to install into when nothing is chosen."""
    return [key for key in ("claude", "codex") if key in known] or list(known)


def folders(target):
    """The folders for --target: names of tools, or a path."""
    known = tools()
    chosen = usual(known) if target in (None, "both") else [part.strip() for part in target.split(",")]
    unknown = [key for key in chosen if key not in known]
    if not unknown:
        return [known[key]["dir"] for key in chosen]
    if target.startswith((".", "~")) or "/" in target or os.sep in target:
        return [Path(target).expanduser()]
    raise SystemExit(f"unknown tool: {', '.join(unknown)}. Choose from {', '.join(known)}, or write a folder like ./skills")


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.read()


def safe_extract(data, dest):
    """Unzip into dest, refusing entries that would escape it."""
    root = dest.resolve()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for member in zf.infolist():
            out = (dest / member.filename).resolve()
            if root != out and root not in out.parents:
                raise SystemExit(f"unsafe path in archive: {member.filename}")
        zf.extractall(dest)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("skills", nargs="*", help="skill ids to install")
    ap.add_argument("--base", default="http://127.0.0.1:8766", help="API base URL")
    ap.add_argument("--target",
                    help="one or more of " + ", ".join(TOOLS) + ", separated by commas, or a folder like ./skills")
    ap.add_argument("--all", action="store_true", help="install every skill")
    ap.add_argument("--category", help="install every skill in a category")
    ap.add_argument("--query", help="install every skill matching a search term")
    ap.add_argument("--list", action="store_true", help="list skills and exit")
    ap.add_argument("--force", action="store_true", help="replace existing skills")
    ap.add_argument("--allow-blocked", action="store_true",
                    help="install skills that failed the safety scan (review them first)")
    args = ap.parse_args()

    api = args.base.rstrip("/") + "/api/skills"
    params = {k: v for k, v in (("category", args.category), ("q", args.query)) if v}
    query = "?" + urllib.parse.urlencode(params) if params else ""
    catalog = json.loads(fetch(api + query))["skills"]

    if args.list:
        for s in catalog:
            print(f"{s['id']:<40} [{s['category']}] {s['description'][:70]}")
        print(f"\n{len(catalog)} skills", file=sys.stderr)
        return

    if args.all or args.category or args.query:
        ids = [s["id"] for s in catalog]
    else:
        ids = args.skills
    if not ids:
        ap.error("name at least one skill, or use --all / --category / --query")

    dirs = folders(args.target)
    known = {s["id"] for s in catalog} if not args.skills else None
    for sid in ids:
        if known is not None and sid not in known:
            print(f"unknown skill: {sid}", file=sys.stderr)
            continue
        try:
            flag = "?allow_blocked=true" if args.allow_blocked else ""
            data = fetch(f"{api}/{urllib.parse.quote(sid)}/archive.zip{flag}")
        except urllib.error.HTTPError as err:
            if err.code == 403:
                print(f"BLOCKED {sid}: failed the safety scan. Review with: "
                      f"curl -s {api}/{sid}/scan   (override: --allow-blocked)",
                      file=sys.stderr)
            else:
                print(f"{sid}: HTTP {err.code}", file=sys.stderr)
            continue
        for base in dirs:
            target = base / sid
            if target.exists() and not args.force:
                print(f"skip   {target} (exists; use --force)")
                continue
            if target.exists():
                shutil.rmtree(target)
            base.mkdir(parents=True, exist_ok=True)
            safe_extract(data, base)
            print(f"install {target}")


if __name__ == "__main__":
    main()
