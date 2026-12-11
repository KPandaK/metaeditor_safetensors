"""The exact-text helper: a value shown in a text box keeps every character
the user did not touch (FLOW-CUSTOM-FIELDS-R03)."""

import random
import time

import pytest
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit

from metaeditor_safetensors.widgets.exact_text import (
    ExactText,
    Shown,
    splice,
    value_text,
)

# Characters, or pairs, and what a text box shows for each (a list: Ruff
# takes two lone surrogates for the same dict key)
SPECIAL = [
    ("\r\n", "\n"),
    ("\r", "\n"),
    ("\n", "\n"),
    ("\u2029", "\n"),
    ("\ufdd0", "\n"),
    ("\ufdd1", "\n"),
    ("\u2028", "\u2028"),
    ("\ud83d\ude00", "\U0001f600"),
    ("\ud800", ""),
    ("\udc00", ""),
]


def edit(value: str, after: str) -> str:
    return splice(value, Shown(value), after)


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
    value = f"a{special}b\u00a0c\td"
    widget.setPlainText(value)

    assert Shown(value).text == value_text(widget)
    assert Shown(value).text == f"a{shows}b\u00a0c\td"


@pytest.mark.parametrize("special", [special for special, _ in SPECIAL])
def test_no_edit_keeps_the_value(special):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    value = f"{special}x{special}y{special}"
    assert edit(value, Shown(value).text) == value


@pytest.mark.parametrize("special", ["\r\n", "\r", "\u2029", "\ufdd0"])
def test_edits_keep_the_characters_around_them(special):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    value = f"one{special}two{special}three"
    text = Shown(value).text  # "one\ntwo\nthree"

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
    value = "a\ud83d\ude00b"
    assert edit(value, "a\U0001f600!b") == "a\ud83d\ude00!b"
    assert edit(value, "ab") == "ab"


def test_clearing_the_box_empties_the_value():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    assert edit("a\r\nb\u2029", "") == ""
    assert edit("\ud800abc", "") == ""


def test_random_edits_show_what_the_user_typed():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    alphabet = ["a", "b", "\n", "\r", "\r\n", "\u2029", "\ufdd0", "\ud800"]
    alphabet += ["\ud83d\ude00", "\u00a0"]
    typed = ["a", "b", "\n", "\u00a0", "\U0001f600"]
    rng = random.Random(71)
    for _ in range(3000):
        value = "".join(rng.choice(alphabet) for _ in range(rng.randrange(12)))
        text = Shown(value).text
        for _ in range(rng.randrange(1, 3)):
            start = rng.randrange(len(text) + 1)
            stop = rng.randrange(start, len(text) + 1)
            insert = "".join(rng.choice(typed) for _ in range(rng.randrange(3)))
            text = text[:start] + insert + text[stop:]

        assert Shown(edit(value, text)).text == text, repr(value)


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


def test_replacing_a_long_value_splices_quickly():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    old_lines = "\r\n".join(f"old line {n}" for n in range(2000))
    new_lines = "\n".join(f"new text {n}" for n in range(2000))
    value = f"head\r\n{old_lines}\r\ntail"
    after = f"head\n{new_lines}\ntail"
    result, elapsed = timed_splice(value, after)

    assert result == f"head\r\n{new_lines}\r\ntail"
    assert elapsed < 0.1


def timed_splice(value: str, after: str):
    before = Shown(value)
    started = time.perf_counter()
    result = splice(value, before, after)
    return result, time.perf_counter() - started


def test_moving_a_line_of_a_long_value_keeps_every_other_line_break():
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    lines = [f"line {n}" for n in range(1000)]
    moved = lines[1:] + lines[:1]

    result, elapsed = timed_splice("\r\n".join(lines), "\n".join(moved))

    assert result == "\r\n".join(lines[1:]) + "\nline 0"
    assert elapsed < 0.1


def test_editing_one_of_many_equal_lines_keeps_the_rest():
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    lines = ["same"] * 1000
    changed = lines[:500] + ["diff"] + lines[501:]

    result, elapsed = timed_splice("\r\n".join(lines), "\n".join(changed))

    assert result == "\r\n".join(changed)
    assert elapsed < 0.1


def test_moving_a_line_among_equal_lines_keeps_every_other_line_break():
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    lines = ["a"] * 500 + ["b"] * 500
    moved = lines[1:] + lines[:1]

    result, elapsed = timed_splice("\r\n".join(lines), "\n".join(moved))

    assert result == "\r\n".join(lines[1:]) + "\na"
    assert elapsed < 0.1


def test_moving_lines_into_the_middle_keeps_every_other_line_break():
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    lines = [f"{n}: value" for n in range(1000)]
    moved = lines[2:500] + lines[:2] + lines[500:]
    value = "\r\n".join(lines)
    after = "\n".join(moved)

    result = splice(value, Shown(value), after)

    assert Shown(result).text == after
    bare = result.replace("\r\n", "").count("\n")
    assert bare <= 2


def test_an_edit_in_two_places_keeps_unshown_characters_beside_them():
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    lone = chr(0xD800)
    value = f"first\r\nmid\r\nkeep{lone}this tail\r\nend"
    after = "FIRST\nmid\nkeepthis TAIL\nend"

    result = splice(value, Shown(value), after)

    assert result == f"FIRST\r\nmid\r\nkeep{lone}this TAIL\r\nend"


def test_moving_a_line_among_a_few_repeated_lines_keeps_their_line_breaks():
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    lines = ["x", "y"] * 6
    value = "\r\n".join(lines)
    after = "\n".join(lines[1:] + lines[:1])

    result = splice(value, Shown(value), after)

    assert Shown(result).text == after
    assert result.replace("\r\n", "").count("\n") <= 1


@pytest.mark.parametrize(
    "rest",
    [
        ["a"] * 99,
        ["a"] * 1000,
        # Alternating blocks of repeated lines
        (["a"] * 3 + ["c"] * 3) * 20,
    ],
    ids=["99 equal", "1000 equal", "alternating blocks"],
)
def test_dragging_equal_lines_past_repeated_lines_keeps_their_line_breaks(rest):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    lines = ["b", "b"] + rest
    moved = rest + ["b", "b"]

    result, elapsed = timed_splice("\r\n".join(lines), "\n".join(moved))

    assert result == "\r\n".join(rest) + "\nb\nb"
    assert elapsed < 0.1


LONE = chr(0xD800)


@pytest.mark.parametrize(
    ("value", "after", "kept"),
    [
        # Lines matched where a stretch starts
        (f"x\r\ny{LONE}\r\ny\r\na\r", "y\nx\ny\na\nq", f"y\nx\r\ny{LONE}\r\na\rq"),
        # Lines matched where a stretch ends
        ("y\r\ny\r\na\r", "\ny\na\ny", "\r\ny\r\na\ry"),
        # A short stretch of repeated lines, matched exactly
        ("x\na\r\nx\na\r", "a\nx\na\nq", "a\r\nx\na\rq"),
        # Only a line unique on both sides anchors a match
        (f"a{LONE}\na\ny", "y\na\na", f"y\na{LONE}\na"),
        (f"a\ny\ny{LONE}", "y\ny\na", f"y\ny{LONE}\na"),
    ],
)
def test_matched_lines_keep_their_own_characters(value, after, kept):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    assert splice(value, Shown(value), after) == kept
