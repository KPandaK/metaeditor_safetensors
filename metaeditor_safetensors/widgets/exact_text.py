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
from bisect import bisect_left, bisect_right
from collections import Counter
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
# A line with its line break, or the last line without one
_LINE = re.compile(r"[^\n]*\n|[^\n]+")
# The most steps the fewest-edits match of a stretch with no line unique to
# both sides may take, about 15 ms; past it, its lines are matched greedily
EDIT_LIMIT = 50_000


def value_text(edit: TextBox) -> str:
    """The text a box shows, with each line break as "\\n".

    The raw text keeps a no-break space and a line separator that
    toPlainText would change; only Qt's paragraph mark is a line break.
    It is read through a cursor, not the box's document: with the form's
    boxes read on every keystroke, taking the document from Python crashed
    the test run on Windows (PySide6 6.12).
    """
    cursor = edit.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    return cursor.selectedText().replace(PARAGRAPH_SEPARATOR, "\n")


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


def _lines(text: str) -> Tuple[List[str], List[int]]:
    """The lines of text, each with its line break, and where each starts."""
    lines = _LINE.findall(text)
    starts = []
    at = 0
    for line in lines:
        starts.append(at)
        at += len(line)
    return lines, starts


def _increasing(pairs: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """The longest run of pairs, in their order, whose first items increase."""
    tails: List[int] = []  # index in pairs ending the best run of each length
    back = [-1] * len(pairs)
    for n, (old, _) in enumerate(pairs):
        size = bisect_left(tails, old, key=lambda t: pairs[t][0])
        back[n] = tails[size - 1] if size else -1
        if size == len(tails):
            tails.append(n)
        else:
            tails[size] = n
    run = []
    n = tails[-1] if tails else -1
    while n != -1:
        run.append(pairs[n])
        n = back[n]
    return run[::-1]


def _unique_anchors(
    a: List[str], b: List[str], a0: int, a1: int, b0: int, b1: int
) -> List[Tuple[int, int]]:
    """Lines that occur once in a[a0:a1] and once in b[b0:b1], as many of
    them as keep their order on both sides."""
    count_a = Counter(a[a0:a1])
    count_b = Counter(b[b0:b1])
    where_a = {a[i]: i for i in range(a0, a1) if count_a[a[i]] == 1}
    pairs = [
        (where_a[b[j]], j)
        for j in range(b0, b1)
        if count_b[b[j]] == 1 and b[j] in where_a
    ]
    return _increasing(pairs)


def _fewest_edits(
    a: List[str], b: List[str], a0: int, a1: int, b0: int, b1: int
) -> Optional[List[Tuple[int, int]]]:
    """Pairs of equal lines of a[a0:a1] and b[b0:b1] that leave the fewest
    lines to add and remove (Myers' diff), or None past EDIT_LIMIT steps.

    Its cost grows with the lines the user changed, not the lines repeated,
    so a moved block keeps every line it passes over.
    """
    n, m = a1 - a0, b1 - b0
    # For each diagonal k = x - y, the furthest x reached with d edits
    reach: Dict[int, int] = {1: 0}
    trace: List[Dict[int, int]] = []
    steps = 0
    for d in range(n + m + 1):
        before, reach = reach, {}
        for k in range(-d, d + 1, 2):
            if k == -d or (k != d and before[k - 1] < before[k + 1]):
                x = before[k + 1]
            else:
                x = before[k - 1] + 1
            y = x - k
            steps += 1
            while x < n and y < m and a[a0 + x] == b[b0 + y]:
                x, y = x + 1, y + 1
                steps += 1
            reach[k] = x
            if x >= n and y >= m:
                trace.append(reach)
                return _edit_pairs(trace, n, m, a0, b0)
        trace.append(reach)
        if steps > EDIT_LIMIT:
            return None
    return None


def _edit_pairs(
    trace: List[Dict[int, int]], x: int, y: int, a0: int, b0: int
) -> List[Tuple[int, int]]:
    """Walk the fewest-edits trace back from its end, collecting the pairs
    of equal lines it passed along."""
    pairs = []
    for d in range(len(trace) - 1, 0, -1):
        before = trace[d - 1]
        k = x - y
        if k == -d or (k != d and before[k - 1] < before[k + 1]):
            k_from = k + 1
        else:
            k_from = k - 1
        x_from = before[k_from]
        y_from = x_from - k_from
        while x > x_from and y > y_from:
            x, y = x - 1, y - 1
            pairs.append((a0 + x, b0 + y))
        x, y = x_from, y_from
    while x > 0 and y > 0:
        x, y = x - 1, y - 1
        pairs.append((a0 + x, b0 + y))
    return pairs


def _greedy(
    a: List[str], b: List[str], a0: int, a1: int, b0: int, b1: int
) -> List[Tuple[int, int]]:
    """Match each line of a[a0:a1] to the next equal line of b[b0:b1]."""
    where_b: Dict[str, List[int]] = {}
    for j in range(b0, b1):
        where_b.setdefault(b[j], []).append(j)
    pairs = []
    next_b = b0
    for i in range(a0, a1):
        places = where_b.get(a[i])
        if places:
            k = bisect_left(places, next_b)
            if k < len(places):
                pairs.append((i, places[k]))
                next_b = places[k] + 1
    return pairs


def _match_lines(a: List[str], b: List[str]) -> List[Tuple[int, int]]:
    """Pairs of equal lines of a and b, in order on both sides.

    A patience diff: the common start and end of each stretch match, then
    lines unique to both sides anchor it and the stretches between anchors
    are matched the same way. A stretch with no unique line is matched by
    the fewest edits, which costs about its length times the lines changed,
    so a moved line keeps every line it passes over. Only when that passes
    EDIT_LIMIT, as when most of a long value is replaced, is the stretch
    matched greedily, which can leave equal lines unmatched.
    """
    pairs: List[Tuple[int, int]] = []
    stretches = [(0, len(a), 0, len(b))]
    while stretches:
        a0, a1, b0, b1 = stretches.pop()
        while a0 < a1 and b0 < b1 and a[a0] == b[b0]:
            pairs.append((a0, b0))
            a0, b0 = a0 + 1, b0 + 1
        while a0 < a1 and b0 < b1 and a[a1 - 1] == b[b1 - 1]:
            a1, b1 = a1 - 1, b1 - 1
            pairs.append((a1, b1))
        if a0 == a1 or b0 == b1:
            continue
        anchors = _unique_anchors(a, b, a0, a1, b0, b1)
        if anchors:
            for i, j in anchors:
                pairs.append((i, j))
                stretches.append((a0, i, b0, j))
                a0, b0 = i + 1, j + 1
            stretches.append((a0, a1, b0, b1))
        else:
            fewest = _fewest_edits(a, b, a0, a1, b0, b1)
            if fewest is None:
                fewest = _greedy(a, b, a0, a1, b0, b1)
            pairs.extend(fewest)
    pairs.sort()
    return pairs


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

    Only what changed between the two texts is replaced: the text and the
    whole lines the two share keep the value's own characters, so even an
    edit that changes two places at once, such as moving a line by dragging
    it, leaves what lies between them alone. When a change sits beside a
    character it repeats, which side it lands on is a guess, as in any
    text diff.
    """
    old = before.text
    limit = min(len(old), len(after))
    start = _common_prefix(old, after, limit)
    end = _common_suffix(old, after, limit - start)
    old_lines, old_starts = _lines(old[start : len(old) - end])
    new_lines, new_starts = _lines(after[start : len(after) - end])

    # Stretches the two texts share: (where in old, where in after, length)
    shared = [(0, 0, start)]
    for i, j in _match_lines(old_lines, new_lines):
        shared.append((start + old_starts[i], start + new_starts[j], len(old_lines[i])))
    shared.append((len(old) - end, len(after) - end, end))

    pieces: List[Tuple[bool, str]] = []

    def keep(old_from: int, old_to: int):
        pieces.append((True, value[before.origin(old_from) : before.origin(old_to)]))

    old_at = new_at = 0
    for old_from, new_from, size in shared:
        # Between two shared stretches, keep what the changed part's own
        # start and end still share
        gap_old = old[old_at:old_from]
        gap_new = after[new_at:new_from]
        gap_limit = min(len(gap_old), len(gap_new))
        head = _common_prefix(gap_old, gap_new, gap_limit)
        tail = _common_suffix(gap_old, gap_new, gap_limit - head)
        keep(old_at, old_at + head)
        pieces.append((False, gap_new[head : len(gap_new) - tail]))
        keep(old_from - tail, old_from)
        keep(old_from, old_from + size)
        old_at, new_at = old_from + size, new_from + size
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
