"""Drive the assembled app through its widgets, the way a user would.

`UiDriver` builds the app exactly as `app.py` does, then acts only through
what a user can reach: fields, buttons, menu actions, shortcuts and the
answers to prompts. Screenshots go to the folder in `UI_SHOTS`, if set.
"""

import json
import os
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence, QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QTextEdit,
)

from metaeditor_safetensors.app import App, build_app

# The form's fields, by the name a scenario uses for them.
FIELDS = {
    "title": "title_edit",
    "description": "description_edit",
    "tags": "tags_edit",
    "author": "author_edit",
    "date": "date_time_edit",
    "merged from": "merged_from_edit",
    "usage hint": "usage_hint_edit",
    "license": "license_edit",
    "model type": "type_select",
}

ANSWERS = {
    "save": QMessageBox.StandardButton.Save,
    "discard": QMessageBox.StandardButton.Discard,
    "cancel": QMessageBox.StandardButton.Cancel,
}

TENSOR_DATA = bytes(range(256)) * 16


def write_model_file(
    path: Path, metadata: Dict[str, Any], data: bytes = TENSOR_DATA
) -> Path:
    """Write a model file whose metadata may hold any JSON value."""
    header = {
        "weight": {
            "dtype": "F32",
            "shape": [len(data) // 4],
            "data_offsets": [0, len(data)],
        },
        "__metadata__": metadata,
    }
    raw = json.dumps(header).encode("utf-8")
    raw += b" " * (-len(raw) % 8)
    path.write_bytes(struct.pack("<Q", len(raw)) + raw + data)
    return path


def read_metadata(path: Path) -> Dict[str, Any]:
    with open(path, "rb") as f:
        (size,) = struct.unpack("<Q", f.read(8))
        metadata: Dict[str, Any] = json.loads(f.read(size)).get("__metadata__", {})
        return metadata


def read_tensor_data(path: Path) -> bytes:
    with open(path, "rb") as f:
        (size,) = struct.unpack("<Q", f.read(8))
        f.seek(8 + size)
        return f.read()


class UiDriver:
    def __init__(self, qt_app: QApplication, config_dir: Path, size=(1100, 800)):
        self.app: App = build_app(qt_app, config_dir / "settings.json")
        self.view = self.app.view
        self.prompts: List[str] = []
        self._answer = QMessageBox.StandardButton.Cancel
        # The one place the app asks about unsaved changes.
        self.app.controller._ask_unsaved_changes = self._ask  # type: ignore[method-assign]
        self.view.resize(*size)
        self.view.show()
        QTest.qWaitForWindowExposed(self.view)

    # -- what the user sees -------------------------------------------------

    @property
    def title(self) -> str:
        return self.view.windowTitle()

    @property
    def has_unsaved_changes(self) -> bool:
        return "*" in self.title

    @property
    def compliance(self) -> str:
        return str(self.view.status_widget.text()).strip()

    @property
    def compliance_details(self) -> str:
        """The compliance tooltip as plain text: what is missing or invalid."""
        document = QTextDocument()
        document.setHtml(self.view.status_widget.toolTip())
        return str(document.toPlainText())

    @property
    def status_message(self) -> str:
        return self.view.statusBar().currentMessage()

    @property
    def hash_offer_shown(self) -> bool:
        return bool(self.view.set_hash_button.isVisible())

    @property
    def non_string_notice(self) -> Optional[str]:
        notice = self.view.non_string_notice
        return notice.text() if notice.isVisible() else None

    def field(self, name: str):
        return getattr(self.view.ui, FIELDS[name])

    def text_of(self, name: str) -> str:
        widget = self.field(name)
        if isinstance(widget, (QTextEdit, QPlainTextEdit)):
            return widget.toPlainText()
        if isinstance(widget, QComboBox):
            return widget.currentText()
        return str(widget.text())

    # -- what the user does -------------------------------------------------

    def open(self, path: Path):
        """Open a file the way a drop onto the window does."""
        self.view.file_dropped.emit(str(path))
        self.wait_until_idle()

    def type_into(self, name: str, text: str, replace: bool = True):
        widget = self.field(name)
        widget.setFocus()
        if replace:
            QTest.keyClick(widget, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
            QTest.keyClick(widget, Qt.Key.Key_Delete)
        QTest.keyClicks(widget, text)
        QTest.qWait(50)

    def press(self, shortcut: str):
        """Press a shortcut such as "Ctrl+S" in the main window."""
        sequence = QKeySequence(shortcut)[0]  # type: ignore[index]
        QTest.keyClick(self.view, sequence.key(), sequence.keyboardModifiers())
        self.wait_until_idle()

    def menu(self, path: str):
        """Trigger a menu item by its path, such as "File/Save"."""
        *menus, item = path.split("/")
        actions = self.view.menuBar().actions()
        for name in menus:
            menu = next(a.menu() for a in actions if _label(a) == name)
            assert isinstance(menu, QMenu), f"{name} is not a menu"
            actions = menu.actions()
        action = next(a for a in actions if _label(a) == item)
        assert action.isEnabled(), f"{path} is disabled"
        action.trigger()
        self.wait_until_idle()

    def click_set_hash(self):
        QTest.mouseClick(self.view.set_hash_button, Qt.MouseButton.LeftButton)
        self.wait_until_idle()

    def answer_prompts(self, answer: str):
        """Answer every later unsaved-changes prompt with save, discard or cancel."""
        self._answer = ANSWERS[answer]

    def close_window(self):
        self.view.close()
        QTest.qWait(50)

    # -- waiting and seeing -------------------------------------------------

    def wait_until_idle(self, timeout_ms: int = 5000):
        """Wait until no hash or save is running."""
        controller = self.app.controller

        def busy():
            return (
                controller._hash_running or controller._safetensor_service.is_saving()
            )

        waited = 0
        while busy() and waited < timeout_ms:
            QTest.qWait(25)
            waited += 25
        assert not busy(), "the app was still busy after %d ms" % timeout_ms
        QTest.qWait(50)

    def screenshot(self, name: str) -> Optional[Path]:
        """Save the window as UI_SHOTS/<name>.png when UI_SHOTS is set."""
        folder = os.environ.get("UI_SHOTS")
        if not folder:
            return None
        path = Path(folder) / f"{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.view.grab().save(str(path))
        return path

    def shutdown(self):
        # Leave without the unsaved-changes prompt a scenario may leave pending
        self.app.model.load_data({})
        self.view.close()
        self.app.shutdown()

    def _ask(self) -> QMessageBox.StandardButton:
        self.prompts.append("unsaved changes")
        return self._answer


def _label(action: QAction) -> str:
    return action.text().replace("&", "")
