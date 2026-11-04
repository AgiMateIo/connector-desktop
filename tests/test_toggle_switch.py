"""Tests for the ON/OFF switch control."""

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qt_app():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    yield app


class TestToggleSwitch:
    def test_starts_off_with_its_label(self, qt_app):
        from ui import branding
        from ui.toggle_switch import ToggleSwitch

        switch = ToggleSwitch("Enable backend", branding.DARK)

        assert switch.isChecked() is False
        assert switch.text() == "Enable backend"
        assert switch.accessibleName() == "Enable backend"

    def test_click_toggles_and_emits(self, qt_app):
        from ui import branding
        from ui.toggle_switch import ToggleSwitch

        switch = ToggleSwitch("Enable backend", branding.DARK)
        seen = []
        switch.toggled.connect(seen.append)

        switch.click()
        assert switch.isChecked() is True
        assert seen == [True]

        switch.click()
        assert switch.isChecked() is False
        assert seen == [True, False]

    def test_set_checked_keeps_the_state(self, qt_app):
        from ui import branding
        from ui.toggle_switch import ToggleSwitch

        switch = ToggleSwitch("Enable backend", branding.DARK)

        switch.setChecked(True)
        assert switch.isChecked() is True

        switch.setChecked(False)
        assert switch.isChecked() is False

    def test_disabled_switch_ignores_clicks(self, qt_app):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from ui import branding
        from ui.toggle_switch import ToggleSwitch

        switch = ToggleSwitch("Enable backend", branding.DARK)
        switch.resize(220, 34)
        switch.show()
        switch.setEnabled(False)

        QTest.mouseClick(switch, Qt.MouseButton.LeftButton)

        assert switch.isChecked() is False

    def test_space_toggles(self, qt_app):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from ui import branding
        from ui.toggle_switch import ToggleSwitch

        switch = ToggleSwitch("Enable backend", branding.DARK)
        switch.resize(220, 34)
        switch.show()
        switch.setFocus()

        QTest.keyClick(switch, Qt.Key.Key_Space)

        assert switch.isChecked() is True

    def test_size_hint_reserves_the_track(self, qt_app):
        from ui import branding
        from ui.toggle_switch import ToggleSwitch

        switch = ToggleSwitch("Enable backend", branding.DARK)
        hint = switch.sizeHint()

        assert hint.width() >= (
            switch.fontMetrics().horizontalAdvance("Enable backend")
            + ToggleSwitch.LABEL_GAP
            + ToggleSwitch.TRACK_WIDTH
            + ToggleSwitch.TRACK_MARGIN
        )
        assert hint.height() >= ToggleSwitch.TRACK_HEIGHT

    def test_no_label_sizes_to_the_track(self, qt_app):
        from ui import branding
        from ui.toggle_switch import ToggleSwitch

        switch = ToggleSwitch("", branding.DARK)

        assert switch.sizeHint().width() == (
            ToggleSwitch.TRACK_WIDTH + ToggleSwitch.TRACK_MARGIN
        )

    @pytest.mark.parametrize("theme_name", ["DARK", "LIGHT"])
    @pytest.mark.parametrize("checked", [False, True])
    def test_paints_both_states_in_both_themes(self, qt_app, theme_name, checked):
        from ui import branding
        from ui.toggle_switch import ToggleSwitch

        theme = getattr(branding, theme_name)
        switch = ToggleSwitch("Enable backend", theme)
        switch.resize(240, 34)
        switch.setChecked(checked)

        pixmap = switch.grab()

        assert not pixmap.isNull()
        assert pixmap.width() > 0
