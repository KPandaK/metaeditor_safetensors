"""Show a value in a Qt text box and read the user's edits back into it
without changing a character the user did not touch.

Qt's document holds each line break as its own paragraph mark, so a text
box cannot show some characters as they are. A probe of setPlainText and
the raw text over U+0000 to U+FFFF finds that "\\r\\n", "\\r", U+2029,
U+FDD0 and U+FDD1 all show as a line break, that an unpaired surrogate is
dropped, and that a surrogate pair shows as the one character it encodes.
Every other character shows as it is.

So the box shows the value's shown text, and each edit is spliced into the
value itself where the box's document reports it: only what the edit
changed is replaced, and the rest of the value stays exactly as it was.
"""

import re
from bisect import bisect_right
from typing import Dict, List, Optional, Tuple, Union

from PySide6.QtCore import QSignalBlocker
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit

TextBox = Union[QTextEdit, QPlainTextEdit]

PARAGRAPH_SEPARATOR = "\u2029"

_BREAKS = frozenset("\r\u2029\ufdd0\ufdd1")
# What a text box shows other than as it is; a lone "\n" shows as itself
_SPECIAL = re.compile(
    r"\r\n|[\r\u2029\ufdd0\ufdd1]|[\ud800-\udbff][\udc00-\udfff]|[\ud800-\udfff]"
)
# A character Qt holds as two UTF-16 units
_ASTRAL = re.compile("[\U00010000-\U0010ffff]")


def _box_text(cursor: QTextCursor) -> str:
    """The text of the document cursor is in, with each line break as "\\n".

    The raw text keeps a no-break space and a line separator that
    toPlainText would change; only Qt's paragraph mark is a line break.
    """
    cursor.select(QTextCursor.SelectionType.Document)
    return cursor.selectedText().replace(PARAGRAPH_SEPARATOR, "\n")


def value_text(edit: TextBox) -> str:
    """The text a box shows, with each line break as "\\n".

    It is read through the box's cursor, not its document: with the form's
    boxes read on every keystroke, taking the document from Python crashed
    the test run on Windows (PySide6 6.12).
    """
    return _box_text(edit.textCursor())


class Shown:
    """What a text box shows for a value (what value_text reads after
    setPlainText), and where in the value each shown character comes from.

    The map is kept as anchors where the two drift apart, so a long value
    with few special characters costs little.
    """

    def __init__(self, value: str):
        self.value_length = len(value)
        # Shown index and value index from which the two advance together
        self._shown_at: List[int] = [0]
        self._value_at: List[int] = [0]
        parts = []
        last = 0
        shown_length = 0
        for match in _SPECIAL.finditer(value):
            parts.append(value[last : match.start()])
            shown_length += match.start() - last
            found = match.group()
            if found == "\r\n" or found in _BREAKS:
                found = "\n"
            elif len(found) == 2:
                found = found.encode("utf-16", "surrogatepass").decode("utf-16")
            else:
                # An unpaired surrogate is dropped: it stays with the
                # character before it
                found = ""
            parts.append(found)
            shown_length += len(found)
            last = match.end()
            if len(found) != len(match.group()):
                self._shown_at.append(shown_length)
                self._value_at.append(last)
        parts.append(value[last:])
        self.text = "".join(parts)

    def origin(self, index: int) -> int:
        """Where in the value shown character index starts; the value's
        length for the end of the text. A dropped character at the very
        start goes with the first character."""
        if index == 0:
            return 0
        if index >= len(self.text):
            return self.value_length
        anchor = bisect_right(self._shown_at, index) - 1
        return self._value_at[anchor] + index - self._shown_at[anchor]


def _common_prefix(a: str, b: str, limit: int) -> int:
    low, high = 0, limit
    while low < high:
        middle = (low + high + 1) // 2
        if a[:middle] == b[:middle]:
            low = middle
        else:
            high = middle - 1
    return low


def _common_suffix(a: str, b: str, limit: int) -> int:
    low, high = 0, limit
    while low < high:
        middle = (low + high + 1) // 2
        if a[len(a) - middle :] == b[len(b) - middle :]:
            low = middle
        else:
            high = middle - 1
    return low


def _join(pieces: List[Tuple[bool, str]]) -> str:
    """Join kept and new pieces of the value. A "\\r" must not meet a "\\n"
    it was apart from, or the two would show as one line break: new line
    breaks there are written "\\r", and a kept "\\n" there makes the "\\r"
    a "\\r\\n" of its own."""
    out: List[str] = []
    for kept, text in pieces:
        if not text:
            continue
        if out and out[-1].endswith("\r") and text.startswith("\n"):
            if kept:
                out[-1] += "\n"
            else:
                rest = text.lstrip("\n")
                text = "\r" * (len(text) - len(rest)) + rest
        out.append(text)
    return "".join(out)


def _overlap(a: str, b: str) -> int:
    """The length of the longest end of a that b starts with."""
    pattern = b[: len(a)]
    # For each prefix of pattern, its longest proper prefix that also ends it
    fall = [0] * len(pattern)
    k = 0
    for i in range(1, len(pattern)):
        while k and pattern[i] != pattern[k]:
            k = fall[k - 1]
        if pattern[i] == pattern[k]:
            k += 1
        fall[i] = k
    k = 0
    for char in a[len(a) - len(pattern) :]:
        while k and (k == len(pattern) or char != pattern[k]):
            k = fall[k - 1]
        if k < len(pattern) and char == pattern[k]:
            k += 1
    return k


def _turn(old: str, new: str, block: int) -> Optional[int]:
    """Where old is cut so that new is its two parts swapped, as a block
    moved unchanged leaves it: new == old[turn:] + old[:turn]. None when
    new is not old turned. When old repeats itself, several cuts show the
    same text; block, the length of the text the user had selected, picks
    the cut a drag of it made, at either end."""
    size = len(old)
    if size != len(new) or size < 2:
        return None
    for turn in (block, size - block):
        if 0 < turn < size and old[turn:] + old[:turn] == new:
            return turn
    turn = (old + old).find(new, 1, 2 * size - 1)
    return None if turn == -1 else turn


def splice(
    value: str,
    before: Shown,
    after: str,
    start: int = 0,
    end: int = 0,
    selected: Tuple[int, int] = (0, 0),
) -> str:
    """The value after an edit changed the box from before.text to after.

    The edit lies between the first start and the last end characters of
    both texts, which it left alone; the box's document reports where. A
    block moved unchanged, as a drag does, keeps every character's form,
    the block's included: the edit only reordered them. selected, the ends
    of the text the user last selected in before.text, is the block a drag
    moves; text typed over exactly that selection is no move.
    Otherwise what changed is replaced, and the larger of these is kept:
    what the two texts share at either end of the edit, or what a block
    that changed on the way passed over (Qt writes a dragged no-break space
    out as a space). A character typed beside one it repeats lands on the
    side a text diff would guess.
    """
    old = before.text
    old_mid = old[start : len(old) - end]
    new_mid = after[start : len(after) - end]
    if old_mid == new_mid:
        return value

    pieces: List[Tuple[bool, str]] = []

    def keep(old_from: int, old_to: int):
        pieces.append((True, value[before.origin(old_from) : before.origin(old_to)]))

    stop = start + len(old_mid)
    keep(0, start)
    replaced = selected == (start, stop)
    turn = None if replaced else _turn(old_mid, new_mid, selected[1] - selected[0])
    if turn is not None:
        keep(start + turn, stop)
        keep(start, start + turn)
        keep(stop, len(old))
        return _join(pieces)

    limit = min(len(old_mid), len(new_mid))
    head = _common_prefix(old_mid, new_mid, limit)
    tail = _common_suffix(old_mid, new_mid, limit - head)
    went_after = came_before = 0
    if head + tail < limit:
        went_after = _overlap(old_mid, new_mid)
        came_before = _overlap(old_mid[::-1], new_mid[::-1])
    if went_after > max(head + tail, came_before):
        # What the block passed over, then the block
        keep(stop - went_after, stop)
        pieces.append((False, new_mid[went_after:]))
    elif came_before > head + tail:
        # The block, then what it passed over
        pieces.append((False, new_mid[: len(new_mid) - came_before]))
        keep(start, start + came_before)
    else:
        keep(start, start + head)
        pieces.append((False, new_mid[head : len(new_mid) - tail]))
        keep(stop - tail, stop)
    keep(stop, len(old))
    return _join(pieces)


def _advance(text: str, at: int, units: int) -> int:
    """Where in text the given UTF-16 units from at end; Qt counts
    positions in those units, and a character beyond U+FFFF takes two."""
    stop = min(at + units, len(text))
    if not _ASTRAL.search(text, at, stop):
        return stop
    encoded = text[at:stop].encode("utf-16-le", "surrogatepass")[: 2 * units]
    return at + len(encoded.decode("utf-16-le", "surrogatepass"))


class ExactText:
    """A value shown in a text box, kept exactly outside the user's edits.

    Each edit the box's document reports is spliced into the value as it
    happens, before the box says its text changed, so value() is current
    in a textChanged handler. An undo or redo gives back the value held at
    that step exactly.
    """

    def __init__(self, edit: TextBox):
        self._edit = edit
        self._value = ""
        self._shown = Shown("")
        self._showing = False
        # The value held at each count of undo steps the document has, and
        # whether the edit being reported added a step, as only a new edit
        # does: an undo or redo adds none
        self._steps: Dict[int, str] = {0: ""}
        self._step_added = False
        # The ends of the last text the user selected, in UTF-16 units
        self._selected = (0, 0)
        # The document is taken from the box once: value_text says why it
        # is not taken on every keystroke
        self._document = edit.document()
        self._document.contentsChange.connect(self._on_change)
        self._document.undoCommandAdded.connect(self._on_step_added)
        edit.selectionChanged.connect(self._on_selection)

    def show(self, value: str):
        """Hold value, and show it unless the box shows it already, so the
        cursor stays where it is while the user types."""
        if value != self._value:
            self._value = value
            self._shown = Shown(value)
        if value_text(self._edit) != self._shown.text:
            blocker = QSignalBlocker(self._edit)
            self._showing = True
            try:
                self._edit.setPlainText(self._shown.text)
            finally:
                self._showing = False
                blocker.unblock()
            # Setting the text clears the box's undo steps
            self._steps = {0: self._value}

    def value(self) -> str:
        """The value, with every edit made in the box spliced in."""
        return self._value

    def _on_step_added(self):
        self._step_added = True

    def _on_selection(self):
        cursor = self._edit.textCursor()
        if cursor.hasSelection():
            self._selected = (cursor.selectionStart(), cursor.selectionEnd())

    def _on_change(self, position: int, removed: int, added: int):
        if self._showing:
            return
        # Read through a cursor of its own: while setPlainText reports, the
        # box's cursor still finds the text empty
        after = _box_text(QTextCursor(self._document))
        steps = self._document.availableUndoSteps()
        new_step, self._step_added = self._step_added, False
        held = self._steps.get(steps)
        if not new_step and held is not None and Shown(held).text == after:
            # An undo or redo back to a step this value was held at
            self._value = held
            self._shown = Shown(held)
            return
        old = self._shown.text
        start = _advance(after, 0, position)
        end = len(after) - _advance(after, start, added)
        # Qt counts the document's closing paragraph mark in some reports;
        # if the report does not fit the two texts, the whole text is the
        # edit's
        fits = start + end <= min(len(old), len(after))
        if not fits or (
            old[:start] != after[:start]
            or old[len(old) - end :] != after[len(after) - end :]
        ):
            start = end = 0
        selected_from = _advance(old, 0, self._selected[0])
        selected = (
            selected_from,
            _advance(old, selected_from, self._selected[1] - self._selected[0]),
        )
        self._value = splice(self._value, self._shown, after, start, end, selected)
        self._shown = Shown(self._value)
        # An undo or redo only lands on a step an edit since the undo steps
        # began has recorded here, so a step it no longer reaches is never
        # given back
        self._steps[steps] = self._value
