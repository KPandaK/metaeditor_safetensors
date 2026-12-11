"""What a model creator does in the window, driven through its widgets."""

import hashlib

from metaeditor_safetensors.services import safetensors_service
from metaeditor_safetensors.services.safetensors_service import SafetensorsService

from ..model_files import (
    TENSOR_DATA,
    read_metadata,
    read_tensor_data,
    write_model_file,
)
from .driver import FIELDS

GOOD_HASH = "0x" + hashlib.sha256(TENSOR_DATA).hexdigest()

COMPLETE = {
    "modelspec.sai_model_spec": "1.0.1",
    "modelspec.architecture": "stable-diffusion-xl-v1-base",
    "modelspec.implementation": "sgm",
    "modelspec.title": "Good Model",
    "modelspec.resolution": "1024x1024",
    "modelspec.author": "Tester",
    "modelspec.description": "A test model",
    "modelspec.date": "2026-01-02T03:04:05",
    "modelspec.hash_sha256": GOOD_HASH,
    "my.custom": "keep me",
}


def test_opening_a_file_changes_nothing(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R01
    verifies: FLOW-OPEN-FILE-R02
    """
    path = write_model_file(tmp_path / "good.safetensors", COMPLETE)
    before = path.read_bytes()

    ui.open(path)
    ui.screenshot("open-complete-file")

    assert ui.text_of("title") == "Good Model"
    assert not ui.has_unsaved_changes
    assert ui.compliance == "Status: Compliant"
    assert not ui.hash_offer_shown
    assert path.read_bytes() == before


def test_editing_and_saving_keeps_everything_else(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R03, verifies: PRD-METAEDITOR-R12
    verifies: FLOW-EDIT-FORM-R01, verifies: FLOW-SAVE-R01
    """
    path = write_model_file(tmp_path / "good.safetensors", COMPLETE)
    ui.open(path)

    ui.type_into("title", "Edited Title")
    assert ui.has_unsaved_changes
    ui.press("Ctrl+S")
    ui.screenshot("saved-after-edit")

    assert not ui.has_unsaved_changes
    saved = read_metadata(path)
    assert saved == {**COMPLETE, "modelspec.title": "Edited Title"}
    assert all(isinstance(value, str) for value in saved.values())
    assert read_tensor_data(path) == TENSOR_DATA


def test_unsaved_changes_are_asked_about_before_opening_another_file(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R10"""
    first = write_model_file(tmp_path / "first.safetensors", COMPLETE)
    second = write_model_file(
        tmp_path / "second.safetensors", {"modelspec.title": "Second"}
    )
    ui.open(first)
    ui.type_into("author", "Someone Else")

    ui.answer_prompts("cancel")
    ui.open(second)
    assert ui.prompts == ["unsaved changes"]
    assert ui.text_of("author") == "Someone Else"

    ui.answer_prompts("discard")
    ui.open(second)
    assert ui.text_of("title") == "Second"
    assert read_metadata(first) == COMPLETE


def test_closing_with_unsaved_changes_asks_first(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R10"""
    ui.open(write_model_file(tmp_path / "good.safetensors", COMPLETE))
    ui.type_into("license", "MIT")

    ui.answer_prompts("cancel")
    ui.close_window()

    assert ui.prompts == ["unsaved changes"]
    assert ui.view.isVisible()


def test_a_missing_hash_is_offered_not_written(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R02"""
    path = write_model_file(
        tmp_path / "nohash.safetensors", {"modelspec.title": "No Hash"}
    )
    before = path.read_bytes()

    ui.open(path)
    ui.screenshot("hash-offer")
    assert ui.hash_offer_shown
    assert not ui.has_unsaved_changes
    assert path.read_bytes() == before

    ui.click_set_hash()
    assert ui.has_unsaved_changes
    ui.press("Ctrl+S")
    assert read_metadata(path)["modelspec.hash_sha256"] == GOOD_HASH


def test_a_wrong_hash_is_offered(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R02"""
    wrong = {**COMPLETE, "modelspec.hash_sha256": "0x" + "0" * 64}
    ui.open(write_model_file(tmp_path / "badhash.safetensors", wrong))

    assert ui.hash_offer_shown
    assert not ui.has_unsaved_changes


def test_non_string_values_are_shown_and_saved_as_text(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R13, verifies: PRD-METAEDITOR-R12"""
    path = write_model_file(
        tmp_path / "nonstring.safetensors",
        {"modelspec.title": "Non String", "ss_epochs": 10, "ss_tags": ["a", "b"]},
    )

    ui.open(path)
    ui.screenshot("non-string-notice")
    assert ui.non_string_notice == "2 value(s) will be saved as text"

    ui.type_into("author", "Me")
    ui.press("Ctrl+S")

    saved = read_metadata(path)
    assert saved["ss_epochs"] == "10"
    assert saved["ss_tags"] == '["a", "b"]'
    assert saved["modelspec.author"] == "Me"


def test_saving_through_the_file_menu_writes_only_strings(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R06"""
    path = write_model_file(
        tmp_path / "mixed.safetensors",
        {
            **COMPLETE,
            "ss_epochs": 10,
            "ss_lr": 0.5,
            "ss_flags": [True, None],
            "ss_config": {"steps": 3},
        },
    )
    ui.open(path)
    ui.type_into("tags", "portrait, photo")

    ui.menu("File/Save")

    assert not ui.has_unsaved_changes
    saved = read_metadata(path)
    assert all(isinstance(value, str) for value in saved.values()), saved
    assert saved["modelspec.tags"] == "portrait, photo"


def test_compliance_names_what_is_missing_or_invalid(ui, tmp_path):
    """verifies: PRD-METAEDITOR-R08"""
    ui.open(write_model_file(tmp_path / "good.safetensors", COMPLETE))
    assert ui.compliance == "Status: Compliant"

    incomplete = {
        key: value
        for key, value in COMPLETE.items()
        if key not in ("modelspec.architecture", "modelspec.implementation")
    }
    incomplete["modelspec.date"] = 1700000000
    ui.answer_prompts("discard")
    ui.open(write_model_file(tmp_path / "incomplete.safetensors", incomplete))
    ui.screenshot("compliance-incomplete")

    assert ui.compliance == "Status: Partially Compliant"
    details = ui.compliance_details
    assert "architecture" in details
    assert "implementation" in details
    assert "date" in details

    ui.open(write_model_file(tmp_path / "bare.safetensors", {"my.custom": "x"}))
    assert ui.compliance == "Status: Not Compliant"
    assert "title" in ui.compliance_details


def test_a_failed_save_stays_on_screen_while_the_hash_check_finishes(
    ui, tmp_path, monkeypatch
):
    """verifies: PRD-METAEDITOR-R04
    verifies: FLOW-SAVE-R05
    """
    path = write_model_file(
        tmp_path / "nohash.safetensors", {"modelspec.title": "No Hash"}
    )
    before = path.read_bytes()

    # The first hash check is still running when the user saves.
    real_hash = SafetensorsService.compute_hash_async
    held = []

    def slow_first_hash(service, *args, **kwargs):
        if not held:
            held.append(args)
            return
        real_hash(service, *args, **kwargs)

    monkeypatch.setattr(SafetensorsService, "compute_hash_async", slow_first_hash)
    # The write fails at its last step, as on a full disk.
    monkeypatch.setattr(
        safetensors_service.os,
        "replace",
        lambda *a: (_ for _ in ()).throw(OSError("No space left on device")),
    )

    ui.open(path, wait=False)
    ui.type_into("author", "Me")
    ui.press("Ctrl+S")
    ui.screenshot("save-failed")

    assert ui.status_message.startswith("Save failed")
    assert ui.hash_offer_shown
    assert ui.has_unsaved_changes
    assert path.read_bytes() == before


def test_a_short_window_scrolls_the_form_to_its_last_field(ui, tmp_path):
    ui.resize_window(1100, 500)
    ui.open(write_model_file(tmp_path / "good.safetensors", COMPLETE))
    ui.wait_until_settled()

    assert ui.form_scroll_range > 0
    assert ui.form_scroll_bar_shown
    assert not ui.field_fully_visible("license")

    ui.scroll_to("license")
    ui.screenshot("short-window-scrolled-to-license")

    assert ui.field_fully_visible("license")
    license_edit = ui.field("license")
    assert license_edit.height() == license_edit.sizeHint().height()


def test_a_tall_window_shows_the_whole_form_without_scrolling(ui, tmp_path):
    ui.resize_window(1100, 1200)
    ui.open(write_model_file(tmp_path / "good.safetensors", COMPLETE))
    ui.wait_until_settled()
    ui.screenshot("tall-window-whole-form")

    assert ui.form_scroll_range == 0
    for name in FIELDS:
        assert ui.field_fully_visible(name), name


def test_a_narrow_window_keeps_the_whole_width_of_the_form(ui, tmp_path):
    ui.open(write_model_file(tmp_path / "good.safetensors", COMPLETE))
    ui.resize_window(300, 500)
    ui.screenshot("narrow-window")

    assert ui.view.width() > 300  # the window stops at the form's minimum width
    ui.scroll_to("license")
    assert ui.field_fully_visible("license")


def test_clearing_the_thumbnail_removes_its_key(ui, tmp_path):
    """verifies: FLOW-SET-THUMBNAIL-R09"""
    path = write_model_file(
        tmp_path / "thumb.safetensors",
        {**COMPLETE, "modelspec.thumbnail": "data:image/png;base64,AAAA"},
    )
    ui.open(path)

    ui.click_clear_thumbnail()
    assert ui.has_unsaved_changes
    ui.press("Ctrl+S")

    assert "modelspec.thumbnail" not in read_metadata(path)


def test_set_hash_is_a_button_centred_in_the_dark_status_bar(ui, tmp_path):
    ui.use_theme("dark-modern")
    wrong = {**COMPLETE, "modelspec.hash_sha256": "0x" + "0" * 64}

    ui.open(write_model_file(tmp_path / "badhash.safetensors", wrong))
    ui.screenshot("dark-hash-offer")
    ui.screenshot("dark-hash-offer-status-bar", ui.status_bar_area)

    assert ui.hash_offer_shown
    button, bar = ui.set_hash_button_area, ui.status_bar_area
    assert abs(button.center().y() - bar.center().y()) <= 1
    assert button.height() < bar.height()
