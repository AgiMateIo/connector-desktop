"""Tests for the app/skill declaration sent at link time."""

import re

import pytest

from core.app_skill import (
    SKILL_STARTERS,
    SkillLoadError,
    build_app_block,
    build_skill_block,
    get_skill_body_path,
)
import core.tool_types as tool_types
from core.constants import APP_VERSION


def test_build_app_block_uses_desktop_identity():
    assert build_app_block() == {
        "code": "desktop",
        "title": "AgiMate Desktop",
        "version": APP_VERSION,
    }


def test_build_skill_block_reads_bundled_body_as_is():
    block = build_skill_block()
    assert set(block) == {"title", "description", "body", "starters", "language"}
    assert block["title"] == "AgiMate Desktop"
    assert block["language"] == "EN"
    assert block["starters"] == SKILL_STARTERS
    assert block["description"].strip()
    assert block["body"] == get_skill_body_path().read_text(encoding="utf-8")
    assert not block["body"].startswith("---")


def test_app_version_matches_pyproject():
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == APP_VERSION


def test_bundled_body_documents_every_declared_tool():
    body = build_skill_block()["body"]
    tool_names = [
        value
        for name, value in vars(tool_types).items()
        if name.startswith("TOOL_") and isinstance(value, str)
    ]
    assert tool_names
    documented = set(re.findall(r"^- `([a-z0-9_]+)`", body, re.MULTILINE))
    assert documented == set(tool_names)
    assert "app_desktop." not in body


def test_missing_body_raises_skill_load_error(monkeypatch, tmp_path):
    monkeypatch.setattr("core.app_skill.get_skill_body_path", lambda: tmp_path / "missing.md")
    with pytest.raises(SkillLoadError, match="Cannot read skill body"):
        build_skill_block()


def test_empty_body_is_rejected(monkeypatch, tmp_path):
    path = tmp_path / "app-desktop.md"
    path.write_text(" \n", encoding="utf-8")
    monkeypatch.setattr("core.app_skill.get_skill_body_path", lambda: path)
    with pytest.raises(SkillLoadError, match="empty"):
        build_skill_block()


def test_body_over_limit_is_rejected(monkeypatch, tmp_path):
    path = tmp_path / "app-desktop.md"
    path.write_text("x" * 32769, encoding="utf-8")
    monkeypatch.setattr("core.app_skill.get_skill_body_path", lambda: path)
    with pytest.raises(SkillLoadError, match="32768"):
        build_skill_block()


def test_body_at_limit_is_accepted(monkeypatch, tmp_path):
    path = tmp_path / "app-desktop.md"
    path.write_text("x" * 32768, encoding="utf-8")
    monkeypatch.setattr("core.app_skill.get_skill_body_path", lambda: path)
    assert len(build_skill_block()["body"]) == 32768


def test_non_utf8_body_is_rejected(monkeypatch, tmp_path):
    path = tmp_path / "app-desktop.md"
    path.write_bytes(b"\xff\xfe")
    monkeypatch.setattr("core.app_skill.get_skill_body_path", lambda: path)
    with pytest.raises(SkillLoadError, match="Cannot read skill body"):
        build_skill_block()


@pytest.mark.parametrize(
    "starters",
    [
        [""],
        ["one", "one"],
        ["line\nbreak"],
        ["line\rbreak"],
        ["x" * 151],
        ["1", "2", "3", "4", "5", "6"],
    ],
)
def test_invalid_starters_are_rejected(monkeypatch, starters):
    monkeypatch.setattr("core.app_skill.SKILL_STARTERS", starters)
    with pytest.raises(SkillLoadError, match="starter"):
        build_skill_block()


@pytest.mark.parametrize("description", ["", "x" * 2001])
def test_invalid_description_is_rejected(monkeypatch, description):
    monkeypatch.setattr("core.app_skill.SKILL_DESCRIPTION", description)
    with pytest.raises(SkillLoadError, match="description"):
        build_skill_block()


@pytest.mark.parametrize("title", ["", "x" * 201])
def test_invalid_title_is_rejected(monkeypatch, title):
    monkeypatch.setattr("core.app_skill.SKILL_TITLE", title)
    with pytest.raises(SkillLoadError, match="title"):
        build_skill_block()


def test_invalid_language_is_rejected(monkeypatch):
    monkeypatch.setattr("core.app_skill.SKILL_LANGUAGE", "DE")
    with pytest.raises(SkillLoadError, match="language"):
        build_skill_block()


def test_ru_language_is_accepted(monkeypatch):
    monkeypatch.setattr("core.app_skill.SKILL_LANGUAGE", "RU")
    assert build_skill_block()["language"] == "RU"
