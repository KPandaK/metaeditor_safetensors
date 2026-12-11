"""Unit tests for the background runner: hash, save and thumbnail work all
run through it."""

import threading
import time
import weakref

import pytest

from metaeditor_safetensors.services.background_runner import BackgroundRunner
from metaeditor_safetensors.services.utility import Cancelled


class Gate:
    """Work that blocks until released, checking for a cancel meanwhile."""

    def __init__(self, result="done"):
        self.result = result
        self.started = threading.Event()
        self.release = threading.Event()
        self.thread = None
        self.saw_cancel = False

    def __call__(self, is_cancelled, report_progress):
        self.thread = threading.get_ident()
        self.started.set()
        report_progress(50)
        while not self.release.wait(0.01):
            if is_cancelled():
                self.saw_cancel = True
                raise Cancelled()
        return self.result


class Calls:
    """Records each callback with the thread it ran on."""

    def __init__(self):
        self.calls = []

    def record(self, name):
        return lambda *args: self.calls.append((name, args, threading.get_ident()))

    def names(self):
        return [name for name, _, _ in self.calls]


@pytest.fixture
def runner():
    runner = BackgroundRunner()
    yield runner
    runner.stop()


def start(runner, work, calls):
    runner.start(
        work,
        on_finished=calls.record("finished"),
        on_error=calls.record("error"),
        on_progress=calls.record("progress"),
    )


def no_thread_left(runner):
    return not runner._runs


def test_work_runs_off_this_thread_and_calls_back_on_it(runner, qtbot):
    work, calls = Gate("result"), Calls()
    start(runner, work, calls)
    assert work.started.wait(5)
    assert runner.is_running()
    work.release.set()
    qtbot.waitUntil(lambda: "finished" in calls.names(), timeout=5000)

    here = threading.get_ident()
    assert work.thread != here
    # Callbacks connected as plain lambdas still run here, not on the worker
    assert calls.calls == [
        ("progress", (50,), here),
        ("finished", ("result",), here),
    ]
    assert not runner.is_running()
    assert no_thread_left(runner)


def test_an_error_reaches_on_error_on_this_thread(runner, qtbot):
    calls = Calls()

    def fail(is_cancelled, report_progress):
        raise ValueError("cannot read")

    start(runner, fail, calls)
    qtbot.waitUntil(lambda: bool(calls.calls), timeout=5000)

    assert calls.calls == [("error", ("cannot read",), threading.get_ident())]
    assert not runner.is_running()
    assert no_thread_left(runner)


def test_abandoning_returns_at_once_and_drops_the_report(runner, qtbot):
    work, calls = Gate(), Calls()
    start(runner, work, calls)
    assert work.started.wait(5)
    qtbot.waitUntil(lambda: "progress" in calls.names(), timeout=5000)

    began = time.monotonic()
    runner.abandon()
    assert time.monotonic() - began < 0.5
    assert not runner.is_running()

    # A new run may start while the abandoned one is still winding down
    second, second_calls = Gate("second"), Calls()
    start(runner, second, second_calls)
    second.release.set()
    qtbot.waitUntil(lambda: no_thread_left(runner), timeout=5000)

    assert work.saw_cancel
    assert calls.names() == ["progress"]
    assert second_calls.names() == ["progress", "finished"]


def test_an_abandoned_run_that_returns_anyway_reports_nothing(runner, qtbot):
    work, calls = Gate(), Calls()
    start(runner, work, calls)
    assert work.started.wait(5)
    qtbot.waitUntil(lambda: bool(calls.calls), timeout=5000)
    runner.abandon()
    work.release.set()  # the work finishes its step before seeing the cancel
    # done comes last, so every later report has arrived by now
    qtbot.waitUntil(lambda: no_thread_left(runner), timeout=5000)

    assert calls.names() == ["progress"]


def test_an_abandoned_run_reports_no_more_progress(runner, qtbot):
    calls, go = Calls(), threading.Event()

    def report_twice(is_cancelled, report_progress):
        report_progress(10)
        go.wait(5)
        report_progress(90)  # the work has not looked at is_cancelled yet

    start(runner, report_twice, calls)
    qtbot.waitUntil(lambda: bool(calls.calls), timeout=5000)
    runner.abandon()
    go.set()
    qtbot.waitUntil(lambda: no_thread_left(runner), timeout=5000)

    assert calls.calls == [("progress", (10,), threading.get_ident())]


def test_stop_cancels_and_waits_for_the_thread(runner):
    work, calls = Gate(), Calls()
    start(runner, work, calls)
    assert work.started.wait(5)
    worker_thread = runner._runs[1].thread

    runner.stop()

    assert work.saw_cancel
    assert worker_thread.isFinished()
    assert not runner.is_running()
    assert no_thread_left(runner)


def test_stop_waits_for_abandoned_runs_too(runner):
    work = Gate()
    start(runner, work, Calls())
    assert work.started.wait(5)
    worker_thread = runner._runs[1].thread
    runner.abandon()

    runner.stop()

    assert worker_thread.isFinished()
    assert no_thread_left(runner)


def test_work_that_cancels_itself_ends_the_run_without_a_report(runner, qtbot):
    calls = Calls()

    def give_up(is_cancelled, report_progress):
        raise Cancelled()

    start(runner, give_up, calls)
    qtbot.waitUntil(lambda: not runner.is_running(), timeout=5000)

    assert calls.calls == []
    assert no_thread_left(runner)


def test_starting_while_a_run_is_current_is_refused(runner):
    work = Gate()
    start(runner, work, Calls())
    with pytest.raises(RuntimeError):
        runner.start(Gate())


def test_worker_and_thread_are_freed_on_this_thread(runner, qtbot):
    work, calls = Gate(), Calls()
    start(runner, work, calls)
    run = runner._runs[1]
    freed = []
    # Each records the thread that lets its object go, which frees the Qt
    # object with it
    weakref.finalize(run.worker, lambda: freed.append(threading.get_ident()))
    weakref.finalize(run.thread, lambda: freed.append(threading.get_ident()))
    del run
    work.release.set()
    qtbot.waitUntil(lambda: len(freed) == 2, timeout=5000)

    assert freed == [threading.get_ident()] * 2


def test_a_callback_may_start_the_next_run(runner, qtbot):
    calls = Calls()

    def then_second(result):
        runner.start(
            lambda is_cancelled, report_progress: result + 1, calls.record("second")
        )

    runner.start(lambda is_cancelled, report_progress: 1, then_second)
    qtbot.waitUntil(lambda: bool(calls.calls), timeout=5000)

    assert calls.calls == [("second", (2,), threading.get_ident())]
    qtbot.waitUntil(lambda: no_thread_left(runner), timeout=5000)
