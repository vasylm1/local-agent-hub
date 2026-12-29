"""Which tools can get skills, and where their folders are."""

import pytest

from local_agent_hub import skills_catalog, skills_install


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(skills_install.Path, "home", lambda: tmp_path)
    for name in skills_install.TOOLS:
        monkeypatch.delenv(f"SKILLS_{name.upper()}_DIR", raising=False)
    monkeypatch.delenv("SKILLS_TOOLS", raising=False)
    return tmp_path


def dirs(home):
    return {key: t["dir"].relative_to(home).as_posix() for key, t in skills_install.tools().items()}


def test_every_tool_has_its_own_folder(home):
    assert dirs(home) == {
        "claude": ".claude/skills", "codex": ".agents/skills", "hermes": ".hermes/skills", "opencode": ".config/opencode/skills",
        "gemini": ".gemini/skills", "copilot": ".copilot/skills", "cursor": ".cursor/skills"}


def test_codex_keeps_the_folder_that_is_already_in_use(home):
    (home / ".codex" / "skills").mkdir(parents=True)
    assert dirs(home)["codex"] == ".codex/skills"


def test_only_tools_on_this_computer_are_found(home):
    (home / ".hermes").mkdir()
    (home / ".codex").mkdir()  # its skills folder is elsewhere
    assert [key for key, t in skills_install.tools().items() if t["found"]] == ["codex", "hermes"]


def test_settings_move_and_limit_the_tools(home, monkeypatch):
    monkeypatch.setenv("SKILLS_GEMINI_DIR", str(home / "x"))
    monkeypatch.setenv("SKILLS_TOOLS", "claude, gemini")
    assert dirs(home) == {"claude": ".claude/skills", "gemini": "x"}


def test_a_skill_in_a_category_folder_is_noticed(tmp_path):
    def write(path, name):
        (tmp_path / path).mkdir(parents=True)
        (tmp_path / path / "SKILL.md").write_text(f"---\nname: {name}\n---\n")

    write("software/plans", "Plans")
    write("other", "other")
    write("other/example", "nested example")
    write("mine", "mine")
    clash = skills_catalog._name_clash
    assert clash(tmp_path, "plans", "plans") == "software/plans"
    assert clash(tmp_path, "new", "nested example") is None  # a part of another skill, not a skill of its own
    assert clash(tmp_path, "mine", "mine") is None


def test_the_api_says_which_tools_are_there(client):
    targets = client.get("/api/skills/targets").json()
    assert list(targets) == list(skills_install.TOOLS)
    assert targets["hermes"]["label"] == "Hermes" and targets["hermes"]["found"] is True


def test_an_import_without_targets_uses_what_is_offered(client, monkeypatch):
    from local_agent_hub import state

    monkeypatch.setattr(state.catalog, "targets", {"hermes": state.catalog.targets["hermes"]})
    assert client.post("/api/skills/import", json={"ids": []}).json()["targets"] == ["hermes"]
