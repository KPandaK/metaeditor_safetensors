from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QScrollArea


class VerticalScrollArea(QScrollArea):
    """A scroll area that scrolls up and down only.

    It asks for its content's minimum width, plus room for the scroll bar, so
    the window never gets narrow enough to cut the content off at the side.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        content = self.widget()
        if content is None:
            return hint
        frame = 2 * self.frameWidth()
        bar = self.verticalScrollBar().sizeHint().width()
        width = content.minimumSizeHint().width() + bar + frame
        return QSize(max(hint.width(), width), hint.height())
