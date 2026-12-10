"""Setting, viewing and clearing the thumbnail, driven through the window."""

import re
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from metaeditor_safetensors.services.utility import (
    data_uri_to_pixmap,
    image_to_data_uri,
    read_image,
    scaled_to_longer_side,
)
from metaeditor_safetensors.services.widget_binding_service import (
    WidgetBindingService,
)

from ..model_files import write_model_file
from .driver import UiDriver

MODEL = {"modelspec.title": "Thumbnail Model"}


def write_image(path: Path, width: int, height: int) -> Path:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(0x3366CC)
    assert image.save(str(path))
    return path


def write_noise(path: Path, width: int, height: int) -> Path:
    """An image that compresses poorly, so its stored size is large: about
    4 bytes of stored size for each pixel."""
    pixels = np.random.default_rng(7).integers(0, 256, (height, width, 4), np.uint8)
    image = QImage(
        pixels.tobytes(), width, height, width * 4, QImage.Format.Format_RGB32
    )
    assert image.copy().save(str(path))
    return path


def stored_size(path: Path) -> int:
    return len(image_to_data_uri(read_image(str(path))))


def size_offers(ui):
    return [p for p in ui.prompts if p.startswith("thumbnail size: ")]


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


# -- the size limit ---------------------------------------------------------


def test_the_limit_is_2_mb_until_changed(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R11"""
    open_model(ui, tmp_path)
    small = write_noise(tmp_path / "small.png", 600, 400)
    large = write_noise(tmp_path / "large.png", 1300, 1000)
    assert stored_size(small) < 2_000_000 < stored_size(large)

    assert ui.thumbnail_size_limit_setting == 2.0
    ui.set_thumbnail(small)
    assert size_offers(ui) == []
    ui.set_thumbnail(large)
    assert len(size_offers(ui)) == 1
    assert "limit of 2.0 MB" in size_offers(ui)[0]


def test_a_limit_set_in_settings_applies_to_the_next_image(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R12"""
    open_model(ui, tmp_path)
    picture = write_noise(tmp_path / "picture.png", 400, 300)
    assert 300_000 < stored_size(picture) < 2_000_000

    ui.set_thumbnail_size_limit("0.3", confirm=False)
    assert ui.thumbnail_size_limit_setting == 2.0
    ui.set_thumbnail_size_limit("0.3")
    assert ui.thumbnail_size_limit_setting == 0.3
    ui.screenshot("thumbnail-size-limit-set")

    ui.set_thumbnail(picture)
    assert len(size_offers(ui)) == 1
    assert "limit of 0.3 MB" in size_offers(ui)[0]


def test_the_limit_starts_at_its_smallest_and_moves_in_tenths(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R12"""
    ui.set_thumbnail_size_limit("0.1")
    assert ui.thumbnail_size_limit_setting == 0.1
    ui.set_thumbnail_size_limit("12.7")
    assert ui.thumbnail_size_limit_setting == 12.7
    # Below the smallest limit is not taken; the limit stays as it was
    ui.set_thumbnail_size_limit("0.0")
    assert ui.thumbnail_size_limit_setting == 12.7


def test_the_limit_is_kept_between_runs(ui, qapp, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R13"""
    ui.set_thumbnail_size_limit("0.3")
    ui.shutdown()
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]

    again = UiDriver(qapp, tmp_path / "config")
    try:
        assert again.thumbnail_size_limit_setting == 0.3
        open_model(again, tmp_path)
        again.set_thumbnail(write_noise(tmp_path / "picture.png", 400, 300))
        assert "limit of 0.3 MB" in size_offers(again)[0]
    finally:
        again.shutdown()
        WidgetBindingService.cache_clear()  # type: ignore[attr-defined]


def test_an_image_over_the_limit_is_offered_before_anything_is_held(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R14"""
    open_model(ui, tmp_path)
    ui.set_thumbnail_size_limit("0.1")
    picture = write_noise(tmp_path / "picture.png", 400, 300)
    size = stored_size(picture)

    ui.answer_size_offers("keep")
    ui.set_thumbnail(picture)

    (offer,) = size_offers(ui)
    stated = re.search(r"would add ([\d.]+) MB", offer)
    assert stated is not None
    assert abs(float(stated.group(1)) - size / 1e6) < 0.05
    assert "above the thumbnail size limit of 0.1 MB" in offer
    assert ui.thumbnail_when_offered is None


def test_downscale_shrinks_only_as_far_as_the_limit_needs(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R15"""
    open_model(ui, tmp_path)
    ui.set_thumbnail_size_limit("0.1")
    picture = write_noise(tmp_path / "picture.png", 400, 300)

    ui.answer_size_offers("downscale")
    ui.set_thumbnail(picture)
    ui.screenshot("thumbnail-downscaled")

    assert len(size_offers(ui)) == 1
    width, height = held_size(ui)
    assert len(ui.thumbnail) <= 100_000
    # Proportions kept, to the nearest whole pixel
    assert abs(height - width * 300 / 400) <= 1
    # A tenth larger would not fit
    original = read_image(str(picture))
    bigger = min(400, int(width / 0.9) + 1)
    assert len(image_to_data_uri(scaled_to_longer_side(original, bigger))) > 100_000
    assert ui.has_unsaved_changes
    assert ui.status_message == "Thumbnail set."


def test_keep_holds_the_image_at_its_own_size(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R05"""
    open_model(ui, tmp_path)
    ui.set_thumbnail_size_limit("0.1")
    picture = write_noise(tmp_path / "picture.png", 400, 300)

    ui.answer_size_offers("keep")
    ui.set_thumbnail(picture)

    assert len(size_offers(ui)) == 1
    assert held_size(ui) == (400, 300)
    assert len(ui.thumbnail) > 100_000
    assert ui.has_unsaved_changes
    assert ui.status_message == "Thumbnail set."


def test_cancelling_the_offer_keeps_the_thumbnail(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R06"""
    open_model(ui, tmp_path)
    ui.set_thumbnail_size_limit("0.1")
    big = write_noise(tmp_path / "picture.png", 400, 300)

    ui.answer_size_offers("cancel")
    ui.set_thumbnail(big)
    assert len(size_offers(ui)) == 1
    assert ui.thumbnail is None
    assert not ui.has_unsaved_changes

    ui.set_thumbnail(write_image(tmp_path / "small.png", 40, 40))
    before = ui.thumbnail
    ui.set_thumbnail(big)
    assert len(size_offers(ui)) == 2
    assert ui.thumbnail == before


def test_an_image_within_the_limit_is_set_without_asking(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R16"""
    open_model(ui, tmp_path)
    ui.set_thumbnail_size_limit("0.1")
    picture = write_noise(tmp_path / "picture.png", 150, 120)
    assert stored_size(picture) <= 100_000

    ui.set_thumbnail(picture)

    assert size_offers(ui) == []
    assert held_size(ui) == (150, 120)


def test_a_thumbnail_in_the_file_over_the_limit_is_kept_as_it_is(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R19"""
    ui.set_thumbnail_size_limit("0.1")
    held = image_to_data_uri(
        read_image(str(write_noise(tmp_path / "big.png", 400, 300)))
    )
    assert len(held) > 100_000
    path = write_model_file(
        tmp_path / "model.safetensors", {**MODEL, "modelspec.thumbnail": held}
    )

    ui.open(path)

    assert size_offers(ui) == []
    assert ui.thumbnail == held
    assert ui.thumbnail_shown is not None
    assert not ui.has_unsaved_changes


def test_changing_the_limit_keeps_the_thumbnail_held(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R20"""
    open_model(ui, tmp_path)
    picture = write_noise(tmp_path / "picture.png", 400, 300)
    assert 100_000 < stored_size(picture) < 2_000_000
    ui.set_thumbnail(picture)
    held = ui.thumbnail

    ui.set_thumbnail_size_limit("0.1")

    assert size_offers(ui) == []
    assert ui.thumbnail == held
    assert held_size(ui) == (400, 300)
