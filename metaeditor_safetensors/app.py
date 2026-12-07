import logging
import os
import sys
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QApplication

from .controllers.main_controller import MainController
from .models.metadata import Metadata
from .services.config_service import ConfigService
from .services.modelspec_service import ModelSpecService
from .services.safetensors_service import SafetensorsService
from .services.theme_service import ThemeService
from .services.widget_binding_service import WidgetBindingService
from .views.main_view import MainView


def get_app_version():
    try:
        return version("metaeditor-safetensors")
    except PackageNotFoundError:
        return "dev"


@dataclass
class App:
    """The assembled application: what main() runs and the UI driver drives."""

    model: Metadata
    view: MainView
    controller: MainController
    config_service: ConfigService
    theme_service: ThemeService

    def shutdown(self):
        self.controller.shutdown()
        self.theme_service.shutdown()


def build_app(qt_app: QApplication, config_path: Optional[Path] = None) -> App:
    """Wire the services, model, view and controller, and start the controller."""
    config_service = ConfigService(config_path)
    safetensors_service = SafetensorsService()

    model = Metadata()

    widget_binding_service = WidgetBindingService()
    widget_binding_service.set_metadata_service(model)

    # Initialize modelspec service with metadata dependency
    modelspec_service = ModelSpecService(model)

    # Initialize theme service
    theme_service = ThemeService()
    theme_service.add_theme_changed_observer(
        lambda theme: qt_app.setStyleSheet(theme.get_qss())
    )

    view = MainView(config_service)
    controller = MainController(
        model,
        view,
        config_service,
        safetensors_service,
        theme_service,
        modelspec_service,
    )
    controller.run()
    return App(model, view, controller, config_service, theme_service)


def main():
    # Set logging level from environment variable
    log_level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)
    logging.basicConfig(level=log_level)

    # Create the QApplication instance. This is a requirement for any Qt app.
    app = QApplication(sys.argv)

    app.setApplicationDisplayName("Safetensors Metadata Editor")
    app.setApplicationVersion(get_app_version())

    parts = build_app(app)

    # Start the Qt event loop.
    try:
        exit_code = app.exec()
    finally:
        # Ensure proper cleanup before exit
        parts.shutdown()

    sys.exit(exit_code)
