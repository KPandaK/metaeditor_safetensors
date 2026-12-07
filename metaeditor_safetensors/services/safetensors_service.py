import hashlib
import json
import logging
import os
import struct
from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import QThread

from .hash_worker import HashWorker
from .save_worker import SaveWorker

logger = logging.getLogger(__name__)


def to_string_metadata(metadata: Dict[str, Any]) -> Dict[str, str]:
    """Return the metadata with every value as a string.

    A model file's metadata maps strings to strings; a value of another type
    (for example from a file another tool wrote) is written as its JSON text.
    """
    result: Dict[str, str] = {}
    for key, value in metadata.items():
        if isinstance(value, str):
            result[str(key)] = value
            continue
        try:
            text = json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            text = str(value)
        logger.warning("Writing non-string metadata value for %s as text", key)
        result[str(key)] = text
    return result


class SafetensorsService:
    def __init__(self):
        self._save_worker: Optional[SaveWorker] = None
        self._worker_thread: Optional[QThread] = None
        self._hash_worker: Optional[HashWorker] = None
        self._hash_thread: Optional[QThread] = None

    def read_metadata(self, filepath: str) -> Dict[str, Any]:
        try:
            with open(filepath, "rb") as f:
                # Read the 8-byte header length
                header_len_bytes = f.read(8)
                if len(header_len_bytes) != 8:
                    raise ValueError("Invalid safetensors file.")

                header_len = struct.unpack("<Q", header_len_bytes)[0]

                # Read the JSON header
                header_bytes = f.read(header_len)
                if len(header_bytes) != header_len:
                    raise ValueError("File is truncated or header length is incorrect.")

                header_json = json.loads(header_bytes.decode("utf-8"))

                # Return the metadata exactly as stored: opening a file never
                # changes it.
                metadata = header_json.get("__metadata__", {})

            return dict(metadata)

        except FileNotFoundError:
            raise
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to parse JSON header: {e}")
        except Exception as e:
            raise ValueError(
                f"An unexpected error occurred while reading the file: {e}"
            )

    def write_metadata(
        self,
        filepath: str,
        metadata: Dict[str, Any],
        progress_callback: Optional[Callable[[int], None]] = None,
        source_filepath: Optional[str] = None,
    ) -> str:
        temp_filepath = filepath + ".tmp"
        source_file = source_filepath or filepath

        try:
            with open(source_file, "rb") as f_in, open(temp_filepath, "wb") as f_out:
                # Read and update the header
                header_len_bytes = f_in.read(8)
                if len(header_len_bytes) != 8:
                    raise ValueError("Invalid safetensors file.")

                header_len = struct.unpack("<Q", header_len_bytes)[0]
                header_bytes = f_in.read(header_len)
                header_json = json.loads(header_bytes.decode("utf-8"))

                # Update the metadata; every value is written as a string
                header_json["__metadata__"] = to_string_metadata(metadata)

                # Use compact JSON formatting to match typical safetensors format
                new_header_bytes = json.dumps(
                    header_json, separators=(",", ":")
                ).encode("utf-8")
                new_header_len = len(new_header_bytes)
                f_out.write(struct.pack("<Q", new_header_len))
                f_out.write(new_header_bytes)

                # Stream tensor data from old file to new file
                tensor_data_start = 8 + header_len
                f_in.seek(tensor_data_start)

                total_size = os.path.getsize(source_file)
                bytes_copied = 0
                chunk_size = 1024 * 1024

                while True:
                    chunk = f_in.read(chunk_size)
                    if not chunk:
                        break
                    f_out.write(chunk)
                    bytes_copied += len(chunk)
                    if progress_callback is not None and total_size > 0:
                        denominator = total_size - tensor_data_start
                        if denominator > 0:
                            progress = int((bytes_copied / denominator) * 100)
                        else:
                            # If denominator is zero, assume complete.
                            progress = 100
                        progress_callback(min(progress, 100))

            # Replace the original file with the temp file
            os.replace(temp_filepath, filepath)

            if progress_callback is not None:
                progress_callback(100)

            return filepath

        except Exception as e:
            # Clean up the temp file on error
            if os.path.exists(temp_filepath):
                os.remove(temp_filepath)
            raise IOError(f"Failed to save file: {e}")
        finally:
            # Final cleanup just in case
            if os.path.exists(temp_filepath):
                try:
                    os.remove(temp_filepath)
                except OSError:
                    pass

    def calculate_hash(
        self,
        filepath: str,
        progress_callback: Optional[Callable[[int], None]] = None,
        is_cancelled: Optional[Callable[[], bool]] = None,
    ) -> Optional[str]:
        """Return the hash of the file's tensor data, or None if cancelled."""
        hasher = hashlib.sha256()

        with open(filepath, "rb") as f:
            # Read the header size
            header_len_bytes = f.read(8)
            if len(header_len_bytes) != 8:
                raise ValueError("Invalid safetensors file.")

            header_len = struct.unpack("<Q", header_len_bytes)[0]
            tensor_data_start = 8 + header_len
            total = max(os.path.getsize(filepath) - tensor_data_start, 0)

            # Skip the header
            f.seek(tensor_data_start)

            # 4MB chunks
            CHUNK_SIZE = 4 * 1024 * 1024
            hashed = 0
            last_progress = -1

            # Read the tensor data and hash it
            for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
                if is_cancelled is not None and is_cancelled():
                    return None
                hasher.update(chunk)
                hashed += len(chunk)
                if progress_callback is not None and total > 0:
                    progress = min(int(hashed * 100 / total), 100)
                    if progress != last_progress:
                        last_progress = progress
                        progress_callback(progress)

        if progress_callback is not None:
            progress_callback(100)

        # Return hash in ModelSpec format (0x prefix + lowercase hex)
        return f"0x{hasher.hexdigest().lower()}"

    @staticmethod
    def hashes_match(stored: Any, computed: str) -> bool:
        """Whether a stored hash is the computed one, in ModelSpec format."""
        return isinstance(stored, str) and stored == computed

    def compute_hash_async(
        self,
        filepath: str,
        progress_callback: Optional[Callable[[int], None]] = None,
        success_callback: Optional[Callable[[str, str], None]] = None,
        error_callback: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        """Hash the file on a worker thread, cancelling any hash in progress."""
        self.cancel_hash()

        self._hash_worker = HashWorker(self, filepath)
        self._hash_thread = QThread()
        self._hash_worker.moveToThread(self._hash_thread)

        if progress_callback:
            self._hash_worker.progress.connect(progress_callback)
        if success_callback:
            self._hash_worker.finished.connect(success_callback)
        if error_callback:
            self._hash_worker.error.connect(error_callback)

        self._hash_thread.started.connect(self._hash_worker.run)
        self._hash_worker.done.connect(self._hash_thread.quit)
        self._hash_thread.start()

    def is_hashing(self) -> bool:
        return self._hash_thread is not None and self._hash_thread.isRunning()

    def cancel_hash(self) -> None:
        """Stop a hash in progress and wait until it no longer holds the file."""
        if self._hash_worker is not None:
            self._hash_worker.cancel()
        if self._hash_thread is not None:
            self._hash_thread.quit()
            self._hash_thread.wait()
        self._hash_thread = None
        self._hash_worker = None

    def write_metadata_async(
        self,
        filepath: str,
        metadata: Dict[str, Any],
        progress_callback: Optional[Callable[[int], None]] = None,
        success_callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
        source_filepath: Optional[str] = None,
    ) -> bool:
        if self.is_saving():
            return False

        self._save_worker = SaveWorker(self, filepath, metadata, source_filepath)
        self._worker_thread = QThread()
        self._save_worker.moveToThread(self._worker_thread)

        # Connect signals to callbacks
        if progress_callback:
            self._save_worker.progress.connect(progress_callback)
        if success_callback:
            self._save_worker.finished.connect(success_callback)
        if error_callback:
            self._save_worker.error.connect(error_callback)

        # Connect thread started signal to worker run method
        self._worker_thread.started.connect(self._save_worker.run)

        # Connect cleanup - use queued connections to avoid blocking
        self._save_worker.finished.connect(self._worker_thread.quit)
        self._save_worker.error.connect(self._worker_thread.quit)
        self._worker_thread.finished.connect(self._on_save_finished)

        # Start thread
        self._worker_thread.start()
        return True

    def is_saving(self) -> bool:
        return self._worker_thread is not None and self._worker_thread.isRunning()

    def _on_save_finished(self):
        if self._worker_thread:
            self._worker_thread.wait()
            self._worker_thread = None
        self._save_worker = None

    def shutdown(self):
        self.cancel_hash()
        if self._worker_thread and self._worker_thread.isRunning():
            self._worker_thread.quit()
            self._worker_thread.wait(5000)  # Wait up to 5 seconds
        self._worker_thread = None
        self._save_worker = None
