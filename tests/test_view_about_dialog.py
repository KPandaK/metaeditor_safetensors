"""
Tests for AboutDialog
=====================

The About dialog follows the app's look while it is open: a theme the app
applies and a light/dark switch in the operating system (issue #59).
"""

import logging

import pytest
import shiboken6
from PySide6.QtCore import QEvent
from PySide6.QtGui import QColor, QPalette

from metaeditor_safetensors.app import build_app
from metaeditor_safetensors.services.widget_binding_service import (
    WidgetBindingService,
)
from metaeditor_safetensors.views.about_dialog import AboutDialog
from metaeditor_safetensors.widgets.clickable_image import ThemeMode

LIGHT = "light-modern"
DARK = "dark-modern"


def background(widget) -> str:
    return str(widget.palette().color(QPalette.ColorRole.Window).name())


@pytest.fixture
def app(qapp, qtbot, tmp_path):
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]
    built = build_app(qapp, tmp_path / "settings.json")
    qtbot.addWidget(built.view)  # closes and deletes the window afterwards
    yield built
    built.shutdown()
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]


@pytest.fixture
def about(app, qapp):
    dialog = AboutDialog(app.view)
    dialog.show()
    yield dialog
    dialog.close()
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture
def system_palette(qapp):
    """Switch the application palette the way an OS light/dark change does."""
    original = qapp.palette()

    def switch(window: str, text: str):
        palette = QPalette(original)
        palette.setColor(QPalette.ColorRole.Window, QColor(window))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(text))
        qapp.setPalette(palette)
        qapp.processEvents()

    yield switch
    qapp.setPalette(original)


def test_dialog_follows_a_theme_applied_while_open(app, about, qapp, system_palette):
    system_palette("#f3f3f3", "#000000")  # whatever this machine's OS uses
    app.theme_service.apply_theme(DARK)
    qapp.processEvents()
    assert background(about) == background(app.view) == "#1e1e1e"
    assert about.ui.github_link._current_mode == ThemeMode.DARK

    app.theme_service.apply_theme(LIGHT)
    qapp.processEvents()
    assert background(about) == background(app.view) != "#1e1e1e"
    assert about.ui.github_link._current_mode == ThemeMode.LIGHT


def test_dialog_follows_an_os_light_dark_switch(app, about, system_palette):
    # The light theme has no stylesheet, so the OS palette shows through
    app.theme_service.apply_theme(LIGHT)
    system_palette("#f3f3f3", "#000000")
    assert about.ui.github_link._current_mode == ThemeMode.LIGHT

    system_palette("#202020", "#ffffff")
    assert background(about) == background(app.view) == "#202020"
    assert about.ui.github_link._current_mode == ThemeMode.DARK

    system_palette("#f3f3f3", "#000000")
    assert about.ui.github_link._current_mode == ThemeMode.LIGHT


def test_closing_the_dialog_leaves_no_theme_callback(app, qapp, caplog):
    observers = list(app.theme_service._theme_changed_observers)
    system_callbacks = list(app.theme_service._system_theme_callbacks)

    dialog = AboutDialog(app.view)
    dialog.show()
    dialog.close()
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not shiboken6.isValid(dialog)

    assert app.theme_service._theme_changed_observers == observers
    assert app.theme_service._system_theme_callbacks == system_callbacks
    with caplog.at_level(logging.WARNING):
        app.theme_service.apply_theme(DARK)
        app.theme_service._on_system_theme_changed("Light")
    assert "already deleted" not in caplog.text
