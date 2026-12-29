"""app.css keeps one place per element; a second rule further down that overrides the first is not allowed."""

import re

from server import ROOT

CSS = ROOT / "local_agent_hub" / "static" / "assets" / "app.css"


def rules(text, around=""):
    """(surrounding @ rule, selector, property) for every declaration."""
    while text.strip():
        head, _, rest = text.partition("{")
        depth = end = 1
        for end, char in enumerate(rest, 1):
            depth += {"{": 1, "}": -1}.get(char, 0)
            if not depth:
                break
        body, text, head = rest[:end - 1], rest[end:], " ".join(head.split())
        if head.startswith("@"):
            yield from rules(body, head)
            continue
        for selector in re.split(r",(?![^(]*\))", head):
            for line in body.split(";"):
                if ":" in line:
                    yield around, selector.strip(), line.split(":")[0].strip()


def test_nothing_is_set_twice_for_the_same_element():
    found = list(rules(re.sub(r"/\*.*?\*/", "", CSS.read_text(encoding="utf-8"), flags=re.DOTALL)))
    assert len(found) > 500
    assert sorted({r for r in found if found.count(r) > 1}) == []
