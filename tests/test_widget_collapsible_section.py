"""The collapsible section asks its parent for the height it shows."""

import pytest
from PySide6.QtCore import QAbstractAnimation, QSize
from PySide6.QtWidgets import QWidget

from metaeditor_safetensors.widgets.collapsible_section import CollapsibleSection


def _block(height):
    widget = QWidget()
    widget.setFixedSize(QSize(100, height))
    return widget


@pytest.fixture
def section(qtbot):
    section = CollapsibleSection(title="Section")
    section.add_widget(_block(250))
    qtbot.addWidget(section)
    section.show()
    qtbot.waitExposed(section)
    return section


def _settle(qtbot, section):
    qtbot.waitUntil(
        lambda: section.animation.state() != QAbstractAnimation.State.Running
    )


def _header_only(section):
    margins = section.contentsMargins()
    return margins.top() + section.header_widget.sizeHint().height() + margins.bottom()


def test_expanded_minimum_is_the_full_height(section):
    minimum = section.minimumSizeHint().height()

    assert minimum == section.sizeHint().height()
    assert minimum >= _header_only(section) + 250


def test_collapsed_minimum_is_the_header(qtbot, section):
    section.setExpanded(False)
    _settle(qtbot, section)

    assert section.minimumSizeHint().height() == _header_only(section)


def test_expanded_again_minimum_is_the_full_height(qtbot, section):
    full = section.minimumSizeHint().height()
    section.setExpanded(False)
    _settle(qtbot, section)
    section.setExpanded(True)
    _settle(qtbot, section)

    assert section.minimumSizeHint().height() == full


def test_content_that_grows_grows_the_section(qtbot, section):
    before = section.minimumSizeHint().height()

    section.add_widget(_block(80))

    qtbot.waitUntil(lambda: section.minimumSizeHint().height() > before)
    assert section.content_widget.height() >= section.content_widget.sizeHint().height()
