# SPDX-License-Identifier: AGPL-3.0-or-later
"""Brings the catalog and the folders of the tools in step, in both directions.

Each installed copy remembers the fingerprint it had when both sides were last
equal. Comparing with it tells which side changed:

  same         nothing to do
  new          only in the tool          -> copied into the source "My skills"
  edited       changed in the tool       -> copied into "My skills", if it lives there
  outdated     changed in the catalog    -> the tool gets the new version
  own_changes  changed in the tool, but the skill belongs to a link or upload: left alone
  differs      both changed, or it is unknown which one: left alone
  hidden       taken out of the catalog by the person: left alone

Nothing is deleted, and nothing is installed into a tool that does not have the
skill. Every copy is scanned first, and a replaced copy goes to backups/.
"""

import hashlib
import shutil
import time
import uuid

from . import skills_scan
from .errors import Refused

OWN = "_own"  # no link or upload can get an id with an underscore


def fingerprint(root, files):
    total = hashlib.sha256()
    for rel in files:
        total.update(rel.encode() + b"\0" + hashlib.sha256((root / rel).read_bytes()).digest())
    return total.hexdigest()


class Sync:
    """One comparison of a Catalog with its tools. The catalog's work lock must be held to run it."""

    def __init__(self, catalog, targets, files, frontmatter, now):
        wanted = list(dict.fromkeys(targets))
        if not wanted or any(t not in catalog.targets for t in wanted):
            raise Refused("targets must be a non-empty list of: " + ", ".join(catalog.targets))
        self.catalog, self.targets = catalog, wanted
        self.files, self.frontmatter, self.now = files, frontmatter, now

    def _print(self, root):
        return fingerprint(root, self.files(root))

    def _copies(self, target):
        """The skills in one tool's folder. A link to another folder belongs to someone else."""
        base = self.catalog.targets[target]["dir"]
        return [m.parent for m in sorted(base.glob("*/SKILL.md"))
                if not (m.is_symlink() or m.parent.is_symlink() or m.parent.name.startswith("."))]

    def compare(self):
        entries, hidden, manifest = self.catalog._entries(), self.catalog.hidden(), self.catalog._read("installed.json")
        prints, items = {}, []  # prints: {id: fingerprint in the catalog}
        for target in self.targets:
            for folder in self._copies(target):
                sid = folder.name
                if sid not in entries:
                    items.append({"id": sid, "tool": target, "state": "hidden" if sid in hidden else "new"})
                    continue
                if sid not in prints:
                    prints[sid] = self._print(self.catalog._root(entries[sid]))
                mine, before = self._print(folder), manifest.get(target, {}).get(sid, {}).get("print")
                if mine == prints[sid]:
                    state = "same"
                elif before == mine:
                    state = "outdated"
                elif before == prints[sid]:
                    state = "edited" if entries[sid]["source"] == OWN else "own_changes"
                else:
                    state = "differs"
                items.append({"id": sid, "tool": target, "state": state})
        return items

    def run(self):
        """First everything the tools have to give, then what the catalog has to give."""
        results, taken = {}, set()
        for item in self.compare():
            # The same skill can be new in two tools. The second one is compared again below.
            if item["state"] in ("new", "edited") and item["id"] not in taken:
                results[item["tool"], item["id"]] = result = self._take(item)
                if result == "collected":
                    taken.add(item["id"])
        if taken:
            self._list_own()
        out = []
        for item in self.compare():
            key = item["tool"], item["id"]
            result = results.get(key) or (self._give(item) if item["state"] == "outdated" else "same" if item["state"] == "same" else "left")
            if result in ("collected", "updated", "same"):
                self._remember(item["tool"], item["id"])
            out.append({**item, "result": result})
        return out

    def _staged(self, root):
        staged = self.catalog.folder / "staging" / uuid.uuid4().hex
        for rel in self.files(root):
            (staged / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / rel, staged / rel)
        return staged

    def _take(self, item):
        """From the tool into "My skills". What is scanned is exactly what is kept."""
        catalog, sid = self.catalog, item["id"]
        staged = self._staged(catalog.targets[item["tool"]]["dir"] / sid)
        try:
            meta = self.frontmatter((staged / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
            if not meta.get("name") or not meta.get("description"):
                return "invalid"
            if skills_scan.scan_skill(staged, use_cache=False)["verdict"] == "block":
                return "blocked"
            place = catalog._sources / OWN / sid
            place.parent.mkdir(parents=True, exist_ok=True)
            if place.exists():
                self._keep_old(place, OWN, sid)
            staged.rename(place)
        except OSError:
            return "error"
        finally:
            shutil.rmtree(staged, ignore_errors=True)
        return "collected"

    def _list_own(self):
        catalog = self.catalog
        cfg = catalog._read("sources.json")
        sources = cfg.get("sources", [])
        own = next((s for s in sources if s["id"] == OWN), None)
        if own is None:
            own = {"id": OWN, "label": "My skills"}
            sources = [*sources, own]
        own["added"] = uuid.uuid4().hex  # tells the scan that the content is new
        catalog._write("sources.json", {**cfg, "sources": sources})
        catalog._changed()

    def _give(self, item):
        """From the catalog into the tool."""
        catalog, sid = self.catalog, item["id"]
        entry, root = catalog._find(sid)
        staged = self._staged(root)
        try:
            if skills_scan.scan_skill(staged, use_cache=False)["verdict"] == "block":
                return "blocked"
            meta = self.frontmatter((staged / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
            placed = catalog._place(staged, item["tool"], sid, meta.get("name", sid), replace=True)["status"]
        except OSError:
            return "error"
        finally:
            shutil.rmtree(staged, ignore_errors=True)
        return "updated" if placed == "installed" else placed

    def _remember(self, target, sid):
        """Both sides are equal now."""
        catalog = self.catalog
        entry, manifest = catalog._find(sid)[0], catalog._read("installed.json")
        old = manifest.setdefault(target, {}).get(sid, {})
        mark = self._print(catalog.targets[target]["dir"] / sid)
        if old.get("print") != mark:
            manifest[target][sid] = {"verdict": catalog._verdict(sid), **old, "source": entry["source"], "commit": entry["commit"],
                                     "print": mark, "at": self.now()}
            catalog._write("installed.json", manifest)

    def _keep_old(self, folder, group, sid):
        backup = self.catalog.folder / "backups" / group / f"{sid}-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(folder), str(backup))
