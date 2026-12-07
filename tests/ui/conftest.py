import os
import sys

import pytest

from metaeditor_safetensors.services.widget_binding_service import (
    WidgetBindingService,
)

from .driver import UiDriver


def pytest_configure(config):
    # Qt's offscreen platform ships no fonts on Windows; without these, text in
    # screenshots renders as empty boxes.
    if sys.platform == "win32" and "QT_QPA_FONTDIR" not in os.environ:
        windir = os.environ.get("WINDIR", r"C:\Windows")
        os.environ["QT_QPA_FONTDIR"] = os.path.join(windir, "Fonts")


@pytest.fixture
def ui(qapp, qtbot, tmp_path):
    # The binding service is a singleton: give each scenario a fresh one
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]
    driver = UiDriver(qapp, tmp_path / "config")
    qtbot.addWidget(driver.view)
    yield driver
    driver.shutdown()
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]
