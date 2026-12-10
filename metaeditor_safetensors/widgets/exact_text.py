"""Show a value in a Qt text box and read the user's edits back into it
without changing a character the user did not touch.

Qt's document holds each line break as its own paragraph mark, so a text
box cannot show some characters as they are. A probe of setPlainText and
the raw text over U+0000 to U+FFFF finds that "\\r\\n", "\\r", U+2029,
U+FDD0 and U+FDD1 all show as a line break, that an unpaired surrogate is
dropped, and that a surrogate pair shows as the one character it encodes.
Every other character shows as it is.

So the box shows the value's shown text, and an edit is spliced into the
value itself: only the parts of the shown text that changed are replaced,
and the rest of the value stays exactly as it was.
"""

import re
from bisect import bisect_right
from difflib import SequenceMatcher
from typing import List, Tuple, Union

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit

TextBox = Union[QTextEdit, QPlainTextEdit]

PARAGRAPH_SEPARATOR = "\u2029"

_BREAKS = frozenset("\r\u2029\ufdd0\ufdd1")
# What a text box shows other than as it is; a lone "\n" shows as itself
_SPECIAL = re.compile(
    r"\r\n|[\r\u2029\ufdd0\ufdd1]|[\ud800-\udbff][\udc00-\udfff]|[\ud800-\udfff]"
)
# A line break, or the text between two
_TOKEN = re.compile(r"\n|[^\n]+")
# The most old tokens times new tokens an edit is matched over; matching
# grows much faster than that product, and runs on each keystroke
MATCH_LIMIT = 10_000


def value_text(edit: TextBox) -> str:
    """The text a box shows, with each line break as "\\n".

    The raw text keeps a no-break space and a line separator that
    toPlainText would change; only Qt's paragraph mark is a line break.
    """
    return edit.document().toRawText().replace(PARAGRAPH_SEPARATOR, "\n")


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


def _tokens(text: str) -> Tuple[List[str], List[int]]:
    """The line breaks and the runs of text between them, and where each
    starts, ending with the text's length."""
    tokens = _TOKEN.findall(text)
    starts = [0]
    for token in tokens:
        starts.append(starts[-1] + len(token))
    return tokens, starts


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


def splice(value: str, before: Shown, after: str) -> str:
    """The value after the user changed the box from before.text to after.

    Only what changed between the two texts is replaced: the lines and line
    breaks the two share keep the value's own characters, so even an edit
    that changes two places at once, such as moving text by dragging it,
    leaves what lies between them alone. When a change sits beside a
    character it repeats, which side it lands on is a guess, as in any
    text diff.
    """
    old = before.text
    limit = min(len(old), len(after))
    start = _common_prefix(old, after, limit)
    end = _common_suffix(old, after, limit - start)
    old_tokens, old_starts = _tokens(old[start : len(old) - end])
    new_middle = after[start : len(after) - end]
    new_tokens, new_starts = _tokens(new_middle)

    pieces = [(True, value[: before.origin(start)])]
    if len(old_tokens) * len(new_tokens) > MATCH_LIMIT:
        # Too many lines to match while the user types: the whole changed
        # part is new, and the common start and end are still kept exactly
        pieces.append((False, new_middle))
    else:
        matcher = SequenceMatcher(None, old_tokens, new_tokens, autojunk=False)
        for tag, old_from, old_to, new_from, new_to in matcher.get_opcodes():
            if tag == "equal":
                first = before.origin(start + old_starts[old_from])
                last = before.origin(start + old_starts[old_to])
                pieces.append((True, value[first:last]))
            else:
                pieces.append(
                    (False, new_middle[new_starts[new_from] : new_starts[new_to]])
                )
    pieces.append((True, value[before.origin(len(old) - end) :]))
    return _join(pieces)


class ExactText:
    """A value shown in a text box, kept exactly outside the user's edits.

    Call value() on every change of the box, so each edit is spliced in on
    its own.
    """

    def __init__(self, edit: TextBox):
        self._edit = edit
        self._value = ""
        self._shown = Shown("")

    def show(self, value: str):
        """Hold value, and show it unless the box shows it already, so the
        cursor stays where it is while the user types."""
        if value != self._value:
            self._value = value
            self._shown = Shown(value)
        if value_text(self._edit) != self._shown.text:
            blocker = QSignalBlocker(self._edit)
            self._edit.setPlainText(self._shown.text)
            blocker.unblock()

    def value(self) -> str:
        """The value, with what the user has typed in the box spliced in."""
        typed = value_text(self._edit)
        if typed != self._shown.text:
            self._value = splice(self._value, self._shown, typed)
            self._shown = Shown(self._value)
        return self._value
