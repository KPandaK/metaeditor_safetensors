"""Check a packaged build the way a model creator uses it.

Opens a model file through the window, edits the title, saves, and checks what
reached the disk. `metaeditor.spec` builds it beside the shipped app from the
same libraries and data files, and `build.py` runs it; it never ships.
"""

import sys
import tempfile
from pathlib import Path
from typing import List

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from metaeditor_safetensors.app import get_app_version
from metaeditor_safetensors.services.utility import (
    data_uri_to_pixmap,
    filepath_to_data_uri,
    get_package_root,
)
from tests.model_files import (
    TENSOR_DATA,
    read_metadata,
    read_tensor_data,
    write_model_file,
)
from tests.ui.driver import UiDriver

BEFORE = {"modelspec.title": "Before", "my.custom": "keep me"}


def main() -> int:
    qt_app = QApplication(sys.argv)
    failures: List[str] = []

    def check(ok: bool, what: str) -> None:
        sys.stdout.write(("ok    " if ok else "FAIL  ") + what + "\n")
        if not ok:
            failures.append(what)

    app_version = get_app_version()
    # "0.0.0" is the placeholder in pyproject.toml: the versioning plugin did not run.
    check(
        app_version not in ("dev", "0.0.0"),
        f"the version is read from the packaged build: {app_version}",
    )
    check((get_package_root() / "models.yaml").is_file(), "models.yaml is bundled")

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        ui = UiDriver(qt_app, folder / "config")
        try:
            for theme in ("dark-modern", "light-modern"):
                check(ui.app.theme_service.has_theme(theme), f"theme {theme} loads")

            path = write_model_file(folder / "model.safetensors", BEFORE)
            ui.open(path)
            check(ui.text_of("title") == "Before", "opening shows the title")

            ui.type_into("title", "After")
            ui.press("Ctrl+S")
            check(not ui.has_unsaved_changes, "saving clears the unsaved changes")
            check(
                read_metadata(path) == {**BEFORE, "modelspec.title": "After"},
                "saving writes the new title and keeps the rest",
            )
            check(read_tensor_data(path) == TENSOR_DATA, "tensor data is unchanged")

            # A thumbnail goes through Qt's image plugins (JPEG in, WebP out),
            # which the spec's module check cannot see.
            picture = folder / "thumbnail.jpg"
            image = QImage(64, 64, QImage.Format.Format_RGB32)
            image.fill(0x3366CC)
            check(image.save(str(picture)), "a JPEG can be written")
            thumbnail = filepath_to_data_uri(str(picture))
            shown = data_uri_to_pixmap(thumbnail)
            check(
                thumbnail.startswith("data:image/webp;base64,")
                and shown is not None
                and not shown.isNull(),
                "a JPEG becomes a WebP thumbnail and shows again",
            )
        finally:
            ui.shutdown()

    sys.stdout.write("smoke passed\n" if not failures else "smoke FAILED\n")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
