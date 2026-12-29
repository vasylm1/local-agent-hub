"""The file format must give back exactly the value that went in."""

import pytest

from local_agent_hub import secretstore

VALUES = {
    "plain": "abc|def$ghi # not a comment",
    "empty": "",
    "pem with final newline": "-----BEGIN KEY-----\nab: c\n## x\n\n-----END KEY-----\n",
    "several final newlines": "a\n\n\n",
    "only a newline": "\n",
    "windows line endings": "a\r\nb\r\n",
    "leading and trailing spaces": "  pad  ",
    "whitespace-only line inside": "a\n   \nb",
    "indented lines": "  a\n    b",
    "bare pipe": "|",
    "unicode line separator": "a\u2028b\x85c\x0bd",
}


@pytest.mark.parametrize("value", VALUES.values(), ids=VALUES.keys())
def test_value_round_trips_exactly(value):
    data = {"one": {"k": value, "after": "x"}, "two": {"last": value}, "three": {"k": "y"}}
    assert secretstore.parse(secretstore.serialize(data)) == data


def test_blank_lines_in_a_hand_written_file_are_not_part_of_the_value():
    text = "## s\nkey: |\n  line1\n\n  line2\n\nnext: v\n\n\n"
    assert secretstore.parse(text) == {"s": {"key": "line1\n\nline2", "next": "v"}}


def test_file_saved_with_windows_line_endings_is_read_normally():
    text = "## s\r\nkey: |\r\n  a\r\n  b\r\nnext: v\r\n"
    assert secretstore.parse(text) == {"s": {"key": "a\nb", "next": "v"}}
