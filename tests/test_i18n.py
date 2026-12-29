"""Every language must cover every text, with the same placeholders."""

import json
import re
from pathlib import Path

import pytest

STATIC = Path(__file__).parent.parent / "local_agent_hub" / "static"
I18N = STATIC / "assets" / "i18n"
# Whole-number plural forms, plus the "other" fallback.
FORMS = {"en": {"one", "other"}, "de": {"one", "other"}, "zh": {"other"}, "uk": {"one", "few", "many", "other"},
         "pl": {"one", "few", "many", "other"}, "fr": {"one", "many", "other"}, "es": {"one", "many", "other"}}
TEXTS = {code: json.loads((I18N / f"{code}.json").read_text(encoding="utf-8")) for code in FORMS}


def variants(text):
    return list(text.values()) if isinstance(text, dict) else [text]


@pytest.mark.parametrize("code", FORMS)
def test_language_is_complete(code):
    assert TEXTS[code].keys() == TEXTS["en"].keys()
    for key, text in TEXTS[code].items():
        wanted = set(re.findall(r"\{\w+\}", variants(TEXTS["en"][key])[0]))
        for variant in variants(text):
            assert variant.strip() and set(re.findall(r"\{\w+\}", variant)) == wanted, key
        if isinstance(TEXTS["en"][key], dict):
            assert text.keys() == FORMS[code], key


def test_picker_offers_every_language():
    listed = re.search(r"const LANGS = \{(.*?)\}", (STATIC / "assets" / "i18n.js").read_text(encoding="utf-8")).group(1)
    assert set(re.findall(r"(\w+):", listed)) == set(FORMS)


def test_used_and_defined_texts_match():
    html = "".join(p.read_text(encoding="utf-8") for p in STATIC.glob("*.html"))
    js = "".join(p.read_text(encoding="utf-8") for p in (STATIC / "assets").glob("*.js"))
    marked = set(re.findall(r'data-i18n(?:-[a-z-]+)?="(\w+)"', html))
    quoted = set(re.findall(r"""['"`](\w+)['"`]""", js))
    called = set(re.findall(r"""\bt\(['"](\w+)['"](?! \+)""", js))
    dynamic = {k for k in TEXTS["en"] if k.startswith(("cat_", "sev_", "hue_", "ev_", "topic_"))}
    assert marked | called <= TEXTS["en"].keys()
    assert TEXTS["en"].keys() - marked - quoted - dynamic == set()


def test_the_name_is_the_same_in_every_language():
    assert {texts["app_name"] for texts in TEXTS.values()} == {"Local Agent Hub"}
