"""Tests for settings validation."""

import asyncio
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import sys

from core.config_manager import ConfigManager
from core.plugin_manager import PluginManager
from core.device_info import DeviceInfo


@pytest.fixture
def config_manager(tmp_path):
    """Create a test config manager."""
    config_path = tmp_path / "config.json"
    return ConfigManager(config_path)


@pytest.fixture
def plugin_manager(tmp_path):
    """Create a mock plugin manager."""
    mock = MagicMock(spec=PluginManager)
    mock.triggers = {}
    mock.actions = {}
    return mock


@pytest.fixture
def device_info(config_manager):
    """Create a test device info."""
    config_manager.load()
    return DeviceInfo(config_manager)


@pytest.fixture
def settings_window(config_manager, plugin_manager, device_info):
    """Create settings window instance."""
    # Import here to avoid Qt initialization issues in tests
    try:
        from PySide6.QtWidgets import QApplication
        from ui.settings import SettingsWindow

        # Create QApplication if it doesn't exist
        app = QApplication.instance()
        if app is None:
            app = QApplication(sys.argv)

        window = SettingsWindow(config_manager, plugin_manager, device_info)
        yield window

        # Clean up
        if window:
            window.deleteLater()
    except ImportError:
        pytest.skip("PySide6 not available")
    except Exception as e:
        pytest.skip(f"Could not create Qt window: {e}")


class TestServerUrlValidation:
    """Tests for server URL validation."""

    def test_valid_http_url(self, settings_window):
        valid, error = settings_window._validate_server_url("http://localhost:8080")
        assert valid is True
        assert error == ""

    def test_valid_https_url(self, settings_window):
        valid, error = settings_window._validate_server_url("https://example.com")
        assert valid is True
        assert error == ""

    def test_valid_url_with_path(self, settings_window):
        valid, error = settings_window._validate_server_url("https://example.com/api")
        assert valid is True
        assert error == ""

    def test_valid_url_with_port(self, settings_window):
        valid, error = settings_window._validate_server_url("http://localhost:3000")
        assert valid is True
        assert error == ""

    def test_empty_url_invalid(self, settings_window):
        valid, error = settings_window._validate_server_url("")
        assert valid is False
        assert "cannot be empty" in error.lower()

    def test_whitespace_url_invalid(self, settings_window):
        valid, error = settings_window._validate_server_url("   ")
        assert valid is False
        assert "cannot be empty" in error.lower()

    def test_url_without_scheme_invalid(self, settings_window):
        valid, error = settings_window._validate_server_url("example.com")
        assert valid is False
        assert "http://" in error or "https://" in error

    def test_url_with_invalid_scheme(self, settings_window):
        valid, error = settings_window._validate_server_url("ftp://example.com")
        assert valid is False
        assert "invalid" in error.lower() or "scheme" in error.lower()

    def test_url_without_hostname(self, settings_window):
        valid, error = settings_window._validate_server_url("http://")
        assert valid is False
        assert "hostname" in error.lower()


class TestDeviceKeyValidation:
    """Tests for device key validation."""

    def test_valid_device_key(self, settings_window):
        valid, error = settings_window._validate_device_key("1234567890abcdef")
        assert valid is True
        assert error == ""

    def test_long_device_key_valid(self, settings_window):
        valid, error = settings_window._validate_device_key("a" * 50)
        assert valid is True
        assert error == ""

    def test_empty_device_key_valid(self, settings_window):
        # Empty device key is allowed
        valid, error = settings_window._validate_device_key("")
        assert valid is True
        assert error == ""

    def test_short_device_key_invalid(self, settings_window):
        valid, error = settings_window._validate_device_key("short")
        assert valid is False
        assert "10 characters" in error

    def test_exactly_10_chars_valid(self, settings_window):
        valid, error = settings_window._validate_device_key("1234567890")
        assert valid is True
        assert error == ""

    def test_9_chars_invalid(self, settings_window):
        valid, error = settings_window._validate_device_key("123456789")
        assert valid is False
        assert "10 characters" in error

    def test_whitespace_only_valid(self, settings_window):
        # Whitespace-only is treated as empty after strip
        valid, error = settings_window._validate_device_key("   ")
        assert valid is True
        assert error == ""


class TestSaveSettingsValidation:
    """Tests for settings save with validation."""

    def test_save_with_valid_settings(self, settings_window):
        settings_window.server_url_edit.setText("http://localhost:8080")
        settings_window.device_key_edit.setText("valid_device_key_12345")

        # Mock message boxes to avoid UI popup
        with patch("PySide6.QtWidgets.QMessageBox.information"):
            settings_window._save_settings()

        # Should save successfully
        assert settings_window.config_manager.get("server_url") == "http://localhost:8080"
        assert settings_window.config_manager.get("device_key") == "valid_device_key_12345"

    def test_save_with_invalid_url_shows_error(self, settings_window):
        settings_window.server_url_edit.setText("")
        settings_window.device_key_edit.setText("valid_device_key_12345")

        # Mock message box to avoid UI popup
        with patch("PySide6.QtWidgets.QMessageBox.warning") as mock_warning:
            settings_window._save_settings()

        # Should show validation error
        mock_warning.assert_called_once()
        call_args = mock_warning.call_args
        assert "Validation Error" in call_args[0][1]
        assert "cannot be empty" in call_args[0][2].lower()

    def test_save_with_invalid_device_key_shows_error(self, settings_window):
        settings_window.server_url_edit.setText("http://localhost:8080")
        settings_window.device_key_edit.setText("short")

        # Mock message box to avoid UI popup
        with patch("PySide6.QtWidgets.QMessageBox.warning") as mock_warning:
            settings_window._save_settings()

        # Should show validation error
        mock_warning.assert_called_once()
        call_args = mock_warning.call_args
        assert "Validation Error" in call_args[0][1]
        assert "10 characters" in call_args[0][2]

    def test_save_trims_whitespace_from_url(self, settings_window):
        settings_window.server_url_edit.setText("  http://localhost:8080  ")
        settings_window.device_key_edit.setText("valid_device_key_12345")

        with patch("PySide6.QtWidgets.QMessageBox.information"):
            settings_window._save_settings()

        # URL should be trimmed
        assert settings_window.config_manager.get("server_url") == "http://localhost:8080"

    def test_save_with_empty_device_key_allowed(self, settings_window):
        settings_window.server_url_edit.setText("http://localhost:8080")
        settings_window.device_key_edit.setText("")

        with patch("PySide6.QtWidgets.QMessageBox.information"):
            settings_window._save_settings()

        # Empty device key is allowed
        assert settings_window.config_manager.get("server_url") == "http://localhost:8080"
        assert settings_window.config_manager.get("device_key") == ""


class TestSettingsLayout:
    """The tabs and groups must match the settings surface."""

    def test_last_tab_is_info(self, settings_window):
        labels = [
            settings_window.tabs.tabText(i)
            for i in range(settings_window.tabs.count())
        ]
        assert labels == ["General", "MCP Server", "Plugins", "Info"]
        assert settings_window.tabs.widget(3) is settings_window.info_tab

    def test_backend_switch_lives_in_general(self, settings_window):
        check = settings_window.backend_enabled_check
        assert settings_window.general_tab.isAncestorOf(check) is True
        assert settings_window.mcp_tab.isAncestorOf(check) is False

    def test_mcp_tab_has_only_the_mcp_group(self, settings_window):
        from PySide6.QtWidgets import QGroupBox

        titles = [
            group.title()
            for group in settings_window.mcp_tab.findChildren(QGroupBox)
        ]
        assert titles == ["MCP Server (Streamable HTTP)"]

    def test_mcp_switch_is_the_first_mcp_row(self, settings_window):
        from PySide6.QtWidgets import QFormLayout, QGroupBox

        mcp_group = next(
            group
            for group in settings_window.mcp_tab.findChildren(QGroupBox)
            if group.title() == "MCP Server (Streamable HTTP)"
        )
        # Spanning first row, like the backend switch.
        assert (
            mcp_group.layout().itemAt(0, QFormLayout.ItemRole.SpanningRole)
            is not None
        )
        assert (
            mcp_group.layout()
            .itemAt(0, QFormLayout.ItemRole.FieldRole)
            .widget()
            is settings_window.mcp_enabled_check
        )

    def test_mcp_switch_disables_dependent_controls(self, settings_window):
        dependent = (
            settings_window.mcp_port_spin,
            settings_window._mcp_url_label,
        )
        labels = (
            settings_window._mcp_layout.labelForField(
                settings_window.mcp_port_spin
            ),
            settings_window._mcp_layout.labelForField(
                settings_window._mcp_url_label
            ),
        )

        settings_window.mcp_enabled_check.setChecked(False)
        for widget in dependent:
            assert widget.isEnabled() is False
        for label in labels:
            assert label.isEnabled() is False

        settings_window.mcp_enabled_check.setChecked(True)
        for widget in dependent:
            assert widget.isEnabled() is True
        for label in labels:
            assert label.isEnabled() is True

    def test_enable_controls_are_switches(self, settings_window):
        from ui.toggle_switch import ToggleSwitch

        assert isinstance(settings_window.backend_enabled_check, ToggleSwitch)
        assert isinstance(settings_window.mcp_enabled_check, ToggleSwitch)

    def test_backend_switch_captions_the_server_card(self, settings_window):
        """The switch stands where the card caption used to be."""
        from PySide6.QtWidgets import QGroupBox

        server_group = settings_window.general_tab.findChild(
            QGroupBox, "connectionGroup"
        )
        assert server_group is not None
        assert server_group.title() == ""
        assert (
            server_group.isAncestorOf(settings_window.backend_enabled_check)
            is False
        )
        assert (
            settings_window.general_tab.isAncestorOf(
                settings_window.backend_enabled_check
            )
            is True
        )

    def test_backend_switch_disables_dependent_controls(self, settings_window):
        dependent = (
            settings_window.server_url_edit,
            settings_window.device_key_edit,
            settings_window.auto_connect_check,
            settings_window.reconnect_spin,
            settings_window.link_btn,
        )
        labels = (
            settings_window._server_layout.labelForField(
                settings_window.server_url_edit
            ),
            settings_window._server_layout.labelForField(
                settings_window.device_key_edit
            ),
            settings_window._server_layout.labelForField(
                settings_window.reconnect_spin
            ),
            settings_window.link_status_label,
        )

        settings_window.backend_enabled_check.setChecked(False)
        for widget in dependent:
            assert widget.isEnabled() is False
        for label in labels:
            assert label.isEnabled() is False

        settings_window.backend_enabled_check.setChecked(True)
        for widget in dependent:
            assert widget.isEnabled() is True
        for label in labels:
            assert label.isEnabled() is True

    def test_general_tab_never_compresses_its_groups(self, settings_window):
        """At the minimum window size the form used to overlap its rows."""
        from PySide6.QtWidgets import QApplication, QGroupBox
        from ui import branding

        app = QApplication.instance()
        previous = app.styleSheet()
        app.setStyleSheet(branding.stylesheet(branding.current_theme()))
        try:
            settings_window.resize(600, 480)
            settings_window.show()
            QApplication.processEvents()

            server_group = settings_window.general_tab.findChild(
                QGroupBox, "connectionGroup"
            )
            assert server_group.height() >= server_group.minimumSizeHint().height()
        finally:
            app.setStyleSheet(previous)


class TestSpacing:
    """The window's spacing scale must hold across tabs and cards."""

    def test_tab_content_starts_at_the_header_edge(self, settings_window):
        from PySide6.QtWidgets import QApplication, QGroupBox
        from ui import branding

        app = QApplication.instance()
        previous = app.styleSheet()
        app.setStyleSheet(branding.stylesheet(branding.current_theme()))
        try:
            settings_window.show()
            header = settings_window.layout().itemAt(0).widget()
            header_x = header.mapTo(
                settings_window, header.rect().topLeft()
            ).x()

            for index, find_group in (
                (
                    0,
                    lambda tab: tab.findChild(QGroupBox, "connectionGroup"),
                ),
                (
                    1,
                    lambda tab: next(
                        group
                        for group in tab.findChildren(QGroupBox)
                        if group.title() == "MCP Server (Streamable HTTP)"
                    ),
                ),
                (
                    3,
                    lambda tab: next(
                        group
                        for group in tab.findChildren(QGroupBox)
                        if group.title() == "Device Information"
                    ),
                ),
            ):
                settings_window.tabs.setCurrentIndex(index)
                QApplication.processEvents()
                tab = settings_window.tabs.currentWidget()
                group = find_group(tab)
                assert (
                    group.mapTo(settings_window, group.rect().topLeft()).x()
                    == header_x
                )
        finally:
            app.setStyleSheet(previous)

    def test_plugins_tab_has_one_horizontal_inset(self, settings_window):
        from PySide6.QtWidgets import QApplication

        settings_window.show()
        settings_window.tabs.setCurrentIndex(2)
        QApplication.processEvents()

        assert settings_window.plugins_tab.layout().contentsMargins().left() == 0
        assert settings_window.plugins_layout.contentsMargins().left() == 0

    def test_cards_keep_the_block_rhythm(self, settings_window):
        from PySide6.QtWidgets import QApplication, QGroupBox

        settings_window.show()
        settings_window.tabs.setCurrentIndex(0)
        QApplication.processEvents()

        server = settings_window.general_tab.findChild(
            QGroupBox, "connectionGroup"
        )
        logging = next(
            group
            for group in settings_window.general_tab.findChildren(QGroupBox)
            if group.title() == "Logging"
        )

        assert logging.y() - (server.y() + server.height()) == 12

    def test_form_uses_the_group_padding_only(self, settings_window):
        from PySide6.QtWidgets import QGroupBox

        server = settings_window.general_tab.findChild(
            QGroupBox, "connectionGroup"
        )

        assert server.layout().contentsMargins().left() == 0
        assert server.layout().verticalSpacing() == 8

    def test_default_height_fits_the_general_tab(self, settings_window):
        assert settings_window.height() == 640


class TestSettingsLinkDevice:
    """The Settings link button must use the shared link implementation."""

    @pytest.mark.asyncio
    async def test_link_device_uses_server_client_with_declaration(self, settings_window):
        settings_window.plugin_manager.get_capabilities.return_value = {
            "triggers": {},
            "tools": {},
        }
        mock_client = MagicMock()
        mock_client.link_device = AsyncMock(return_value=True)
        mock_client.close = AsyncMock()
        linked = []
        settings_window.link_succeeded.connect(lambda: linked.append(True))

        with patch("ui.settings.ServerClient", return_value=mock_client):
            await settings_window._link_device_async(
                "http://test-server", "test-key"
            )

        kwargs = mock_client.link_device.call_args.kwargs
        assert kwargs["app"]["code"] == "desktop"
        assert kwargs["skills"]["default"]["body"].strip()
        assert set(kwargs["skills"]) == {"default", "screenshots", "system-info"}
        assert kwargs["capabilities"] == {"triggers": {}, "tools": {}}
        mock_client.close.assert_awaited_once()
        assert settings_window.config_manager.get("device_linked") is True
        assert settings_window.link_btn.isEnabled() is True

        # The link used these credentials, so they must survive a restart,
        # and the application must be told to connect the shared client.
        assert settings_window.config_manager.get("server_url") == "http://test-server"
        assert settings_window.config_manager.get("device_key") == "test-key"
        assert linked == [True]

    @pytest.mark.asyncio
    async def test_link_device_persists_the_backend_switch(self, settings_window):
        """Linking from General requires the switch, so save it as enabled."""
        settings_window.config_manager.set("backend", "disabled")
        settings_window.backend_enabled_check.setChecked(True)

        mock_client = MagicMock()
        mock_client.link_device = AsyncMock(return_value=True)
        mock_client.close = AsyncMock()

        with patch("ui.settings.ServerClient", return_value=mock_client):
            await settings_window._link_device_async(
                "http://test-server", "test-key"
            )

        assert settings_window.config_manager.get("backend") == "enabled"

    @pytest.mark.asyncio
    async def test_link_device_missing_skill_body_fails_before_request(
        self, settings_window, monkeypatch, tmp_path
    ):
        monkeypatch.setattr(
            "core.app_skill.get_skill_body_path", lambda filename="": tmp_path / "missing.md"
        )

        with patch("ui.settings.ServerClient") as mock_server_client:
            await settings_window._link_device_async(
                "http://test-server", "test-key"
            )

        mock_server_client.assert_not_called()
        assert settings_window.link_btn.isEnabled() is True
        assert "Skill declaration unavailable" in settings_window.link_status_label.text()

    def test_app_key_visibility_toggle(self, settings_window):
        from PySide6.QtWidgets import QLineEdit

        edit = settings_window.device_key_edit
        action = settings_window._app_key_visibility_action

        assert edit.echoMode() == QLineEdit.EchoMode.Password
        assert action.icon().isNull() is False
        assert "Show" in action.toolTip()

        settings_window._toggle_app_key_visibility()
        assert edit.echoMode() == QLineEdit.EchoMode.Normal
        assert "Hide" in action.toolTip()

        settings_window._toggle_app_key_visibility()
        assert edit.echoMode() == QLineEdit.EchoMode.Password
        assert "Show" in action.toolTip()

    @pytest.mark.asyncio
    async def test_link_device_failure_shows_reason(self, settings_window):
        mock_client = MagicMock()
        mock_client.link_device = AsyncMock(return_value=False)
        mock_client.last_link_error = (
            "Authorization failed. Check the app key. "
            "Use the app key (appk...), not the user JWT."
        )
        mock_client.close = AsyncMock()
        linked = []
        settings_window.link_succeeded.connect(lambda: linked.append(True))

        with patch("ui.settings.ServerClient", return_value=mock_client):
            await settings_window._link_device_async("http://test-server", "bad-key")

        assert (
            settings_window.link_status_label.text()
            == "Authorization failed. Check the app key. "
            "Use the app key (appk...), not the user JWT."
        )
        assert settings_window.link_btn.isEnabled() is True

        # A failed link must not persist the credentials or connect anything.
        assert settings_window.config_manager.get("server_url") != "http://test-server"
        assert settings_window.config_manager.get("device_key") != "bad-key"
        assert settings_window.config_manager.get("device_linked") is False
        assert linked == []


class TestLinkStateFollowsTheFields:
    """A link belongs to the credentials it was made with."""

    def _linked_window(
        self, window, url="https://api.agimate.io", key="saved-key-1234"
    ):
        window.config_manager.set("server_url", url)
        window.config_manager.set("device_key", key)
        window.config_manager.set("device_linked", True)
        window._load_settings()

    def test_editing_the_url_offers_linking_again(self, settings_window):
        self._linked_window(settings_window)
        assert settings_window.link_status_label.text() == (
            "Linked to api.agimate.io"
        )
        assert settings_window.link_btn.text() == "Unlink Device"

        settings_window.server_url_edit.setText("http://other")

        assert settings_window.link_status_label.text() == "Not linked yet"
        assert settings_window.link_btn.text() == "Link Device"
        assert settings_window.link_btn.isEnabled() is True

    def test_editing_the_key_offers_linking_again(self, settings_window):
        self._linked_window(settings_window)

        settings_window.device_key_edit.setText("another-key-1234")

        assert settings_window.link_status_label.text() == "Not linked yet"
        assert settings_window.link_btn.text() == "Link Device"

    def test_restoring_the_saved_values_shows_linked_again(self, settings_window):
        self._linked_window(settings_window)

        settings_window.server_url_edit.setText("http://other")
        settings_window.server_url_edit.setText("https://api.agimate.io")

        assert settings_window.link_status_label.text() == (
            "Linked to api.agimate.io"
        )
        assert settings_window.link_btn.text() == "Unlink Device"

    def test_saved_link_names_its_server(self, settings_window):
        self._linked_window(settings_window, url="https://api.example.com")

        assert settings_window.link_status_label.text() == (
            "Linked to api.example.com"
        )

    def test_clicking_after_an_edit_links_instead_of_unlinking(self, settings_window):
        self._linked_window(settings_window)
        settings_window.device_key_edit.setText("another-key-1234")

        with patch.object(settings_window, "_do_link_device") as do_link:
            settings_window._on_link_device()

        do_link.assert_called_once()

    def test_clicking_while_linked_still_unlinks(self, settings_window):
        self._linked_window(settings_window)

        with patch.object(settings_window, "_do_link_device") as do_link:
            settings_window._on_link_device()

        do_link.assert_not_called()
        assert settings_window.config_manager.get("device_linked") is False

    def test_saving_changed_credentials_clears_the_linked_flag(self, settings_window):
        self._linked_window(settings_window)
        settings_window.server_url_edit.setText("http://other")

        settings_window._save_settings()

        assert settings_window.config_manager.get("server_url") == "http://other"
        assert settings_window.config_manager.get("device_linked") is False
        assert settings_window.link_status_label.text() == "Not linked yet"
        assert settings_window.link_btn.text() == "Link Device"

    def test_saving_unchanged_credentials_keeps_the_linked_flag(self, settings_window):
        self._linked_window(settings_window)

        settings_window._save_settings()

        assert settings_window.config_manager.get("device_linked") is True
        assert settings_window.link_status_label.text() == (
            "Linked to api.agimate.io"
        )


class TestConnectionForm:
    """The connection block says one thing per row, and validates one way."""

    def test_link_validates_the_url_before_talking_to_the_server(
        self, settings_window
    ):
        settings_window.server_url_edit.setText("not-a-url")
        settings_window.device_key_edit.setText("valid_device_key_12345")

        with (
            patch("ui.settings.QMessageBox.warning") as warning,
            patch("ui.settings.ServerClient") as client,
        ):
            settings_window._do_link_device()

        warning.assert_called_once()
        assert "Validation Error" in warning.call_args[0][1]
        client.assert_not_called()

    def test_link_validates_the_key_before_talking_to_the_server(
        self, settings_window
    ):
        settings_window.server_url_edit.setText("http://localhost:8080")
        settings_window.device_key_edit.setText("short")

        with (
            patch("ui.settings.QMessageBox.warning") as warning,
            patch("ui.settings.ServerClient") as client,
        ):
            settings_window._do_link_device()

        warning.assert_called_once()
        client.assert_not_called()

    def test_reconnect_interval_is_read_in_seconds(self, settings_window):
        settings_window.config_manager.set("reconnect_interval", 5000)
        settings_window._load_settings()

        assert settings_window.reconnect_spin.value() == 5
        assert settings_window.reconnect_spin.suffix() == " s"

    def test_reconnect_interval_is_saved_in_milliseconds(self, settings_window):
        settings_window.config_manager.set(
            "server_url", "https://api.agimate.io"
        )
        settings_window.config_manager.set("device_key", "saved-key-1234")
        settings_window._load_settings()
        settings_window.reconnect_spin.setValue(12)

        settings_window._save_settings()

        assert settings_window.config_manager.get("reconnect_interval") == 12000

    def test_reconnect_interval_is_visible_with_the_options(self, settings_window):
        assert (
            settings_window._server_layout.isRowVisible(
                settings_window.reconnect_spin
            )
            is True
        )
        assert not hasattr(settings_window, "advanced_btn")

    def test_connection_copy_names_the_product(self, settings_window):
        assert settings_window.backend_enabled_check.text() == "Connect to AgiMate"
        assert settings_window.auto_connect_check.text() == (
            "Connect automatically on startup"
        )


class TestPluginConfigApply:
    """A plugin switch must reach the running plugin, not just the JSON file."""

    @pytest.mark.asyncio
    async def test_saved_plugin_config_is_applied(self, settings_window):
        manager = MagicMock()
        manager.apply_config = AsyncMock()
        settings_window.plugin_manager = manager

        settings_window._on_plugin_config_saved("file_watcher")
        await asyncio.sleep(0)
        await asyncio.sleep(0)

        manager.apply_config.assert_awaited_once_with("file_watcher")
