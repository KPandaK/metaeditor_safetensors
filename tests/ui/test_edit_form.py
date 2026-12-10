"""Editing the form's text boxes, driven through its widgets."""

import pytest
from PySide6.QtCore import QMimeData
from PySide6.QtWidgets import QApplication

from ..model_files import read_metadata, write_model_file

# Characters a Qt text box does not show as they are: each must stay as
# the file holds it while the user edits elsewhere in the box
CHARACTERS = {
    "no-break space": "\u00a0",
    "line separator": "\u2028",
    "paragraph separator": "\u2029",
    "carriage return and line feed": "\r\n",
    "carriage return": "\r",
    "U+FDD0": "\ufdd0",
    "U+FDD1": "\ufdd1",
}

BOXES = {
    "description": "modelspec.description",
    "usage hint": "modelspec.usage_hint",
}


def open_file(ui, tmp_path, character):
    metadata = {
        "modelspec.title": "Text Boxes",
        "modelspec.description": f"first{character}second",
        "modelspec.usage_hint": f"use{character}this",
    }
    path = write_model_file(tmp_path / "boxes.safetensors", metadata)
    ui.open(path)
    return path, metadata


@pytest.mark.parametrize("character", CHARACTERS.values(), ids=CHARACTERS.keys())
def test_typing_in_a_text_box_keeps_the_characters_not_touched(ui, tmp_path, character):
    """verifies: FLOW-EDIT-FORM-R01"""
    path, metadata = open_file(ui, tmp_path, character)

    for name in BOXES:
        # Two characters: the second shows whether the box keeps its cursor
        ui.type_into(name, "!?", replace=False)
    ui.press("Ctrl+S")

    saved = read_metadata(path)
    for key in BOXES.values():
        assert saved[key] == metadata[key] + "!?"


@pytest.mark.parametrize("character", CHARACTERS.values(), ids=CHARACTERS.keys())
def test_typing_a_text_box_back_leaves_no_unsaved_changes(ui, tmp_path, character):
    """verifies: FLOW-EDIT-FORM-R07"""
    open_file(ui, tmp_path, character)

    for name in BOXES:
        ui.type_into(name, "!", replace=False)
        assert ui.has_unsaved_changes
        ui.press_in(name, "Backspace")
    assert not ui.has_unsaved_changes


def test_pasting_formatted_text_holds_only_its_text(ui, tmp_path):
    """verifies: FLOW-EDIT-FORM-R01"""
    path, metadata = open_file(ui, tmp_path, " ")
    pasted = QMimeData()
    pasted.setHtml("<table><tr><td>cell</td></tr></table><p><b>bold</b></p>")
    pasted.setText("cell bold")
    QApplication.clipboard().setMimeData(pasted)

    for name in BOXES:
        ui.type_into(name, "", replace=False)
        ui.press_in(name, "Ctrl+V")
    ui.press("Ctrl+S")

    saved = read_metadata(path)
    for key in BOXES.values():
        assert saved[key] == metadata[key] + "cell bold"
