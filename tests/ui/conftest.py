import pytest

from metaeditor_safetensors.services.widget_binding_service import (
    WidgetBindingService,
)

from .driver import UiDriver


@pytest.fixture
def ui(qapp, qtbot, tmp_path):
    # The binding service is a singleton: give each scenario a fresh one
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]
    driver = UiDriver(qapp, tmp_path / "config")
    qtbot.addWidget(driver.view)
    yield driver
    driver.shutdown()
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]
