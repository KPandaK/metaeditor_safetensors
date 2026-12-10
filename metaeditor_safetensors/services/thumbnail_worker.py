from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, QThread, Signal

from .utility import Cancelled


class ThumbnailWorker(QObject):
    """Runs one piece of thumbnail work, reading, encoding or downscaling an
    image, on its own thread, so the window stays responsive."""

    finished = Signal(object)
    error = Signal(str)
    # Always emitted last, including after a cancel, so the thread can stop
    done = Signal()

    def __init__(self, work: Callable[[Callable[[], bool]], Any]):
        super().__init__()
        self._work = work
        self._cancelled = False
        self._thread: Optional[QThread] = None

    def start(self) -> None:
        self._thread = QThread()
        self.moveToThread(self._thread)
        self._thread.started.connect(self._run)
        self.done.connect(self._thread.quit)
        self._thread.start()

    def abandon(self) -> None:
        """Ask the work to stop at its next step, without waiting. An
        abandoned worker reports nothing but done; keep it until then."""
        self._cancelled = True

    def stop(self) -> None:
        """Abandon the work and wait for its thread to end. Called once the
        worker is done, the wait is brief; before then, it lasts as long as
        the step running, so only closing the product does that."""
        self.abandon()
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()

    def is_cancelled(self) -> bool:
        return self._cancelled

    def _run(self) -> None:
        try:
            result = self._work(self.is_cancelled)
            if not self._cancelled:
                self.finished.emit(result)
        except Cancelled:
            pass
        except Exception as e:
            if not self._cancelled:
                self.error.emit(str(e))
        finally:
            self.done.emit()
