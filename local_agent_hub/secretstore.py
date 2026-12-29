# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Shared parser/serializer for ~/.secrets/secrets.md.

Format:

    ## section-name
    key: value
    other_key: |
      multi-line value, indented 2 spaces past the "other_key:" column,
      ends when a line's indentation drops back down

Inside a multi-line value an unindented blank line is an empty line, except at
the end, where it only separates entries. Final line breaks that belong to the
value are written as lines holding just the indentation.
"""
import re

HEADER = (
    "# Secrets\n"
    "#\n"
    "# One `## name` section per service/host. Plain `key: value` lines, or\n"
    "# `key: |` followed by indented lines for multi-line values (SSH keys, etc).\n"
    "# This file is chmod 600 - readable only by your user account.\n"
)

# A key is anything up to the first ':' (so keys can't contain ':'), and
# can't start with '#' (that's a comment line). Pipes, spaces, '@', '/',
# '$' etc. are all fine.
KEY_RE = re.compile(r"^([^\s:#][^:]*?)\s*:\s*(.*)$")


def valid_section(name):
    """Section names can't contain '.' (refs are split on the first '.')."""
    return bool(name) and name == name.strip() and not any(c in name for c in ".\r\n")


def valid_key(name):
    """Key names can't contain ':' or start with '#' (see KEY_RE)."""
    return (bool(name) and name == name.strip() and not name.startswith("#")
            and not any(c in name for c in ":\r\n"))


def _needs_block(v):
    # Single-line form strips surrounding whitespace and treats a bare "|"
    # as a block marker, so those values must use the block form instead.
    return "\n" in v or v != v.strip() or v == "|"


def parse(text):
    """Parse secrets.md text into an ordered dict: {section: {key: value}}."""
    sections = {}
    current = None
    key = None
    block_lines = None
    block_indent = None

    def flush_block():
        nonlocal block_lines, block_indent
        if block_lines is not None and current is not None and key is not None:
            while block_lines and block_lines[-1] is None:
                block_lines.pop()
            sections[current][key] = "\n".join(line or "" for line in block_lines)
        block_lines = None
        block_indent = None

    lines = text.split("\n")
    if all(line.endswith("\r") for line in lines[:-1]):  # saved by a Windows editor
        lines = [line.removesuffix("\r") for line in lines]
    for line in lines:
        if block_lines is not None:
            if line.startswith(" " * block_indent):
                block_lines.append(line[block_indent:])
                continue
            if line.strip() == "":
                block_lines.append(None)
                continue
            flush_block()

        stripped = line.strip()
        if stripped.startswith("## "):
            current = stripped[3:].strip()
            sections.setdefault(current, {})
            continue
        if not stripped or stripped.startswith("#"):
            continue
        m = KEY_RE.match(stripped)
        if m and current is not None:
            key, val = m.group(1), m.group(2)
            if val == "|":
                block_indent = (len(line) - len(line.lstrip(" "))) + 2
                block_lines = []
            else:
                sections[current][key] = val
    flush_block()
    return sections


def serialize(sections):
    """Serialize {section: {key: value}} back into secrets.md text."""
    out = [HEADER]
    for name, kv in sections.items():
        out.append(f"\n## {name}\n")
        for k, v in kv.items():
            if _needs_block(v):
                out.append(f"{k}: |\n")
                body = v.rstrip("\n")
                for vline in body.split("\n"):
                    out.append(f"  {vline}\n" if vline else "\n")
                out.append("  \n" * (len(v) - len(body)))
            else:
                out.append(f"{k}: {v}\n")
    return "".join(out)
