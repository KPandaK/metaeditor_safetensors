import logging
from importlib.metadata import PackageNotFoundError, version

from PySide6.QtCore import QEvent, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPalette
from PySide6.QtWidgets import QApplication, QDialog

from ..layouts.about_ui_layout import Ui_AboutDialog
from ..widgets.clickable_image import ThemeMode

logger = logging.getLogger(__name__)


def get_app_version():
    try:
        return version("metaeditor_safetensors")
    except PackageNotFoundError:
        return "dev"


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Each opening makes a new dialog; none should linger under the window
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        self.ui = Ui_AboutDialog()
        self.ui.setup_ui(self)

        self.setWindowTitle("About")
        self.setFixedSize(690, 425)

        # Set version from package metadata
        app_version = get_app_version()
        self.ui.about_version.setText(f"v{app_version}")

        self._setup_clickable_images()

        self.ui.copy_version_btn.clicked.connect(self._copy_version_to_clipboard)

    def _setup_clickable_images(self):
        # Signals, not handlers assigned onto the images: a handler that
        # refers back to this dialog would hold it in a reference cycle, which
        # Python frees whenever its collector runs, possibly on a worker thread
        self.ui.github_link.clicked.connect(self._open_github_link)
        self.ui.kofi_link.clicked.connect(self._open_kofi_link)

        self._update_link_buttons()

    def changeEvent(self, event):
        super().changeEvent(event)
        # The palette changes both when the app applies a theme stylesheet and
        # when the OS switches light/dark, so follow it rather than the theme.
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange):
            self._update_link_buttons()

    def _update_link_buttons(self):
        background = self.palette().color(QPalette.ColorRole.Window)
        if background.lightness() < 128:
            self.ui.github_link.setMode(ThemeMode.DARK)
        else:
            self.ui.github_link.setMode(ThemeMode.LIGHT)

    def _open_github_link(self):
        QDesktopServices.openUrl(
            QUrl("https://github.com/KPandaK/metaeditor_safetensors")
        )

    def _open_kofi_link(self):
        QDesktopServices.openUrl(QUrl("https://ko-fi.com/kpandak"))

    def _copy_version_to_clipboard(self):
        clipboard = QApplication.clipboard()
        app_version = get_app_version()
        version_text = f"v{app_version}"
        clipboard.setText(version_text)
