"""Drive the assembled app through its widgets, the way a user would.

`UiDriver` builds the app exactly as `app.py` does, then acts only through
what a user can reach: fields, buttons, menu actions, shortcuts and the
answers to prompts. Screenshots go to the folder in `UI_SHOTS`, if set.
"""

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from PySide6.QtCore import QMimeData, QPoint, QPointF, QRect, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QKeySequence,
    QTextDocument,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialogButtonBox,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QTextEdit,
)

from metaeditor_safetensors.app import App, build_app
from metaeditor_safetensors.views.raw_metadata_dialog import RawMetadataDialog
from metaeditor_safetensors.views.settings_dialog import SettingsDialog
from metaeditor_safetensors.views.thumbnail_dialog import ThumbnailDialog
from metaeditor_safetensors.widgets.collapsible_section import CollapsibleSection
from metaeditor_safetensors.widgets.custom_fields_list import CustomFieldsList
from metaeditor_safetensors.widgets.exact_text import value_text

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

# The size offer's buttons, by the answer a scenario gives.
SIZE_OFFER_BUTTONS = {
    "downscale": "Downscale",
    "keep": "Keep as Chosen",
    "cancel": "Cancel",
}


class UiDriver:
    def __init__(self, qt_app: QApplication, config_dir: Path, size=(1100, 800)):
        self.app: App = build_app(qt_app, config_dir / "settings.json")
        self.view = self.app.view
        self.prompts: List[str] = []
        self._answer = QMessageBox.StandardButton.Cancel
        self._size_answer = "cancel"
        # What the thumbnail held when the size offer was shown, if it was.
        self.thumbnail_when_offered: Optional[str] = None
        # The one place the app asks about unsaved changes in the metadata.
        self.app.controller._ask_unsaved_changes = self._ask  # type: ignore[method-assign]
        # The one place the raw metadata view asks about discarding edits.
        self.app.controller._ask_discard_raw_edits = self._ask_discard  # type: ignore[method-assign]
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
    def set_hash_button_area(self) -> QRect:
        """Where the Set Hash button sits in the window."""
        return self._area_of(self.view.set_hash_button)

    @property
    def status_bar_area(self) -> QRect:
        """Where the status bar sits in the window."""
        return self._area_of(self.view.statusBar())

    def _area_of(self, widget) -> QRect:
        return QRect(widget.mapTo(self.view, QPoint(0, 0)), widget.size())

    @property
    def non_string_notice(self) -> Optional[str]:
        notice = self.view.non_string_notice
        return notice.text() if notice.isVisible() else None

    @property
    def thumbnail(self) -> Optional[str]:
        """The thumbnail the metadata holds, as its data URI."""
        value = self.app.model.get_value("modelspec.thumbnail", None)
        return None if value is None else str(value)

    @property
    def thumbnail_shown(self) -> Optional[QSize]:
        """The size of the image the form shows as the thumbnail, if any."""
        display = self.view.ui.thumbnail_display
        return display.pixmap().size() if display.hasPixmap() else None

    def field(self, name: str):
        return getattr(self.view.ui, FIELDS[name])

    @property
    def form_scroll_range(self) -> int:
        """How far the form scrolls down; 0 when all of it fits."""
        return int(self.view.ui.form_scroll_area.verticalScrollBar().maximum())

    @property
    def form_scroll_bar_shown(self) -> bool:
        """Whether the form shows its scroll bar."""
        return bool(self.view.ui.form_scroll_area.verticalScrollBar().isVisible())

    def field_fully_visible(self, name: str) -> bool:
        """Whether the whole field shows in the form, none of it cut off."""
        return self._fully_visible(self.field(name))

    @property
    def custom_fields(self) -> List[Tuple[str, str]]:
        """The custom fields list as shown: (key, value) for each row, with
        each line break shown as "\\n"."""
        return [
            (row.key_edit.text(), value_text(row.value_edit))
            for row in self._custom_fields.rows
        ]

    def custom_field_error(self, key: Optional[str] = None) -> Optional[str]:
        """The message shown on the field held as key, or on the new field
        for None; None when no message shows."""
        fields = self._custom_fields
        if key is None:
            label = fields.new_error_label
        else:
            label = self._custom_row(key).error_label
        return label.text() if label.isVisible() else None

    @property
    def new_custom_field(self) -> Tuple[str, str]:
        """What the new field's key and value boxes hold."""
        fields = self._custom_fields
        return fields.new_key_edit.text(), value_text(fields.new_value_edit)

    @property
    def recent_files(self) -> List[Path]:
        """The files File > Open Recent lists, in order."""
        files = []
        for action in self.view.recent_files_menu.actions():
            if action.isSeparator():
                break
            if action.isEnabled():
                # Each entry shows the file's name, with its path as tooltip
                files.append(Path(action.toolTip()))
        return files

    @property
    def raw_metadata_shown(self) -> bool:
        return self._raw_metadata_view() is not None

    @property
    def raw_metadata_text(self) -> str:
        return self._raw_view.text()

    @property
    def raw_metadata_error(self) -> Optional[str]:
        """The message the raw metadata view shows, or None."""
        label = self._raw_view.error_label
        return label.text() if label.isVisible() else None

    def text_of(self, name: str) -> str:
        widget = self.field(name)
        if isinstance(widget, (QTextEdit, QPlainTextEdit)):
            return value_text(widget)
        if isinstance(widget, QComboBox):
            return widget.currentText()
        return str(widget.text())

    # -- what the user does -------------------------------------------------

    def open(self, path: Path, wait: bool = True):
        """Open a file by dropping it onto the window. With wait unset,
        return while the hash check may still be running."""
        assert self.drop(path), f"the window did not accept {path.name}"
        if wait:
            self.wait_until_idle()
        else:
            QTest.qWait(50)

    def drop(self, path: Path, onto: Optional[str] = None) -> bool:
        """Drag the file from a file manager and drop it onto the form field
        named, or the middle of the window. The window routes the drag as it
        does the system's. Returns whether the window accepted it: the system
        drops a file only where it was accepted while dragged."""
        dragged = QMimeData()
        dragged.setUrls([QUrl.fromLocalFile(str(path))])
        if onto is None:
            point = self.view.rect().center()
        else:
            widget = self.field(onto)
            self._scroll_to(widget)
            point = widget.mapTo(self.view, widget.rect().center())
        drag = (
            QPointF(point),
            Qt.DropAction.CopyAction,
            dragged,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        window = self.view.windowHandle()
        for event in (QDragEnterEvent(*drag), QDragMoveEvent(*drag)):
            QApplication.sendEvent(window, event)
            if not event.isAccepted():
                QApplication.sendEvent(window, QDragLeaveEvent())
                return False
        drop = QDropEvent(*drag)
        QApplication.sendEvent(window, drop)
        return drop.isAccepted()

    def type_into(self, name: str, text: str, replace: bool = True):
        """Type text into the field, in place of what it holds, or with
        replace unset at the end of it."""
        widget = self.field(name)
        widget.setFocus()
        if replace:
            QTest.keyClick(widget, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
            QTest.keyClick(widget, Qt.Key.Key_Delete)
        else:
            QTest.keyClick(widget, Qt.Key.Key_End, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClicks(widget, text)
        QTest.qWait(50)

    def press_in(self, name: str, shortcut: str):
        """Press a key or shortcut such as "Backspace" in the field."""
        widget = self.field(name)
        widget.setFocus()
        sequence = QKeySequence(shortcut)[0]  # type: ignore[index]
        QTest.keyClick(widget, sequence.key(), sequence.keyboardModifiers())
        QTest.qWait(50)

    def paste_into(self, name: str, text: str, html: str):
        """Paste at the end of the field what a browser copies: text and
        the same as formatted HTML."""
        copied = QMimeData()
        copied.setHtml(html)
        copied.setText(text)
        clipboard = QApplication.clipboard()
        clipboard.setMimeData(copied)
        try:
            self.type_into(name, "", replace=False)
            self.press_in(name, "Ctrl+V")
        finally:
            # The process crashes on exit while the clipboard holds data
            clipboard.clear()

    def press(self, shortcut: str):
        """Press a shortcut such as "Ctrl+S" in the main window."""
        sequence = QKeySequence(shortcut)[0]  # type: ignore[index]
        if QApplication.activeWindow() is None:
            # Offscreen, closing a dialog leaves no window active, where the
            # system would activate the main window again
            self.view.activateWindow()
            QTest.qWaitForWindowActive(self.view)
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

    def resize_window(self, width: int, height: int):
        """Resize the window, as the user does by dragging its edge.

        The window stops at its minimum size, as it does for the user.
        """
        self.view.resize(width, height)
        self.wait_until_settled()

    def scroll_to(self, name: str):
        """Scroll the form until the field shows, as with the scroll bar."""
        self._scroll_to(self.field(name))

    def scroll_to_new_custom_field(self):
        """Scroll the form to the new field's boxes, the end of the list."""
        self._scroll_to(self._custom_fields.new_field)

    @property
    def new_custom_field_fully_visible(self) -> bool:
        return self._fully_visible(self._custom_fields.new_field)

    def type_new_custom_field(self, key: str, value: str = ""):
        """Type a key and value for a new custom field, without adding it."""
        fields = self._custom_fields
        self._type(fields.new_key_edit, key)
        self._type(fields.new_value_edit, value)

    def add_custom_field(self, key: str, value: str = ""):
        """Type a key and value for a new custom field and click Add."""
        fields = self._custom_fields
        self.type_new_custom_field(key, value)
        QTest.mouseClick(fields.add_button, Qt.MouseButton.LeftButton)
        self.wait_until_settled()

    def type_custom_key(self, key: str, new_key: str):
        """Type a new key over the custom field held as key, without Enter."""
        self._type(self._custom_row(key).key_edit, new_key)

    def rename_custom_field(self, key: str, new_key: str):
        """Type a new key over the custom field held as key and press Enter."""
        key_edit = self._custom_row(key).key_edit
        self._type(key_edit, new_key)
        QTest.keyClick(key_edit, Qt.Key.Key_Return)
        self.wait_until_settled()

    def set_custom_value(self, key: str, value: str):
        """Type a value over the custom field held as key; each newline is
        typed as Return."""
        self._type(self._custom_row(key).value_edit, value)

    def append_to_custom_value(self, key: str, text: str):
        """Type text at the end of the custom field's value, keeping the rest."""
        value_edit = self._custom_row(key).value_edit
        value_edit.setFocus()
        QTest.keyClick(value_edit, Qt.Key.Key_End, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClicks(value_edit, text)
        self.wait_until_settled()

    def remove_custom_field(self, key: str):
        row = self._custom_row(key)
        QTest.mouseClick(row.remove_button, Qt.MouseButton.LeftButton)
        self.wait_until_settled()

    def press_key_in(self, name: str, key: Qt.Key):
        """Click into a form field and press a key, delivered to the main
        window as the system delivers it, so a modal window blocks it."""
        widget = self.field(name)
        window = self.view.windowHandle()
        QTest.mouseClick(
            window,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            widget.mapTo(self.view, widget.rect().center()),
        )
        QTest.keyClick(window, key)

    def edit_raw_metadata(self, text: str):
        """Replace the raw metadata view's text, as select all and paste do."""
        editor = self._raw_view.editor
        editor.setFocus()
        editor.selectAll()
        editor.insertPlainText(text)

    def apply_raw_metadata(self):
        QTest.mouseClick(self._raw_view.apply_button, Qt.MouseButton.LeftButton)
        self.wait_until_settled()

    def close_raw_metadata(self):
        """Close the raw metadata view with Escape, as without applying."""
        QTest.keyClick(self._raw_view.editor, Qt.Key.Key_Escape)
        self.wait_until_settled()

    def click_clear_thumbnail(self):
        QTest.mouseClick(self.view.ui.clear_thumbnail_btn, Qt.MouseButton.LeftButton)
        self.wait_until_idle()

    def click_set_hash(self):
        QTest.mouseClick(self.view.set_hash_button, Qt.MouseButton.LeftButton)
        self.wait_until_idle()

    def set_thumbnail(self, path: Optional[Path]):
        """Choose Set beside the thumbnail and pick the file at path; None
        cancels the file dialog. A size offer gets the answer given to
        answer_size_offers."""
        self.app.controller._pick_thumbnail_file = (  # type: ignore[method-assign]
            lambda: str(path) if path else ""
        )
        with self._while_modal(self._answer_size_offer):
            QTest.mouseClick(self.view.ui.set_thumbnail_btn, Qt.MouseButton.LeftButton)
            self.wait_until_idle(timeout_ms=30000)

    def answer_size_offers(self, answer: str):
        """Answer every later thumbnail size offer with downscale, keep or cancel."""
        self._size_answer = answer

    def view_thumbnail(self) -> Optional[QSize]:
        """Choose View beside the thumbnail. Returns the size the image is
        shown at in its own window, which is then closed, or None if no
        window opened."""
        shown: List[QSize] = []

        def look(widget) -> bool:
            if not isinstance(widget, ThumbnailDialog):
                return False
            shown.append(widget.image.pixmap().size())
            widget.close()
            return True

        with self._while_modal(look):
            QTest.mouseClick(self.view.ui.view_thumbnail_btn, Qt.MouseButton.LeftButton)
        self.wait_until_idle()
        return shown[0] if shown else None

    def clear_thumbnail(self):
        QTest.mouseClick(self.view.ui.clear_thumbnail_btn, Qt.MouseButton.LeftButton)
        self.wait_until_idle()

    def open_and_close_about(self) -> str:
        """Open Help > About, then close it. Returns its window title."""
        titles: List[str] = []

        def close(widget) -> bool:
            titles.append(widget.windowTitle())
            widget.close()
            return True

        with self._while_modal(close):
            self.menu("Help/About")
        return titles[0]

    @property
    def thumbnail_size_limit_setting(self) -> float:
        """The thumbnail size limit Settings shows, in MB."""
        shown: List[float] = []

        def look(widget) -> bool:
            if not isinstance(widget, SettingsDialog):
                return False
            shown.append(widget.thumbnail_size_limit_spin.value())
            widget.reject()
            return True

        self._in_settings(look)
        return shown[0]

    def set_thumbnail_size_limit(self, text: str, confirm: bool = True):
        """Type the thumbnail size limit into Settings, such as "0.5", and
        press OK, or Cancel when confirm is unset."""

        def enter(widget) -> bool:
            if not isinstance(widget, SettingsDialog):
                return False
            spin = widget.thumbnail_size_limit_spin
            tabs = widget.tab_widget
            tabs.setCurrentIndex(
                next(
                    i for i in range(tabs.count()) if tabs.widget(i).isAncestorOf(spin)
                )
            )
            spin.setFocus()
            spin.selectAll()
            QTest.keyClicks(spin, text)
            box = widget.button_box
            button = box.button(
                QDialogButtonBox.StandardButton.Ok
                if confirm
                else QDialogButtonBox.StandardButton.Cancel
            )
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            return True

        self._in_settings(enter)

    def _in_settings(self, handle):
        with self._while_modal(handle):
            self.menu("File/Settings...")

    def use_theme(self, theme_id: str):
        """Switch the app's theme, as choosing it in Settings does."""
        assert self.app.theme_service.apply_theme(theme_id)
        self.wait_until_settled()

    def answer_prompts(self, answer: str):
        """Answer every later prompt with save, discard or cancel: the
        unsaved-changes prompt, and the raw metadata view's discard prompt
        (cancel goes back to the view)."""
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
                controller._hash_running
                or controller._safetensor_service.is_saving()
                or controller._thumbnail_runner.is_running()
            )

        waited = 0
        while busy() and waited < timeout_ms:
            QTest.qWait(25)
            waited += 25
        assert not busy(), "the app was still busy after %d ms" % timeout_ms
        QTest.qWait(50)

    def wait_until_settled(self, timeout_ms: int = 2000):
        """Wait until no form section moves and the window's layout is done.

        Done means the sizes of the window, the form's viewport and the form
        stay the same across two passes of the event loop.
        """
        area = self.view.ui.form_scroll_area
        sections = self.view.findChildren(CollapsibleSection)

        def state():
            return (
                any(section.is_animating() for section in sections),
                self.view.size(),
                area.viewport().size(),
                area.widget().size(),
                area.verticalScrollBar().maximum(),
            )

        waited, last = 0, None
        while waited < timeout_ms:
            QTest.qWait(10)
            waited += 10
            now = state()
            if now == last and not now[0]:
                return
            last = now
        raise AssertionError("the window was still changing after %d ms" % timeout_ms)

    def screenshot(self, name: str, area: Optional[QRect] = None) -> Optional[Path]:
        """Save the window, one area of it, or the raw metadata view while it
        shows, as UI_SHOTS/<name>.png when UI_SHOTS is set."""
        folder = os.environ.get("UI_SHOTS")
        if not folder:
            return None
        path = Path(folder) / f"{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = self._raw_metadata_view()
        if raw is not None:
            raw.grab().save(str(path))
        else:
            self.view.grab(area or self.view.rect()).save(str(path))
        return path

    def shutdown(self):
        # Leave without the prompts a scenario may leave pending, or a
        # refused custom-field key that would stop the close
        self._answer = QMessageBox.StandardButton.Discard
        view = self._raw_metadata_view()
        if view is not None:
            view.reject()
        self._custom_fields.clear()
        self.app.model.load_data({})
        self.view.close()
        self.app.shutdown()

    @property
    def _custom_fields(self) -> CustomFieldsList:
        fields: CustomFieldsList = self.view.ui.custom_fields
        return fields

    def _raw_metadata_view(self) -> Optional[RawMetadataDialog]:
        return next(
            (
                view
                for view in self.view.findChildren(RawMetadataDialog)
                if view.isVisible()
            ),
            None,
        )

    @property
    def _raw_view(self) -> RawMetadataDialog:
        view = self._raw_metadata_view()
        assert view is not None, "the raw metadata view is not open"
        return view

    def _custom_row(self, key: str):
        row = self._custom_fields.row_for(key)
        assert row is not None, f"no custom field {key!r} in the list"
        self._scroll_to(row)
        return row

    def _scroll_to(self, widget):
        self.view.ui.form_scroll_area.ensureWidgetVisible(widget)
        self.wait_until_settled()

    def _fully_visible(self, widget) -> bool:
        """Whether the whole widget shows in the form, none of it cut off."""
        viewport = self.view.ui.form_scroll_area.viewport()
        shown = QRect(widget.mapTo(viewport, QPoint(0, 0)), widget.size())
        return bool(widget.isVisible() and viewport.rect().contains(shown))

    def _type(self, widget, text: str):
        """Replace what the widget holds with text, typed key by key."""
        widget.setFocus()
        QTest.keyClick(widget, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(widget, Qt.Key.Key_Delete)
        for number, line in enumerate(text.split("\n")):
            if number:
                QTest.keyClick(widget, Qt.Key.Key_Return)
            QTest.keyClicks(widget, line)
        self.wait_until_settled()

    def _answer_size_offer(self, widget) -> bool:
        if not (isinstance(widget, QMessageBox) and widget.isVisible()):
            return False
        self.prompts.append("thumbnail size: " + widget.text())
        self.thumbnail_when_offered = self.thumbnail
        label = SIZE_OFFER_BUTTONS[self._size_answer]
        button = next(b for b in widget.buttons() if _label_of(b) == label)
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        return True

    @contextmanager
    def _while_modal(self, handle) -> Iterator[None]:
        """While the block runs, hand each modal window that opens to handle
        until it says it dealt with one; a modal window blocks the caller
        until it closes."""
        timer = QTimer()

        def check():
            widget = QApplication.activeModalWidget()
            if widget is not None and handle(widget):
                timer.stop()

        timer.timeout.connect(check)
        timer.start(20)
        try:
            yield
        finally:
            # The timer holds check, which holds the timer and this driver: a
            # loop through Qt that Python cannot see, so it would keep the
            # whole app alive. Disconnecting breaks it.
            timer.stop()
            timer.timeout.disconnect(check)

    def _ask(self) -> QMessageBox.StandardButton:
        self.prompts.append("unsaved changes")
        return self._answer

    def _ask_discard(self, dialog) -> bool:
        self.prompts.append("discard raw edits")
        return self._answer == QMessageBox.StandardButton.Discard


def _label(action: QAction) -> str:
    return action.text().replace("&", "")


def _label_of(button) -> str:
    return str(button.text()).replace("&", "")
