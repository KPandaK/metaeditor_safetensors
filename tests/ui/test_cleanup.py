"""Qt objects are freed on the GUI thread (issue #79).

What sits in reference cycles is freed only by Python's cycle collector,
which runs on whichever thread allocates: in the app, often the hash or save
worker. Freed there, Qt objects corrupt memory. So the suite frees each
test's app on the GUI thread, and nothing the app opens and closes while it
runs is left for the collector. The first two tests run in file order.
"""

import gc
import weakref
from collections import Counter

import pytest

from metaeditor_safetensors.services.widget_binding_service import (
    WidgetBindingService,
)

from ..model_files import write_model_file
from .driver import UiDriver
from .test_thumbnail import write_image, write_noise

# What the first test leaves behind for the second to look for
_LEFT_BEHIND: list = []


def _driver(qapp, config_dir) -> UiDriver:
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]
    return UiDriver(qapp, config_dir)


def test_an_app_is_left_for_the_cycle_collector(qapp, tmp_path):
    # Hold the automatic collector off until the next test has looked
    gc.disable()
    driver = _driver(qapp, tmp_path / "config")
    driver.shutdown()
    _LEFT_BEHIND.append(weakref.ref(driver.app.controller))
    del driver
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]

    # Released, but freed only by the cycle collector
    assert _LEFT_BEHIND[0]() is not None


def test_the_last_test_app_is_freed_before_this_test_starts():
    try:
        if not _LEFT_BEHIND:
            pytest.skip("runs after the test that leaves an app behind")
        assert _LEFT_BEHIND[0]() is None, "an earlier test's app is still alive"
    finally:
        gc.enable()


def test_watching_for_a_modal_window_lets_the_app_go(qapp, tmp_path):
    driver = _driver(qapp, tmp_path / "config")
    # As the driver's own steps do, with one of its methods; nothing modal
    # opens, so the watcher just runs and ends
    with driver._while_modal(driver._answer_size_offer):
        pass
    driver.shutdown()
    gone = weakref.ref(driver)
    del driver
    WidgetBindingService.cache_clear()  # type: ignore[attr-defined]
    gc.collect()

    assert gone() is None, "the watcher keeps the driver and its app alive"


def _ours(thing) -> bool:
    module = getattr(type(thing), "__module__", "")
    return isinstance(module, str) and module.startswith(
        ("PySide6", "metaeditor_safetensors")
    )


def _left_for_the_collector(action) -> Counter:
    """The Qt and app objects that action makes and only the cycle collector
    would free."""
    gc.collect()
    gc.disable()
    try:
        before = {id(thing) for thing in gc.get_objects() if _ours(thing)}
        action()
        made = []
        for thing in gc.get_objects():
            if _ours(thing) and id(thing) not in before:
                try:
                    made.append((type(thing).__qualname__, weakref.ref(thing)))
                except TypeError:
                    pass
        gc.collect()
        return Counter(name for name, ref in made if ref() is None)
    finally:
        gc.enable()


def test_dialogs_and_work_leave_nothing_for_the_cycle_collector(ui, tmp_path):
    ui.open(write_model_file(tmp_path / "model.safetensors", {"modelspec.title": "M"}))
    ui.set_thumbnail_size_limit("0.1")
    ui.answer_size_offers("downscale")
    steps = {
        "About": ui.open_and_close_about,
        "Settings": lambda: ui.thumbnail_size_limit_setting,
        "a thumbnail set": lambda: ui.set_thumbnail(
            write_image(tmp_path / "small.png", 40, 40)
        ),
        "View Thumbnail": ui.view_thumbnail,
        "the size offer and a downscale": lambda: ui.set_thumbnail(
            write_noise(tmp_path / "large.png", 400, 300)
        ),
        "a save": lambda: (ui.type_into("title", "Edited"), ui.press("Ctrl+S")),
        "a hash check": lambda: ui.open(tmp_path / "model.safetensors"),
    }

    left = {name: _left_for_the_collector(step) for name, step in steps.items()}

    assert {name: dict(objects) for name, objects in left.items() if objects} == {}
