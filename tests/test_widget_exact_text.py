"""The exact-text helper: a value shown in a text box keeps every character
the user did not touch (FLOW-CUSTOM-FIELDS-R03)."""

import random
import time

import pytest
from PySide6.QtGui import QInputMethodEvent, QTextCursor
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QTextEdit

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


@pytest.mark.parametrize("box", [QTextEdit, QPlainTextEdit])
def test_the_slot_and_value_text_read_the_box_the_same_way(qtbot, box):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget, text = box_with(qtbot, box, "")
    widget.insertPlainText("a\u2029b\u00a0c\u2028d")

    # The slot read the typed text; value_text reads it again
    assert value_text(widget) == "a\nb\u00a0c\u2028d"
    assert text.value() == value_text(widget)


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


def test_editing_one_of_many_equal_lines_keeps_the_rest():
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    lines = ["same"] * 1000
    changed = lines[:500] + ["diff"] + lines[501:]

    result, elapsed = timed_splice("\r\n".join(lines), "\n".join(changed))

    assert result == "\r\n".join(changed)
    assert elapsed < 0.1


# -- edits made in a real box ----------------------------------------------


def select(widget, start: int, stop: int) -> QTextCursor:
    cursor: QTextCursor = widget.textCursor()
    cursor.setPosition(start)
    cursor.setPosition(stop, QTextCursor.MoveMode.KeepAnchor)
    widget.setTextCursor(cursor)
    return cursor


def drag(widget, start: int, stop: int, to: int):
    """What a drop of the text from start to stop at to does: one edit
    block that removes the text and inserts it as plain text, leaving the
    cursor after it. Positions are in the box's text before the drag."""
    cursor = select(widget, start, stop)
    block = cursor.selection().toPlainText()
    cursor.beginEditBlock()
    cursor.removeSelectedText()
    cursor.setPosition(to if to <= start else to - (stop - start))
    cursor.insertText(block)
    widget.setTextCursor(cursor)
    cursor.endEditBlock()


@pytest.fixture
def timed_changes(monkeypatch):
    """The time ExactText takes for each change the box reports."""
    times = []
    report = ExactText._on_change

    def timed(self, *change):
        started = time.perf_counter()
        report(self, *change)
        times.append(time.perf_counter() - started)

    monkeypatch.setattr(ExactText, "_on_change", timed)
    return times


@pytest.mark.parametrize(
    ("moved", "past"), [(2, 50_000), (200, 1_000), (2_000, 10_000)]
)
def test_dragging_lines_past_equal_lines_keeps_every_untouched_break(
    qtbot, timed_changes, moved, past
):
    """verifies: FLOW-CUSTOM-FIELDS-R17, verifies: FLOW-CUSTOM-FIELDS-R18"""
    widget, text = box_with(qtbot, QTextEdit, "b\r\n" * moved + "a\r\n" * past)
    timed_changes.clear()

    end = 2 * (moved + past)
    drag(widget, 0, 2 * moved, end)

    # The drag only reordered the lines: each keeps its own break
    assert text.value() == "a\r\n" * past + "b\r\n" * moved
    assert max(timed_changes) < 0.1


def test_dragging_a_long_block_back_keeps_both_blocks(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\n" * 2 + "b\r\n" * 200)

    drag(widget, 4, 404, 0)

    assert text.value() == "b\r\n" * 200 + "a\r\n" * 2


def test_dragging_a_long_block_on_keeps_both_blocks(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, QTextEdit, "b\r\n" * 200 + "a\r\n" * 2)

    drag(widget, 0, 400, 404)

    assert text.value() == "a\r\n" * 2 + "b\r\n" * 200


@pytest.mark.parametrize(
    ("value", "start", "stop", "to", "dragged"),
    [
        # A line dragged below an empty line
        ("text\r\n\r\nmore", 0, 5, 6, "\r\ntext\r\nmore"),
        # A line dragged below one it starts like
        ("foo bar\r\nfoo\r\nend", 0, 8, 12, "foo\r\nfoo bar\r\nend"),
        # Qt reports a span one character wider than the move
        (
            "\ud800\u2028\U0001f600\ufdd0wx\r\u2029\U0001f600",
            1,
            7,
            0,
            "\U0001f600\ufdd0wx\r\ud800\u2028\u2029\U0001f600",
        ),
        # Spans that repeat themselves: several swaps show the same text
        ("Note\r\n\r\nNote\n\nend", 0, 10, 12, "\n\nNote\r\n\r\nNoteend"),
        ("a\r\n\r\na\n\nb", 0, 4, 6, "\n\na\r\n\r\nab"),
        # A move that brings a kept return before a kept line feed
        ("x\ra\ny", 1, 2, 3, "xa\r\n\ny"),
    ],
)
def test_dragging_and_undoing_keep_every_character(
    qtbot, value, start, stop, to, dragged
):
    """verifies: FLOW-CUSTOM-FIELDS-R17, verifies: FLOW-CUSTOM-FIELDS-R18"""
    widget, text = box_with(qtbot, QTextEdit, value)

    drag(widget, start, stop, to)
    assert text.value() == dragged
    widget.undo()
    assert text.value() == value
    widget.redo()
    assert text.value() == dragged


def test_a_box_that_already_holds_text_is_held_as_shown(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget = QTextEdit()
    qtbot.addWidget(widget)
    widget.setPlainText("abc")
    text = ExactText(widget)

    widget.moveCursor(QTextCursor.MoveOperation.End)
    widget.insertPlainText("!")

    assert text.value() == "abc!"


def test_a_block_that_changes_on_the_way_keeps_what_it_passed(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    # Qt writes a dragged no-break space out as a space, so the block is
    # typed again
    widget, text = box_with(qtbot, QTextEdit, "x\u00a0y\r\n" + "a\r\n" * 50)

    drag(widget, 0, 4, 104)

    assert text.value() == "a\r\n" * 50 + "x y\n"


def test_a_block_that_changes_on_the_way_back_keeps_what_it_passed(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\n" * 50 + "x\u00a0y")

    drag(widget, 100, 103, 0)

    assert text.value() == "x y" + "a\r\n" * 50


def test_undo_after_typing_gives_back_the_value(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb")

    widget.moveCursor(QTextCursor.MoveOperation.End)
    widget.insertPlainText("\nc")
    drag(widget, 0, 2, 5)
    widget.undo()
    assert text.value() == "a\r\nb\nc"
    widget.undo()
    assert text.value() == "a\r\nb"
    widget.redo()
    widget.redo()
    assert text.value() == "b\nca\r\n"


def test_text_typed_over_a_selection_is_typed_even_when_it_swaps_it(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R19"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb\r\n")

    widget.selectAll()
    widget.insertPlainText("b\na\n")

    # Only the break the two share at their end is kept
    assert text.value() == "b\na\r\n"


def test_an_edit_after_undoing_a_drag_is_not_taken_for_the_drag(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R19"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb\r\n")
    drag(widget, 0, 2, 4)
    widget.undo()

    # What the drag made, typed by hand: Qt counts as many undo steps for
    # these edits as for the drag
    for start, stop, typed in ((0, 3, "b"), (1, 1, "a"), (1, 1, "\n")):
        select(widget, start, stop)
        widget.insertPlainText(typed)

    assert text.value() == "b\na\r\n"


def test_an_edit_after_undoing_that_looks_the_same_is_typed(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17, verifies: FLOW-CUSTOM-FIELDS-R19"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb")

    select(widget, 1, 1)
    widget.insertPlainText("\n")
    widget.undo()
    # Shows as the undone edit did, but the break is typed after the kept one
    select(widget, 2, 2)
    widget.insertPlainText("\n")

    assert text.value() == "a\r\n\nb"


def test_undo_to_a_step_from_before_the_box_was_held(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget = QTextEdit()
    qtbot.addWidget(widget)
    widget.setPlainText("a")
    widget.moveCursor(QTextCursor.MoveOperation.End)
    widget.insertPlainText("b")
    text = ExactText(widget)

    widget.undo()

    assert text.value() == "a"


def test_text_set_outside_show_is_held_and_starts_the_steps(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb")
    select(widget, 0, 1)
    widget.insertPlainText("A")

    widget.setPlainText("A\nb")
    assert text.value() == "A\nb"
    widget.moveCursor(QTextCursor.MoveOperation.End)
    widget.insertPlainText("!")
    widget.undo()
    assert text.value() == "A\nb"


def test_a_box_without_undo_holds_each_edit(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb")
    widget.setUndoRedoEnabled(False)

    for start, typed in ((1, "\n"), (3, "\n"), (0, "x")):
        select(widget, start, start)
        widget.insertPlainText(typed)

    assert text.value() == "xa\n\r\n\nb"


def test_a_break_typed_beside_an_equal_break_lands_where_typed(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17, verifies: FLOW-CUSTOM-FIELDS-R19"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\na")

    select(widget, 1, 1)
    widget.insertPlainText("\n")

    assert text.value() == "a\n\r\na"


def test_edits_in_two_places_keep_unshown_characters_beside_them(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    lone = chr(0xD800)
    widget, text = box_with(
        qtbot, QTextEdit, f"first\r\nmid\r\nkeep{lone}this tail\r\nend"
    )

    select(widget, 0, 5)
    widget.insertPlainText("FIRST")
    select(widget, 19, 23)
    widget.insertPlainText("TAIL")

    assert text.value() == f"FIRST\r\nmid\r\nkeep{lone}this TAIL\r\nend"


def test_select_all_and_type_replaces_the_value(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb")

    widget.selectAll()
    widget.insertPlainText("new\ntext")

    assert text.value() == "new\ntext"


@pytest.mark.parametrize("box", [QTextEdit, QPlainTextEdit])
def test_cut_and_paste_keep_what_they_do_not_cover(qtbot, box):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, box, "a\r\nb\r\nc\r\nd")
    try:
        select(widget, 2, 4)
        widget.cut()
        assert text.value() == "a\r\nc\r\nd"
        select(widget, 5, 5)
        widget.paste()
        assert text.value() == "a\r\nc\r\ndb\n"
    finally:
        # The process crashes on exit while the clipboard holds data
        QApplication.clipboard().clear()


def test_pasting_over_a_break_keeps_the_break_after_it(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    # Qt reports this paste as covering the untouched break after it too
    widget, text = box_with(qtbot, QTextEdit, "\r\n\u2029")
    try:
        QApplication.clipboard().setText("\U0001f600\U0001f600")
        select(widget, 0, 1)
        widget.paste()
        assert text.value() == "\U0001f600\U0001f600\u2029"
    finally:
        QApplication.clipboard().clear()


def test_undo_and_redo_keep_what_they_do_not_cover(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb\r\nc")

    select(widget, 2, 3)
    widget.insertPlainText("B")
    widget.undo()
    assert text.value() == "a\r\nb\r\nc"
    widget.redo()
    assert text.value() == "a\r\nB\r\nc"


def test_input_method_text_is_held_once_committed(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03, verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb")
    select(widget, 1, 1)

    composing = QInputMethodEvent("ka", [])
    QApplication.sendEvent(widget, composing)
    assert text.value() == "a\r\nb"

    committed = QInputMethodEvent()
    committed.setCommitString("\u304b")
    QApplication.sendEvent(widget, committed)
    assert text.value() == "a\u304b\r\nb"


def test_value_is_current_when_the_box_says_it_changed(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    widget, text = box_with(qtbot, QTextEdit, "a\r\nb")
    seen = []
    widget.textChanged.connect(lambda: seen.append(text.value()))

    widget.moveCursor(QTextCursor.MoveOperation.End)
    widget.insertPlainText("!")

    assert seen == ["a\r\nb!"]


def test_a_character_beyond_the_basic_plane_counts_once(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R17"""
    widget, text = box_with(qtbot, QTextEdit, "\U0001f600\r\nb")

    # Qt counts the emoji as two positions
    select(widget, 2, 2)
    widget.insertPlainText("\n")

    assert text.value() == "\U0001f600\n\r\nb"


def identity_runs(tokens):
    """The runs of untouched characters that were neighbours in the value,
    as it holds them. Where an edit brought two apart, the value may add a
    line feed between them to keep two breaks two (R18)."""
    runs, run, last = [], [], None
    for held, origin in tokens:
        if origin is None or (last is not None and origin != last + 1):
            if run:
                runs.append("".join(run))
            run = []
        if origin is not None:
            run.append(held)
        last = origin
    if run:
        runs.append("".join(run))
    return runs


def test_random_edit_sequences_keep_every_untouched_character(qtbot):
    """verifies: FLOW-CUSTOM-FIELDS-R03, verifies: FLOW-CUSTOM-FIELDS-R17, verifies: FLOW-CUSTOM-FIELDS-R18"""
    pieces = ["w", "x", "\r\n", "\r", "\n", "\u2029", "\u00a0", "\ud83d\ude00"]
    typed = ["t", "\n", "\u00a0"]
    rng = random.Random(83)
    widget = QTextEdit()
    qtbot.addWidget(widget)
    text = ExactText(widget)
    for _ in range(150):
        value = "".join(rng.choice(pieces) for _ in range(rng.randrange(4, 24)))
        text.show(value)
        # Each character the box shows, with what the value holds for it
        # and where it was in the value, or None once an edit touched it
        tokens = [(held, i) for i, held in enumerate(exact_text_tokens(value))]
        for _ in range(rng.randrange(1, 5)):
            shown = "".join(Shown(held).text for held, _ in tokens)
            units = [len(c.encode("utf-16-le")) // 2 for c in shown]
            start = rng.randrange(len(shown) + 1)
            stop = rng.randrange(start, len(shown) + 1)
            at = lambda i: sum(units[:i])  # noqa: E731
            if stop > start and rng.random() < 0.4:
                to = rng.choice(
                    [i for i in range(len(shown) + 1) if not start < i < stop]
                )
                drag(widget, at(start), at(stop), at(to))
                where = to if to <= start else to - (stop - start)
                tokens = moved_tokens(tokens, shown, start, stop, where)
            else:
                insert = "".join(rng.choice(typed) for _ in range(rng.randrange(3)))
                select(widget, at(start), at(stop))
                widget.insertPlainText(insert)
                tokens = tokens[:start] + [(t, None) for t in insert] + tokens[stop:]

            held = text.value()
            assert Shown(held).text == value_text(widget)
            at_ = 0
            for run in identity_runs(tokens):
                found = held.find(run, at_)
                assert found != -1, (
                    ascii(value),
                    ascii(held),
                    ascii(run),
                    ascii(tokens),
                )
                at_ = found + len(run)


def moved_tokens(tokens, shown: str, start: int, stop: int, where: int):
    """The tokens after the block from start to stop moved to where. A
    block that moves unchanged keeps what each character holds; when Qt
    changes it on the way, or when another reordering shows the same text,
    which characters are which cannot be told, so the whole span counts
    as typed."""
    block = tokens[start:stop]
    rest = tokens[:start] + tokens[stop:]
    moved = rest[:where] + block + rest[where:]
    low, high = min(start, where), max(stop, where + stop - start)
    old = shown[low:high]
    new = "".join(Shown(held).text for held, _ in moved[low:high])
    changes = any(c in shown[start:stop] for c in "\u00a0\u2028")
    if (
        changes
        or old == new
        or (old + old).find(new, 1)
        != (stop - start if where > start else len(old) - (stop - start))
    ):
        return moved[:low] + [(t, None) for t in new] + moved[high:]
    return moved


def exact_text_tokens(value: str):
    """What the value holds for each character the box shows; a dropped
    character goes with the one before it."""
    shown = Shown(value)
    return [
        value[shown.origin(i) : shown.origin(i + 1)] for i in range(len(shown.text))
    ]
