from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import QObject, QThread, Signal, Slot

from .utility import Cancelled

# What a run does on its thread: given is_cancelled and report_progress, return
# the result. It checks is_cancelled between steps and may raise Cancelled.
Work = Callable[[Callable[[], bool], Callable[[int], None]], Any]


class _Worker(QObject):
    """Runs one piece of work on the thread it is moved to. Every signal
    carries the run's id, so the runner never needs to ask who sent it."""

    progress = Signal(int, int)
    finished = Signal(int, object)
    error = Signal(int, str)
    # Always emitted last, including after a cancel
    done = Signal(int)

    def __init__(self, run_id: int, work: Work):
        super().__init__()
        self._run_id = run_id
        self._work = work
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled

    def _report_progress(self, value: int) -> None:
        self.progress.emit(self._run_id, value)

    @Slot()
    def run(self) -> None:
        try:
            result = self._work(self.is_cancelled, self._report_progress)
            if not self._cancelled:
                self.finished.emit(self._run_id, result)
        except Cancelled:
            pass
        except Exception as e:
            if not self._cancelled:
                self.error.emit(self._run_id, str(e))
        finally:
            self.done.emit(self._run_id)


class _Run:
    """A run's worker and thread, and what to call when it reports."""

    def __init__(
        self,
        worker: _Worker,
        thread: QThread,
        on_finished: Optional[Callable[[Any], None]],
        on_error: Optional[Callable[[str], None]],
        on_progress: Optional[Callable[[int], None]],
    ):
        self.worker = worker
        self.thread = thread
        self.on_finished = on_finished
        self.on_error = on_error
        self.on_progress = on_progress

    def forget_callbacks(self) -> None:
        # The callbacks may refer back to their owner: dropping them keeps the
        # two out of a reference cycle, which Python would free at a moment of
        # its own choosing, possibly on the worker's thread
        self.on_finished = self.on_error = self.on_progress = None

    def wait(self) -> None:
        """Ask the work to stop and wait for its thread to end. Once the work
        has returned, the wait is brief; before then, it lasts as long as the
        step running."""
        self.worker.cancel()
        self.thread.quit()
        self.thread.wait()


class BackgroundRunner(QObject):
    """Runs work on a thread of its own, one run at a time, and calls back on
    the thread the runner lives on, the UI thread.

    An abandoned run reports nothing and is kept until its work returns, so
    abandoning never waits; only stop waits. A run's worker and thread are let
    go on the runner's thread, once their thread has ended.
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._last_id = 0
        self._current: Optional[int] = None
        # Every run whose thread may still be running, current or abandoned
        self._runs: Dict[int, _Run] = {}

    def is_running(self) -> bool:
        """Whether a run has started and not yet reported or been abandoned."""
        return self._current is not None

    def start(
        self,
        work: Work,
        on_finished: Optional[Callable[[Any], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_progress: Optional[Callable[[int], None]] = None,
    ) -> None:
        """Run work on its own thread, then on_finished with its result, or
        on_error with the message of what it raised, on this runner's thread.
        on_progress gets each value the work reports while the run is current."""
        if self._current is not None:
            raise RuntimeError("A run is already in progress")
        self._last_id += 1
        run_id = self._last_id
        worker = _Worker(run_id, work)
        thread = QThread()
        worker.moveToThread(thread)
        # Slots of this object, so they run on its thread, not the worker's
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_finished)
        worker.error.connect(self._on_error)
        worker.done.connect(self._on_done)
        thread.started.connect(worker.run)
        self._runs[run_id] = _Run(worker, thread, on_finished, on_error, on_progress)
        self._current = run_id
        thread.start()

    def abandon(self) -> None:
        """Ask the current run to stop at its next step and drop its report,
        without waiting for it."""
        if self._current is None:
            return
        run = self._runs[self._current]
        self._current = None
        run.worker.cancel()
        run.forget_callbacks()

    def stop(self) -> None:
        """Abandon the current run and wait for every run's thread to end."""
        self.abandon()
        runs, self._runs = list(self._runs.values()), {}
        for run in runs:
            run.wait()

    def _end_current(self, run_id: int) -> Optional[_Run]:
        """End the run and return it, if it is the current one."""
        if run_id != self._current:
            return None
        self._current = None
        run = self._runs.pop(run_id)
        run.wait()
        return run

    @Slot(int, int)
    def _on_progress(self, run_id: int, value: int) -> None:
        if run_id == self._current:
            on_progress = self._runs[run_id].on_progress
            if on_progress is not None:
                on_progress(value)

    @Slot(int, object)
    def _on_finished(self, run_id: int, result: Any) -> None:
        run = self._end_current(run_id)
        if run is not None and run.on_finished is not None:
            run.on_finished(result)

    @Slot(int, str)
    def _on_error(self, run_id: int, message: str) -> None:
        run = self._end_current(run_id)
        if run is not None and run.on_error is not None:
            run.on_error(message)

    @Slot(int)
    def _on_done(self, run_id: int) -> None:
        # A run that reported has already ended. One abandoned, or stopped by
        # its own work without a report, ends here.
        if run_id == self._current:
            self._current = None
        run = self._runs.pop(run_id, None)
        if run is not None:
            run.wait()
