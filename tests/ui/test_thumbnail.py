"""Setting, viewing and clearing the thumbnail, driven through the window."""

from pathlib import Path

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from metaeditor_safetensors.services.utility import data_uri_to_pixmap

from ..model_files import write_model_file

MODEL = {"modelspec.title": "Thumbnail Model"}


def write_image(path: Path, width: int, height: int) -> Path:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(0x3366CC)
    assert image.save(str(path))
    return path


def held_size(ui):
    pixmap = data_uri_to_pixmap(ui.thumbnail)
    assert pixmap is not None
    return pixmap.width(), pixmap.height()


def open_model(ui, tmp_path):
    ui.open(write_model_file(tmp_path / "model.safetensors", MODEL))


def test_set_holds_the_image_as_webp_and_shows_it(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R01"""
    open_model(ui, tmp_path)
    picture = write_image(tmp_path / "picture.png", 120, 80)

    ui.set_thumbnail(picture)
    ui.screenshot("thumbnail-set")

    assert ui.thumbnail.startswith("data:image/webp;base64,")
    assert held_size(ui) == (120, 80)
    assert ui.thumbnail_shown is not None
    assert (ui.thumbnail_shown.width(), ui.thumbnail_shown.height()) == (120, 80)
    assert ui.has_unsaved_changes
    assert ui.status_message == "Thumbnail set."


def test_an_unreadable_image_keeps_the_thumbnail(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R02"""
    open_model(ui, tmp_path)
    ui.set_thumbnail(write_image(tmp_path / "picture.png", 40, 40))
    before = ui.thumbnail
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"this is not an image")

    ui.set_thumbnail(broken)

    assert ui.status_message.startswith("Could not set the thumbnail")
    assert ui.thumbnail == before


def test_cancelling_the_file_dialog_keeps_the_thumbnail(ui, tmp_path):
    """The brief's variation: cancelling the file dialog changes nothing."""
    open_model(ui, tmp_path)

    ui.set_thumbnail(None)

    assert ui.thumbnail is None
    assert not ui.has_unsaved_changes


def test_view_shows_the_thumbnail_at_its_own_size(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R08"""
    open_model(ui, tmp_path)
    ui.set_thumbnail(write_image(tmp_path / "picture.png", 200, 150))

    shown = ui.view_thumbnail()

    assert shown is not None
    assert (shown.width(), shown.height()) == (200, 150)


def test_view_scales_a_thumbnail_down_only_to_fit_the_screen(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R08"""
    screen = QApplication.primaryScreen().availableGeometry()
    width, height = screen.width() * 3, screen.height() * 2
    open_model(ui, tmp_path)
    ui.set_thumbnail(write_image(tmp_path / "picture.png", width, height))

    shown = ui.view_thumbnail()

    assert shown is not None
    assert shown.width() <= screen.width() and shown.height() <= screen.height()
    # Scaled with its proportions kept, by the factor the taller ratio needs
    assert abs(shown.width() / shown.height() - width / height) < 0.01


def test_clear_holds_no_thumbnail(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R09"""
    open_model(ui, tmp_path)
    ui.set_thumbnail(write_image(tmp_path / "picture.png", 64, 64))

    ui.clear_thumbnail()

    assert "modelspec.thumbnail" not in ui.app.model.get_all_data()
    assert ui.thumbnail_shown is None
    assert ui.status_message == "Thumbnail cleared."


def test_view_without_a_thumbnail_says_there_is_none(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R10"""
    open_model(ui, tmp_path)

    assert ui.view_thumbnail() is None
    assert ui.status_message == "No thumbnail to view."
