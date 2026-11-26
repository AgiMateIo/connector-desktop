"""Tests for the app/skills declaration sent at link time."""

import re
from dataclasses import replace

import pytest

import core.tool_types as tool_types
from core.app_skill import (
    DEFAULT_SKILL_KEY,
    MAX_SKILLS,
    SKILL_DECLARATIONS,
    SkillLoadError,
    build_app_block,
    build_skills_block,
    get_skill_body_path,
)
from core.constants import APP_VERSION


def _declarations_with(monkeypatch, **changes):
    """Replace fields on the default declaration, leaving other skills as-is."""
    monkeypatch.setattr(
        "core.app_skill.SKILL_DECLARATIONS",
        tuple(
            replace(declaration, **changes)
            if declaration.key == DEFAULT_SKILL_KEY
            else declaration
            for declaration in SKILL_DECLARATIONS
        ),
    )


def _patch_body(monkeypatch, path):
    monkeypatch.setattr(
        "core.app_skill.get_skill_body_path", lambda filename="": path
    )


def test_build_app_block_uses_desktop_identity():
    assert build_app_block() == {
        "code": "desktop",
        "title": "AgiMate Connector Desktop",
        "version": APP_VERSION,
    }


def test_skills_map_has_one_entry_per_declaration():
    block = build_skills_block()
    assert list(block) == [declaration.key for declaration in SKILL_DECLARATIONS]
    assert DEFAULT_SKILL_KEY in block
    assert {"screenshots", "system-info"} <= set(block)


def test_default_skill_is_the_general_map_of_the_connector():
    block = build_skills_block()[DEFAULT_SKILL_KEY]
    assert set(block) == {"title", "description", "body", "starters", "language"}
    assert block["title"] == "AgiMate Connector Desktop"
    assert block["language"] == "EN"
    assert block["starters"]
    assert block["description"].strip()
    assert block["body"] == get_skill_body_path().read_text(encoding="utf-8")
    assert not block["body"].startswith("---")


def test_focused_skills_describe_their_own_tools():
    block = build_skills_block()
    screenshots = block["screenshots"]
    assert screenshots["body"].strip()
    assert screenshots["description"].strip()
    assert "screenshot_fullscreen" in screenshots["body"]
    assert "sysinfo_snapshot" not in screenshots["body"]

    system_info = block["system-info"]
    assert system_info["body"].strip()
    assert system_info["description"].strip()
    assert "sysinfo_snapshot" in system_info["body"]
    assert "screenshot_fullscreen" not in system_info["body"]


def test_skill_keys_are_kebab_case():
    for key in build_skills_block():
        assert re.fullmatch(r"^[a-z0-9]+(-[a-z0-9]+)*$", key), key


def test_app_version_matches_pyproject():
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == APP_VERSION


def test_bundled_bodies_document_every_declared_tool():
    block = build_skills_block()
    tool_names = {
        value
        for name, value in vars(tool_types).items()
        if name.startswith("TOOL_") and isinstance(value, str)
    }
    assert tool_names

    default_body = block[DEFAULT_SKILL_KEY]["body"]
    documented = set(re.findall(r"^- `([a-z0-9_]+)`", default_body, re.MULTILINE))
    assert documented == tool_names

    for skill in block.values():
        names = set(re.findall(r"^- `([a-z0-9_]+)`", skill["body"], re.MULTILINE))
        assert names <= tool_names
        assert "app_desktop." not in skill["body"]


def test_missing_body_raises_skill_load_error(monkeypatch, tmp_path):
    _patch_body(monkeypatch, tmp_path / "missing.md")
    with pytest.raises(SkillLoadError, match="Cannot read skill body"):
        build_skills_block()


def test_empty_body_is_rejected(monkeypatch, tmp_path):
    path = tmp_path / "app-desktop.md"
    path.write_text(" \n", encoding="utf-8")
    _patch_body(monkeypatch, path)
    with pytest.raises(SkillLoadError, match="empty"):
        build_skills_block()


def test_body_over_limit_is_rejected(monkeypatch, tmp_path):
    path = tmp_path / "app-desktop.md"
    path.write_text("x" * 32769, encoding="utf-8")
    _patch_body(monkeypatch, path)
    with pytest.raises(SkillLoadError, match="32768"):
        build_skills_block()


def test_body_at_limit_is_accepted(monkeypatch, tmp_path):
    path = tmp_path / "app-desktop.md"
    path.write_text("x" * 32768, encoding="utf-8")
    _patch_body(monkeypatch, path)
    assert len(build_skills_block()[DEFAULT_SKILL_KEY]["body"]) == 32768


def test_non_utf8_body_is_rejected(monkeypatch, tmp_path):
    path = tmp_path / "app-desktop.md"
    path.write_bytes(b"\xff\xfe")
    _patch_body(monkeypatch, path)
    with pytest.raises(SkillLoadError, match="Cannot read skill body"):
        build_skills_block()


@pytest.mark.parametrize(
    "starters",
    [
        ("",),
        ("one", "one"),
        ("line\nbreak",),
        ("line\rbreak",),
        ("x" * 151,),
        ("1", "2", "3", "4", "5", "6"),
    ],
)
def test_invalid_starters_are_rejected(monkeypatch, starters):
    _declarations_with(monkeypatch, starters=starters)
    with pytest.raises(SkillLoadError, match="starter"):
        build_skills_block()


@pytest.mark.parametrize("description", ["", "x" * 2001])
def test_invalid_description_is_rejected(monkeypatch, description):
    _declarations_with(monkeypatch, description=description)
    with pytest.raises(SkillLoadError, match="description"):
        build_skills_block()


@pytest.mark.parametrize("title", ["", "x" * 201])
def test_invalid_title_is_rejected(monkeypatch, title):
    _declarations_with(monkeypatch, title=title)
    with pytest.raises(SkillLoadError, match="title"):
        build_skills_block()


def test_absent_title_and_language_are_allowed(monkeypatch):
    _declarations_with(monkeypatch, title=None, language=None)
    block = build_skills_block()[DEFAULT_SKILL_KEY]
    assert "title" not in block
    assert "language" not in block


def test_invalid_language_is_rejected(monkeypatch):
    _declarations_with(monkeypatch, language="DE")
    with pytest.raises(SkillLoadError, match="language"):
        build_skills_block()


def test_ru_language_is_accepted(monkeypatch):
    _declarations_with(monkeypatch, language="RU")
    assert build_skills_block()[DEFAULT_SKILL_KEY]["language"] == "RU"


@pytest.mark.parametrize(
    "key",
    ["", "Default", "screenshot s", "screenshot.window", "-leading", "trailing-", "x" * 65],
)
def test_invalid_skill_key_is_rejected(monkeypatch, key):
    _declarations_with(monkeypatch, key=key)
    with pytest.raises(SkillLoadError, match="key"):
        build_skills_block()


def test_too_many_skills_are_rejected(monkeypatch):
    declarations = tuple(
        replace(SKILL_DECLARATIONS[0], key=f"skill-{index}")
        for index in range(MAX_SKILLS + 1)
    )
    monkeypatch.setattr("core.app_skill.SKILL_DECLARATIONS", declarations)
    with pytest.raises(SkillLoadError, match=str(MAX_SKILLS)):
        build_skills_block()


def test_duplicate_skill_keys_are_rejected(monkeypatch):
    monkeypatch.setattr(
        "core.app_skill.SKILL_DECLARATIONS",
        SKILL_DECLARATIONS + (SKILL_DECLARATIONS[0],),
    )
    with pytest.raises(SkillLoadError, match="duplicate"):
        build_skills_block()


def test_missing_default_skill_is_rejected(monkeypatch):
    monkeypatch.setattr(
        "core.app_skill.SKILL_DECLARATIONS",
        (replace(SKILL_DECLARATIONS[0], key="overview"),),
    )
    with pytest.raises(SkillLoadError, match="default"):
        build_skills_block()
