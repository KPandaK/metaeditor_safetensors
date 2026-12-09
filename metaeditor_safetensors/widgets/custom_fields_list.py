"""The custom fields list: one row per custom field, and a row to add one."""

from typing import List, Optional, Sequence, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

# Room for the theme's minimum text box height, padding and border
VALUE_HEIGHT = 80
BUTTON_WIDTH = 72
# How Qt's document ends a paragraph: a line break in the value
PARAGRAPH_SEPARATOR = "\u2029"


def _value_edit(parent: QWidget, object_name: str) -> QTextEdit:
    """A plain-text value box a few lines tall that scrolls for longer values."""
    edit = QTextEdit(parent)
    edit.setObjectName(object_name)
    edit.setAcceptRichText(False)
    edit.setTabChangesFocus(True)
    edit.setFixedHeight(VALUE_HEIGHT)
    return edit


def value_text(edit: QTextEdit | QPlainTextEdit) -> str:
    """The text a value box holds, exactly as typed.

    toPlainText would turn a no-break space into a space and a line
    separator into a line break; the raw text keeps both, and only Qt's
    paragraph break is a line break.
    """
    return edit.document().toRawText().replace(PARAGRAPH_SEPARATOR, "\n")


def _error_label(parent: QWidget, object_name: str) -> QLabel:
    label = QLabel(parent)
    label.setObjectName(object_name)
    label.setProperty("messageType", "error")
    # The message quotes the key typed; never render it as rich text
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setContentsMargins(8, 4, 8, 4)
    label.setVisible(False)
    return label


def _set_error(label: QLabel, message: Optional[str]):
    label.setText(message or "")
    label.setVisible(bool(message))


def _row_layout(parent: QWidget) -> QGridLayout:
    layout = QGridLayout(parent)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setColumnStretch(0, 2)
    layout.setColumnStretch(1, 3)
    return layout


class CustomFieldRow(QWidget):
    """One custom field: its key and value, a Remove button, and a message
    when the key typed is refused."""

    def __init__(self, key: str, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("CustomFieldRow")
        # The key the metadata holds this field under; the key box may show
        # a refused key the user typed instead
        self.key = key

        self.key_edit = QLineEdit(key, self)
        self.key_edit.setObjectName("CustomFieldKey")
        self.value_edit = _value_edit(self, "CustomFieldValue")
        self.remove_button = QPushButton("Remove", self)
        self.remove_button.setObjectName("CustomFieldRemove")
        self.remove_button.setFixedWidth(BUTTON_WIDTH)
        self.error_label = _error_label(self, "CustomFieldError")

        layout = _row_layout(self)
        layout.addWidget(self.key_edit, 0, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.value_edit, 0, 1)
        layout.addWidget(self.remove_button, 0, 2, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.error_label, 1, 0, 1, 3)

    def hold(self, key: str):
        """Show that the metadata now holds this field under key."""
        self.key = key
        self.key_edit.blockSignals(True)
        self.key_edit.setText(key)
        self.key_edit.blockSignals(False)
        _set_error(self.error_label, None)

    def show_value(self, text: str):
        if value_text(self.value_edit) != text:
            self.value_edit.blockSignals(True)
            self.value_edit.setPlainText(text)
            self.value_edit.blockSignals(False)


class CustomFieldsList(QWidget):
    """Lists custom fields and reports what the user does with them.

    It holds no metadata itself: each signal asks for a change, and
    set_fields shows the fields the metadata holds afterwards.
    """

    # typed key, value
    field_added = Signal(str, str)
    # held key, typed key
    key_changed = Signal(str, str)
    # held key, value
    value_changed = Signal(str, str)
    # held key
    field_removed = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("CustomFieldsList")
        self._rows: List[CustomFieldRow] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        header = QWidget(self)
        header_layout = _row_layout(header)
        header_layout.addWidget(QLabel("Key:", header), 0, 0)
        header_layout.addWidget(QLabel("Value:", header), 0, 1)
        spacer = QWidget(header)
        spacer.setFixedWidth(BUTTON_WIDTH)
        header_layout.addWidget(spacer, 0, 2)
        layout.addWidget(header)

        self._rows_layout = QVBoxLayout()
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self._rows_layout)

        # The boxes and button for adding a field
        self.new_field = new_field = QWidget(self)
        new_field.setObjectName("NewCustomField")
        self.new_key_edit = QLineEdit(new_field)
        self.new_key_edit.setObjectName("NewCustomFieldKey")
        self.new_key_edit.setPlaceholderText("New key")
        self.new_value_edit = _value_edit(new_field, "NewCustomFieldValue")
        self.new_value_edit.setPlaceholderText("Value")
        self.add_button = QPushButton("Add", new_field)
        self.add_button.setObjectName("AddCustomField")
        self.add_button.setFixedWidth(BUTTON_WIDTH)
        self.new_error_label = _error_label(new_field, "NewCustomFieldError")

        new_layout = _row_layout(new_field)
        new_layout.addWidget(self.new_key_edit, 0, 0, Qt.AlignmentFlag.AlignTop)
        new_layout.addWidget(self.new_value_edit, 0, 1)
        new_layout.addWidget(self.add_button, 0, 2, Qt.AlignmentFlag.AlignTop)
        new_layout.addWidget(self.new_error_label, 1, 0, 1, 3)
        layout.addWidget(new_field)

        self.add_button.clicked.connect(self._on_add)
        self.new_key_edit.returnPressed.connect(self._on_add)

    # -- what the list shows ------------------------------------------------

    @property
    def rows(self) -> List[CustomFieldRow]:
        return list(self._rows)

    def row_for(self, key: str) -> Optional[CustomFieldRow]:
        return next((row for row in self._rows if row.key == key), None)

    def set_fields(self, fields: Sequence[Tuple[str, str]]):
        """Show these (key, value text) fields, in this order.

        A row whose key is still held keeps its widgets, so focus and a
        refused key the user typed stay. Rows whose keys are gone take the
        new keys in order, so a renamed field stays where it was.
        """
        keys = {key for key, _ in fields}
        by_key = {row.key: row for row in self._rows}
        unmatched = [row for row in self._rows if row.key not in keys]

        rows = []
        for key, text in fields:
            row = by_key.get(key)
            if row is None:
                if unmatched:
                    row = unmatched.pop(0)
                    row.hold(key)
                else:
                    row = self._new_row(key)
            row.show_value(text)
            rows.append(row)

        for row in unmatched:
            self._rows_layout.removeWidget(row)
            row.deleteLater()

        if rows != self._rows:
            for row in rows:
                self._rows_layout.removeWidget(row)
            for row in rows:
                self._rows_layout.addWidget(row)
            self._rows = rows

    def clear(self):
        """Forget every row, and what the user typed for a new field."""
        self.set_fields([])
        self.clear_new_field()

    def clear_new_field(self):
        self.new_key_edit.clear()
        self.new_value_edit.clear()
        _set_error(self.new_error_label, None)

    def typed_keys(self) -> List[Tuple[str, str]]:
        """(held key, typed key) for each row whose key box holds a key the
        metadata does not hold it under: typed and not yet entered, or refused."""
        return [
            (row.key, row.key_edit.text())
            for row in self._rows
            if row.key_edit.text() != row.key
        ]

    def typed_new_field(self) -> Optional[Tuple[str, str]]:
        """The key and value typed for a new field and not yet added, if any."""
        key, value = self.new_key_edit.text(), value_text(self.new_value_edit)
        return (key, value) if key or value else None

    def refused_keys(self) -> List[Tuple[str, str]]:
        """(held key, typed key) for each row showing why its key was refused."""
        return [
            (row.key, row.key_edit.text())
            for row in self._rows
            if row.error_label.text()
        ]

    def show_key(self, key: str):
        """Show the row held as key with that key again, and no message."""
        row = self.row_for(key)
        if row is not None:
            row.hold(key)

    def show_error(self, key: Optional[str], message: Optional[str]):
        """Show why a key was refused, on the row held as key or, for None,
        on the new field; None as message hides it."""
        if key is None:
            _set_error(self.new_error_label, message)
            return
        row = self.row_for(key)
        if row is not None:
            _set_error(row.error_label, message)

    # -- what the user does -------------------------------------------------

    def _new_row(self, key: str) -> CustomFieldRow:
        row = CustomFieldRow(key, self)
        row.key_edit.editingFinished.connect(lambda: self._on_key_edited(row))
        row.value_edit.textChanged.connect(
            lambda: self.value_changed.emit(row.key, value_text(row.value_edit))
        )
        row.remove_button.clicked.connect(lambda: self.field_removed.emit(row.key))
        return row

    def _on_key_edited(self, row: CustomFieldRow):
        typed = row.key_edit.text()
        if typed == row.key:
            # Back to the key it is held under: nothing to change
            _set_error(row.error_label, None)
            return
        self.key_changed.emit(row.key, typed)

    def _on_add(self):
        self.field_added.emit(self.new_key_edit.text(), value_text(self.new_value_edit))
