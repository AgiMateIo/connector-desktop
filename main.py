#!/usr/bin/env python3
"""Main entry point for AgiMate Connector Desktop.

Uses dependency injection architecture with EventBus for decoupled communication.
"""

import asyncio
import logging
import sys
from pathlib import Path

# Add the project root to the path before imports
if not getattr(sys, 'frozen', False):
    PROJECT_ROOT = Path(__file__).parent
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from core.constants import APP_NAME
from core.di_container import ContainerBuilder
from core.application import Application
from ui import branding

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def _hide_from_dock() -> None:
    """Run as a macOS menu-bar agent: no Dock icon and no Cmd-Tab entry.

    A bundled .app carries LSUIElement in its Info.plist. A source run has no
    plist, so set the activation policy at runtime. QApplication resets it to
    Regular during construction, so call this *after* QApplication exists.
    """
    if sys.platform != "darwin" or getattr(sys, "frozen", False):
        return

    try:
        from AppKit import (
            NSApplication,
            NSApplicationActivationPolicyAccessory,
        )
        NSApplication.sharedApplication().setActivationPolicy_(
            NSApplicationActivationPolicyAccessory
        )
        logger.info("macOS activation policy: accessory (menu bar only)")
    except Exception as e:
        logger.warning(f"Could not hide Dock icon: {e}")


def main():
    """Main entry point."""
    # Create Qt application
    app = QApplication(sys.argv)
    _hide_from_dock()
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("AgiMate")
    app.setQuitOnLastWindowClosed(False)

    # Fusion before the brand: the native macOS and Windows styles paint many
    # widgets from their own palette and ignore a stylesheet's ground, so the
    # dark theme would come out half-applied. Fusion honours both.
    app.setStyle("Fusion")
    branding.apply(app)

    # Create async event loop
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)

    # Build DI container
    logger.info("Building DI container...")
    container = ContainerBuilder.build_container(app, loop)

    # Create application with dependencies
    logger.info("Creating application...")
    application = Application(
        config_manager=container.get("config_manager"),
        device_info=container.get("device_info"),
        plugin_manager=container.get("plugin_manager"),
        server_client=container.get("server_client"),
        tray_manager=container.get("tray_manager"),
        event_bus=container.get("event_bus"),
        app=app,
        loop=loop,
        mcp_server=container.get("mcp_server"),
    )

    # Run application
    with loop:
        try:
            loop.run_until_complete(application.run())
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
            loop.run_until_complete(application._shutdown())


if __name__ == "__main__":
    main()
