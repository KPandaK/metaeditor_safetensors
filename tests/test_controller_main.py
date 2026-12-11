"""
Tests for MainController
========================

Drive the real view, model and services through the controller, as the user
would, against model files written by the official safetensors library.
"""

import threading
import time

import numpy as np
import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QFileDialog, QMessageBox
from safetensors import safe_open
from safetensors.numpy import load_file, save_file

from metaeditor_safetensors.controllers.main_controller import (
    MainController,
    ThumbnailSizeChoice,
)
from metaeditor_safetensors.models.metadata import Metadata
from metaeditor_safetensors.services.modelspec_service import ModelSpecService
from metaeditor_safetensors.services.safetensors_service import SafetensorsService
from metaeditor_safetensors.services.utility import ModelType, image_to_data_uri
from metaeditor_safetensors.services.widget_binding_service import (
    WidgetBindingService,
)
from metaeditor_safetensors.views.main_view import MainView
from metaeditor_safetensors.widgets.optional_date_time_edit import NO_DATE

from .model_files import write_model_file

CONTROLLER = "metaeditor_safetensors.controllers.main_controller"
TENSORS = {"weight": np.arange(1024, dtype=np.float32)}
Button = QMessageBox.StandardButton


def file_metadata(path):
    with safe_open(path, framework="numpy") as f:
        return f.metadata()


@pytest.fixture
def make_file(tmp_path):
    def make(name, metadata):
        path = str(tmp_path / name)
        save_file(TENSORS, path, metadata=metadata)
        return path

    return make


@pytest.fixture
def make_raw_file(tmp_path):
    """Write a model file whose metadata may hold non-string values."""

    def make(name, metadata):
        path = tmp_path / name
        write_model_file(path, metadata, TENSORS["weight"].tobytes())
        return str(path)

    return make


@pytest.fixture
def app(qtbot, mocker):
    # The binding service is a singleton: start each test with a fresh one
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]
    model = Metadata()
    WidgetBindingService().set_metadata_service(model)

    config = mocker.MagicMock()
    config.get_window_size.return_value = (800, 600)
    config.get_recent_files.return_value = []

    view = MainView(config)
    service = SafetensorsService()
    controller = MainController(
        model,
        view,
        config,
        service,
        mocker.MagicMock(),
        ModelSpecService(model),
    )
    yield controller
    # Close without the unsaved-changes prompt a test may leave pending
    model.load_data({})
    view.close()
    controller.shutdown()
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]


def open_and_check(controller, qtbot, path):
    controller._load_file(path)
    qtbot.waitUntil(lambda: not controller._hash_running, timeout=5000)


def save_and_wait(controller, qtbot, start):
    start()
    qtbot.waitUntil(
        lambda: (
            not controller._safetensor_service.is_saving()
            and controller._view.ui.title_edit.isEnabled()
        ),
        timeout=5000,
    )


def test_opening_a_file_changes_nothing(app, qtbot, make_file):
    """verifies: PRD-METAEDITOR-R01"""
    metadata = {
        "modelspec.title": "My Model",
        "modelspec.architecture": "stable-diffusion-xl-v1-base",
        "modelspec.tags": "a,b",
        "custom.key": "kept",
    }
    path = make_file("model.safetensors", metadata)

    open_and_check(app, qtbot, path)

    assert app._model.get_all_data() == metadata
    assert not app._model.is_dirty()
    assert "*" not in app._view.windowTitle()
    # The detected model type is shown, never stored
    assert app._view.ui.type_select.currentData() == ModelType.IMAGE_GENERATION
    assert not app._view.ui.type_select.isEnabled()


def test_model_type_is_shown_and_never_saved(app, qtbot, make_file):
    """verifies: PRD-METAEDITOR-R14"""
    path = make_file(
        "model.safetensors",
        {"modelspec.title": "T", "modelspec.architecture": "llama-2"},
    )
    open_and_check(app, qtbot, path)
    assert app._view.ui.type_select.currentData() == ModelType.TEXT_PREDICTION

    app._view.ui.title_edit.setText("New")
    save_and_wait(app, qtbot, app.on_save_requested)

    assert file_metadata(path) == {
        "modelspec.title": "New",
        "modelspec.architecture": "llama-2",
    }


def test_saving_never_adds_the_modelspec_version(app, qtbot, make_file):
    """verifies: PRD-METAEDITOR-R16"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)

    app._view.ui.author_edit.setText("Me")
    save_and_wait(app, qtbot, app.on_save_requested)

    assert "modelspec.sai_model_spec" not in file_metadata(path)


def test_untouched_keys_are_kept_and_non_strings_saved_as_json_text(
    app, qtbot, make_raw_file
):
    """verifies: PRD-METAEDITOR-R12
    verifies: FLOW-SAVE-R06
    """
    path = make_raw_file(
        "model.safetensors",
        {
            "modelspec.title": "T",
            "custom.key": "kept exactly ",
            "ss_steps": 1200,
            "modelspec.tags": ["a", "b"],
        },
    )
    open_and_check(app, qtbot, path)
    app._view.ui.author_edit.setText("Me")
    save_and_wait(app, qtbot, app.on_save_requested)

    assert file_metadata(path) == {
        "modelspec.title": "T",
        "custom.key": "kept exactly ",
        "ss_steps": "1200",
        "modelspec.tags": '["a", "b"]',
        "modelspec.author": "Me",
    }
    # The file now holds only strings, so nothing is left to warn about
    assert app._view.non_string_notice.isHidden()
    assert not app._model.is_dirty()
    np.testing.assert_array_equal(load_file(path)["weight"], TENSORS["weight"])


def test_non_string_values_are_shown_as_json_text_with_a_notice(
    app, qtbot, make_raw_file, make_file
):
    """verifies: PRD-METAEDITOR-R13"""
    path = make_raw_file(
        "model.safetensors",
        {"modelspec.title": "T", "ss_steps": 1200, "modelspec.tags": ["a", "b"]},
    )
    open_and_check(app, qtbot, path)

    # Opening still changes nothing
    assert not app._model.is_dirty()
    assert app._view.ui.tags_edit.text() == '["a", "b"]'
    notice = app._view.non_string_notice
    assert not notice.isHidden()
    assert "modelspec.tags" in notice.toolTip()
    assert "ss_steps" in notice.toolTip()
    assert "saving will store them as strings" in notice.toolTip()

    # Editing the field makes its value a string; the other is still listed
    app._view.ui.tags_edit.setText("a, b")
    assert "modelspec.tags" not in notice.toolTip()
    assert not notice.isHidden()

    clean = make_file("clean.safetensors", {"modelspec.title": "T"})
    app._model.load_data({})
    open_and_check(app, qtbot, clean)
    assert notice.isHidden()


def test_file_without_date_shows_no_date_and_writes_none(app, qtbot, make_file):
    """verifies: PRD-METAEDITOR-R01
    verifies: FLOW-EDIT-FORM-R05
    """
    path = make_file("model.safetensors", {"modelspec.title": "T"})

    open_and_check(app, qtbot, path)
    app._view.ui.title_edit.setText("New title")
    save_and_wait(app, qtbot, app.on_save_requested)

    assert app._view.ui.date_time_edit.dateTime() == NO_DATE
    assert file_metadata(path) == {"modelspec.title": "New title"}


def test_wrong_hash_is_offered_and_set_only_when_user_agrees(app, qtbot, make_file):
    """verifies: PRD-METAEDITOR-R02"""
    wrong = "0x" + "0" * 64
    path = make_file("model.safetensors", {"modelspec.hash_sha256": wrong})

    open_and_check(app, qtbot, path)

    computed = app._safetensor_service.calculate_hash(path)
    assert not app._view.set_hash_button.isHidden()
    assert app._model.get_value("modelspec.hash_sha256") == wrong
    assert not app._model.is_dirty()

    app._view.set_hash_button.click()

    assert app._model.get_value("modelspec.hash_sha256") == computed
    assert app._model.is_dirty()
    assert app._view.set_hash_button.isHidden()


def test_missing_hash_is_offered_and_correct_hash_is_not(app, qtbot, make_file):
    """verifies: PRD-METAEDITOR-R02"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    assert not app._view.set_hash_button.isHidden()

    computed = app._safetensor_service.calculate_hash(path)
    good = make_file("good.safetensors", {"modelspec.hash_sha256": computed})
    open_and_check(app, qtbot, good)
    assert app._view.set_hash_button.isHidden()


def test_edited_values_are_saved_as_strings(app, qtbot, make_file):
    """verifies: PRD-METAEDITOR-R06
    verifies: PRD-METAEDITOR-R12
    """
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)

    app._view.ui.tags_edit.setText("anime, style ,, lora")
    app._view.ui.author_edit.setText("Me")
    save_and_wait(app, qtbot, app.on_save_requested)

    saved = file_metadata(path)
    assert saved == {
        "modelspec.title": "T",
        "modelspec.tags": "anime, style, lora",
        "modelspec.author": "Me",
    }
    assert all(isinstance(v, str) for v in saved.values())
    np.testing.assert_array_equal(load_file(path)["weight"], TENSORS["weight"])


def test_hash_check_runs_in_the_background_and_shows_progress(
    app, qtbot, make_file, mocker
):
    """verifies: PRD-METAEDITOR-R11"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    service = app._safetensor_service
    service.HASH_CHUNK_SIZE = 256  # 4 KiB of tensor data: 16 steps

    hashing_threads: list = []
    calculate_hash = service.calculate_hash

    def spy(*args, **kwargs):
        hashing_threads.append(threading.get_ident())
        return calculate_hash(*args, **kwargs)

    mocker.patch.object(service, "calculate_hash", side_effect=spy)
    show_progress = mocker.spy(app._view, "show_progress_bar")
    set_progress = mocker.spy(app._view, "set_progress_value")

    open_and_check(app, qtbot, path)

    assert hashing_threads
    assert threading.get_ident() not in hashing_threads
    show_progress.assert_called()
    values = [call.args[0] for call in set_progress.call_args_list]
    assert len([v for v in values if 0 < v < 100]) >= 10
    assert app._view.ui.progress_bar.isHidden()


def test_failed_save_as_keeps_the_open_file(app, qtbot, make_file, mocker, tmp_path):
    """verifies: PRD-METAEDITOR-R04
    verifies: FLOW-SAVE-R09
    """
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    app._view.ui.title_edit.setText("Changed")

    target = tmp_path / "copy.safetensors"
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), ""))
    # The write fails at its last step, as on a full disk
    mocker.patch(
        "metaeditor_safetensors.services.safetensors_service.os.replace",
        side_effect=OSError("No space left on device"),
    )
    save_and_wait(app, qtbot, app.on_save_as_requested)

    assert "Save failed" in app._view.statusBar().currentMessage()
    # The session still points at the old file, and says so after more edits
    assert app._current_file == path
    assert app._view.windowTitle().startswith("model.safetensors")
    app._view.ui.author_edit.setText("Me")
    assert app._view.windowTitle().startswith("model.safetensors")
    assert app._model.is_dirty()
    # Nothing was written at the new path, and the old file is unchanged
    assert list(tmp_path.iterdir()) == [tmp_path / "model.safetensors"]
    assert file_metadata(path) == {"modelspec.title": "T"}
    np.testing.assert_array_equal(load_file(path)["weight"], TENSORS["weight"])


def test_save_as_moves_to_the_new_file_after_success(
    app, qtbot, make_file, mocker, tmp_path
):
    # verifies: FLOW-SAVE-R07, verifies: FLOW-SAVE-R14
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    app._view.ui.title_edit.setText("Changed")

    target = str(tmp_path / "copy.safetensors")
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=(target, ""))
    save_and_wait(app, qtbot, app.on_save_as_requested)

    assert app._current_file == target
    assert not app._model.is_dirty()
    assert file_metadata(target) == {"modelspec.title": "Changed"}
    assert file_metadata(path) == {"modelspec.title": "T"}


@pytest.fixture
def dirty_app(app, qtbot, make_file):
    first = make_file("first.safetensors", {"modelspec.title": "First"})
    second = make_file("second.safetensors", {"modelspec.title": "Second"})
    open_and_check(app, qtbot, first)
    app._view.ui.title_edit.setText("Edited")
    return app, first, second


def test_cancel_keeps_unsaved_changes_on_open(dirty_app, mocker):
    """verifies: PRD-METAEDITOR-R10"""
    app, first, second = dirty_app
    ask = mocker.patch.object(app, "_ask_unsaved_changes", return_value=Button.Cancel)

    app.on_file_dropped(second)

    ask.assert_called_once()
    assert app._current_file == first
    assert app._model.get_value("modelspec.title") == "Edited"


def test_discard_opens_the_other_file(dirty_app, qtbot, mocker):
    """verifies: PRD-METAEDITOR-R10"""
    app, first, second = dirty_app
    mocker.patch.object(app, "_ask_unsaved_changes", return_value=Button.Discard)

    app.on_recent_file_triggered(second)
    qtbot.waitUntil(lambda: not app._hash_running, timeout=5000)

    assert app._current_file == second
    assert file_metadata(first) == {"modelspec.title": "First"}


def test_save_then_opens_the_other_file(dirty_app, qtbot, mocker):
    """verifies: PRD-METAEDITOR-R10
    verifies: FLOW-SAVE-R11
    """
    app, first, second = dirty_app
    mocker.patch.object(app, "_ask_unsaved_changes", return_value=Button.Save)

    app.on_file_dropped(second)
    qtbot.waitUntil(lambda: app._current_file == second, timeout=5000)

    assert file_metadata(first) == {"modelspec.title": "Edited"}


def test_no_prompt_without_unsaved_changes(app, qtbot, make_file, mocker):
    """verifies: PRD-METAEDITOR-R10"""
    first = make_file("first.safetensors", {"modelspec.title": "First"})
    second = make_file("second.safetensors", {"modelspec.title": "Second"})
    open_and_check(app, qtbot, first)
    ask = mocker.patch.object(app, "_ask_unsaved_changes")

    app.on_file_dropped(second)

    ask.assert_not_called()
    assert app._current_file == second


def test_close_and_exit_ask_about_unsaved_changes(dirty_app, mocker):
    """verifies: PRD-METAEDITOR-R10"""
    app, first, _ = dirty_app
    app._view.show()
    ask = mocker.patch.object(app, "_ask_unsaved_changes", return_value=Button.Cancel)

    assert app._view.close() is False
    app.on_exit_requested()

    assert ask.call_count == 2
    assert app._view.isVisible()

    ask.return_value = Button.Discard
    assert app._view.close() is True
    assert file_metadata(first) == {"modelspec.title": "First"}


def test_save_on_close_saves_then_closes(dirty_app, qtbot, mocker):
    """verifies: PRD-METAEDITOR-R10
    verifies: FLOW-SAVE-R11
    """
    app, first, _ = dirty_app
    app._view.show()
    mocker.patch.object(app, "_ask_unsaved_changes", return_value=Button.Save)

    assert app._view.close() is False
    qtbot.waitUntil(lambda: not app._view.isVisible(), timeout=5000)

    assert file_metadata(first) == {"modelspec.title": "Edited"}


class SlowStep:
    """Stands in for a thumbnail step on the worker thread: it records the
    thread it runs on and blocks until released, then returns result."""

    def __init__(self, result):
        self.result = result
        self.started = threading.Event()
        self.release = threading.Event()
        self.thread = None

    def __call__(self, *args, **kwargs):
        self.thread = threading.get_ident()
        self.started.set()
        self.release.wait(10)
        return self.result


def tiny_thumbnail():
    image = QImage(4, 4, QImage.Format.Format_RGB32)
    image.fill(0x3366CC)
    return image, image_to_data_uri(image)


def pick_slowly(app, mocker, limit, result=None):
    """Pick an image whose preparation blocks until released."""
    app._config_service.get_thumbnail_size_limit.return_value = limit
    mocker.patch.object(app, "_pick_thumbnail_file", return_value="picked.png")
    prepare = SlowStep(result or tiny_thumbnail())
    mocker.patch(f"{CONTROLLER}.prepare_thumbnail", prepare)
    app.on_set_thumbnail_requested()
    assert prepare.started.wait(5)
    return prepare


def status(app):
    return app._view.statusBar().currentMessage()


def test_preparing_runs_in_the_background_and_says_so(app, qtbot, make_file, mocker):
    """verifies: PRD-METAEDITOR-R11"""
    open_and_check(app, qtbot, make_file("m.safetensors", {"modelspec.title": "M"}))

    prepare = pick_slowly(app, mocker, limit=2_000_000)
    qtbot.wait(50)  # the window keeps handling events meanwhile

    assert prepare.thread != threading.get_ident()
    assert status(app) == "Preparing the thumbnail..."
    prepare.release.set()
    qtbot.waitUntil(lambda: not app._thumbnail_runner.is_running(), timeout=5000)
    assert app._model.get_value("modelspec.thumbnail", None) == tiny_thumbnail()[1]


def test_downscaling_runs_in_the_background_and_says_so(app, qtbot, make_file, mocker):
    """verifies: PRD-METAEDITOR-R11"""
    open_and_check(app, qtbot, make_file("m.safetensors", {"modelspec.title": "M"}))
    image, data_uri = tiny_thumbnail()
    mocker.patch.object(
        app, "_ask_thumbnail_size", return_value=ThumbnailSizeChoice.DOWNSCALE
    )
    downscale = SlowStep(data_uri)
    mocker.patch(f"{CONTROLLER}.downscale_to_limit", downscale)

    prepare = pick_slowly(app, mocker, limit=10, result=(image, data_uri))
    prepare.release.set()
    # The offer is answered here, on this thread, before downscaling starts
    qtbot.waitUntil(downscale.started.is_set, timeout=5000)
    qtbot.wait(50)

    assert downscale.thread not in (None, threading.get_ident())
    assert status(app) == "Downscaling the thumbnail..."
    downscale.release.set()
    qtbot.waitUntil(lambda: not app._thumbnail_runner.is_running(), timeout=5000)
    assert app._model.get_value("modelspec.thumbnail", None) == data_uri


def test_an_image_prepared_while_a_save_runs_gets_no_offer_and_is_not_set(
    app, qtbot, make_file, mocker
):
    """verifies: FLOW-SET-THUMBNAIL-R17"""
    open_and_check(app, qtbot, make_file("m.safetensors", {"modelspec.title": "M"}))
    ask = mocker.patch.object(app, "_ask_thumbnail_size")

    prepare = pick_slowly(app, mocker, limit=10)  # over the limit
    mocker.patch.object(app._safetensor_service, "is_saving", return_value=True)
    prepare.release.set()
    qtbot.waitUntil(lambda: not app._thumbnail_runner.is_running(), timeout=5000)

    ask.assert_not_called()
    assert app._model.get_value("modelspec.thumbnail", None) is None
    assert "a save started" in status(app)


def test_an_image_is_not_set_if_a_save_ran_while_it_was_prepared(
    app, qtbot, make_file, mocker
):
    """verifies: FLOW-SET-THUMBNAIL-R17"""
    path = make_file("m.safetensors", {"modelspec.title": "M"})
    open_and_check(app, qtbot, path)
    app._model.set_value("modelspec.title", "Edited")
    mocker.patch.object(
        app, "_ask_thumbnail_size", return_value=ThumbnailSizeChoice.KEEP
    )

    prepare = pick_slowly(app, mocker, limit=10)  # over the limit
    save_and_wait(app, qtbot, app._save_current_file)
    assert file_metadata(path)["modelspec.title"] == "Edited"
    prepare.release.set()
    qtbot.waitUntil(lambda: not app._thumbnail_runner.is_running(), timeout=5000)

    assert app._model.get_value("modelspec.thumbnail", None) is None
    assert "a save started" in status(app)
    assert not app._model.is_dirty()


def test_opening_another_file_drops_the_thumbnail_being_prepared_at_once(
    app, qtbot, make_file, mocker
):
    """verifies: PRD-METAEDITOR-R11, verifies: FLOW-SET-THUMBNAIL-R18"""
    first = make_file("first.safetensors", {"modelspec.title": "First"})
    second = make_file("second.safetensors", {"modelspec.title": "Second"})
    open_and_check(app, qtbot, first)
    prepare = pick_slowly(app, mocker, limit=2_000_000)

    began = time.monotonic()
    open_and_check(app, qtbot, second)
    took = time.monotonic() - began
    prepare.release.set()
    # The abandoned work's thread ends once its step returns
    qtbot.waitUntil(lambda: not app._thumbnail_runner._runs, timeout=5000)

    assert took < 2, "opening waited for the thumbnail being prepared"
    assert not app._thumbnail_runner.is_running()
    assert app._model.get_value("modelspec.thumbnail", None) is None
    assert not app._model.is_dirty()


def test_an_image_exactly_at_the_limit_is_set_without_asking(
    app, qtbot, make_file, mocker
):
    """verifies: FLOW-SET-THUMBNAIL-R16"""
    open_and_check(app, qtbot, make_file("m.safetensors", {"modelspec.title": "M"}))
    ask = mocker.patch.object(app, "_ask_thumbnail_size")
    image, data_uri = tiny_thumbnail()

    prepare = pick_slowly(app, mocker, limit=len(data_uri), result=(image, data_uri))
    prepare.release.set()
    qtbot.waitUntil(lambda: not app._thumbnail_runner.is_running(), timeout=5000)

    ask.assert_not_called()
    assert app._model.get_value("modelspec.thumbnail", None) == data_uri


def test_a_downscaled_image_is_not_set_if_a_save_ran_while_it_shrank(
    app, qtbot, make_file, mocker
):
    """verifies: FLOW-SET-THUMBNAIL-R17"""
    path = make_file("m.safetensors", {"modelspec.title": "M"})
    open_and_check(app, qtbot, path)
    app._model.set_value("modelspec.title", "Edited")
    image, data_uri = tiny_thumbnail()
    mocker.patch.object(
        app, "_ask_thumbnail_size", return_value=ThumbnailSizeChoice.DOWNSCALE
    )
    downscale = SlowStep(data_uri)
    mocker.patch(f"{CONTROLLER}.downscale_to_limit", downscale)

    prepare = pick_slowly(app, mocker, limit=10, result=(image, data_uri))
    prepare.release.set()
    qtbot.waitUntil(downscale.started.is_set, timeout=5000)
    save_and_wait(app, qtbot, app._save_current_file)
    assert file_metadata(path)["modelspec.title"] == "Edited"
    downscale.release.set()
    qtbot.waitUntil(lambda: not app._thumbnail_runner.is_running(), timeout=5000)

    assert app._model.get_value("modelspec.thumbnail", None) is None
    assert "a save started" in status(app)
    assert not app._model.is_dirty()
