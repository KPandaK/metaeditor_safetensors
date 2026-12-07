"""
Tests for the widget binding converters
=======================================

Every value a form widget gives the metadata is a string, and a widget that
shows nothing set gives nothing.
"""

from PySide6.QtCore import QDate, QDateTime, QTime

from metaeditor_safetensors.services.widget_binding_service import (
    datetime_to_iso_string,
    iso_string_to_datetime,
    normalize_tags,
    tags_to_string,
)
from metaeditor_safetensors.widgets.optional_date_time_edit import (
    NO_DATE,
    OptionalDateTimeEdit,
)


def test_missing_or_unreadable_date_shows_no_date():
    """verifies: PRD-METAEDITOR-R01"""
    assert iso_string_to_datetime("") == NO_DATE
    assert iso_string_to_datetime(None) == NO_DATE
    assert iso_string_to_datetime("not a date") == NO_DATE


def test_no_date_writes_nothing():
    """verifies: PRD-METAEDITOR-R01"""
    assert datetime_to_iso_string(NO_DATE) == ""


def test_date_round_trips_as_a_string():
    """verifies: PRD-METAEDITOR-R06"""
    dt = QDateTime(QDate(2024, 5, 6), QTime(7, 8, 9))
    text = datetime_to_iso_string(dt)

    assert text == "2024-05-06T07:08:09.000"
    assert iso_string_to_datetime(text) == dt


def test_date_widget_starts_with_no_date(qtbot):
    """verifies: PRD-METAEDITOR-R01"""
    widget = OptionalDateTimeEdit()
    qtbot.addWidget(widget)

    assert not widget.has_date()
    assert widget.text() == "No date"


def test_tags_are_one_comma_separated_string():
    """verifies: PRD-METAEDITOR-R06"""
    assert normalize_tags("anime, style ,, lora ") == "anime, style, lora"
    assert normalize_tags(["a", " b "]) == "a, b"
    assert normalize_tags("") == ""
    assert tags_to_string(["a", "b"]) == "a, b"
    assert tags_to_string("a,b") == "a,b"
