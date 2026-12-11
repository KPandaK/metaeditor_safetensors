import hashlib
import json
import logging
import os
import struct
from typing import Any, BinaryIO, Callable, Dict, Optional

from .background_runner import BackgroundRunner
from .utility import metadata_value_as_string, non_string_keys

logger = logging.getLogger(__name__)


def to_string_metadata(metadata: Dict[str, Any]) -> Dict[str, str]:
    """Return the metadata with every value as a string.

    A model file's metadata maps strings to strings; a value of another type
    (for example from a file another tool wrote) is written as its JSON text.
    """
    for key in non_string_keys(metadata):
        logger.warning("Writing non-string metadata value for %s as text", key)
    return {
        str(key): metadata_value_as_string(value) for key, value in metadata.items()
    }


def _create_temp_file(filepath: str) -> BinaryIO:
    """Create the file a save writes before it replaces filepath, beside it,
    under a name no file has: a file already there is the user's to keep."""
    for attempt in range(100):
        candidate = f"{filepath}.{attempt}.tmp" if attempt else f"{filepath}.tmp"
        try:
            return open(candidate, "xb")
        except FileExistsError:
            continue
    raise FileExistsError(f"No free name for a temporary file beside {filepath}")


def _sync_folder(filepath: str) -> None:
    """Put the folder entry naming filepath on the disk, where the system
    allows it. Windows cannot open a folder for this; there, and if it fails,
    a crash can at worst undo the rename and leave the old file."""
    if os.name == "nt":
        return
    try:
        folder = os.open(os.path.dirname(os.path.abspath(filepath)), os.O_RDONLY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)
    except OSError as e:
        # The file is saved by now: this must not report the save as failed
        logger.warning("Could not sync the folder of %s: %s", filepath, e)


class SafetensorsService:
    # Bytes of tensor data hashed between progress reports and cancel checks
    HASH_CHUNK_SIZE = 4 * 1024 * 1024

    def __init__(self) -> None:
        self._hash_runner = BackgroundRunner()
        self._save_runner = BackgroundRunner()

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
        source_file = source_filepath or filepath
        # Set once this save has made its temporary file, which only it removes
        temp_filepath: Optional[str] = None

        try:
            with open(source_file, "rb") as f_in, _create_temp_file(filepath) as f_out:
                temp_filepath = f_out.name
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

                # On the disk before it replaces the model, so a crash leaves
                # the old file or the new one, never a part-written one
                f_out.flush()
                os.fsync(f_out.fileno())

            # Replace the original file with the temp file
            os.replace(temp_filepath, filepath)
            temp_filepath = None
            _sync_folder(filepath)

            if progress_callback is not None:
                progress_callback(100)

            return filepath

        except Exception as e:
            raise IOError(f"Failed to save file: {e}")
        finally:
            if temp_filepath is not None:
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

            chunk_size = self.HASH_CHUNK_SIZE
            hashed = 0
            last_progress = -1

            # Read the tensor data and hash it
            for chunk in iter(lambda: f.read(chunk_size), b""):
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

        def hash_file(
            is_cancelled: Callable[[], bool], report_progress: Callable[[int], None]
        ) -> Optional[str]:
            return self.calculate_hash(
                filepath, progress_callback=report_progress, is_cancelled=is_cancelled
            )

        def on_finished(file_hash: str) -> None:
            if success_callback:
                success_callback(filepath, file_hash)

        def on_error(message: str) -> None:
            if error_callback:
                error_callback(filepath, message)

        self._hash_runner.start(hash_file, on_finished, on_error, progress_callback)

    def cancel_hash(self) -> None:
        """Stop a hash in progress and wait until it no longer holds the file."""
        self._hash_runner.stop()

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

        def write(
            is_cancelled: Callable[[], bool], report_progress: Callable[[int], None]
        ) -> str:
            return self.write_metadata(
                filepath,
                metadata,
                progress_callback=report_progress,
                source_filepath=source_filepath,
            )

        self._save_runner.start(
            write, success_callback, error_callback, progress_callback
        )
        return True

    def is_saving(self) -> bool:
        return self._save_runner.is_running()

    def shutdown(self):
        self._hash_runner.stop()
        self._save_runner.stop()
