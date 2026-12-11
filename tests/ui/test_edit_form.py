"""Editing the form's text boxes, driven through its widgets."""

import pytest

from ..model_files import read_metadata, write_model_file
from ..test_widget_exact_text import drag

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
    return open_with(ui, tmp_path, f"first{character}second", f"use{character}this")


def open_with(ui, tmp_path, description, usage_hint):
    metadata = {
        "modelspec.title": "Text Boxes",
        "modelspec.description": description,
        "modelspec.usage_hint": usage_hint,
    }
    path = write_model_file(tmp_path / "boxes.safetensors", metadata)
    ui.open(path)
    return path, metadata


def saved_boxes(ui, path):
    ui.press("Ctrl+S")
    saved = read_metadata(path)
    return [saved[key] for key in BOXES.values()]


@pytest.mark.parametrize("character", CHARACTERS.values(), ids=CHARACTERS.keys())
def test_typing_in_a_text_box_keeps_the_characters_not_touched(ui, tmp_path, character):
    """verifies: FLOW-EDIT-FORM-R01, verifies: FLOW-EDIT-FORM-R08"""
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

    for name in BOXES:
        ui.paste_into(
            name,
            "cell bold",
            "<table><tr><td>cell</td></tr></table><p><b>bold</b></p>",
        )
    ui.press("Ctrl+S")

    saved = read_metadata(path)
    for key in BOXES.values():
        assert saved[key] == metadata[key] + "cell bold"


def test_a_line_break_typed_in_a_text_box_is_a_line_feed(ui, tmp_path):
    """verifies: FLOW-EDIT-FORM-R10"""
    path, _ = open_with(ui, tmp_path, "one\r\ntwo", "use\r\nthis")

    for name in BOXES:
        ui.type_into(name, "", replace=False)
        ui.press_in(name, "Return")
        ui.type_into(name, "end", replace=False)

    assert saved_boxes(ui, path) == ["one\r\ntwo\nend", "use\r\nthis\nend"]


def test_a_line_break_typed_after_a_kept_return_stays_a_break_of_its_own(ui, tmp_path):
    """verifies: FLOW-EDIT-FORM-R09, verifies: FLOW-EDIT-FORM-R10"""
    path, _ = open_with(ui, tmp_path, "one\r", "use\r")

    for name in BOXES:
        ui.type_into(name, "", replace=False)
        ui.press_in(name, "Return")

    # A line feed after the kept return would make the two one break
    assert saved_boxes(ui, path) == ["one\r\r", "use\r\r"]


def test_deleting_text_between_two_kept_breaks_keeps_both(ui, tmp_path):
    """verifies: FLOW-EDIT-FORM-R09"""
    path, _ = open_with(ui, tmp_path, "one\rX\ntwo", "use\rX\nthis")

    for name in BOXES:
        ui.type_into(name, "", replace=False)
        # From the end, back over the last line and its break, to after X
        ui.press_in(name, "Home")
        ui.press_in(name, "Left")
        ui.press_in(name, "Backspace")

    # The kept return and line feed now meet, yet the box shows two breaks
    assert saved_boxes(ui, path) == ["one\r\n\ntwo", "use\r\n\nthis"]


def test_dragging_a_line_and_undoing_keep_every_break(ui, tmp_path):
    """verifies: FLOW-EDIT-FORM-R08, verifies: FLOW-EDIT-FORM-R09"""
    path, metadata = open_with(ui, tmp_path, "one\r\ntwo\r\n", "use\r\nthis\r\n")

    # The first line and its break, dropped after the second line
    for name, end in (("description", 8), ("usage hint", 9)):
        drag(ui.field(name), 0, 4, end)
    assert saved_boxes(ui, path) == ["two\r\none\r\n", "this\r\nuse\r\n"]

    for name in BOXES:
        ui.press_in(name, "Ctrl+Z")
    assert saved_boxes(ui, path) == [metadata[key] for key in BOXES.values()]
