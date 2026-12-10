"""The exact-text helper: a value shown in a text box keeps every character
the user did not touch (FLOW-CUSTOM-FIELDS-R03)."""

import random

import pytest
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit

from metaeditor_safetensors.widgets.exact_text import (
    ExactText,
    shown,
    splice,
    value_text,
)

# Characters, or pairs, and what a text box shows for each (a list: Ruff
# takes two lone surrogates for the same dict key)
SPECIAL = [
    ("\r\n", "\n"),
    ("\r", "\n"),
    ("\n", "\n"),
    (" ", "\n"),
    ("﷐", "\n"),
    ("﷑", "\n"),
    (" ", " "),
    ("😀", "\U0001f600"),
    ("\ud800", ""),
    ("\udc00", ""),
]


def edit(value: str, after: str) -> str:
    return splice(value, shown(value), after)


def box_with(qtbot, box, value: str):
    widget = box()
    qtbot.addWidget(widget)
    text = ExactText(widget)
    text.show(value)
    return widget, text


@pytest.mark.parametrize("box", [QTextEdit, QPlainTextEdit])
@pytest.mark.parametrize(("special", "shows"), SPECIAL)
def test_shown_is_what_the_box_shows(qtbot, box, special, shows):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget = box()
    qtbot.addWidget(widget)
    value = f"a{special}b c\td"
    widget.setPlainText(value)

    assert shown(value).text == value_text(widget)
    assert shown(value).text == f"a{shows}b c\td"


@pytest.mark.parametrize("special", [special for special, _ in SPECIAL])
def test_no_edit_keeps_the_value(special):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    value = f"{special}x{special}y{special}"
    assert edit(value, shown(value).text) == value


@pytest.mark.parametrize("special", ["\r\n", "\r", " ", "﷐"])
def test_edits_keep_the_characters_around_them(special):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    value = f"one{special}two{special}three"
    text = shown(value).text  # "one\ntwo\nthree"

    assert edit(value, "!" + text) == f"!one{special}two{special}three"
    assert edit(value, text.replace("two", "2")) == f"one{special}2{special}three"
    assert edit(value, text + "!") == f"one{special}two{special}three!"


def test_deleting_a_line_break_removes_all_of_it():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    assert edit("a\r\nb\r\nc", "ab\nc") == "ab\r\nc"
    assert edit("a\r\nb", "ab") == "ab"


def test_a_typed_line_break_is_a_newline():
    """verifies: FLOW-CUSTOM-FIELDS-R03, verifies: FLOW-CUSTOM-FIELDS-R17, verifies: FLOW-CUSTOM-FIELDS-R19"""
    assert edit("a\r\nb", "a\nb\nc") == "a\r\nb\nc"


def test_a_typed_line_break_after_a_lone_return_stays_two_breaks():
    """verifies: FLOW-CUSTOM-FIELDS-R03, verifies: FLOW-CUSTOM-FIELDS-R18, verifies: FLOW-CUSTOM-FIELDS-R19"""
    assert edit("a\rb", "a\n\nb") == "a\r\rb"


def test_deleting_between_a_return_and_a_newline_keeps_two_breaks():
    """verifies: FLOW-CUSTOM-FIELDS-R03, verifies: FLOW-CUSTOM-FIELDS-R18"""
    assert edit("x\rY\nz", "x\n\nz") == "x\r\n\nz"
    assert edit("\r\rab\nc", "\n\n\nc") == "\r\r\n\nc"


def test_a_pasted_block_replaces_only_what_it_covers():
    """verifies: FLOW-CUSTOM-FIELDS-R03, verifies: FLOW-CUSTOM-FIELDS-R17, verifies: FLOW-CUSTOM-FIELDS-R19"""
    value = "keep\r\nold one\r\nold two\r\nkeep"
    assert edit(value, "keep\nnew block\nkeep") == "keep\r\nnew block\r\nkeep"
    assert edit("keep\r\nkeep", "keep\nnew\nlines\nkeep") == (
        "keep\r\nnew\nlines\nkeep"
    )
    assert edit("a\rb", "a\n\n\nb") == "a\r\r\rb"


def test_an_edit_in_two_places_keeps_what_lies_between():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    # Dragging "A" to the end is one edit that changes both ends
    assert edit("A\r\nB\r\nC", "\nB\nCA") == "\r\nB\r\nCA"


def test_a_surrogate_pair_is_edited_as_one_character():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    value = "a😀b"
    assert edit(value, "a\U0001f600!b") == "a😀!b"
    assert edit(value, "ab") == "ab"


def test_clearing_the_box_empties_the_value():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    assert edit("a\r\nb ", "") == ""
    assert edit("\ud800abc", "") == ""


def test_random_edits_show_what_the_user_typed():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    alphabet = ["a", "b", "\n", "\r", "\r\n", " ", "﷐", "\ud800"]
    alphabet += ["😀", " "]
    typed = ["a", "b", "\n", " ", "\U0001f600"]
    rng = random.Random(71)
    for _ in range(3000):
        value = "".join(rng.choice(alphabet) for _ in range(rng.randrange(12)))
        text = shown(value).text
        for _ in range(rng.randrange(1, 3)):
            start = rng.randrange(len(text) + 1)
            stop = rng.randrange(start, len(text) + 1)
            insert = "".join(rng.choice(typed) for _ in range(rng.randrange(3)))
            text = text[:start] + insert + text[stop:]

        assert shown(edit(value, text)).text == text, repr(value)


@pytest.mark.parametrize("box", [QTextEdit, QPlainTextEdit])
def test_exact_text_keeps_the_value_through_typing(qtbot, box):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget, text = box_with(qtbot, box, "line1\r\nline2")
    assert value_text(widget) == "line1\nline2"

    widget.moveCursor(QTextCursor.MoveOperation.End)
    widget.insertPlainText("!")
    value = text.value()
    assert value == "line1\r\nline2!"

    # Showing the value the edit made leaves the box and its cursor alone
    text.show(value)
    widget.insertPlainText("?")
    assert text.value() == "line1\r\nline2!?"


def test_exact_text_takes_an_edit_block_as_one_edit(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget, text = box_with(qtbot, QTextEdit, "A\r\nB\r\nC")
    changes = []
    widget.textChanged.connect(lambda: changes.append(text.value()))

    # What a drag-move does: remove the text and insert it elsewhere
    cursor = widget.textCursor()
    cursor.beginEditBlock()
    cursor.setPosition(0)
    cursor.setPosition(1, QTextCursor.MoveMode.KeepAnchor)
    cursor.removeSelectedText()
    cursor.movePosition(QTextCursor.MoveOperation.End)
    cursor.insertText("A")
    cursor.endEditBlock()

    assert changes[-1] == "\r\nB\r\nCA"


def test_exact_text_shows_a_new_value(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb")
    text.show("c")

    assert value_text(widget) == "c"
    assert text.value() == "c"


def test_exact_text_leaves_blocked_signals_blocked(qtbot):
    widget, text = box_with(qtbot, QTextEdit, "a")
    widget.blockSignals(True)
    text.show("b")

    assert widget.signalsBlocked()
