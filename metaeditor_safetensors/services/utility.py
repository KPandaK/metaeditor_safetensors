import base64
import json
from enum import Enum
from importlib import resources
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QImageWriter, QPixmap


class ModelType(Enum):
    UNKNOWN = "Unknown"
    IMAGE_GENERATION = "Image Generation"
    TEXT_PREDICTION = "Text Prediction"


def metadata_value_as_string(value: Any) -> str:
    """A metadata value as the string it is written as: itself if a string,
    otherwise its JSON text."""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except TypeError, ValueError:
        return str(value)


def non_string_keys(metadata: Dict[str, Any]) -> List[str]:
    """Keys whose values are not strings, which saving will turn into text."""
    return sorted(key for key, value in metadata.items() if not isinstance(value, str))


def get_project_root(start_path: Optional[Path] = None) -> Path:
    if start_path is None:
        start_path = Path.cwd()
    else:
        start_path = Path(start_path).resolve()

    # Search upward for project markers
    markers = ["pyproject.toml", ".git", "justfile"]
    for path in [start_path] + list(start_path.parents):
        for marker in markers:
            if (path / marker).exists():
                return path

    # Fallback to current directory if no markers found
    return start_path


def get_package_root(package_name: str = "metaeditor_safetensors") -> Path:
    try:
        package_files = resources.files(package_name)
        return Path(str(package_files))

    except Exception:
        # Fallback: find in project structure
        project_root = get_project_root()
        return project_root / package_name


def read_image(filepath: str) -> QImage:
    """The image in a file, as Qt reads it; ValueError if it cannot be read."""
    image = QImage(filepath)
    if image.isNull():
        raise ValueError(f"Unsupported or corrupted image file: {filepath}")
    return image


def image_to_data_uri(image: QImage) -> str:
    """The image as a WebP data URI, the form the thumbnail is held in."""
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QImageWriter(buffer, b"webp")
    writer.setQuality(100)
    writer.setCompression(100)
    if not writer.write(image):
        raise ValueError(f"Failed to write WebP: {writer.errorString()}")
    encoded = base64.b64encode(buffer.data().data()).decode("utf-8")
    buffer.close()
    return f"data:image/webp;base64,{encoded}"


def filepath_to_data_uri(filepath: str) -> str:
    return image_to_data_uri(read_image(filepath))


def megabytes_apart(size: int, limit: int) -> Tuple[str, str]:
    """Two sizes in bytes as megabytes (1 MB is 1,000,000 bytes), with as
    many decimals as it takes for them to read differently, from one to six."""
    for decimals in range(1, 7):
        shown = (f"{size / 1e6:.{decimals}f} MB", f"{limit / 1e6:.{decimals}f} MB")
        if shown[0] != shown[1]:
            break
    return shown


def prepare_thumbnail(filepath: str) -> Tuple[QImage, str]:
    """The image in a file and the data URI the thumbnail would hold for it.
    Safe to run off the GUI thread."""
    image = read_image(filepath)
    return image, image_to_data_uri(image)


def scaled_to_longer_side(image: QImage, longer_side: int) -> QImage:
    """The image with its longer side at longer_side pixels, proportions kept
    to the nearest whole pixel and no side under 1."""
    width, height = image.width(), image.height()
    factor = longer_side / max(width, height)
    return image.scaled(
        max(1, round(width * factor)),
        max(1, round(height * factor)),
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


class Cancelled(Exception):
    """Raised when work is stopped before it finishes."""


def downscale_to_limit(
    image: QImage,
    stored_size: int,
    limit: int,
    is_cancelled: Callable[[], bool] = lambda: False,
) -> str:
    """The data URI of the image shrunk, proportions kept, until its stored
    size is at or under limit bytes, with its sides no more than a tenth
    smaller than the largest that would fit.

    stored_size is the size of the image's own data URI, which is over the
    limit. The search works on the longer side in whole pixels, between a
    size that fits and one that does not, starting from the size the area
    ratio suggests, and stops once the size that fits is at least nine
    tenths of the one that does not, or one pixel below it.
    """
    longer = max(image.width(), image.height())
    too_big = longer
    fits: Optional[Tuple[int, str]] = None
    candidate = max(1, min(longer - 1, int(longer * (limit / stored_size) ** 0.5)))
    while True:
        if is_cancelled():
            raise Cancelled()
        data_uri = image_to_data_uri(scaled_to_longer_side(image, candidate))
        size = len(data_uri)
        if size <= limit:
            fits = (candidate, data_uri)
        else:
            too_big = candidate
        if fits is not None:
            if fits[0] * 10 >= too_big * 9 or too_big - fits[0] <= 1:
                return fits[1]
            candidate = max(
                fits[0] + 1, min(too_big - 1, int((fits[0] * too_big) ** 0.5))
            )
        elif candidate == 1:
            raise ValueError("The image cannot be made small enough for the limit.")
        else:
            shrink = min(0.9, (limit / size) ** 0.5)
            candidate = max(1, int(candidate * shrink))


def data_uri_to_pixmap(data_uri: str) -> QPixmap | None:
    if not data_uri or "base64," not in data_uri:
        return None

    try:
        base64_data = data_uri.split("base64,")[1]
        pixmap_data = base64.b64decode(base64_data)
        pixmap = QPixmap()
        pixmap.loadFromData(pixmap_data)
        return pixmap if not pixmap.isNull() else None
    except Exception:
        return None


def pixmap_to_data_uri(pixmap: QPixmap) -> str:
    if pixmap.isNull():
        return ""

    # Convert pixmap to PNG bytes
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not pixmap.save(buffer, "PNG"):
        return ""

    png_bytes = buffer.data().data()
    buffer.close()

    # Encode as base64 data URI
    encoded_string = base64.b64encode(png_bytes).decode("utf-8")
    return f"data:image/png;base64,{encoded_string}"
