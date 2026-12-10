"""The raw metadata view's text, and what an apply of it changes."""

import json

import pytest

from metaeditor_safetensors.models.raw_metadata import (
    RawChanges,
    RawMetadataError,
    changes,
    read_text,
    shown_values,
    to_text,
)

SHOWN = {"modelspec.title": "T", "ss_epochs": "10", " spaced ": "s"}


def refusal(text: str, shown_keys=SHOWN.keys()) -> str:
    with pytest.raises(RawMetadataError) as caught:
        read_text(text, shown_keys)
    return str(caught.value)


def test_values_that_are_not_strings_show_as_their_json_text():
    """verifies: FLOW-RAW-METADATA-R02"""
    shown = shown_values({"a": "text", "n": 10, "o": {"k": [1, True]}, "z": None})
    assert shown == {"a": "text", "n": "10", "o": '{"k": [1, true]}', "z": "null"}
    assert json.loads(to_text(shown)) == shown


def test_text_that_is_not_json_is_refused_with_line_and_column():
    """verifies: FLOW-RAW-METADATA-R04"""
    message = refusal('{\n  "a": "b",\n  "c" "d"\n}')
    assert "line 3, column 7" in message


def test_json_that_is_not_one_object_is_refused():
    """verifies: FLOW-RAW-METADATA-R05"""
    for text in ('["a", "b"]', '[["a", "b"]]', '"text"', "null"):
        assert "one JSON object" in refusal(text)


def test_a_value_that_is_not_a_string_is_refused_by_key():
    """verifies: FLOW-RAW-METADATA-R06"""
    for value in ("10", "null", "true", '["x"]', '{"k": "v"}'):
        message = refusal('{"ss_epochs": %s}' % value)
        assert '"ss_epochs"' in message and "must be a string" in message


def test_a_key_held_twice_is_refused_by_key():
    """verifies: FLOW-RAW-METADATA-R07"""
    message = refusal('{"a": "1", "modelspec.title": "T", "a": "2"}')
    assert message == 'The key "a" appears more than once.'


def test_a_key_twice_inside_a_nested_object_is_a_value_problem():
    message = refusal('{"o": {"k": "1", "k": "2"}}')
    assert '"o"' in message and "must be a string" in message


def test_an_added_key_that_is_empty_or_spaced_is_refused():
    """verifies: FLOW-RAW-METADATA-R08"""
    assert "A key is needed" in refusal('{"": "v"}')
    assert "A key is needed" in refusal('{"  ": "v"}')
    assert refusal('{" trigger": "v"}') == (
        'The key " trigger" has spaces at its start or end.'
    )
    assert "spaces" in refusal('{"trigger\\t": "v"}')
    # A key the view showed is accepted, whatever it holds
    assert read_text('{" spaced ": "s2"}', SHOWN.keys()) == {" spaced ": "s2"}
    assert read_text('{"": "v"}', [""]) == {"": "v"}


def test_an_added_key_under_the_modelspec_prefix_is_refused_by_key():
    """verifies: FLOW-RAW-METADATA-R16"""
    message = refusal('{"modelspec.trigger": "v"}')
    assert '"modelspec.trigger" is not a ModelSpec field' in message
    # ModelSpec fields are accepted, shown or not, and so are other cases
    assert read_text(
        '{"modelspec.architecture": "a", "Modelspec.Trigger": "b"}', []
    ) == {"modelspec.architecture": "a", "Modelspec.Trigger": "b"}
    # A key under the prefix the view showed stays
    assert read_text('{"modelspec.mine": "v"}', ["modelspec.mine"]) == {
        "modelspec.mine": "v"
    }


def test_keys_and_values_are_held_exactly_as_written():
    """verifies: FLOW-RAW-METADATA-R10"""
    text = '{"Key.Case": "", "multi": "a\\nb  ", "unicode": "café"}'
    assert read_text(text, []) == {"Key.Case": "", "multi": "a\nb  ", "unicode": "café"}


def test_only_what_the_user_changed_is_a_change():
    """verifies: FLOW-RAW-METADATA-R09"""
    shown = {"a": "1", "b": "2", "n": "10", "gone": "x", "old": "same"}
    edited = {"new": "v", "n": "10", "b": "3", "a": "1", "renamed": "same"}
    assert changes(shown, edited) == RawChanges(
        renamed=[("old", "renamed")],
        removed=["gone"],
        values={"b": "3", "renamed": "same", "new": "v"},
    )


def test_reordering_or_reformatting_is_no_change():
    """verifies: FLOW-RAW-METADATA-R12"""
    shown = {"a": "1", "b": "2"}
    edited = read_text('{"b":"2",\n\n   "a":"1"}', shown.keys())
    assert not changes(shown, edited)


def test_characters_an_editor_would_change_are_shown_escaped():
    """verifies: FLOW-RAW-METADATA-R01"""
    shown = {
        "nbsp": "a\u00a0b",
        "line\u2028key": "c\u2028d\u2029e",
        "frame": "\ufdd0f\ufdd1",
        "surrogates": "\ud800 \udfff",
    }
    text = to_text(shown)
    codes = ("00a0", "2028", "2029", "fdd0", "fdd1", "d800", "dfff")
    assert not {chr(int(code, 16)) for code in codes} & set(text)
    for code in codes:
        assert "\\u" + code in text
    assert read_text(text, shown.keys()) == shown
