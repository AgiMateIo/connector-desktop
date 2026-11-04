"""Tests for the plugin configuration card on the Plugins tab.

The JSON editor is an advanced surface: collapsed, the card is one row, and
the editor only gets a real height when it is asked for. The bug this guards
against is the opposite — an always-visible editor squeezed by the scroll
layout down to a single line, which read as an empty config.
"""

import json
import os
import sys
from unittest.mock import patch

import pytest


@pytest.fixture(scope="module")
def qt_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    yield app


@pytest.fixture
def config_path(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"enabled": True, "answer": 42}, indent=2), encoding="utf-8"
    )
    return path


@pytest.fixture
def card(qt_app, config_path):
    from ui.settings import PluginConfigWidget

    widget = PluginConfigWidget("file_watcher", "File Watcher", config_path)
    yield widget
    widget.deleteLater()


class TestCollapsedCard:
    """The list is for scanning; the JSON is asked for."""

    def test_the_config_starts_hidden(self, card):
        assert card.config_edit.isHidden()
        assert card.configure_btn.text() == "Configure"

    def test_the_editor_hides_the_enabled_key(self, card):
        # enabled belongs to the switch, so it cannot conflict with the text.
        assert json.loads(card.config_edit.toPlainText()) == {"answer": 42}

    def test_the_summary_names_the_config_size(self, card):
        # enabled is the switch, not part of the editable config.
        assert card.summary_label.text() == "Configuration · 3 lines"

    def test_the_summary_follows_edits(self, card):
        card.config_edit.setPlainText('{\n  "answer": 43\n}')

        assert card.summary_label.text() == "Configuration · 3 lines"

    def test_an_empty_config_says_so(self, card):
        card.config_edit.setPlainText("")

        assert card.summary_label.text() == "No configuration yet"

    def test_the_card_uses_the_group_padding_only(self, card):
        margins = card.layout().contentsMargins()

        assert (
            margins.left(),
            margins.top(),
            margins.right(),
            margins.bottom(),
        ) == (0, 0, 0, 0)
        header = card.layout().itemAt(0).layout()
        assert header.contentsMargins().left() == 0
        assert header.spacing() == 12

    def test_configure_leads_and_the_switch_trails(self, card):
        header = card.layout().itemAt(0).layout()

        assert header.itemAt(0).widget() is card.configure_btn
        assert header.itemAt(1).widget() is card.summary_label
        assert header.itemAt(header.count() - 1).widget() is card.enabled_check


class TestExpandedCard:
    """The editor gets a height the scroll layout cannot squeeze away."""

    def test_expanding_shows_the_editor(self, card):
        card.configure_btn.click()

        assert not card.config_edit.isHidden()
        assert card.configure_btn.text() == "Hide"

    def test_the_editor_is_marked_for_its_height_rule(self, card):
        # QSS min-height overrides setMinimumHeight, so the height lives in
        # the sheet keyed by this role — the widget's job is to carry it.
        assert card.config_edit.property("role") == "config"

    def test_collapsing_hides_the_editor_again(self, card):
        card.configure_btn.click()
        card.configure_btn.click()

        assert card.config_edit.isHidden()
        assert card.configure_btn.text() == "Configure"


class TestSaving:
    def test_a_collapsed_card_still_saves_its_edits(self, card, config_path):
        card.config_edit.setPlainText('{"enabled": true, "answer": 43}')

        card.save_config()

        assert json.loads(config_path.read_text(encoding="utf-8"))["answer"] == 43

    def test_saving_ends_with_a_newline(self, card, config_path):
        card.save_config()

        assert config_path.read_text(encoding="utf-8").endswith("\n")

    def test_a_changed_config_calls_the_save_handler(self, config_path):
        from ui.settings import PluginConfigWidget

        seen = []
        card = PluginConfigWidget(
            "file_watcher", "File Watcher", config_path, on_saved=seen.append
        )
        card.enabled_check.setChecked(False)

        card.save_config()

        assert seen == ["file_watcher"]
        card.deleteLater()

    def test_an_unchanged_config_does_not_call_the_save_handler(self, config_path):
        from ui.settings import PluginConfigWidget

        seen = []
        card = PluginConfigWidget(
            "file_watcher", "File Watcher", config_path, on_saved=seen.append
        )

        card.save_config()

        assert seen == []
        card.deleteLater()

    def test_saving_refreshes_the_editor_without_enabled(self, card, config_path):
        card.config_edit.setPlainText('{"enabled": true, "answer": 43}')
        card.enabled_check.setChecked(False)

        card.save_config()

        assert json.loads(card.config_edit.toPlainText()) == {"answer": 43}
        assert json.loads(config_path.read_text())["enabled"] is False

    def test_non_object_json_is_rejected(self, card, config_path):
        card.config_edit.setPlainText("[1, 2]")

        with patch("PySide6.QtWidgets.QMessageBox.warning") as warning:
            card.save_config()

        warning.assert_called_once()
        assert json.loads(config_path.read_text()) == {
            "enabled": True,
            "answer": 42,
        }

    def test_validator_sees_the_config_before_enabled_is_added(self, config_path):
        from ui.settings import PluginConfigWidget

        seen = []

        def validator(config):
            seen.append(dict(config))
            return False, "answer must be positive"

        card = PluginConfigWidget(
            "file_watcher",
            "File Watcher",
            config_path,
            validator=validator,
        )
        card.enabled_check.setChecked(False)

        with patch("PySide6.QtWidgets.QMessageBox.warning") as warning:
            card.save_config()

        assert seen == [{"answer": 42}]
        assert "enabled" not in seen[0]
        warning.assert_called_once()
        assert json.loads(config_path.read_text()) == {
            "enabled": True,
            "answer": 42,
        }
        card.deleteLater()


class TestEnabledSwitch:
    def test_enabled_is_a_switch(self, card):
        from ui.toggle_switch import ToggleSwitch

        assert isinstance(card.enabled_check, ToggleSwitch)

    def test_enabled_switch_has_no_visible_label(self, card):
        # ON/OFF is already written in the track; the name remains for
        # assistive technology and the tooltip.
        assert card.enabled_check.text() == ""
        assert card.enabled_check.accessibleName() == "Enabled"

    def test_saving_keeps_the_switch_state(self, card, config_path):
        card.enabled_check.setChecked(False)

        card.save_config()

        saved = json.loads(config_path.read_text(encoding="utf-8"))
        assert saved["enabled"] is False
