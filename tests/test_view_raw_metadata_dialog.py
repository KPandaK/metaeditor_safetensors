"""
Tests for RawMetadataDialog
===========================

The view's editor holds the text the view shows without changing a
character of it, so an untouched view is not edited and gives back every
value as it was shown.
"""

import pytest

from metaeditor_safetensors.models.raw_metadata import changes, read_text, to_text
from metaeditor_safetensors.views.raw_metadata_dialog import RawMetadataDialog
from metaeditor_safetensors.widgets.exact_text import shown as box_shows

# Characters Qt's editor turns into line breaks or drops when held raw.
# A file never holds a high surrogate just before a low one: JSON reads
# that pair as one character
ALTERED = ["\u2029", "\ufdd0", "\ufdd1", "\ud800", "\udbff", "\udc00", "\udfff"]
# Every other character a value can hold, outside the surrogates, and some
# beyond the Basic Multilingual Plane
EVERY_OTHER = "".join(
    chr(code)
    for code in [*range(0x1, 0xD800), *range(0xE000, 0x10000), 0x1F600, 0x10FFFF]
)


def opened(qtbot, shown: dict) -> RawMetadataDialog:
    dialog = RawMetadataDialog(to_text(shown))
    qtbot.addWidget(dialog)
    return dialog


@pytest.mark.parametrize("char", ALTERED, ids=lambda c: f"U+{ord(c):04X}")
def test_an_untouched_view_gives_back_a_character_the_editor_alters(qtbot, char):
    """verifies: FLOW-RAW-METADATA-R14, FLOW-RAW-METADATA-R09"""
    shown = {f"key{char}": f"a{char}b"}
    dialog = opened(qtbot, shown)
    assert not dialog.is_edited()
    assert read_text(dialog.text(), shown.keys()) == shown


def test_an_untouched_view_gives_back_every_character(qtbot):
    """verifies: FLOW-RAW-METADATA-R14, FLOW-RAW-METADATA-R09"""
    shown = {"every": EVERY_OTHER, "altered": "|".join(ALTERED)}
    # The text holds nothing a text box shows other than as it is
    assert box_shows(to_text(shown)).text == to_text(shown)
    dialog = opened(qtbot, shown)
    assert not dialog.is_edited()
    edited = read_text(dialog.text(), shown.keys())
    assert edited == shown
    assert not changes(shown, edited)
