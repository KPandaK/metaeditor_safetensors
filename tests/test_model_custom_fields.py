"""Which keys are custom fields, and which keys a custom field may take."""

from metaeditor_safetensors.models.custom_fields import (
    check_key,
    custom_fields,
    is_reserved_key,
)
from metaeditor_safetensors.models.modelspec import ModelSpec

FORM_KEYS = {"modelspec.title", "modelspec.author"}
HELD = {"modelspec.title": "T", "my.key": "v", " spaced ": "s"}


def test_modelspec_keys_come_from_the_modelspec_model():
    keys = ModelSpec.field_keys()
    assert {
        "modelspec.title",
        "modelspec.sai_model_spec",
        "modelspec.thumbnail",
    } <= keys
    assert all(key.startswith("modelspec.") for key in keys)
    assert len(keys) == len(ModelSpec.model_fields)


def test_custom_fields_are_the_keys_modelspec_does_not_define():
    """verifies: FLOW-CUSTOM-FIELDS-R01"""
    metadata = {
        "modelspec.title": "T",
        "ss_epochs": 10,
        "modelspec.unknown": "u",
        "Modelspec.Title": "x",
    }
    assert custom_fields(metadata) == [
        ("ss_epochs", 10),
        ("modelspec.unknown", "u"),
        ("Modelspec.Title", "x"),
    ]


def test_a_key_is_trimmed_before_it_is_checked():
    """verifies: FLOW-CUSTOM-FIELDS-R06"""
    assert check_key("  new.key \t", HELD, FORM_KEYS) == ("new.key", None)
    assert check_key(" my.key ", HELD, FORM_KEYS)[1] is not None


def test_an_empty_key_is_refused():
    """verifies: FLOW-CUSTOM-FIELDS-R07"""
    assert check_key("   ", HELD, FORM_KEYS) == ("", "A key is needed.")


def test_a_held_key_is_refused_unless_it_is_the_fields_own():
    """verifies: FLOW-CUSTOM-FIELDS-R08"""
    assert check_key("my.key", HELD, FORM_KEYS)[1] == (
        'The key "my.key" already exists.'
    )
    assert check_key("my.key", HELD, FORM_KEYS, own_key="my.key") == ("my.key", None)
    assert check_key("My.Key", HELD, FORM_KEYS) == ("My.Key", None)


def test_a_modelspec_key_is_refused_naming_where_to_edit_it():
    """verifies: FLOW-CUSTOM-FIELDS-R09"""
    _, in_form = check_key("modelspec.title", HELD, FORM_KEYS)
    assert (
        in_form
        == '"modelspec.title" is the ModelSpec field title. Edit it in the form.'
    )
    _, elsewhere = check_key("modelspec.architecture", HELD, FORM_KEYS)
    assert elsewhere is not None
    assert "architecture" in elsewhere and "raw metadata view" in elsewhere
    # Compared exactly: another spelling is a custom field
    assert check_key("Modelspec.Title", HELD, FORM_KEYS)[1] is None


def test_a_new_key_under_the_modelspec_prefix_is_refused():
    """verifies: FLOW-CUSTOM-FIELDS-R13"""
    _, message = check_key(" modelspec.unknown ", HELD, FORM_KEYS)
    assert message == (
        'Keys starting with "modelspec." belong to the ModelSpec. Choose another key.'
    )
    # A field a file already holds under the prefix keeps its own key
    held = {**HELD, "modelspec.unknown": "u"}
    assert check_key(
        "modelspec.unknown", held, FORM_KEYS, own_key="modelspec.unknown"
    ) == ("modelspec.unknown", None)
    # Only the exact prefix: another spelling is a custom field
    assert check_key("Modelspec.unknown", HELD, FORM_KEYS)[1] is None


def test_reserved_keys_are_undefined_keys_under_the_modelspec_prefix():
    """verifies: FLOW-CUSTOM-FIELDS-R13"""
    assert is_reserved_key("modelspec.unknown")
    assert not is_reserved_key("modelspec.title")
    assert not is_reserved_key("Modelspec.unknown")
    assert not is_reserved_key("my.key")
