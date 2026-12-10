import math
from enum import Enum
from typing import Any, List

from pydantic import BaseModel, Field, field_validator

# The thumbnail size limit, in bytes of stored size (1 MB is 1,000,000 bytes)
DEFAULT_THUMBNAIL_SIZE_LIMIT = 2_000_000
MIN_THUMBNAIL_SIZE_LIMIT = 100_000


class WindowSettings(BaseModel):
    width: int = 1100
    height: int = 800


class Settings(BaseModel):
    config_version: str = "1.0"
    recent_files: List[str] = []
    theme: str = "system"
    window: WindowSettings = Field(default_factory=WindowSettings)
    thumbnail_size_limit: int = DEFAULT_THUMBNAIL_SIZE_LIMIT

    @field_validator("thumbnail_size_limit", mode="before")
    @classmethod
    def _usable_thumbnail_size_limit(cls, value: Any) -> int:
        """A limit edited by hand into something unusable falls back to the
        default, or up to the smallest limit, without losing other settings."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return DEFAULT_THUMBNAIL_SIZE_LIMIT
        if not math.isfinite(value):
            return DEFAULT_THUMBNAIL_SIZE_LIMIT
        return max(MIN_THUMBNAIL_SIZE_LIMIT, int(value))
