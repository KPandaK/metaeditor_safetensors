"""The suite frees each test's app on the GUI thread (issue #79).

An app sits in reference cycles, so only Python's cycle collector frees it,
and that collector runs on whichever thread allocates. Freed on a worker
thread, its windows corrupt memory. These tests run in file order.
"""

import gc
import weakref

import pytest

from metaeditor_safetensors.services.widget_binding_service import (
    WidgetBindingService,
)

from .driver import UiDriver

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
