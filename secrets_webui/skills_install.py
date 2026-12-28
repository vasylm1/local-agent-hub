#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Install skills from the local skills API into Claude Code and/or Codex.

  curl -s http://127.0.0.1:8766/api/skills/install.py | python3 - --list
  curl -s http://127.0.0.1:8766/api/skills/install.py | python3 - --target claude seo-audit
  python3 skills_install.py --target both --category marketing-skill
  python3 skills_install.py --target codex --all --force

Both tools read <dir>/<skill-id>/SKILL.md, so the same archive serves either.
Existing skills are skipped unless --force is given.
"""

import argparse
import io
import json
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

TARGETS = {
    "claude": [Path.home() / ".claude" / "skills"],
    "codex": [Path.home() / ".codex" / "skills"],
}
TARGETS["both"] = TARGETS["claude"] + TARGETS["codex"]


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
    ap.add_argument("--target", default="both", help="claude, codex, both, or a dir")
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

    dirs = TARGETS.get(args.target) or [Path(args.target).expanduser()]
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
