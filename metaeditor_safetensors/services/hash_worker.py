from typing import Any

from PySide6.QtCore import QObject, Signal


class HashWorker(QObject):
    """Computes a model file's hash on a worker thread, with progress."""

    progress = Signal(int)
    # (filepath, hash) when the hash was computed
    finished = Signal(str, str)
    # (filepath, error message) when it could not be
    error = Signal(str, str)
    # Always emitted last, including after a cancel, so the thread can stop
    done = Signal()

    def __init__(self, service: Any, filepath: str, parent=None):
        super().__init__(parent)
        self._service = service
        self._filepath = filepath
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled

    def run(self) -> None:
        try:
            result = self._service.calculate_hash(
                self._filepath,
                progress_callback=self.progress.emit,
                is_cancelled=self.is_cancelled,
            )
            if result is not None and not self._cancelled:
                self.finished.emit(self._filepath, result)
        except Exception as e:
            if not self._cancelled:
                self.error.emit(self._filepath, str(e))
        finally:
            self.done.emit()
