"""Managing custom fields in the form, driven through its widgets."""

from PySide6.QtCore import Qt

from metaeditor_safetensors.controllers import main_controller

from ..model_files import read_metadata, write_model_file

FILE = {
    "modelspec.title": "Custom Model",
    "modelspec.architecture": "stable-diffusion-xl-v1-base",
    "Modelspec.Title": "not the title",
    "modelspec.not_in_the_spec": "mine",
    "ss_network_dim": "32",
    "my.notes": "first line",
}


def open_file(ui, tmp_path, metadata=FILE):
    path = write_model_file(tmp_path / "custom.safetensors", metadata)
    ui.open(path)
    return path


def test_the_list_shows_every_custom_field_and_no_modelspec_field(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R01"""
    open_file(ui, tmp_path)
    ui.scroll_to_new_custom_field()
    ui.screenshot("custom-fields-listed")

    assert ui.custom_fields == [
        ("Modelspec.Title", "not the title"),
        ("modelspec.not_in_the_spec", "mine"),
        ("ss_network_dim", "32"),
        ("my.notes", "first line"),
    ]
    assert not ui.has_unsaved_changes


def test_adding_a_field_holds_it_and_saves_it(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R02, verifies: FLOW-CUSTOM-FIELDS-R06
    verifies: FLOW-CUSTOM-FIELDS-R11, verifies: PRD-METAEDITOR-R07
    """
    path = open_file(ui, tmp_path)

    ui.add_custom_field("  trigger  ", "a word")
    ui.scroll_to_new_custom_field()
    ui.screenshot("custom-field-added")

    assert ("trigger", "a word") in ui.custom_fields
    assert ui.new_custom_field == ("", "")
    assert ui.has_unsaved_changes
    ui.press("Ctrl+S")
    assert read_metadata(path) == {**FILE, "trigger": "a word"}


def test_a_value_holds_exactly_the_text_typed(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    path = open_file(ui, tmp_path)

    ui.set_custom_value("my.notes", "  line one\nline two\n")
    ui.press("Ctrl+S")

    assert read_metadata(path)["my.notes"] == "  line one\nline two\n"


def test_renaming_a_field_moves_its_value(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R04, verifies: FLOW-CUSTOM-FIELDS-R06
    verifies: PRD-METAEDITOR-R07
    """
    path = open_file(ui, tmp_path)

    ui.rename_custom_field("my.notes", " my.comments ")

    assert ui.custom_fields[-1] == ("my.comments", "first line")
    ui.press("Ctrl+S")
    saved = read_metadata(path)
    assert saved["my.comments"] == "first line"
    assert "my.notes" not in saved


def test_removing_a_field_removes_its_key(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R05, verifies: PRD-METAEDITOR-R07"""
    path = open_file(ui, tmp_path)

    ui.remove_custom_field("ss_network_dim")

    assert "ss_network_dim" not in dict(ui.custom_fields)
    ui.press("Ctrl+S")
    assert "ss_network_dim" not in read_metadata(path)


def test_an_empty_key_is_refused(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R07, verifies: FLOW-CUSTOM-FIELDS-R06"""
    open_file(ui, tmp_path)

    ui.add_custom_field("   ", "orphan value")
    ui.scroll_to_new_custom_field()
    ui.screenshot("custom-field-empty-key")
    assert ui.custom_field_error() == "A key is needed."
    assert ui.new_custom_field == ("   ", "orphan value")

    ui.rename_custom_field("my.notes", "  ")
    assert ui.custom_field_error("my.notes") == "A key is needed."

    assert not ui.has_unsaved_changes
    assert ui.app.model.get_all_data() == FILE


def test_a_key_already_held_is_refused(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R08"""
    open_file(ui, tmp_path)

    ui.add_custom_field("ss_network_dim", "64")
    assert ui.custom_field_error() == 'The key "ss_network_dim" already exists.'
    assert ui.new_custom_field == ("ss_network_dim", "64")

    ui.rename_custom_field("my.notes", "ss_network_dim")
    assert ui.custom_field_error("my.notes") == (
        'The key "ss_network_dim" already exists.'
    )
    assert ui.custom_fields[-1] == ("ss_network_dim", "first line")

    # Its own key, or a key differing only in letter case, is no clash
    ui.rename_custom_field("my.notes", "my.notes")
    assert ui.custom_field_error("my.notes") is None
    ui.add_custom_field("SS_Network_Dim", "64")
    assert ui.custom_field_error() is None
    assert ui.app.model.get_value("SS_Network_Dim") == "64"
    assert ui.app.model.get_value("ss_network_dim") == "32"


def test_a_modelspec_key_is_refused_with_where_to_edit_it(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R09"""
    open_file(ui, tmp_path)

    ui.add_custom_field("modelspec.author", "Me")
    ui.scroll_to_new_custom_field()
    ui.screenshot("custom-field-modelspec-key")
    assert ui.custom_field_error() == (
        '"modelspec.author" is the ModelSpec field author. Edit it in the form.'
    )

    ui.rename_custom_field("my.notes", "modelspec.resolution")
    assert ui.custom_field_error("my.notes") == (
        '"modelspec.resolution" is the ModelSpec field resolution. '
        "Edit it in the raw metadata view (View > View Raw Metadata)."
    )

    assert not ui.has_unsaved_changes
    assert ui.app.model.get_all_data() == FILE


def test_a_refused_key_can_be_corrected(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R04"""
    open_file(ui, tmp_path)

    ui.rename_custom_field("my.notes", "modelspec.title")
    assert ui.custom_field_error("my.notes") is not None
    ui.rename_custom_field("my.notes", "my.title")

    assert ui.custom_field_error("my.title") is None
    assert ui.custom_fields[-1] == ("my.title", "first line")


def test_an_empty_value_keeps_its_key(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R10"""
    path = open_file(ui, tmp_path)

    ui.add_custom_field("empty.on.add")
    ui.set_custom_value("my.notes", "")
    ui.press("Ctrl+S")

    saved = read_metadata(path)
    assert saved["empty.on.add"] == ""
    assert saved["my.notes"] == ""
    assert ("my.notes", "") in ui.custom_fields


def test_undoing_each_edit_leaves_no_unsaved_changes(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R11"""
    open_file(ui, tmp_path)

    ui.set_custom_value("my.notes", "changed")
    assert ui.has_unsaved_changes
    ui.set_custom_value("my.notes", "first line")
    assert not ui.has_unsaved_changes

    ui.rename_custom_field("my.notes", "my.renamed")
    assert ui.has_unsaved_changes
    ui.rename_custom_field("my.renamed", "my.notes")
    assert not ui.has_unsaved_changes

    ui.remove_custom_field("ss_network_dim")
    assert ui.has_unsaved_changes
    ui.add_custom_field("ss_network_dim", "32")
    assert not ui.has_unsaved_changes

    ui.add_custom_field("extra")
    assert ui.has_unsaved_changes
    ui.remove_custom_field("extra")
    assert not ui.has_unsaved_changes


def test_custom_fields_count_toward_compliance_never(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R11"""
    open_file(ui, tmp_path)
    before = ui.compliance_details

    ui.add_custom_field("my.extra", "x")

    assert ui.has_unsaved_changes
    assert ui.compliance_details == before


def test_a_value_that_is_not_a_string_shows_as_json_text(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R01, verifies: PRD-METAEDITOR-R13
    verifies: PRD-METAEDITOR-R12
    """
    path = open_file(ui, tmp_path, {**FILE, "ss_epochs": 10, "ss_tags": ["a", "b"]})
    assert ("ss_epochs", "10") in ui.custom_fields
    assert ("ss_tags", '["a", "b"]') in ui.custom_fields
    assert ui.non_string_notice == "2 value(s) will be saved as text"
    assert not ui.has_unsaved_changes

    ui.set_custom_value("ss_tags", "a, b")
    assert ui.non_string_notice == "1 value(s) will be saved as text"
    ui.press("Ctrl+S")

    saved = read_metadata(path)
    assert saved["ss_epochs"] == "10"
    assert saved["ss_tags"] == "a, b"


def test_the_list_cannot_be_edited_with_no_file_open(ui):
    """verifies: FLOW-OPEN-FILE-R01"""
    assert not ui.view.ui.custom_fields.isEnabled()


def test_a_new_file_starts_with_a_clean_list(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R01"""
    open_file(ui, tmp_path)
    # Refused, then taken back: the messages stay until another file opens
    ui.add_custom_field("modelspec.title", "typed")
    ui.type_new_custom_field("", "")
    ui.rename_custom_field("ss_network_dim", "")
    ui.type_custom_key("ss_network_dim", "ss_network_dim")
    assert ui.custom_field_error() is not None

    other = write_model_file(tmp_path / "other.safetensors", {"ss_network_dim": "8"})
    ui.open(other)

    assert ui.custom_fields == [("ss_network_dim", "8")]
    assert ui.new_custom_field == ("", "")
    assert ui.custom_field_error() is None
    assert ui.custom_field_error("ss_network_dim") is None


def test_clearing_a_form_field_removes_its_key(ui, tmp_path):
    """verifies: FLOW-EDIT-FORM-R02"""
    path = open_file(ui, tmp_path)

    ui.type_into("title", "")
    ui.press("Ctrl+S")

    assert "modelspec.title" not in read_metadata(path)


def test_a_short_window_scrolls_to_the_end_of_a_long_list(ui, tmp_path):
    ui.resize_window(1100, 500)
    open_file(ui, tmp_path)
    for number in range(6):
        ui.add_custom_field(f"extra.{number}", f"value {number}")
    ui.wait_until_settled()
    assert not ui.new_custom_field_fully_visible

    ui.scroll_to_new_custom_field()
    ui.screenshot("custom-fields-scrolled-to-end")

    assert ui.new_custom_field_fully_visible
    assert ui.custom_fields[-1] == ("extra.5", "value 5")


def test_a_refused_key_is_shown_as_typed_not_as_markup(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R08"""
    open_file(ui, tmp_path, {**FILE, "<b>bold</b>": "x"})

    ui.add_custom_field("<b>bold</b>", "y")

    label = ui.view.ui.custom_fields.new_error_label
    assert ui.custom_field_error() == 'The key "<b>bold</b>" already exists.'
    assert label.textFormat() == Qt.TextFormat.PlainText


def test_a_key_typed_without_enter_is_asked_about_before_closing(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R16, verifies: FLOW-CUSTOM-FIELDS-R11"""
    path = open_file(ui, tmp_path)
    ui.type_custom_key("my.notes", "my.renamed")

    ui.answer_prompts("cancel")
    ui.close_window()
    assert ui.prompts == ["unsaved changes"]
    assert ui.view.isVisible()

    ui.answer_prompts("save")
    ui.close_window()
    ui.wait_until_idle()
    saved = read_metadata(path)
    assert saved["my.renamed"] == "first line"
    assert "my.notes" not in saved


def test_a_key_typed_without_enter_is_saved(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R16"""
    path = open_file(ui, tmp_path)
    ui.type_custom_key("my.notes", "my.renamed")

    ui.press("Ctrl+S")

    assert "my.renamed" in read_metadata(path)


def test_a_refused_key_is_checked_again_when_the_metadata_changes(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R08"""
    path = open_file(ui, tmp_path)
    ui.rename_custom_field("my.notes", "ss_network_dim")
    assert ui.custom_field_error("my.notes") is not None

    ui.remove_custom_field("ss_network_dim")
    assert ui.custom_field_error("my.notes") is None

    ui.press("Ctrl+S")
    saved = read_metadata(path)
    assert saved["ss_network_dim"] == "first line"
    assert "my.notes" not in saved


def test_a_new_field_typed_without_add_is_saved(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R14, verifies: FLOW-CUSTOM-FIELDS-R11"""
    path = open_file(ui, tmp_path)
    ui.type_new_custom_field("trigger", "foo")

    ui.press("Ctrl+S")

    assert read_metadata(path)["trigger"] == "foo"
    assert ui.new_custom_field == ("", "")


def test_a_new_field_typed_without_add_is_asked_about_before_closing(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R14, verifies: FLOW-CUSTOM-FIELDS-R11"""
    open_file(ui, tmp_path)
    ui.type_new_custom_field("trigger", "foo")

    ui.answer_prompts("cancel")
    ui.close_window()

    assert ui.prompts == ["unsaved changes"]
    assert ui.view.isVisible()


def test_a_new_key_under_the_modelspec_prefix_is_refused(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R13"""
    path = open_file(ui, tmp_path)

    # A file's own key under the prefix stays listed and editable
    ui.set_custom_value("modelspec.not_in_the_spec", "still mine")
    ui.press("Ctrl+S")
    assert read_metadata(path)["modelspec.not_in_the_spec"] == "still mine"

    ui.add_custom_field("modelspec.my_extra", "x")
    ui.scroll_to_new_custom_field()
    ui.screenshot("custom-field-modelspec-prefix")
    message = (
        'Keys starting with "modelspec." belong to the ModelSpec. Choose another key.'
    )
    assert ui.custom_field_error() == message
    assert ui.new_custom_field == ("modelspec.my_extra", "x")

    ui.rename_custom_field("my.notes", "modelspec.notes")
    assert ui.custom_field_error("my.notes") == message
    assert "modelspec.my_extra" not in ui.app.model.get_all_data()
    assert "modelspec.notes" not in ui.app.model.get_all_data()


def test_a_new_field_typed_without_add_is_added_before_opening(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R14"""
    open_file(ui, tmp_path)
    ui.type_new_custom_field("trigger", "foo")
    other = write_model_file(tmp_path / "other.safetensors", {"x": "1"})

    ui.answer_prompts("cancel")
    ui.open(other)

    assert ui.prompts == ["unsaved changes"]
    assert ui.app.model.get_value("trigger") == "foo"


def test_a_refused_new_field_stops_save_open_and_close(ui, tmp_path, monkeypatch):
    """verifies: FLOW-CUSTOM-FIELDS-R15"""
    path = open_file(ui, tmp_path)
    before = path.read_bytes()
    ui.set_custom_value("my.notes", "edited")
    ui.type_new_custom_field("ss_network_dim", "64")
    refused = 'The key "ss_network_dim" already exists.'

    ui.press("Ctrl+S")
    ui.scroll_to_new_custom_field()
    ui.screenshot("custom-field-refused-stops-save")
    assert ui.custom_field_error() == refused
    assert ui.status_message.startswith("A custom field's key was refused")
    assert path.read_bytes() == before

    dialogs = []
    monkeypatch.setattr(
        main_controller.QFileDialog,
        "getSaveFileName",
        lambda *a, **k: dialogs.append(a) or ("", ""),
    )
    ui.press("Ctrl+Shift+S")
    assert dialogs == []

    other = write_model_file(tmp_path / "other.safetensors", {"x": "1"})
    ui.answer_prompts("discard")
    ui.open(other)
    ui.close_window()

    assert ui.prompts == []
    assert ui.view.isVisible()
    assert ui.app.model.get_value("my.notes") == "edited"
    assert ui.new_custom_field == ("ss_network_dim", "64")


def test_a_refused_typed_key_stops_save_open_and_close(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R15, verifies: FLOW-CUSTOM-FIELDS-R16"""
    path = open_file(ui, tmp_path)
    before = path.read_bytes()
    ui.set_custom_value("my.notes", "edited")
    ui.type_custom_key("my.notes", "ss_network_dim")

    ui.press("Ctrl+S")
    assert ui.custom_field_error("my.notes") == (
        'The key "ss_network_dim" already exists.'
    )
    assert path.read_bytes() == before

    other = write_model_file(tmp_path / "other.safetensors", {"x": "1"})
    ui.answer_prompts("discard")
    ui.open(other)
    ui.close_window()

    assert ui.prompts == []
    assert ui.view.isVisible()
    assert ui.app.model.get_value("my.notes") == "edited"


def test_typing_in_a_value_keeps_the_characters_not_touched(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    original = "no\u00a0break\u2028line\tend"
    path = open_file(ui, tmp_path, {**FILE, "my.notes": original})
    assert ("my.notes", original) in ui.custom_fields

    # Two characters: the second shows whether the box keeps its cursor
    ui.append_to_custom_value("my.notes", "!?")
    ui.press("Ctrl+S")

    assert read_metadata(path)["my.notes"] == original + "!?"


def test_typing_in_a_value_keeps_its_line_endings(ui, tmp_path):
    """verifies: FLOW-CUSTOM-FIELDS-R03"""
    path = open_file(ui, tmp_path, {**FILE, "my.notes": "line1\r\nline2"})

    ui.append_to_custom_value("my.notes", "!")
    ui.press("Ctrl+S")

    assert read_metadata(path)["my.notes"] == "line1\r\nline2!"
