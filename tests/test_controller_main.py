"""
Tests for MainController
========================

Drive the real view, model and services through the controller, as the user
would, against model files written by the official safetensors library.
"""

import os
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSpinBox,
    QFileDialog,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QTextEdit,
    QWidget,
)
from safetensors import safe_open
from safetensors.numpy import load_file, save_file

from metaeditor_safetensors.controllers.main_controller import (
    MainController,
    ThumbnailSizeChoice,
)
from metaeditor_safetensors.models.metadata import Metadata
from metaeditor_safetensors.services.config_service import ConfigService
from metaeditor_safetensors.services.modelspec_service import ModelSpecService
from metaeditor_safetensors.services.safetensors_service import SafetensorsService
from metaeditor_safetensors.services.utility import ModelType, image_to_data_uri
from metaeditor_safetensors.services.widget_binding_service import (
    WidgetBindingService,
)
from metaeditor_safetensors.views.main_view import MainView
from metaeditor_safetensors.widgets.collapsible_section import CollapsibleSection
from metaeditor_safetensors.widgets.optional_date_time_edit import NO_DATE

from .model_files import read_metadata, read_tensor_data, write_model_file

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


# --- Saving (FLOW-SAVE) ---

IN_PROGRESS = "Save operation already in progress."


class HeldWrite:
    """Holds each save's write on its worker thread until released, so a test
    can act while the save runs."""

    def __init__(self, mocker):
        self.started = threading.Event()
        self.release = threading.Event()
        self.targets: list = []
        write = SafetensorsService.write_metadata

        def held(service, filepath, *args, **kwargs):
            self.targets.append(filepath)
            self.started.set()
            self.release.wait(10)
            return write(service, filepath, *args, **kwargs)

        mocker.patch.object(SafetensorsService, "write_metadata", held)


@pytest.fixture
def held_write(app, mocker):
    held = HeldWrite(mocker)
    yield held
    held.release.set()


def finish_held_save(app, qtbot, held):
    held.release.set()
    qtbot.waitUntil(
        lambda: not app._saving and not app._safetensor_service.is_saving(),
        timeout=5000,
    )


def hold_first_hash_check(mocker):
    """Keep the first hash check running until a save stops it; later checks
    run. Returns the files each check was asked for."""
    compute = SafetensorsService.compute_hash_async
    asked: list = []

    def held(service, filepath, *args, **kwargs):
        asked.append(filepath)
        if len(asked) > 1:
            compute(service, filepath, *args, **kwargs)

    mocker.patch.object(SafetensorsService, "compute_hash_async", held)
    return asked


def failing_replace(mocker):
    """Make the write fail at its last step, as on a full disk, until the
    returned switch is turned off."""
    replace = os.replace
    failing = [True]

    def maybe_fail(src, dst):
        if failing[0]:
            raise OSError("No space left on device")
        replace(src, dst)

    mocker.patch(
        "metaeditor_safetensors.services.safetensors_service.os.replace",
        side_effect=maybe_fail,
    )
    return failing


def form_inputs(view):
    """Every widget in the window a user could edit with, but the section
    toggles, which only fold a section away, and the model type, which is
    only shown."""
    kinds = (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QAbstractButton)
    window = view.centralWidget()
    toggles = [s.toggle_button for s in window.findChildren(CollapsibleSection)]
    return [
        w
        for w in window.findChildren(QWidget)
        # The date's calendar is a popup window of its own
        if isinstance(w, kinds) and w.window() is view and w not in toggles
    ]


def test_saving_with_no_file_open_says_to_open_one(app, mocker):
    """verifies: FLOW-SAVE-R02"""
    pick = mocker.patch.object(QFileDialog, "getSaveFileName")
    write = mocker.spy(app._safetensor_service, "write_metadata_async")

    for save in (app._view.save_requested, app._view.save_as_requested):
        app._view.set_status_message("")
        save.emit()
        assert status(app) == "Please open a file first."

    pick.assert_not_called()
    write.assert_not_called()


def test_save_without_unsaved_changes_says_so_and_writes_nothing(
    app, qtbot, make_file, mocker, tmp_path
):
    """verifies: FLOW-SAVE-R03"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    before = (Path(path).read_bytes(), os.stat(path).st_mtime_ns)
    write = mocker.spy(app._safetensor_service, "write_metadata_async")

    app._view.save_requested.emit()
    qtbot.wait(100)

    assert status(app) == "No changes to save."
    write.assert_not_called()
    assert (Path(path).read_bytes(), os.stat(path).st_mtime_ns) == before
    assert list(tmp_path.iterdir()) == [Path(path)]


def test_the_form_cannot_be_edited_while_a_save_runs(app, qtbot, make_file, held_write):
    """verifies: FLOW-SAVE-R04"""
    path = make_file("model.safetensors", {"modelspec.title": "T", "my.key": "v"})
    open_and_check(app, qtbot, path)
    app._view.ui.title_edit.setText("Changed")
    inputs = form_inputs(app._view)
    # The fields, the thumbnail's buttons and the custom fields list's
    assert {app._view.ui.title_edit, app._view.ui.set_thumbnail_btn} < set(inputs)
    assert len(inputs) >= 16
    assert all(w.isEnabled() for w in inputs)
    assert app._view.raw_metadata_action.isEnabled()

    app._view.save_requested.emit()
    assert held_write.started.wait(5)

    assert [w for w in inputs if w.isEnabled()] == []
    assert not app._view.raw_metadata_action.isEnabled()
    QTest.keyClicks(app._view.ui.author_edit, "Me")
    app._view.ui.custom_fields.setFocus()
    QTest.keyClicks(app._view.ui.custom_fields, "x")
    assert app._model.get_all_data() == {"modelspec.title": "Changed", "my.key": "v"}

    finish_held_save(app, qtbot, held_write)
    assert all(w.isEnabled() for w in inputs)
    assert app._view.raw_metadata_action.isEnabled()
    assert file_metadata(path) == {"modelspec.title": "Changed", "my.key": "v"}


def test_set_hash_waits_while_a_save_runs(app, qtbot, make_file, held_write):
    """Set Hash during a save would change the metadata after it was sent to
    be written, and the save would then show it as saved.

    verifies: FLOW-SAVE-R01
    """
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    assert not app._view.set_hash_button.isHidden()
    app._view.ui.title_edit.setText("Changed")

    app._view.save_requested.emit()
    assert held_write.started.wait(5)
    assert not app._view.set_hash_button.isEnabled()
    QTest.mouseClick(app._view.set_hash_button, Qt.MouseButton.LeftButton)
    finish_held_save(app, qtbot, held_write)

    assert not app._model.is_dirty()
    assert app._model.get_all_data() == file_metadata(path)
    assert app._view.set_hash_button.isEnabled()


@pytest.mark.parametrize("typed", ["copy", "copy.safetensors"])
def test_save_as_adds_the_extension_to_a_name_without_it(
    app, qtbot, make_file, mocker, tmp_path, typed
):
    """verifies: FLOW-SAVE-R08"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    app._view.ui.title_edit.setText("Changed")
    pick = mocker.patch.object(
        QFileDialog, "getSaveFileName", return_value=(str(tmp_path / typed), "")
    )

    save_and_wait(app, qtbot, app._view.save_as_requested.emit)

    target = str(tmp_path / "copy.safetensors")
    assert pick.call_args.args[2] == str(tmp_path)  # starts in the file's folder
    assert app._current_file == target
    assert file_metadata(target) == {"modelspec.title": "Changed"}
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "copy.safetensors",
        "model.safetensors",
    ]


@pytest.fixture
def recent_files(app, tmp_path):
    """A real recent files list, kept outside the folder the models are in."""
    config = ConfigService(tmp_path.parent / f"{tmp_path.name}-settings.json")
    config.add_recent_file(str(tmp_path / "older.safetensors"))
    app._config_service = config
    config.add_recent_files_observer(app._on_recent_files_changed)
    return config


def recent_menu(app):
    """The files the Open Recent menu lists, by full path, in order."""
    actions = app._view.recent_files_menu.actions()
    return [a.toolTip() for a in actions if a.toolTip().endswith(".safetensors")]


def test_save_as_puts_the_new_file_first_in_the_recent_files(
    app, qtbot, make_file, mocker, tmp_path, recent_files
):
    """verifies: FLOW-SAVE-R10"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    target = str(tmp_path / "copy.safetensors")
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=(target, ""))

    # Save As writes a copy even with no unsaved changes
    save_and_wait(app, qtbot, app._view.save_as_requested.emit)

    expected = [target, path, str(tmp_path / "older.safetensors")]
    assert recent_files.get_recent_files() == expected
    assert recent_menu(app) == expected


def test_a_failed_save_as_leaves_the_recent_files_alone(
    app, qtbot, make_file, mocker, tmp_path, recent_files
):
    """verifies: FLOW-SAVE-R10"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    before = recent_files.get_recent_files()
    target = str(tmp_path / "copy.safetensors")
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=(target, ""))
    failing_replace(mocker)

    save_and_wait(app, qtbot, app._view.save_as_requested.emit)

    assert status(app).startswith("Save failed")
    assert recent_files.get_recent_files() == before
    assert recent_menu(app) == before


def save_while_hash_check_runs(app, qtbot, mocker, path, target, save):
    """Save to target while the first hash check of path runs, and return
    the files hash checks were asked for once the next check ends."""
    asked = hold_first_hash_check(mocker)
    app._load_file(path)
    assert app._hash_running
    app._view.ui.title_edit.setText("Changed")
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=(target, ""))
    cancel = mocker.spy(app._safetensor_service, "cancel_hash")

    save.emit()
    cancel.assert_called()
    qtbot.waitUntil(lambda: len(asked) == 2, timeout=5000)
    qtbot.waitUntil(lambda: not app._hash_running, timeout=5000)
    return asked


def test_the_hash_is_checked_again_after_a_save_stops_it(app, qtbot, make_file, mocker):
    """verifies: FLOW-SAVE-R12"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})

    asked = save_while_hash_check_runs(
        app, qtbot, mocker, path, path, app._view.save_requested
    )

    # Checked from the start, and the result kept
    assert asked == [path, path]
    assert app._computed_hash == app._safetensor_service.calculate_hash(path)
    assert not app._view.set_hash_button.isHidden()  # the file stores no hash
    assert status(app) == f"Successfully saved to {path}"


def test_after_save_as_stops_the_hash_check_the_new_file_is_checked(
    app, qtbot, make_file, mocker, tmp_path
):
    # The brief's step 2: the product checks the open file again
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    target = str(tmp_path / "copy.safetensors")

    asked = save_while_hash_check_runs(
        app, qtbot, mocker, path, target, app._view.save_as_requested
    )

    assert asked == [path, target]
    assert app._computed_hash == app._safetensor_service.calculate_hash(target)
    assert status(app) == f"Successfully saved to {target}"


def test_the_hash_is_checked_again_after_a_failed_save_stops_it(
    app, qtbot, make_file, mocker
):
    """verifies: FLOW-SAVE-R12"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    asked = hold_first_hash_check(mocker)
    app._load_file(path)
    app._view.ui.title_edit.setText("Changed")
    failing_replace(mocker)

    app._view.save_requested.emit()
    qtbot.waitUntil(lambda: len(asked) == 2, timeout=5000)
    qtbot.waitUntil(lambda: not app._hash_running, timeout=5000)

    assert asked == [path, path]
    assert app._computed_hash == app._safetensor_service.calculate_hash(path)
    assert status(app).startswith("Save failed")


@pytest.mark.parametrize("then", ["open", "close"])
def test_no_hash_check_of_the_saved_file_when_moving_on(
    app, qtbot, make_file, mocker, then
):
    """verifies: FLOW-SAVE-R12"""
    first = make_file("first.safetensors", {"modelspec.title": "First"})
    second = make_file("second.safetensors", {"modelspec.title": "Second"})
    asked = hold_first_hash_check(mocker)
    app._load_file(first)
    app._view.ui.title_edit.setText("Edited")
    app._view.show()
    mocker.patch.object(app, "_ask_unsaved_changes", return_value=Button.Save)

    if then == "open":
        app.on_file_dropped(second)
        qtbot.waitUntil(lambda: app._current_file == second, timeout=5000)
        assert asked == [first, second]
    else:
        assert app._view.close() is False
        qtbot.waitUntil(lambda: not app._view.isVisible(), timeout=5000)
        qtbot.wait(100)
        assert asked == [first]
    assert file_metadata(first) == {"modelspec.title": "Edited"}


def test_a_second_save_while_one_runs_is_refused_and_says_so(
    app, qtbot, make_file, mocker, tmp_path, held_write
):
    """verifies: FLOW-SAVE-R13"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    app._view.ui.title_edit.setText("Changed")
    pick = mocker.patch.object(
        QFileDialog,
        "getSaveFileName",
        return_value=(str(tmp_path / "copy.safetensors"), ""),
    )

    app._view.save_requested.emit()
    assert held_write.started.wait(5)
    for save in (app._view.save_requested, app._view.save_as_requested):
        app._view.set_status_message("")
        save.emit()
        assert status(app) == IN_PROGRESS
    pick.assert_not_called()  # no file is asked for that could not be written

    finish_held_save(app, qtbot, held_write)
    qtbot.wait(100)
    assert held_write.targets == [path]
    assert list(tmp_path.iterdir()) == [Path(path)]
    assert file_metadata(path) == {"modelspec.title": "Changed"}


def test_save_during_a_save_as_without_changes_says_one_is_in_progress(
    app, qtbot, make_file, mocker, tmp_path, held_write
):
    """verifies: FLOW-SAVE-R13"""
    path = make_file("model.safetensors", {"modelspec.title": "T"})
    open_and_check(app, qtbot, path)
    target = str(tmp_path / "copy.safetensors")
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=(target, ""))

    app._view.save_as_requested.emit()
    assert held_write.started.wait(5)
    app._view.save_requested.emit()

    assert status(app) == IN_PROGRESS
    finish_held_save(app, qtbot, held_write)
    assert held_write.targets == [target]


@pytest.mark.parametrize("then", ["open", "close"])
def test_a_failed_save_from_the_prompt_neither_opens_nor_closes(
    dirty_app, qtbot, mocker, then
):
    """verifies: FLOW-SAVE-R15"""
    app, first, second = dirty_app
    app._view.show()
    before = Path(first).read_bytes()
    mocker.patch.object(app, "_ask_unsaved_changes", return_value=Button.Save)
    failing = failing_replace(mocker)

    if then == "open":
        app.on_file_dropped(second)
    else:
        assert app._view.close() is False
    qtbot.waitUntil(lambda: status(app).startswith("Save failed"), timeout=5000)
    qtbot.wait(100)

    assert app._current_file == first
    assert app._view.isVisible()
    assert app._model.get_value("modelspec.title") == "Edited"
    assert app._model.is_dirty()
    assert Path(first).read_bytes() == before

    # A later save that succeeds only saves: the prompt's choice is over
    failing[0] = False
    app._view.ui.title_edit.setText("Edited again")
    save_and_wait(app, qtbot, app._view.save_requested.emit)
    qtbot.wait(100)
    assert file_metadata(first) == {"modelspec.title": "Edited again"}
    assert app._current_file == first
    assert app._view.isVisible()


@pytest.mark.parametrize("save_as", [False, True])
def test_saving_leaves_the_tensor_data_byte_for_byte(
    app, qtbot, make_raw_file, mocker, tmp_path, save_as
):
    """verifies: PRD-METAEDITOR-R03"""
    path = make_raw_file("model.safetensors", {"modelspec.title": "T"})
    tensors = read_tensor_data(Path(path))
    open_and_check(app, qtbot, path)
    app._view.ui.title_edit.setText("A longer title than before, moving the data")
    target = str(tmp_path / "copy.safetensors") if save_as else path
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=(target, ""))

    save = app._view.save_as_requested if save_as else app._view.save_requested
    save_and_wait(app, qtbot, save.emit)

    assert read_tensor_data(Path(target)) == tensors
    assert read_tensor_data(Path(path)) == tensors
    # Nothing is left beside the files: no temporary file
    assert sorted(tmp_path.iterdir()) == sorted({Path(path), Path(target)})


@pytest.mark.parametrize("agree", [False, True])
def test_save_as_asks_before_the_added_extension_replaces_a_file(
    dirty_app, qtbot, mocker, tmp_path, agree
):
    """verifies: FLOW-SAVE-R16"""
    app, first, _ = dirty_app
    existing = tmp_path / "model.safetensors"
    write_model_file(existing, {"modelspec.title": "Another model"})
    before = existing.read_bytes()
    mocker.patch.object(
        QFileDialog, "getSaveFileName", return_value=(str(tmp_path / "model"), "")
    )
    ask = mocker.patch(
        f"{CONTROLLER}.QMessageBox.question",
        return_value=Button.Yes if agree else Button.No,
    )

    save_and_wait(app, qtbot, app._view.save_as_requested.emit)

    ask.assert_called_once()
    assert str(existing) in ask.call_args.args[2]
    if agree:
        assert app._current_file == str(existing)
        assert read_metadata(existing) == {"modelspec.title": "Edited"}
    else:
        assert existing.read_bytes() == before
        assert app._current_file == first
        assert app._model.is_dirty()
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "first.safetensors",
        "model.safetensors",
        "second.safetensors",
    ]


def test_save_as_does_not_ask_again_about_the_name_the_dialog_asked_about(
    dirty_app, qtbot, mocker, tmp_path
):
    """The file dialog asks before replacing the file it returns.

    verifies: FLOW-SAVE-R16
    """
    app, _, second = dirty_app
    mocker.patch.object(QFileDialog, "getSaveFileName", return_value=(second, ""))
    ask = mocker.patch(f"{CONTROLLER}.QMessageBox.question")

    save_and_wait(app, qtbot, app._view.save_as_requested.emit)

    ask.assert_not_called()
    assert app._current_file == second
    assert read_metadata(Path(second)) == {"modelspec.title": "Edited"}
