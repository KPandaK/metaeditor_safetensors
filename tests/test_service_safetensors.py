import logging
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from safetensors import safe_open
from safetensors.numpy import load_file, save_file

from metaeditor_safetensors.services.safetensors_service import SafetensorsService

from .model_files import read_metadata, read_tensor_data, write_model_file


@pytest.fixture
def test_dir():
    """Set up a temporary directory for test files."""
    test_dir = tempfile.mkdtemp()
    yield test_dir
    # Remove the temporary directory after tests
    shutil.rmtree(test_dir)


@pytest.fixture
def service():
    """Create a SafetensorsService instance."""
    return SafetensorsService()


@pytest.fixture
def dummy_tensors():
    """Create dummy tensor data for testing."""
    return {
        "weight1": np.array([1, 2, 3]),
        "weight2": np.array([[4, 5], [6, 7]], dtype=np.float32),
    }


@pytest.fixture
def dummy_metadata():
    """Create dummy metadata for testing."""
    return {
        "author": "Test Suite",
        "license": "MIT",
        "description": "A file generated for compatibility testing.",
    }


@pytest.fixture
def test_filepath(test_dir):
    """Create a test file path."""
    return os.path.join(test_dir, "format_test.safetensors")


class TestSafetensorsService:
    """
    Tests that our custom SafetensorService can correctly read and write files
    compatible with the official safetensors library.
    """

    def test_read_compatibility(
        self, service, dummy_tensors, dummy_metadata, test_filepath
    ):
        """
        Verify metadata reader is compatible with the safetensors file format.
        """
        # Save a file using the official library
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        # Read the metadata using our custom service
        read_metadata = service.read_metadata(test_filepath)

        # verifies: PRD-METAEDITOR-R01
        # Reading returns the metadata exactly as stored, adding nothing
        assert read_metadata == dummy_metadata, (
            "READ FAILED: The metadata read does not match the safetensors file format."
        )

    def test_write_equivalency(self, service, dummy_tensors, dummy_metadata, test_dir):
        """
        Verify metadata writer is compatible with the numpy save function.
        """
        # 1. Define paths for the two files we will compare
        their_path = os.path.join(test_dir, "theirs.safetensors")
        our_path = os.path.join(test_dir, "ours.safetensors")

        # 2. Create the first file using the official library
        save_file(dummy_tensors, their_path, metadata=dummy_metadata)

        # 3. Create the second file using our service.
        # Our service modifies an existing file, so we first create a base
        # file (it can be a copy of the official one or a new one).
        shutil.copy(their_path, our_path)
        # Now, "save" the metadata into it using our service.

        # Use synchronous method for testing
        result_filepath = service.write_metadata(our_path, dummy_metadata)

        # Check operation succeeded
        assert result_filepath == our_path

        # 4. Load both files back using the official library
        tensors_theirs = load_file(their_path)
        tensors_ours = load_file(our_path)

        # Read metadata separately using safe_open
        with safe_open(their_path, framework="numpy") as f:
            metadata_theirs = f.metadata()

        with safe_open(our_path, framework="numpy") as f:
            metadata_ours = f.metadata()

        # 5. Assert that metadata is identical
        assert metadata_theirs == metadata_ours, (
            "WRITE FAILED: The metadata does not match the numpy library's output."
        )

        # 6. Assert that tensor data is identical
        assert len(tensors_theirs) == len(tensors_ours), (
            "WRITE FAILED: The number of tensors changed between numpy's save and our save."
        )

        for key, their_tensor in tensors_theirs.items():
            assert key in tensors_ours, (
                f"WRITE FAILED: Tensor '{key}' is missing from our service's output."
            )
            our_tensor = tensors_ours[key]
            np.testing.assert_array_equal(
                their_tensor,
                our_tensor,
                f"WRITE FAILED: Tensor '{key}' was corrupted by our service's save operation.",
            )

    def test_read_metadata_file_not_found(self, service):
        """Test FileNotFoundError handling when file doesn't exist."""
        with pytest.raises(FileNotFoundError):
            service.read_metadata("nonexistent_file.safetensors")

    def test_read_metadata_file_too_small(self, service, test_dir):
        """Test file too small error handling."""
        # Create a file with less than 8 bytes
        tiny_file = os.path.join(test_dir, "tiny.safetensors")
        with open(tiny_file, "wb") as f:
            f.write(b"tiny")  # Only 4 bytes

        with pytest.raises(ValueError) as exc_info:
            service.read_metadata(tiny_file)
        assert "Invalid safetensors file" in str(exc_info.value)

    def test_read_metadata_invalid_header_length(self, service, test_dir):
        """Test when header length field doesn't equal 8 bytes."""
        invalid_header_file = os.path.join(test_dir, "invalid_header.safetensors")
        with open(invalid_header_file, "wb") as f:
            # Write only 6 bytes instead of 8 for the header length
            f.write(b"123456")

        with pytest.raises(ValueError) as exc_info:
            service.read_metadata(invalid_header_file)
        assert "Invalid safetensors file" in str(exc_info.value)

    def test_write_metadata_invalid_header_length(self, service, test_dir):
        """Test write_metadata when header length field doesn't equal 8 bytes during write operation."""
        invalid_header_file = os.path.join(test_dir, "invalid_header_write.safetensors")
        with open(invalid_header_file, "wb") as f:
            # Write only 6 bytes instead of 8 for the header length
            f.write(b"123456")

        # Use synchronous method and expect exception
        with pytest.raises(IOError) as exc_info:
            service.write_metadata(invalid_header_file, {"new": "data"})

        assert "Invalid safetensors file" in str(exc_info.value)

    def test_read_metadata_truncated_header(self, service, test_dir):
        """Test truncated header error handling."""
        truncated_file = os.path.join(test_dir, "truncated.safetensors")
        with open(truncated_file, "wb") as f:
            # Write valid 8-byte header length indicating 100 bytes
            f.write((100).to_bytes(8, "little"))
            # But only write 10 bytes instead of 100
            f.write(b"short_data")

        with pytest.raises(ValueError) as exc_info:
            service.read_metadata(truncated_file)
        assert "truncated" in str(exc_info.value)

    def test_read_metadata_invalid_json(self, service, test_dir):
        """Test JSON decode error handling."""
        invalid_json_file = os.path.join(test_dir, "invalid_json.safetensors")
        invalid_json = b"invalid json content"

        with open(invalid_json_file, "wb") as f:
            # Write header length
            f.write(len(invalid_json).to_bytes(8, "little"))
            # Write invalid JSON
            f.write(invalid_json)

        with pytest.raises(ValueError) as exc_info:
            service.read_metadata(invalid_json_file)
        assert "Failed to parse JSON" in str(exc_info.value)

    def test_write_metadata_with_progress_callback(
        self, service, dummy_tensors, dummy_metadata, test_filepath
    ):
        """Test progress callback functionality."""
        # Create initial file
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        progress_calls = []

        def progress_callback(progress):
            progress_calls.append(progress)

        # Test with callback
        result_filepath = service.write_metadata(
            test_filepath,
            {"new": "data"},
            progress_callback=progress_callback,
        )

        # Verify progress was called and ended at 100%
        assert len(progress_calls) > 0
        assert progress_calls[-1] == 100
        assert result_filepath == test_filepath

    def test_write_metadata_cleanup_on_error(
        self, mocker, service, dummy_tensors, dummy_metadata, test_filepath
    ):
        """Test temp file cleanup when write fails."""
        # Create initial file
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)
        temp_file = test_filepath + ".tmp"

        # Mock to cause an error during file operations
        mocker.patch("builtins.open", side_effect=IOError("Simulated write error"))

        # Use synchronous method and expect exception
        with pytest.raises(IOError) as exc_info:
            service.write_metadata(test_filepath, {"new": "data"})

        assert "Simulated write error" in str(exc_info.value)

        # Verify temp file was cleaned up
        assert not os.path.exists(temp_file)

    def test_read_metadata_unexpected_error(
        self, mocker, service, dummy_tensors, dummy_metadata, test_filepath
    ):
        """Test general exception handling in read_metadata."""
        # Create valid file first
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        # Mock struct.unpack to raise an unexpected error
        mocker.patch(
            "metaeditor_safetensors.services.safetensors_service.struct.unpack",
            side_effect=RuntimeError("Unexpected error"),
        )
        with pytest.raises(ValueError) as exc_info:
            service.read_metadata(test_filepath)
        assert "unexpected error occurred" in str(exc_info.value)

    def test_read_metadata_no_metadata_key(self, service, dummy_tensors, test_filepath):
        """Test reading file that has no __metadata__ key."""
        # Create file without metadata using safetensors directly
        save_file(dummy_tensors, test_filepath)  # No metadata parameter

        # verifies: PRD-METAEDITOR-R01
        # A file with no metadata reads as empty: nothing is added
        assert service.read_metadata(test_filepath) == {}

    def test_shutdown_with_nothing_running(self, service):
        # Should not raise any errors
        service.shutdown()
        assert not service.is_saving()


class TestSafetensorsServiceAsync:
    """Test async functionality of SafetensorsService."""

    def test_write_metadata_async_success(
        self, service, dummy_tensors, dummy_metadata, test_filepath, qtbot
    ):
        """Test successful async metadata write."""
        # Create initial file
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        # Track callback calls
        success_calls = []
        error_calls = []

        def success_callback(filepath):
            success_calls.append(filepath)

        def error_callback(error):
            error_calls.append(error)

        new_metadata = {"new_key": "new_value", "author": "Test Author"}

        # Start async operation
        result = service.write_metadata_async(
            test_filepath,
            new_metadata,
            success_callback=success_callback,
            error_callback=error_callback,
        )

        # Should return True if started successfully
        assert result is True

        # Wait for completion using qtbot
        def check_completion():
            return len(success_calls) > 0 or len(error_calls) > 0

        qtbot.waitUntil(check_completion, timeout=5000)

        # Check results
        assert len(success_calls) == 1
        assert success_calls[0] == test_filepath
        assert len(error_calls) == 0

        # Verify metadata was actually written
        updated_metadata = service.read_metadata(test_filepath)

        assert updated_metadata == new_metadata

    def test_write_metadata_async_already_running(
        self, service, dummy_tensors, dummy_metadata, test_filepath, qtbot
    ):
        """Test that starting async operation while one is running returns False."""
        # Create initial file
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        # Start first operation
        result1 = service.write_metadata_async(test_filepath, {"first": "data"})
        assert result1 is True

        # Try to start second operation while first is running
        result2 = service.write_metadata_async(test_filepath, {"second": "data"})
        assert result2 is False

        # Clean up
        qtbot.waitUntil(lambda: not service.is_saving(), timeout=5000)

    def test_is_saving(
        self, service, dummy_tensors, dummy_metadata, test_filepath, qtbot
    ):
        """Test is_saving() method."""
        # Create initial file
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        # Initially not saving
        assert not service.is_saving()

        # Start operation
        result = service.write_metadata_async(test_filepath, {"new": "data"})
        assert result is True

        # Wait for completion
        qtbot.waitUntil(lambda: not service.is_saving(), timeout=5000)

        # Should not be saving after completion
        assert not service.is_saving()

    def test_write_metadata_async_no_callbacks(
        self, service, dummy_tensors, dummy_metadata, test_filepath, qtbot
    ):
        """Test async operation with no callbacks provided."""
        # Create initial file
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        # Start async operation with no callbacks
        result = service.write_metadata_async(
            test_filepath,
            {"new": "data"},
            # All callbacks are None (default)
        )

        # Should return True if started successfully
        assert result is True

        # Wait for completion
        qtbot.waitUntil(lambda: not service.is_saving(), timeout=5000)

        # Verify metadata was written even without callbacks
        updated_metadata = service.read_metadata(test_filepath)

        assert updated_metadata == {"new": "data"}


class TestSafetensorsServiceHashFunctionality:
    """Hash computation: SHA-256 of the tensor data, never written on read."""

    def test_reading_never_changes_stored_hash(self, service, dummy_tensors, test_dir):
        """verifies: PRD-METAEDITOR-R01
        verifies: PRD-METAEDITOR-R02

        A wrong stored hash is returned as stored; only the user may change it.
        """
        test_filepath = os.path.join(test_dir, "mismatch_test.safetensors")
        wrong = {"author": "Test", "modelspec.hash_sha256": "0x" + "0" * 64}
        save_file(dummy_tensors, test_filepath, metadata=wrong)

        assert service.read_metadata(test_filepath) == wrong

    def test_hash_format_and_consistency(
        self, service, dummy_tensors, dummy_metadata, test_filepath
    ):
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        hash1 = service.calculate_hash(test_filepath)
        hash2 = service.calculate_hash(test_filepath)

        assert hash1 == hash2
        assert hash1 is not None
        assert hash1.startswith("0x")
        assert len(hash1) == 66  # 0x + 64 hex chars
        assert all(c in "0123456789abcdef" for c in hash1[2:])

    def test_hash_covers_tensor_data_only(self, service, dummy_tensors, test_dir):
        """The hash depends on the tensor data, not on the metadata."""
        path1 = os.path.join(test_dir, "a.safetensors")
        path2 = os.path.join(test_dir, "b.safetensors")
        path3 = os.path.join(test_dir, "c.safetensors")
        save_file(dummy_tensors, path1, metadata={"author": "A"})
        save_file(dummy_tensors, path2, metadata={"author": "Someone else"})
        save_file({"weight1": np.array([9, 9, 9])}, path3, metadata={"author": "A"})

        assert service.calculate_hash(path1) == service.calculate_hash(path2)
        assert service.calculate_hash(path1) != service.calculate_hash(path3)

    def test_hash_unchanged_by_write(
        self, service, dummy_tensors, dummy_metadata, test_filepath
    ):
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)
        initial_hash = service.calculate_hash(test_filepath)

        service.write_metadata(test_filepath, {"author": "New Author"})

        assert service.calculate_hash(test_filepath) == initial_hash

    def test_hash_reports_progress_while_it_runs(self, service, test_filepath):
        """verifies: PRD-METAEDITOR-R11"""
        tensors = {"weight": np.arange(4096, dtype=np.float32)}  # 16 KiB
        save_file(tensors, test_filepath)
        service.HASH_CHUNK_SIZE = 1024

        progress: list = []
        service.calculate_hash(test_filepath, progress_callback=progress.append)

        # Progress rises step by step while hashing, not only at the end
        assert len([p for p in progress if 0 < p < 100]) >= 10
        assert progress == sorted(progress)
        assert progress[-1] == 100

    def test_hash_can_be_cancelled(
        self, service, dummy_tensors, dummy_metadata, test_filepath
    ):
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)

        assert service.calculate_hash(test_filepath, is_cancelled=lambda: True) is None

    def test_cancelling_the_hash_waits_until_it_lets_go_of_the_file(self, service):
        hashing, let_go = threading.Event(), threading.Event()

        def slow_hash(filepath, progress_callback=None, is_cancelled=None):
            hashing.set()
            while not is_cancelled():
                time.sleep(0.01)
            time.sleep(0.1)  # finishing the chunk it was reading
            let_go.set()
            return None

        service.calculate_hash = slow_hash
        service.compute_hash_async("model.safetensors")
        assert hashing.wait(5)

        service.cancel_hash()

        assert let_go.is_set()

    def test_shutdown_waits_for_a_save_in_progress(self, service):
        writing, written = threading.Event(), threading.Event()

        def slow_write(
            filepath, metadata, progress_callback=None, source_filepath=None
        ):
            writing.set()
            time.sleep(0.2)
            written.set()
            return filepath

        service.write_metadata = slow_write
        assert service.write_metadata_async("model.safetensors", {"a": "b"})
        assert writing.wait(5)

        service.shutdown()

        assert written.is_set()

    def test_hash_async_runs_off_the_ui_thread(
        self, service, dummy_tensors, dummy_metadata, test_filepath, qtbot
    ):
        """verifies: PRD-METAEDITOR-R11"""
        save_file(dummy_tensors, test_filepath, metadata=dummy_metadata)
        expected = service.calculate_hash(test_filepath)

        hashing_threads: list = []
        calculate_hash = service.calculate_hash

        def spy(*args, **kwargs):
            hashing_threads.append(threading.get_ident())
            return calculate_hash(*args, **kwargs)

        service.calculate_hash = spy
        results: list = []

        service.compute_hash_async(
            test_filepath,
            success_callback=lambda path, value: results.append((path, value)),
        )
        qtbot.waitUntil(lambda: bool(results), timeout=5000)
        service.cancel_hash()

        assert results == [(test_filepath, expected)]
        assert hashing_threads
        assert threading.get_ident() not in hashing_threads

    def test_hashes_match_only_exact_modelspec_format(self, service):
        computed = "0x" + "ab" * 32
        assert service.hashes_match(computed, computed)
        assert not service.hashes_match(computed.upper(), computed)
        assert not service.hashes_match("", computed)
        assert not service.hashes_match(None, computed)


class TestWriteStringValues:
    def test_non_string_values_are_written_as_strings(
        self, service, dummy_tensors, test_filepath
    ):
        """verifies: PRD-METAEDITOR-R06
        verifies: PRD-METAEDITOR-R12
        """
        save_file(dummy_tensors, test_filepath, metadata={"author": "A"})

        service.write_metadata(
            test_filepath, {"author": "A", "modelspec.tags": ["a", "b"], "steps": 3}
        )

        # The official library only reads string-to-string metadata
        with safe_open(test_filepath, framework="numpy") as f:
            metadata = f.metadata()
        assert metadata == {"author": "A", "modelspec.tags": '["a", "b"]', "steps": "3"}


# --- The file on disk around a save ---

# More than one copy chunk, so a write can stop part of the way through
BIG_TENSOR_DATA = bytes(range(256)) * (10 * 1024)


def folder_contents(folder: Path):
    return {p.name: p.read_bytes() for p in folder.iterdir()}


@pytest.fixture
def model_folder(tmp_path):
    """A model, and beside it a file a user named as the save's temporary
    file would be named."""
    write_model_file(tmp_path / "model.safetensors", {"a": "1"}, BIG_TENSOR_DATA)
    (tmp_path / "model.safetensors.tmp").write_bytes(b"the user's own file")
    return tmp_path


def stop_after_first_chunk(progress):
    if progress < 100:
        raise OSError("The device is not ready")


@pytest.mark.parametrize("save_as", [False, True])
def test_a_save_changes_only_the_file_saved_to(service, model_folder, save_as):
    """verifies: PRD-METAEDITOR-R03"""
    source = model_folder / "model.safetensors"
    target = model_folder / ("copy.safetensors" if save_as else "model.safetensors")
    before = folder_contents(model_folder)

    service.write_metadata(
        str(target), {"a": "2"}, source_filepath=str(source) if save_as else None
    )

    after = folder_contents(model_folder)
    assert read_metadata(target) == {"a": "2"}
    assert read_tensor_data(target) == BIG_TENSOR_DATA
    del after[target.name]
    before.pop(target.name, None)
    assert after == before


@pytest.mark.parametrize("save_as", [False, True])
@pytest.mark.parametrize("fails_at", ["copying", "replacing"])
def test_a_failed_save_leaves_every_file_as_it_was(
    service, model_folder, mocker, save_as, fails_at
):
    """verifies: PRD-METAEDITOR-R04"""
    source = model_folder / "model.safetensors"
    target = model_folder / ("copy.safetensors" if save_as else "model.safetensors")
    before = folder_contents(model_folder)
    progress = None
    if fails_at == "copying":
        progress = stop_after_first_chunk
    else:
        mocker.patch(
            "metaeditor_safetensors.services.safetensors_service.os.replace",
            side_effect=OSError("No space left on device"),
        )

    with pytest.raises(IOError, match="Failed to save file"):
        service.write_metadata(
            str(target),
            {"a": "2"},
            progress_callback=progress,
            source_filepath=str(source) if save_as else None,
        )

    assert folder_contents(model_folder) == before


def test_a_save_as_from_a_file_gone_missing_leaves_the_folder_alone(
    service, model_folder
):
    """verifies: PRD-METAEDITOR-R04"""
    before = folder_contents(model_folder)

    with pytest.raises(IOError, match="Failed to save file"):
        service.write_metadata(
            str(model_folder / "model.safetensors"),
            {"a": "2"},
            source_filepath=str(model_folder / "gone.safetensors"),
        )

    assert folder_contents(model_folder) == before


def test_a_save_is_on_the_disk_before_it_replaces_the_model(service, tmp_path, mocker):
    """A crash just after a save must find the old model or the new one,
    never a file the disk had not yet been given.

    verifies: PRD-METAEDITOR-R04
    """
    # Copied in whole megabytes and then a tail small enough to wait in
    # Python's write buffer until it is flushed
    target = write_model_file(
        tmp_path / "model.safetensors", {"a": "1"}, bytes(2 * 1024 * 1024 + 100)
    )
    module = "metaeditor_safetensors.services.safetensors_service.os"
    events = []
    fsync, replace = os.fsync, os.replace

    def record_fsync(fd):
        events.append(("fsync", os.fstat(fd).st_size))
        fsync(fd)

    def record_replace(src, dst):
        events.append(("replace", os.path.getsize(src)))
        replace(src, dst)

    mocker.patch(f"{module}.fsync", side_effect=record_fsync)
    mocker.patch(f"{module}.replace", side_effect=record_replace)

    service.write_metadata(str(target), {"a": "2"})

    size = target.stat().st_size
    # The whole new file reaches the disk before it takes the model's place
    assert events[:2] == [("fsync", size), ("replace", size)]
    if os.name != "nt":
        # and on POSIX, so does the folder entry that now names it
        assert [e[0] for e in events[2:]] == ["fsync"]
