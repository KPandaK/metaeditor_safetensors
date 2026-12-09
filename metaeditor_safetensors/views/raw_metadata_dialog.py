"""The raw metadata view: all of the metadata as one JSON object, as text."""

from typing import Callable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)


class RawMetadataDialog(QDialog):
    """Shows the text it is given and reports Apply; the controller decides
    whether to accept it. Closing asks the close guard first."""

    # the text as the user left it
    apply_requested = Signal(str)

    def __init__(self, text: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("RawMetadataDialog")
        self.setWindowTitle("Raw Metadata")
        self.resize(760, 560)
        self._shown = text
        self._close_guard: Optional[Callable[[], bool]] = None

        # Plain text: a thumbnail's data URI alone runs to hundreds of KB
        self.editor = QPlainTextEdit(self)
        self.editor.setObjectName("RawMetadataText")
        self.editor.setPlainText(text)

        self.error_label = QLabel(self)
        self.error_label.setObjectName("RawMetadataError")
        self.error_label.setProperty("messageType", "error")
        # The message quotes keys the user typed; never render it as rich text
        self.error_label.setTextFormat(Qt.TextFormat.PlainText)
        self.error_label.setWordWrap(True)
        self.error_label.setContentsMargins(8, 4, 8, 4)
        self.error_label.setVisible(False)

        buttons = QDialogButtonBox(self)
        self.apply_button = buttons.addButton(
            "Apply", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.cancel_button = buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        # Return types a line break in the text; only a click applies
        self.apply_button.setAutoDefault(False)
        self.apply_button.clicked.connect(
            lambda: self.apply_requested.emit(self.text())
        )
        self.cancel_button.clicked.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.editor)
        layout.addWidget(self.error_label)
        layout.addWidget(buttons)

    def set_close_guard(self, guard: Callable[[], bool]):
        self._close_guard = guard

    def is_edited(self) -> bool:
        """Whether the text differs from what the view showed when it opened."""
        return self.text() != self._shown

    def text(self) -> str:
        """The text exactly as it stands, unlike toPlainText, which turns
        no-break spaces into spaces and line separators into line breaks."""
        raw = str(self.editor.document().toRawText())
        # Qt ends each line with a paragraph separator
        return raw.replace("\u2029", "\n")

    def show_error(self, message: str):
        self.error_label.setText(message)
        self.error_label.setVisible(True)

    def reject(self):
        # Cancel, Escape and the window's close button all come here
        if self._close_guard is not None and not self._close_guard():
            return
        super().reject()
