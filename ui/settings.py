"""Settings window for Agimate Desktop."""

import asyncio
import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QWidget,
    QLabel,
    QLineEdit,
    QCheckBox,
    QSpinBox,
    QComboBox,
    QPushButton,
    QFormLayout,
    QGroupBox,
    QScrollArea,
    QTextEdit,
    QMessageBox,
    QFrame,
    QSizePolicy,
)
from PySide6.QtCore import QMetaObject, QPoint, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from urllib.parse import urlparse

from core.constants import (
    APP_VERSION,
    DEFAULT_SERVER_URL,
    DEFAULT_RECONNECT_INTERVAL_MS,
    MIN_RECONNECT_INTERVAL_MS,
    MAX_RECONNECT_INTERVAL_MS,
)
from core.app_skill import SkillLoadError, build_app_block, build_skills_block
from core.server_client import ServerClient
from ui import branding
from ui.toggle_switch import ToggleSwitch

if TYPE_CHECKING:
    from core.config_manager import ConfigManager
    from core.plugin_manager import PluginManager
    from core.device_info import DeviceInfo

logger = logging.getLogger(__name__)


class SettingsWindow(QDialog):
    """Settings window with tabs for app and plugin configuration."""

    settings_changed = Signal()
    link_succeeded = Signal()

    def __init__(
        self,
        config_manager: "ConfigManager",
        plugin_manager: "PluginManager",
        device_info: "DeviceInfo",
        parent=None
    ):
        super().__init__(parent)
        self.config_manager = config_manager
        self.plugin_manager = plugin_manager
        self.device_info = device_info

        self._theme = branding.current_theme()

        self.setWindowTitle("Agimate Desktop - Settings")
        self.setMinimumSize(600, 480)
        self.resize(680, 640)
        self.setWindowFlags(
            self.windowFlags() |
            Qt.WindowType.WindowStaysOnTopHint
        )

        self._background_tasks: set[asyncio.Task] = set()

        self._setup_ui()
        self._load_settings()

    def _create_task(self, coro) -> asyncio.Task:
        """Create a background task with automatic cleanup.

        Prevents tasks from being garbage collected before completion.

        Args:
            coro: Coroutine to run as a task

        Returns:
            The created task
        """
        task = asyncio.create_task(coro)
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)
        return task

    def _create_header(self) -> QWidget:
        """The lockup: the connector mark beside the product name."""
        header = QWidget()
        row = QHBoxLayout(header)
        row.setContentsMargins(2, 0, 2, 6)
        row.setSpacing(12)

        mark = QLabel()
        mark.setPixmap(branding.mark_pixmap(28, self._theme))
        row.addWidget(mark)

        names = QVBoxLayout()
        names.setSpacing(0)

        title = QLabel("Agimate Desktop")
        title.setStyleSheet(
            f"font-size: {branding.Type.HEADING_PX}px;"
            f"font-weight: {branding.Type.WEIGHT_SEMIBOLD};"
        )
        names.addWidget(title)

        subtitle = QLabel("Connector: this machine, as a service")
        branding.caption(subtitle)
        names.addWidget(subtitle)

        row.addLayout(names)
        row.addStretch()
        return header

    def _setup_ui(self) -> None:
        """Set up the UI components."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        layout.addWidget(self._create_header())

        # Tab widget
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # General tab
        self.general_tab = self._create_general_tab()
        self.tabs.addTab(self.general_tab, "General")

        # MCP Server tab
        self.mcp_tab = self._create_mcp_tab()
        self.tabs.addTab(self.mcp_tab, "MCP Server")

        # Plugins tab
        self.plugins_tab = self._create_plugins_tab()
        self.tabs.addTab(self.plugins_tab, "Plugins")

        # Info tab
        self.info_tab = self._create_info_tab()
        self.tabs.addTab(self.info_tab, "Info")

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.save_btn = QPushButton("Save")
        branding.accent(self.save_btn)
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self._save_settings)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_btn)
        button_layout.addWidget(self.save_btn)

        layout.addLayout(button_layout)

    def _create_general_tab(self) -> QWidget:
        """Create the general settings tab.

        Scrolled like Info: at the window's minimum height the branded form
        needs more room than the tab gets, and a squeezed QFormLayout overlaps
        its rows instead of clipping cleanly.
        """
        widget = QWidget()
        outer = QVBoxLayout(widget)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 12, 0, 12)
        layout.setSpacing(12)

        # Server settings group. The title names the product, not the
        # transport: "backend" and "Centrifugo" are implementation words.
        server_group = QGroupBox("AgiMate connection")
        server_layout = QFormLayout(server_group)
        self._server_layout = server_layout
        server_layout.setContentsMargins(0, 0, 0, 0)
        server_layout.setVerticalSpacing(8)
        server_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.backend_enabled_check = ToggleSwitch(
            "Connect to AgiMate", self._theme
        )
        self.backend_enabled_check.toggled.connect(
            self._on_backend_enabled_toggled
        )
        server_layout.addRow(self.backend_enabled_check)

        # The URL and the key are machine values, so they are set in the mono
        # face — the same rule as the device id and endpoints elsewhere.
        self.server_url_edit = QLineEdit()
        self.server_url_edit.setPlaceholderText(DEFAULT_SERVER_URL)
        self.server_url_edit.setMinimumWidth(350)
        branding.mono(self.server_url_edit)
        server_layout.addRow("Server URL:", self.server_url_edit)

        self.device_key_edit = QLineEdit()
        self.device_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.device_key_edit.setPlaceholderText("Enter the app key (appk...)")
        self.device_key_edit.setMinimumWidth(350)
        branding.mono(self.device_key_edit)
        self._app_key_visibility_action = self.device_key_edit.addAction(
            self._app_key_visibility_icon(False),
            QLineEdit.ActionPosition.TrailingPosition,
        )
        self._app_key_visibility_action.setToolTip("Show app key")
        self._app_key_visibility_action.triggered.connect(
            self._toggle_app_key_visibility
        )
        server_layout.addRow("App Key:", self.device_key_edit)

        # A link belongs to the values it was made with: editing either field
        # re-derives the state so the button offers linking again.
        self.server_url_edit.textChanged.connect(self._on_connection_field_changed)
        self.device_key_edit.textChanged.connect(self._on_connection_field_changed)

        # The link state is the outcome of the two fields above, so a hairline
        # separates it from them instead of leaving it as one more form row.
        server_layout.addRow(self._separator())

        link_layout = QHBoxLayout()
        link_layout.setSpacing(12)

        self.link_status_label = QLabel()
        self.link_status_label.setWordWrap(True)
        # The status takes the row's free width and the button keeps its own:
        # a long error wraps instead of being clipped next to the button.
        self.link_status_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        self._set_link_status("Not linked yet", "muted")
        link_layout.addWidget(self.link_status_label)

        self.link_btn = QPushButton("Link Device")
        self.link_btn.setFixedWidth(120)
        self.link_btn.clicked.connect(self._on_link_device)
        link_layout.addWidget(self.link_btn)

        server_layout.addRow(link_layout)

        # Behaviour, not credentials: kept below their own hairline.
        server_layout.addRow(self._separator())

        self.auto_connect_check = QCheckBox("Connect automatically on startup")
        server_layout.addRow(self.auto_connect_check)

        # A polling interval is a tuning knob, not a setting to read on the
        # way past; it stays folded until asked for.
        self._advanced_expanded = False
        self.advanced_btn = QPushButton("Show advanced")
        self.advanced_btn.clicked.connect(self._toggle_advanced)
        advanced_row = QHBoxLayout()
        advanced_row.addWidget(self.advanced_btn)
        advanced_row.addStretch()
        server_layout.addRow(advanced_row)

        self.reconnect_spin = QSpinBox()
        self.reconnect_spin.setRange(
            MIN_RECONNECT_INTERVAL_MS // 1000, MAX_RECONNECT_INTERVAL_MS // 1000
        )
        self.reconnect_spin.setSingleStep(1)
        self.reconnect_spin.setSuffix(" s")
        server_layout.addRow("Reconnect interval:", self.reconnect_spin)
        server_layout.setRowVisible(self.reconnect_spin, False)

        layout.addWidget(server_group)

        # Logging group
        log_group = QGroupBox("Logging")
        log_layout = QFormLayout(log_group)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.setVerticalSpacing(8)

        self.log_level_combo = QComboBox()
        self.log_level_combo.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        log_layout.addRow("Log level:", self.log_level_combo)

        layout.addWidget(log_group)

        layout.addStretch()
        scroll.setWidget(content)
        return widget

    def _create_mcp_tab(self) -> QWidget:
        """Create the MCP Server settings tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(12)

        # MCP Server group
        mcp_group = QGroupBox("MCP Server (Streamable HTTP)")
        mcp_layout = QFormLayout(mcp_group)
        self._mcp_layout = mcp_layout
        mcp_layout.setContentsMargins(0, 0, 0, 0)
        mcp_layout.setVerticalSpacing(8)
        mcp_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.mcp_enabled_check = ToggleSwitch("Enable MCP server", self._theme)
        self.mcp_enabled_check.toggled.connect(self._on_mcp_enabled_toggled)
        mcp_layout.addRow(self.mcp_enabled_check)

        self.mcp_port_spin = QSpinBox()
        self.mcp_port_spin.setRange(1024, 65535)
        self.mcp_port_spin.setValue(9999)
        mcp_layout.addRow("Port:", self.mcp_port_spin)

        # The endpoint is a machine value, so it is set in the mono face.
        self._mcp_url_label = QLabel()
        self._mcp_url_label.setStyleSheet(
            f"color: {self._theme.muted}; font-family: {branding._family_stack(mono=True)};"
            f"font-size: {branding.Type.SMALL_PX}px;"
        )
        mcp_layout.addRow("Endpoint:", self._mcp_url_label)

        layout.addWidget(mcp_group)

        def update_mcp_url():
            port = self.mcp_port_spin.value()
            self._mcp_url_label.setText(f"http://127.0.0.1:{port}/mcp")

        self.mcp_port_spin.valueChanged.connect(update_mcp_url)
        update_mcp_url()

        # Restart hint
        restart_label = QLabel(
            "Changes to MCP Server settings require application restart to take effect."
        )
        restart_label.setStyleSheet(
            f"color: {self._theme.warning}; font-size: {branding.Type.SMALL_PX}px;"
        )
        restart_label.setWordWrap(True)
        layout.addWidget(restart_label)

        layout.addStretch()
        return widget

    def _create_plugins_tab(self) -> QWidget:
        """Create the plugins settings tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)

        # Scroll area for plugins
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        scroll_content = QWidget()
        self.plugins_layout = QVBoxLayout(scroll_content)
        self.plugins_layout.setContentsMargins(0, 12, 0, 12)
        self.plugins_layout.setSpacing(12)

        # Triggers section
        self.plugins_layout.addWidget(self._section_label("Triggers"))

        self.trigger_widgets: dict[str, "PluginConfigWidget"] = {}
        for plugin_id, plugin in self.plugin_manager.triggers.items():
            plugin_widget = PluginConfigWidget(
                plugin_id,
                plugin.name,
                plugin.config_path,
                theme=self._theme,
                on_saved=self._on_plugin_config_saved,
                validator=plugin.validate_config_data,
            )
            self.trigger_widgets[plugin_id] = plugin_widget
            self.plugins_layout.addWidget(plugin_widget)

        # Separator
        self.plugins_layout.addWidget(self._separator())

        # Tools section
        self.plugins_layout.addWidget(self._section_label("Tools"))

        self.tool_widgets: dict[str, "PluginConfigWidget"] = {}
        for plugin_id, plugin in self.plugin_manager.tools.items():
            plugin_widget = PluginConfigWidget(
                plugin_id,
                plugin.name,
                plugin.config_path,
                theme=self._theme,
                on_saved=self._on_plugin_config_saved,
                validator=plugin.validate_config_data,
            )
            self.tool_widgets[plugin_id] = plugin_widget
            self.plugins_layout.addWidget(plugin_widget)

        self.plugins_layout.addStretch()
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        return widget

    def _on_plugin_config_saved(self, plugin_id: str) -> None:
        """Apply a saved plugin config to its running instance."""
        if not self.plugin_manager:
            return

        apply_config = getattr(self.plugin_manager, "apply_config", None)
        if apply_config is None:
            return

        result = apply_config(plugin_id)
        if asyncio.iscoroutine(result):
            self._create_task(result)

    def _section_label(self, text: str) -> QLabel:
        """A section heading in the accent, set small and wide like the brand's."""
        label = QLabel(text.upper())
        label.setStyleSheet(
            f"color: {self._theme.accent}; font-size: {branding.Type.SMALL_PX}px;"
            f"font-weight: {branding.Type.WEIGHT_MEDIUM}; letter-spacing: 1.4px;"
        )
        return label

    def _create_info_tab(self) -> QWidget:
        """Create the info tab.

        Scrolled, because the number of rows is not ours to decide: the system
        information group is built from whatever `get_system_info()` returns,
        and a form with more rows than window compresses them until the text
        clips instead of overflowing.
        """
        widget = QWidget()
        outer = QVBoxLayout(widget)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 12, 0, 12)
        layout.setSpacing(12)

        # Device info group
        info_group = QGroupBox("Device Information")
        info_layout = QFormLayout(info_group)
        info_layout.setContentsMargins(0, 0, 0, 0)
        info_layout.setVerticalSpacing(8)
        info_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        device_id_edit = QLineEdit(self.device_info.device_id)
        device_id_edit.setReadOnly(True)
        branding.mono(device_id_edit)
        device_id_edit.setMinimumWidth(350)
        info_layout.addRow("Device ID:", device_id_edit)

        platform_edit = QLineEdit(self.device_info.get_platform())
        platform_edit.setReadOnly(True)
        info_layout.addRow("Platform:", platform_edit)

        hostname_edit = QLineEdit(self.device_info.get_hostname())
        hostname_edit.setReadOnly(True)
        info_layout.addRow("Hostname:", hostname_edit)

        layout.addWidget(info_group)

        # System info group
        sys_info = self.device_info.get_system_info()
        sys_group = QGroupBox("System Information")
        sys_layout = QFormLayout(sys_group)
        sys_layout.setContentsMargins(0, 0, 0, 0)
        sys_layout.setVerticalSpacing(8)
        sys_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        for key, value in sys_info.items():
            if key not in ("platform", "hostname"):
                edit = QLineEdit(str(value))
                edit.setReadOnly(True)
                branding.mono(edit)
                edit.setMinimumWidth(350)
                sys_layout.addRow(f"{key.replace('_', ' ').title()}:", edit)

        layout.addWidget(sys_group)

        layout.addStretch()
        scroll.setWidget(content)
        return widget

    def _load_settings(self) -> None:
        """Load current settings into the UI."""
        # General settings
        self.server_url_edit.setText(self.config_manager.get("server_url", ""))
        self.device_key_edit.setText(self.config_manager.get("device_key", ""))
        self.auto_connect_check.setChecked(self.config_manager.get("auto_connect", True))
        self.backend_enabled_check.setChecked(
            self.config_manager.get("backend", "enabled") == "enabled"
        )
        self._on_backend_enabled_toggled(
            self.backend_enabled_check.isChecked()
        )
        # The config stores milliseconds; the field speaks seconds. setValue
        # clamps a stale value into the field's range.
        reconnect_ms = self.config_manager.get(
            "reconnect_interval", DEFAULT_RECONNECT_INTERVAL_MS
        )
        self.reconnect_spin.setValue(round(reconnect_ms / 1000))

        log_level = self.config_manager.get("log_level", "INFO")
        index = self.log_level_combo.findText(log_level)
        if index >= 0:
            self.log_level_combo.setCurrentIndex(index)

        # Check link status
        self._update_link_status()

        # MCP settings
        mcp_enabled = self.config_manager.get("mcp_server", "disabled") == "enabled"
        self.mcp_enabled_check.setChecked(mcp_enabled)
        self._on_mcp_enabled_toggled(self.mcp_enabled_check.isChecked())
        self.mcp_port_spin.setValue(self.config_manager.get("mcp_port", 9999))

        # Plugin settings are loaded by PluginConfigWidget

    def _validate_server_url(self, url: str) -> tuple[bool, str]:
        """
        Validate server URL format.

        Returns:
            (is_valid, error_message) tuple
        """
        if not url or not url.strip():
            return False, "Server URL cannot be empty"

        try:
            parsed = urlparse(url)

            if not parsed.scheme:
                return False, "Server URL must include http:// or https://"

            if parsed.scheme not in ("http", "https"):
                return False, f"Invalid URL scheme '{parsed.scheme}'. Must be http or https"

            if not parsed.netloc:
                return False, "Server URL must include a hostname"

            return True, ""

        except Exception as e:
            return False, f"Invalid URL format: {e}"

    def _validate_device_key(self, device_key: str) -> tuple[bool, str]:
        """
        Validate app key.

        Returns:
            (is_valid, error_message) tuple
        """
        # App key can be empty, but if provided should be reasonable length
        stripped = device_key.strip() if device_key else ""
        if stripped and len(stripped) < 10:
            return False, "App Key must be at least 10 characters if provided"

        return True, ""

    def _validated_connection_fields(self) -> tuple[str, str] | None:
        """Validate the credentials the way Save validates them.

        Save and Link share this, so the two cannot disagree about what a
        usable URL or key is. Returns None after telling the user what is
        wrong.
        """
        server_url = self.server_url_edit.text().strip()
        valid, error = self._validate_server_url(server_url)
        if not valid:
            QMessageBox.warning(self, "Validation Error", error)
            self.tabs.setCurrentIndex(0)  # Switch to General tab
            self.server_url_edit.setFocus()
            return None

        device_key = self.device_key_edit.text().strip()
        valid, error = self._validate_device_key(device_key)
        if not valid:
            QMessageBox.warning(self, "Validation Error", error)
            self.tabs.setCurrentIndex(0)  # Switch to General tab
            self.device_key_edit.setFocus()
            return None

        return server_url, device_key

    def _save_settings(self) -> None:
        """Save settings from the UI with validation."""
        fields = self._validated_connection_fields()
        if fields is None:
            return
        server_url, device_key = fields

        # Save general settings
        credentials_changed = (
            server_url != str(self.config_manager.get("server_url", "")).strip()
            or device_key != str(self.config_manager.get("device_key", "")).strip()
        )
        self.config_manager.set("server_url", server_url)
        self.config_manager.set("device_key", device_key)
        if credentials_changed:
            # The stored link was made with the previous values. Application
            # links the new ones on its next connect; until then the device is
            # not linked, even though the old link still exists on the server.
            self.config_manager.set("device_linked", False)
        self.config_manager.set("auto_connect", self.auto_connect_check.isChecked())
        self.config_manager.set(
            "reconnect_interval", self.reconnect_spin.value() * 1000
        )
        self.config_manager.set("log_level", self.log_level_combo.currentText())
        self.config_manager.set(
            "backend",
            "enabled" if self.backend_enabled_check.isChecked() else "disabled",
        )

        # Save MCP settings
        self.config_manager.set(
            "mcp_server",
            "enabled" if self.mcp_enabled_check.isChecked() else "disabled",
        )
        self.config_manager.set("mcp_port", self.mcp_port_spin.value())

        self.config_manager.save()

        # Save plugin settings
        for widget in list(self.trigger_widgets.values()) + list(self.tool_widgets.values()):
            widget.save_config()

        logger.info("Settings saved")
        self._update_link_status()
        self.settings_changed.emit()

    def _set_link_status(self, text: str, status: str) -> None:
        """Paint the link status in a signal colour.

        Signals are state, not brand — they are the same in both themes, and
        nothing else in the window is allowed to use them.
        """
        weight = branding.Type.WEIGHT_MEDIUM if status != "muted" else branding.Type.WEIGHT_REGULAR
        self.link_status_label.setText(text)
        self.link_status_label.setToolTip(text)
        self.link_status_label.setStyleSheet(
            f"color: {branding.status_color(self._theme, status)}; font-weight: {weight};"
        )
        self._fit_link_status()

    def _fit_link_status(self) -> None:
        """Give the wrapped status the height its width needs.

        A QLabel inside a horizontal layout is never asked for its
        height-for-width, so a status that wraps to two lines is otherwise
        clipped to one.
        """
        label = self.link_status_label
        width = label.width()
        if width <= 0:
            return
        label.setMinimumHeight(label.heightForWidth(width))

    def resizeEvent(self, event) -> None:
        """Re-fit the status after the row has a new width."""
        super().resizeEvent(event)
        self._fit_link_status()

    def _is_linked(self) -> bool:
        """Whether the credentials shown in the fields are the linked ones.

        The stored flag only says that some link succeeded. Once the URL or
        the key is edited, the fields no longer describe that device, so the
        status has to fall back to "not linked" and offer linking again.
        """
        if not self.config_manager.get("device_linked", False):
            return False
        saved_url = str(self.config_manager.get("server_url", "")).strip()
        saved_key = str(self.config_manager.get("device_key", "")).strip()
        return (
            self.server_url_edit.text().strip() == saved_url
            and self.device_key_edit.text().strip() == saved_key
        )

    def _on_connection_field_changed(self, _text: str = "") -> None:
        """Re-derive the link state while the credentials are being edited."""
        if not self.link_btn.isEnabled():
            # A link is in flight and owns the status line.
            return
        self._update_link_status()

    def _link_status_text(self) -> str:
        """Name the server, not just the fact of a link."""
        host = urlparse(self.server_url_edit.text().strip()).netloc
        return f"Linked to {host}" if host else "Linked"

    def _update_link_status(self) -> None:
        """Update the link status display."""
        if self._is_linked():
            self._set_link_status(self._link_status_text(), "success")
            self.link_btn.setText("Unlink Device")
        else:
            self._set_link_status("Not linked yet", "muted")
            self.link_btn.setText("Link Device")

    def _toggle_advanced(self) -> None:
        """Reveal the tuning knobs — setup should not carry them."""
        self._advanced_expanded = not self._advanced_expanded
        self.advanced_btn.setText(
            "Hide advanced" if self._advanced_expanded else "Show advanced"
        )
        self._server_layout.setRowVisible(
            self.reconnect_spin, self._advanced_expanded
        )

    @staticmethod
    def _separator() -> QFrame:
        """A hairline that separates blocks inside a group."""
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        return line

    @staticmethod
    def _set_form_field_enabled(
        layout: QFormLayout, widget: QWidget, enabled: bool
    ) -> None:
        """Enable a field together with the label QFormLayout made for it."""
        widget.setEnabled(enabled)
        label = layout.labelForField(widget)
        if label is not None:
            label.setEnabled(enabled)

    def _on_backend_enabled_toggled(self, enabled: bool) -> None:
        """Connection parameters only matter while the backend is enabled."""
        for widget in (
            self.server_url_edit,
            self.device_key_edit,
            self.auto_connect_check,
            self.reconnect_spin,
        ):
            self._set_form_field_enabled(self._server_layout, widget, enabled)
        self.link_btn.setEnabled(enabled)
        self.link_status_label.setEnabled(enabled)
        self.advanced_btn.setEnabled(enabled)

    def _on_mcp_enabled_toggled(self, enabled: bool) -> None:
        """The port and endpoint only matter while the MCP server is enabled."""
        for widget in (self.mcp_port_spin, self._mcp_url_label):
            self._set_form_field_enabled(self._mcp_layout, widget, enabled)

    def _toggle_app_key_visibility(self, checked: bool = False) -> None:
        """Reveal or mask the app key without changing its value."""
        reveal = self.device_key_edit.echoMode() == QLineEdit.EchoMode.Password
        self.device_key_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if reveal else QLineEdit.EchoMode.Password
        )
        self._set_app_key_visibility_action(reveal)

    def _set_app_key_visibility_action(self, visible: bool) -> None:
        self._app_key_visibility_action.setIcon(
            self._app_key_visibility_icon(visible)
        )
        self._app_key_visibility_action.setToolTip(
            "Hide app key" if visible else "Show app key"
        )

    def _app_key_visibility_icon(self, visible: bool) -> QIcon:
        """Draw an eye; a slash marks the key as currently visible."""
        size = 18
        scale = 2
        pixmap = QPixmap(size * scale, size * scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        pixmap.setDevicePixelRatio(scale)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(self._theme.muted), 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        eye = QPainterPath()
        eye.moveTo(2.5, 9.0)
        eye.cubicTo(5.0, 4.5, 13.0, 4.5, 15.5, 9.0)
        eye.cubicTo(13.0, 13.5, 5.0, 13.5, 2.5, 9.0)
        painter.drawPath(eye)
        painter.drawEllipse(QRectF(6.5, 6.5, 5.0, 5.0))

        if visible:
            painter.drawLine(3, 15, 15, 3)
        painter.end()
        return QIcon(pixmap)

    def _on_link_device(self) -> None:
        """Handle link/unlink device button click.

        The button follows the fields, not the stored flag: after a URL or key
        edit it links the new values instead of unlinking the old device.
        """
        if self._is_linked():
            # Unlink device
            self.config_manager.set("device_linked", False)
            self.config_manager.save()
            self._update_link_status()
            logger.info("Device unlinked")
        else:
            # Link device
            self._do_link_device()

    def _do_link_device(self) -> None:
        """Link the device with the values shown in the fields.

        The fields are validated exactly as Save validates them: a link made
        with a URL Save would reject could only fail later, on the server.
        """
        fields = self._validated_connection_fields()
        if fields is None:
            return
        server_url, device_key = fields

        if not device_key:
            QMessageBox.warning(self, "Link Device", "Enter the app key first.")
            return

        # Update UI to show linking in progress
        self.link_btn.setEnabled(False)
        self._set_link_status("Linking...", "warning")

        # Run the async link operation
        self._create_task(self._link_device_async(server_url, device_key))

    async def _link_device_async(self, server_url: str, device_key: str) -> None:
        """Link the device through the shared ServerClient implementation."""
        try:
            app_block = build_app_block()
            skills_block = build_skills_block()
        except SkillLoadError as e:
            logger.error(f"Cannot build the app skill declaration: {e}")
            self._set_link_status(
                "Skill declaration unavailable. Reinstall the app or check its files.",
                "error",
            )
            self.link_btn.setEnabled(True)
            return

        capabilities = (
            self.plugin_manager.get_capabilities() if self.plugin_manager else None
        )
        system_info = self.device_info.get_system_info()
        device_features = {
            "appVersion": APP_VERSION,
            "arch": system_info.get("machine", ""),
            "osVersion": system_info.get("release", ""),
            "pythonVersion": system_info.get("python_version", ""),
        }

        client = ServerClient(
            server_url=server_url,
            device_key=device_key,
            device_id=self.device_info.device_id,
        )
        try:
            linked = await client.link_device(
                device_os=self.device_info.get_platform(),
                device_name=self.device_info.get_hostname(),
                capabilities=capabilities,
                device_features=device_features,
                app=app_block,
                skills=skills_block,
            )
            if linked:
                # The link used these exact credentials. Persist them with the
                # linked flag: otherwise a restart knows it is linked but has
                # no server or key to connect with.
                self.config_manager.set("server_url", server_url.strip())
                self.config_manager.set("device_key", device_key.strip())
                self.config_manager.set(
                    "backend",
                    "enabled" if self.backend_enabled_check.isChecked() else "disabled",
                )
                self.config_manager.set("device_linked", True)
                self.config_manager.save()
                self._update_link_status()
                logger.info("Device linked successfully")
                # The link itself is one HTTP request from a short-lived
                # client. The application's shared client still has to
                # subscribe to Centrifugo, or backend tool calls have no
                # receiver.
                self.link_succeeded.emit()
            else:
                reason = getattr(client, "last_link_error", None)
                if not isinstance(reason, str) or not reason:
                    reason = "Could not link the device. Check the logs for details."
                self._set_link_status(reason, "error")
        except Exception as e:
            logger.error(f"Unexpected error during link: {e}")
            self._set_link_status(
                "Could not link the device. Check the logs for details.", "error"
            )
        finally:
            await client.close()
            self.link_btn.setEnabled(True)


class PluginConfigWidget(QGroupBox):
    """Widget for configuring a single plugin.

    Collapsed is the resting state: the page is a list of plugins first, and
    the raw JSON is an advanced surface. An editor that is always open used to
    be squeezed by the scroll layout down to its minimum — one line — which
    read as an empty config. Collapsed, the card is a row; expanded, the
    editor's role-scoped height forces the page to scroll instead of shrinking
    it.

    The height is a stylesheet rule, not `setMinimumHeight`: a sheet's
    min-height overrides the widget property, so the generic field rule would
    win and pin the editor back to one line.

    The editor owns the plugin-specific settings only. `enabled` belongs to
    the switch and is inserted on save, after the JSON passes the plugin's own
    validator.
    """

    def __init__(
        self,
        plugin_id: str,
        plugin_name: str,
        config_path: Path,
        theme: branding.Theme | None = None,
        on_saved: Callable[[str], None] | None = None,
        validator: Callable[[dict], tuple[bool, str]] | None = None,
    ):
        super().__init__(plugin_name)
        self.plugin_id = plugin_id
        self.config_path = config_path
        self._config: dict = {}
        self._expanded = False
        self._theme = theme or branding.current_theme()
        self._on_saved = on_saved
        self._validator = validator

        self._setup_ui()
        self._load_config()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(12)

        # Configure leads; the summary sits beside it, and the switch trails
        # at the right edge.
        self.configure_btn = QPushButton("Configure")
        self.configure_btn.clicked.connect(self._toggle_config)
        header.addWidget(self.configure_btn)

        # What the Configure button opens, said in one line while collapsed.
        self.summary_label = QLabel()
        branding.caption(self.summary_label)
        header.addWidget(self.summary_label)

        header.addStretch()

        # Enabled switch: a tick reads as "selected", a switch as "this
        # plugin runs". The track already says ON/OFF, so the visible label
        # would only repeat it; the name stays for screen readers and hover.
        self.enabled_check = ToggleSwitch("", self._theme)
        self.enabled_check.setAccessibleName("Enabled")
        self.enabled_check.setToolTip("Enabled")
        self.enabled_check.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        header.addWidget(self.enabled_check)

        layout.addLayout(header)

        # Config editor — hidden until asked for.
        self.config_edit = QTextEdit()
        self.config_edit.setProperty("role", "config")
        branding.mono(self.config_edit)
        self.config_edit.setPlaceholderText("Plugin configuration (JSON)")
        self.config_edit.setVisible(False)
        self.config_edit.textChanged.connect(self._update_summary)
        layout.addWidget(self.config_edit)

    def _toggle_config(self) -> None:
        """Show or hide the JSON editor, giving it the focus when it opens."""
        self._expanded = not self._expanded
        self.config_edit.setVisible(self._expanded)
        self.configure_btn.setText("Hide" if self._expanded else "Configure")
        if self._expanded:
            self.config_edit.setFocus()
            # The page's layout has not recomputed the grown card yet, so the
            # scroll has to wait a turn. A queued slot, not a timer: Qt drops
            # it if the window is closed before it runs.
            QMetaObject.invokeMethod(
                self, "_reveal_editor", Qt.ConnectionType.QueuedConnection
            )

    @Slot()
    def _reveal_editor(self) -> None:
        """Scroll the page to the opened editor instead of leaving it below
        the fold — the last card has no room under it.

        `ensureVisible` rather than `ensureWidgetVisible`: the latter is a
        no-op for a widget nested this deep, while a point in the content's
        coordinates scrolls reliably.
        """
        scroll = self.parentWidget()
        while scroll is not None and not isinstance(scroll, QScrollArea):
            scroll = scroll.parentWidget()
        if scroll is None or scroll.widget() is None:
            return

        bottom = self.config_edit.mapTo(
            scroll.widget(), QPoint(0, self.config_edit.height())
        )
        scroll.ensureVisible(bottom.x(), bottom.y(), 0, 12)

    def _update_summary(self) -> None:
        """Keep the collapsed row honest about what the editor holds."""
        text = self.config_edit.toPlainText()
        if not text.strip():
            self.summary_label.setText("No configuration yet")
            return

        lines = len(text.splitlines())
        self.summary_label.setText(
            f"Configuration · {lines} line{'s' if lines != 1 else ''}"
        )

    @staticmethod
    def _editable_config(config: dict) -> dict:
        """The config the JSON editor owns; enabled belongs to the switch."""
        return {key: value for key, value in config.items() if key != "enabled"}

    def _load_config(self) -> None:
        """Load plugin configuration."""
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    self._config = json.load(f)

                self.enabled_check.setChecked(self._config.get("enabled", True))
                self.config_edit.setPlainText(
                    json.dumps(
                        self._editable_config(self._config),
                        indent=2,
                        ensure_ascii=False,
                    )
                )
            except Exception as e:
                logger.error(f"Failed to load plugin config {self.config_path}: {e}")
                self.summary_label.setText("Configuration could not be loaded")
                return

        self._update_summary()

    def save_config(self) -> None:
        """Save the editor's config, with enabled taken from the switch.

        The editor owns the plugin-specific settings only. Its JSON is parsed
        and validated before enabled is added, so a broken or schema-invalid
        config is never written.
        """
        try:
            previous = self._config

            # Parse and validate the editor's JSON before adding enabled.
            config_text = self.config_edit.toPlainText()
            if config_text.strip():
                parsed = json.loads(config_text)
                if not isinstance(parsed, dict):
                    QMessageBox.warning(
                        self,
                        "Invalid Configuration",
                        "Plugin configuration must be a JSON object.",
                    )
                    return
                candidate = self._editable_config(parsed)
            else:
                candidate = self._editable_config(previous)

            if self._validator is not None:
                try:
                    valid, error = self._validator(candidate)
                except Exception as e:
                    QMessageBox.warning(
                        self,
                        "Invalid Configuration",
                        f"Could not validate the configuration: {e}",
                    )
                    return
                if not valid:
                    QMessageBox.warning(
                        self,
                        "Invalid Configuration",
                        error or "Plugin configuration is invalid.",
                    )
                    return

            new_config = {
                "enabled": self.enabled_check.isChecked(),
                **candidate,
            }
            changed = new_config != previous
            self._config = new_config

            # Save to file
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
                f.write("\n")

            logger.info(f"Saved plugin config: {self.plugin_id}")

            # The editor owns only the plugin-specific part; keep it in sync
            # with what was written and drop any enabled key the user typed.
            refreshed = json.dumps(candidate, indent=2, ensure_ascii=False)
            if self.config_edit.toPlainText() != refreshed:
                self.config_edit.setPlainText(refreshed)

            if changed and self._on_saved is not None:
                try:
                    self._on_saved(self.plugin_id)
                except Exception as e:
                    logger.error(
                        f"Failed to apply plugin config {self.plugin_id}: {e}"
                    )
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in plugin config {self.plugin_id}: {e}")
            QMessageBox.warning(
                self,
                "Invalid Configuration",
                f"Plugin '{self.plugin_id}' has invalid JSON configuration: {e}"
            )
        except Exception as e:
            logger.error(f"Failed to save plugin config {self.plugin_id}: {e}")
