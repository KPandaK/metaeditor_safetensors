"""Write and read model files byte for byte, including metadata that holds
values other than strings, as some tools write them (the official library
refuses to)."""

import json
import struct
from pathlib import Path
from typing import Any, Dict

TENSOR_DATA = bytes(range(256)) * 16


def write_model_file(
    path: Path, metadata: Dict[str, Any], data: bytes = TENSOR_DATA
) -> Path:
    """Write a model file whose metadata may hold any JSON value."""
    header = {
        "weight": {
            "dtype": "F32",
            "shape": [len(data) // 4],
            "data_offsets": [0, len(data)],
        },
        "__metadata__": metadata,
    }
    raw = json.dumps(header).encode("utf-8")
    raw += b" " * (-len(raw) % 8)
    path.write_bytes(struct.pack("<Q", len(raw)) + raw + data)
    return path


def read_metadata(path: Path) -> Dict[str, Any]:
    with open(path, "rb") as f:
        (size,) = struct.unpack("<Q", f.read(8))
        metadata: Dict[str, Any] = json.loads(f.read(size)).get("__metadata__", {})
        return metadata


def read_tensor_data(path: Path) -> bytes:
    with open(path, "rb") as f:
        (size,) = struct.unpack("<Q", f.read(8))
        f.seek(8 + size)
        return f.read()
