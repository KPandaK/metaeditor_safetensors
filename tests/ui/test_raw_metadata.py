"""Viewing and editing the raw metadata, driven through the window."""

import base64
import json
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from metaeditor_safetensors.services.safetensors_service import SafetensorsService

from ..model_files import read_metadata, write_model_file

FILE = {
    "modelspec.sai_model_spec": "1.0.1",
    "modelspec.architecture": "stable-diffusion-xl-v1-base",
    "modelspec.implementation": "sgm",
    "modelspec.title": "Raw Model",
    "modelspec.resolution": "1024x1024",
    "modelspec.author": "Tester",
    "modelspec.description": "A test model",
    "modelspec.date": "2026-01-02T03:04:05",
    "modelspec.not_in_the_spec": "mine",
    " spaced ": "from another tool",
    "ss_network_dim": "32",
    "ss_epochs": 10,
    "ss_tags": {"style": 3},
}


def open_file(ui, tmp_path, metadata=FILE):
    path = write_model_file(tmp_path / "raw.safetensors", metadata)
    ui.open(path)
    return path


def shown(ui) -> dict:
    data: dict = json.loads(ui.raw_metadata_text)
    return data


def edit(ui, **changes):
    """Edit the shown JSON: a key set to None is removed."""
    data = shown(ui)
    for key, value in changes.items():
        if value is None:
            del data[key]
        else:
            data[key] = value
    ui.edit_raw_metadata(json.dumps(data, indent=2))


def thumbnail_uri(folder, size=320) -> str:
    """A PNG of noise, which compresses badly: about 300 KB as a data URI."""
    image = QImage(size, size, QImage.Format.Format_RGB32)
    for y in range(size):
        for x in range(size):
            image.setPixel(x, y, (x * 7919 + y * 104729) * 2654435761 % 0xFFFFFF)
    path = folder / "thumbnail.png"
    image.save(str(path))
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def test_the_view_shows_all_metadata_unsaved_changes_included(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R01, verifies: FLOW-RAW-METADATA-R02
    verifies: PRD-METAEDITOR-R09
    """
    open_file(ui, tmp_path)
    ui.type_into("title", "Edited Title")
    ui.add_custom_field("trigger", "a word")

    ui.press("Ctrl+Shift+R")
    ui.screenshot("raw-metadata-view")

    assert ui.raw_metadata_shown
    assert shown(ui) == {
        **FILE,
        "modelspec.title": "Edited Title",
        "ss_epochs": "10",
        "ss_tags": '{"style": 3}',
        "trigger": "a word",
    }
    # The notice still names the values that are not strings
    assert ui.non_string_notice == "2 value(s) will be saved as text"


def test_the_view_opens_from_the_menu_and_shows_a_real_size_thumbnail(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R01"""
    uri = thumbnail_uri(tmp_path)
    assert len(uri) > 150_000
    open_file(ui, tmp_path, {**FILE, "modelspec.thumbnail": uri})

    started = time.perf_counter()
    ui.menu("View/View Raw Metadata")
    opened = time.perf_counter() - started

    assert shown(ui)["modelspec.thumbnail"] == uri
    # Generous: a rich-text editor takes many seconds on a value this long
    assert opened < 5

    edit(ui, **{"modelspec.title": "With Thumbnail"})
    ui.apply_raw_metadata()
    assert not ui.raw_metadata_shown
    assert ui.text_of("title") == "With Thumbnail"
    assert ui.app.model.get_value("modelspec.thumbnail") == uri


def test_the_form_waits_while_the_view_is_open(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R03"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")

    ui.press_key_in("author", Qt.Key.Key_X)
    assert ui.text_of("author") == "Tester"
    assert not ui.has_unsaved_changes

    ui.close_raw_metadata()
    assert not ui.raw_metadata_shown
    # The same key reaches the form once the view is closed
    ui.press_key_in("author", Qt.Key.Key_X)
    assert ui.text_of("author") != "Tester"


def assert_refused(ui, text: str, message_part: str):
    """The view stays open with the text as typed and the metadata as held."""
    before = ui.app.model.get_all_data()
    ui.edit_raw_metadata(text)
    ui.apply_raw_metadata()
    ui.screenshot("raw-metadata-refused")
    assert ui.raw_metadata_shown
    assert ui.raw_metadata_text == text
    assert message_part in (ui.raw_metadata_error or "")
    assert ui.app.model.get_all_data() == before
    assert not ui.has_unsaved_changes


def test_text_that_is_not_json_is_refused_at_its_line_and_column(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R04"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    text = ui.raw_metadata_text.replace('"Raw Model",', '"Raw Model"', 1)

    line = text.splitlines().index('  "modelspec.resolution": "1024x1024",') + 1
    assert_refused(ui, text, f"line {line}, column 3")


def test_json_that_is_not_one_object_is_refused(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R05"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    assert_refused(ui, '[{"modelspec.title": "x"}]', "must be one JSON object")


def test_a_value_that_is_not_a_string_is_refused_by_key(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R06"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    text = ui.raw_metadata_text.replace(
        '"ss_network_dim": "32"', '"ss_network_dim": 64'
    )
    assert_refused(ui, text, 'The value of "ss_network_dim" is not text')


def test_a_key_twice_is_refused_by_key(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R07"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    text = ui.raw_metadata_text.replace(
        '"ss_network_dim": "32"', '"ss_network_dim": "32",\n  "ss_network_dim": "64"'
    )
    assert_refused(ui, text, 'The key "ss_network_dim" appears more than once.')


def test_an_added_or_renamed_key_must_have_no_spaces_at_its_ends(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R08"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    text = ui.raw_metadata_text
    assert_refused(ui, text.replace('"ss_network_dim"', '"ss_network_dim "'), "spaces")
    assert_refused(ui, text.replace('"ss_network_dim"', '""'), "A key is needed")

    # A key with spaces the file already holds stays, and its value can change
    ui.edit_raw_metadata(text)
    edit(ui, **{" spaced ": "edited"})
    ui.apply_raw_metadata()
    assert not ui.raw_metadata_shown
    assert ui.app.model.get_value(" spaced ") == "edited"


def test_an_added_key_under_the_modelspec_prefix_is_refused(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R16"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    text = ui.raw_metadata_text
    assert_refused(
        ui,
        text.replace('"ss_network_dim"', '"modelspec.network_dim"'),
        '"modelspec.network_dim" is not a ModelSpec field',
    )

    # One the file already holds stays editable; a ModelSpec field is accepted
    ui.edit_raw_metadata(text)
    edit(
        ui,
        **{"modelspec.not_in_the_spec": "edited", "modelspec.prediction_type": "v"},
    )
    ui.apply_raw_metadata()
    assert not ui.raw_metadata_shown
    assert ui.app.model.get_value("modelspec.not_in_the_spec") == "edited"
    assert ui.app.model.get_value("modelspec.prediction_type") == "v"


def test_apply_changes_only_what_the_user_changed(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R09, verifies: FLOW-RAW-METADATA-R10
    verifies: PRD-METAEDITOR-R12
    """
    path = open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")

    data = shown(ui)
    data["modelspec.author"] = "  Someone Else  "
    data["empty"] = ""
    del data["modelspec.description"]
    data = {("network_dim" if k == "ss_network_dim" else k): v for k, v in data.items()}
    ui.edit_raw_metadata(json.dumps(data, indent=2))
    ui.apply_raw_metadata()
    ui.screenshot("raw-metadata-applied")

    held = ui.app.model.get_all_data()
    expected = dict(FILE)
    expected["modelspec.author"] = "  Someone Else  "
    del expected["modelspec.description"]
    expected = {
        ("network_dim" if k == "ss_network_dim" else k): v for k, v in expected.items()
    }
    expected["empty"] = ""
    assert held == expected
    # Values left alone are held as they were, not as the text showed them
    assert held["ss_epochs"] == 10 and held["ss_tags"] == {"style": 3}
    assert ui.non_string_notice == "2 value(s) will be saved as text"
    # A renamed key keeps its place
    assert list(held).index("network_dim") == list(FILE).index("ss_network_dim") - 1

    ui.press("Ctrl+S")
    assert read_metadata(path) == {
        **expected,
        "ss_epochs": "10",
        "ss_tags": '{"style": 3}',
    }


def test_an_edited_value_that_was_not_a_string_holds_the_text(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R10"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    edit(ui, ss_epochs="11")
    ui.apply_raw_metadata()

    assert ui.app.model.get_value("ss_epochs") == "11"
    assert ui.non_string_notice == "1 value(s) will be saved as text"


def test_after_apply_the_window_shows_the_result(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R11"""
    open_file(ui, tmp_path)
    assert ui.compliance == "Status: Compliant"
    ui.press("Ctrl+Shift+R")

    edit(
        ui,
        **{
            "modelspec.title": "Applied Title",
            "modelspec.architecture": None,
            "ss_network_dim": "64",
            "trigger": "a word",
        },
    )
    ui.apply_raw_metadata()
    ui.screenshot("raw-metadata-result")

    assert ui.has_unsaved_changes
    assert ui.text_of("title") == "Applied Title"
    assert ("ss_network_dim", "64") in ui.custom_fields
    assert ("trigger", "a word") in ui.custom_fields
    assert ui.compliance != "Status: Compliant"
    assert "architecture" in ui.compliance_details


def test_an_apply_that_changes_nothing_leaves_unsaved_changes_as_they_were(
    ui, tmp_path
):
    """verifies: FLOW-RAW-METADATA-R12"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    # Reordered and reformatted: the same keys and values
    ui.edit_raw_metadata(json.dumps(dict(reversed(list(shown(ui).items())))))
    ui.apply_raw_metadata()
    assert not ui.raw_metadata_shown
    assert not ui.has_unsaved_changes

    ui.type_into("title", "Unsaved")
    ui.press("Ctrl+Shift+R")
    ui.apply_raw_metadata()
    assert not ui.raw_metadata_shown
    assert ui.has_unsaved_changes
    assert ui.app.model.get_value("modelspec.title") == "Unsaved"


def test_a_value_the_modelspec_rejects_is_applied_and_named(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R13"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    edit(ui, **{"modelspec.resolution": "big"})
    ui.apply_raw_metadata()

    assert not ui.raw_metadata_shown
    assert ui.app.model.get_value("modelspec.resolution") == "big"
    assert "resolution" in ui.compliance_details


def test_closing_with_edits_asks_whether_to_discard_them(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R14"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    ui.close_raw_metadata()
    assert ui.prompts == []
    assert not ui.raw_metadata_shown

    ui.press("Ctrl+Shift+R")
    edit(ui, **{"modelspec.title": "Not Applied"})
    edited = ui.raw_metadata_text

    ui.answer_prompts("cancel")
    ui.close_raw_metadata()
    assert ui.prompts == ["discard raw edits"]
    assert ui.raw_metadata_shown
    assert ui.raw_metadata_text == edited

    ui.answer_prompts("discard")
    ui.close_raw_metadata()
    assert ui.prompts == ["discard raw edits"] * 2
    assert not ui.raw_metadata_shown
    assert ui.text_of("title") == "Raw Model"
    assert not ui.has_unsaved_changes


def test_the_view_does_not_open_with_no_file_or_during_a_save(
    ui, tmp_path, monkeypatch
):
    """verifies: FLOW-RAW-METADATA-R15"""
    action = ui.view.raw_metadata_action
    assert not action.isEnabled()
    ui.press("Ctrl+Shift+R")
    assert not ui.raw_metadata_shown

    open_file(ui, tmp_path)
    assert action.isEnabled()

    # The save stays running until the test ends it
    running = {}

    def hold_save(service, **kwargs):
        running.update(kwargs)
        return True

    monkeypatch.setattr(SafetensorsService, "write_metadata_async", hold_save)
    ui.type_into("title", "Saving")
    ui.press("Ctrl+S")
    assert running

    assert not action.isEnabled()
    ui.press("Ctrl+Shift+R")
    assert not ui.raw_metadata_shown

    running["success_callback"](running["filepath"])
    assert action.isEnabled()


def test_a_modelspec_field_refused_in_the_list_is_edited_in_the_view(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R09"""
    open_file(ui, tmp_path)
    ui.add_custom_field("modelspec.implementation", "diffusers")
    assert "View > View Raw Metadata" in (ui.custom_field_error() or "")

    ui.menu("View/View Raw Metadata")
    edit(ui, **{"modelspec.implementation": "diffusers"})
    ui.apply_raw_metadata()

    assert ui.app.model.get_value("modelspec.implementation") == "diffusers"
    assert ui.has_unsaved_changes


def test_typed_custom_fields_are_entered_before_the_view_opens(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R17"""
    open_file(ui, tmp_path)
    ui.type_new_custom_field("typed", "not added yet")
    ui.type_custom_key("ss_network_dim", "network_dim")
    ui.press("Ctrl+Shift+R")
    assert shown(ui)["typed"] == "not added yet"
    assert "network_dim" in shown(ui) and "ss_network_dim" not in shown(ui)
    assert "left out" not in ui.status_message
    ui.close_raw_metadata()
    assert ("typed", "not added yet") in ui.custom_fields
    assert ui.new_custom_field == ("", "")


def test_a_refused_typed_key_is_left_out_of_the_view(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R18"""
    open_file(ui, tmp_path)
    ui.type_new_custom_field("modelspec.author", "refused")
    ui.type_custom_key("ss_network_dim", "modelspec.network_dim")

    ui.press("Ctrl+Shift+R")
    assert ui.raw_metadata_shown
    assert "left out" in ui.status_message
    assert shown(ui)["modelspec.author"] == "Tester"
    assert "modelspec.network_dim" not in shown(ui)
    assert "ss_network_dim" in shown(ui)
    ui.close_raw_metadata()

    assert ui.new_custom_field == ("modelspec.author", "refused")
    assert "Edit it in the form" in (ui.custom_field_error() or "")
    assert ("modelspec.network_dim", "32") in ui.custom_fields
    assert ui.custom_field_error("ss_network_dim") is not None


def test_apply_refuses_when_the_metadata_changed_under_the_view(ui, tmp_path):
    # Where the menu bar stays usable under the view (macOS), another file
    # can open while it shows; its edits must not land on that file
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    edit(ui, **{"modelspec.title": "For the first file"})

    other = write_model_file(tmp_path / "other.safetensors", {"a": "b"})
    ui.open(other)
    ui.apply_raw_metadata()

    assert ui.raw_metadata_shown
    assert "changed while this view was open" in (ui.raw_metadata_error or "")
    assert ui.app.model.get_all_data() == {"a": "b"}


def test_values_an_editor_would_change_survive_apply(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R09, verifies: FLOW-RAW-METADATA-R12
    verifies: FLOW-RAW-METADATA-R14
    """
    odd = {"nbsp": "no\u00a0break", "lines": "one\u2028two\u2029three"}
    path = open_file(ui, tmp_path, {**FILE, **odd})

    # Untouched: closing asks nothing, and applying changes nothing
    ui.press("Ctrl+Shift+R")
    ui.close_raw_metadata()
    assert ui.prompts == []
    ui.press("Ctrl+Shift+R")
    ui.apply_raw_metadata()
    assert not ui.raw_metadata_shown
    assert not ui.has_unsaved_changes

    # An edit elsewhere keeps them exactly
    ui.press("Ctrl+Shift+R")
    edit(ui, **{"modelspec.title": "Edited"})
    ui.apply_raw_metadata()
    assert not ui.raw_metadata_shown
    ui.press("Ctrl+S")
    saved = read_metadata(path)
    assert saved["nbsp"] == odd["nbsp"] and saved["lines"] == odd["lines"]
    assert saved["modelspec.title"] == "Edited"


def test_text_typed_in_the_view_is_applied_as_typed(ui, tmp_path):
    """verifies: FLOW-RAW-METADATA-R10"""
    open_file(ui, tmp_path)
    ui.press("Ctrl+Shift+R")
    text = ui.raw_metadata_text.replace(
        '"modelspec.title": "Raw Model"', '"modelspec.title": "Raw\u00a0Model"'
    )
    ui.edit_raw_metadata(text)
    assert ui.raw_metadata_text == text
    ui.apply_raw_metadata()
    assert ui.app.model.get_value("modelspec.title") == "Raw\u00a0Model"
