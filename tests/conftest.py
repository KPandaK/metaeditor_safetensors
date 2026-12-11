import gc
import os
import sys
import threading

import pytest

# Every test runs on Qt's offscreen platform, so no window opens on the desktop
# and steals focus. Set QT_QPA_PLATFORM yourself to watch a run on screen.
# This runs before any test module creates the QApplication.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Qt's offscreen platform ships no fonts on Windows; without these, text in
# screenshots renders as empty boxes.
if sys.platform == "win32":
    os.environ.setdefault(
        "QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    )


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    """Free what earlier tests left behind here, on the GUI thread, before
    this test starts any thread.

    Each test's app (controller, window, widgets, services) is held in
    reference cycles, so only Python's cycle collector frees it. That runs on
    whichever thread happens to allocate, often the hash check's worker
    thread, and destroying windows there corrupts memory (issue #79). By the
    time a test starts, the previous test's fixtures are released, so this
    collection frees them all where Qt allows it.
    """
    gc.collect()


@pytest.fixture(autouse=True)
def nothing_left_running():
    """Fail a test that leaves a worker thread running or a window open: what
    one test leaves behind runs on into the next, where a crash points at
    the wrong test."""
    yield
    from PySide6.QtCore import QThread
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    # The app's workers run on QThreads, which threading cannot list
    qthreads = [
        type(thread).__name__
        for thread in gc.get_objects()
        if isinstance(thread, QThread)
        and thread.isRunning()
        and not (app and thread is app.thread())
    ]
    threads = [
        thread.name
        for thread in threading.enumerate()
        if thread is not threading.main_thread()
        # The theme service's listener for the system theme never stops
        and not thread.name.endswith("(listener)")
    ]
    windows = [
        type(widget).__name__
        for widget in (app.topLevelWidgets() if app else [])
        if widget.isVisible()
    ]
    assert not qthreads, f"QThreads still running: {qthreads}"
    assert not threads, f"threads still running: {threads}"
    assert not windows, f"windows still open: {windows}"
