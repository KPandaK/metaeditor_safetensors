"""Opening a model file: by a drop, File > Open and the recent files, and
what the window shows when that fails, a save runs or the hash check fails."""

import struct
from pathlib import Path

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QFileDialog

from metaeditor_safetensors.services.safetensors_service import SafetensorsService
from metaeditor_safetensors.services.utility import image_to_data_uri

from ..model_files import write_model_file
from .driver import FIELDS

FULL = {
    "modelspec.sai_model_spec": "1.0.1",
    "modelspec.architecture": "stable-diffusion-xl-v1-base",
    "modelspec.implementation": "sgm",
    "modelspec.title": "Full Model",
    "modelspec.description": "Every field filled",
    "modelspec.tags": "a, b",
    "modelspec.author": "Tester",
    "modelspec.date": "2026-01-02T03:04:05",
    "modelspec.merged_from": "base",
    "modelspec.usage_hint": "Use it",
    "modelspec.license": "MIT",
    "modelspec.hash_sha256": "0x" + "0" * 64,
    "my.custom": "kept",
}


def model(tmp_path: Path, name: str, title: str) -> Path:
    return write_model_file(tmp_path / name, {"modelspec.title": title})


def open_with_dialog(ui, monkeypatch, path: Path):
    """File > Open, picking the file at path in the dialog, which gives
    paths with forward slashes."""
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *args, **kwargs: (path.as_posix(), "")
    )
    ui.menu("File/Open...")


def hold_save(ui, monkeypatch) -> dict:
    """Save the open file with a change, the save left running until the
    test calls the success callback it holds."""
    running: dict = {}

    def held(service, **kwargs):
        running.update(kwargs)
        return True

    monkeypatch.setattr(SafetensorsService, "write_metadata_async", held)
    ui.type_into("title", "Saving")
    ui.press("Ctrl+S")
    assert running, "the save did not start"
    return running


def window(ui) -> dict:
    """What the window shows of the open file, and whether it can be edited."""
    return {
        "title": ui.title,
        "fields": {
            name: (ui.text_of(name), ui.field(name).isEnabled()) for name in FIELDS
        },
        "custom fields": ui.custom_fields,
        "custom fields enabled": ui.view.ui.custom_fields.isEnabled(),
        "thumbnail": ui.thumbnail_shown,
        "thumbnail buttons enabled": ui.view.ui.set_thumbnail_btn.isEnabled(),
        "raw metadata enabled": ui.view.raw_metadata_action.isEnabled(),
        "hash offer": ui.hash_offer_shown,
        "compliance": (ui.compliance, ui.compliance_details),
        "non-string notice": ui.non_string_notice,
    }


def test_a_dropped_model_file_opens(ui, tmp_path):
    """verifies: FLOW-OPEN-FILE-R03"""
    first = model(tmp_path, "first.safetensors", "First")
    assert ui.drop(first)
    ui.wait_until_idle()
    assert ui.text_of("title") == "First"
    assert ui.field("title").isEnabled()


@pytest.mark.parametrize("field", FIELDS)
def test_a_model_file_dropped_on_a_form_field_opens(ui, tmp_path, field):
    """verifies: FLOW-OPEN-FILE-R03"""
    ui.open(model(tmp_path, "first.safetensors", "First"))
    second = model(tmp_path, "second.safetensors", "Second")

    # The field takes text dropped on it, but a model file is opened
    assert ui.drop(second, onto=field)
    ui.wait_until_idle()

    assert ui.title == "second.safetensors"
    assert ui.text_of("title") == "Second"
    assert not ui.has_unsaved_changes


@pytest.mark.parametrize(
    "name, onto",
    [
        (name, None)
        for name in ["notes.txt", "model.safetensors.bak", "model.ckpt", "safetensors"]
    ]
    # A text field takes text dropped on it, but not another file
    + [("notes.txt", field) for field in FIELDS],
)
def test_a_dropped_file_of_another_name_is_not_accepted(ui, tmp_path, name, onto):
    """verifies: FLOW-OPEN-FILE-R11"""
    opened = model(tmp_path, "open.safetensors", "Open")
    ui.open(opened)
    before = (window(ui), ui.status_message, ui.recent_files)

    # A model file under another name, so it would open if accepted
    other = model(tmp_path, name, "Other")
    assert not ui.drop(other, onto=onto)
    ui.wait_until_idle()

    assert (window(ui), ui.status_message, ui.recent_files) == before


def test_an_opened_file_goes_first_in_the_recent_files(ui, tmp_path, monkeypatch):
    """verifies: FLOW-OPEN-FILE-R04"""
    first = model(tmp_path, "first.safetensors", "First")
    second = model(tmp_path, "second.safetensors", "Second")
    third = model(tmp_path, "third.safetensors", "Third")

    ui.open(first)
    assert ui.recent_files == [first]
    open_with_dialog(ui, monkeypatch, second)
    assert ui.recent_files == [second, first]
    ui.menu("File/Open Recent/first.safetensors")
    assert ui.text_of("title") == "First"
    assert ui.recent_files == [first, second]
    ui.open(third)
    assert ui.recent_files == [third, first, second]


def test_a_recent_file_that_no_longer_exists_is_removed(ui, tmp_path):
    """verifies: FLOW-OPEN-FILE-R05"""
    gone = model(tmp_path, "gone.safetensors", "Gone")
    kept = model(tmp_path, "kept.safetensors", "Kept")
    ui.open(gone)
    ui.open(kept)
    ui.answer_prompts("discard")
    ui.type_into("title", "Kept, edited")
    before = window(ui)
    gone.unlink()

    ui.menu("File/Open Recent/gone.safetensors")

    assert "no longer exists" in ui.status_message
    assert "gone.safetensors" in ui.status_message
    assert ui.recent_files == [kept]
    assert ui.prompts == []
    assert window(ui) == before
    assert ui.title == "kept.safetensors *"
    assert ui.text_of("title") == "Kept, edited"


BAD_FILES = {
    "too short": b"\x10\x00\x00",
    "header cut off": struct.pack("<Q", 1000) + b'{"__metadata__": {}}',
    "header not JSON": struct.pack("<Q", 16) + b"this is not JSON",
}


@pytest.mark.parametrize("bad", BAD_FILES)
def test_a_file_that_cannot_be_read_leaves_no_file_open(ui, tmp_path, bad):
    """verifies: FLOW-OPEN-FILE-R06"""
    at_start = window(ui)
    thumbnail = QImage(40, 40, QImage.Format.Format_RGB32)
    thumbnail.fill(0x3366CC)
    full = write_model_file(
        tmp_path / "full.safetensors",
        {**FULL, "modelspec.thumbnail": image_to_data_uri(thumbnail)},
    )
    ui.open(full)
    assert ui.thumbnail_shown is not None
    assert ui.custom_fields == [("my.custom", "kept")]
    assert ui.hash_offer_shown
    assert ui.compliance == "Status: Partially Compliant"

    broken = tmp_path / "broken.safetensors"
    broken.write_bytes(BAD_FILES[bad])
    ui.open(broken)

    assert ui.status_message.startswith("Error loading file")
    assert window(ui) == at_start
    ui.press("Ctrl+S")
    assert ui.status_message == "Please open a file first."


@pytest.mark.parametrize("way", ["drop", "open recent", "file open"])
def test_no_file_opens_while_a_save_runs(ui, tmp_path, monkeypatch, way):
    """verifies: FLOW-OPEN-FILE-R07"""
    other = model(tmp_path, "other.safetensors", "Other")
    saved = model(tmp_path, "saved.safetensors", "Saved")
    ui.open(other)
    ui.open(saved)
    # Were the open to go ahead, it would discard the edit unasked
    ui.answer_prompts("discard")
    running = hold_save(ui, monkeypatch)
    during_save = window(ui)

    if way == "drop":
        ui.open(other)
    elif way == "open recent":
        ui.menu("File/Open Recent/other.safetensors")
    else:
        open_with_dialog(ui, monkeypatch, other)

    assert ui.status_message == "Please wait for the save to finish."
    assert window(ui) == during_save
    assert ui.text_of("title") == "Saving"
    assert ui.recent_files == [saved, other]
    assert ui.prompts == []

    # Once the save ends, the same file opens
    running["success_callback"](running["filepath"])
    ui.open(other)
    assert ui.text_of("title") == "Other"


def test_a_failed_hash_check_says_so_and_keeps_the_file_open(ui, tmp_path, monkeypatch):
    """verifies: FLOW-OPEN-FILE-R08"""

    def unreadable(service, filepath, **kwargs):
        raise OSError("The device is not ready")

    monkeypatch.setattr(SafetensorsService, "calculate_hash", unreadable)
    ui.open(model(tmp_path, "model.safetensors", "Model"))

    assert ui.status_message == "Could not check the hash: The device is not ready"
    assert ui.title == "model.safetensors"
    assert ui.text_of("title") == "Model"
    assert all(ui.field(name).isEnabled() for name in FIELDS if name != "model type")
    ui.type_into("author", "Me")
    assert ui.text_of("author") == "Me"
    assert ui.has_unsaved_changes


def test_the_window_title_is_the_open_file_name(ui, tmp_path):
    """verifies: FLOW-OPEN-FILE-R09"""
    folder = tmp_path / "models"
    folder.mkdir()
    ui.open(model(folder, "first.safetensors", "First"))
    assert ui.title == "first.safetensors"
    ui.open(model(folder, "second.safetensors", "Second"))
    assert ui.title == "second.safetensors"
