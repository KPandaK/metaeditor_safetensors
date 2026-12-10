"""The raw metadata view's text: the metadata as one JSON object, and what an
apply changes."""

import json
from dataclasses import dataclass, field
from typing import Any, Collection, Dict, List, Tuple

from ..services.utility import metadata_value_as_string
from .custom_fields import MODELSPEC_PREFIX, is_reserved_key


class RawMetadataError(ValueError):
    """Why the text cannot be applied, in words for the user."""


@dataclass
class RawChanges:
    """What an apply changes, against what the view showed."""

    # (old key, new key): a key removed and one added with the value it showed
    renamed: List[Tuple[str, str]] = field(default_factory=list)
    removed: List[str] = field(default_factory=list)
    # Keys added, or shown keys given another value, with their new value
    values: Dict[str, str] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return bool(self.renamed or self.removed or self.values)


def shown_values(metadata: Dict[str, Any]) -> Dict[str, str]:
    """Each value as the string saving writes: a value that is not a string
    as its JSON text."""
    return {key: metadata_value_as_string(value) for key, value in metadata.items()}


# Characters the view's editor would change or lose as it holds them, so
# the text holds them escaped: Qt's paragraph separator and frame marks
# (U+2029, U+FDD0, U+FDD1) read back as line breaks, and a lone surrogate
# is dropped. A no-break space and a line separator read back intact but
# would look like a space and a line break. JSON escapes the control
# characters itself. They only ever occur inside JSON strings.
_ESCAPED = {
    code: f"\\u{code:04x}"
    for code in (0x00A0, 0x2028, 0x2029, 0xFDD0, 0xFDD1, *range(0xD800, 0xE000))
}


def to_text(shown: Dict[str, str]) -> str:
    return json.dumps(shown, indent=2, ensure_ascii=False).translate(_ESCAPED)


class _Pairs(list):
    """A JSON object's members in order, duplicates kept."""


def read_text(text: str, shown_keys: Collection[str]) -> Dict[str, str]:
    """The keys and values the text holds, exactly as written.

    Raises RawMetadataError for text that is not one JSON object of string
    keys and string values, holds a key twice, or adds a key the user may not
    create. Keys in shown_keys are accepted whatever they hold.
    """
    try:
        parsed = json.loads(text, object_pairs_hook=_Pairs)
    except json.JSONDecodeError as error:
        raise RawMetadataError(
            f"This is not valid JSON: {error.msg} at line {error.lineno}, "
            f"column {error.colno}."
        ) from None
    if not isinstance(parsed, _Pairs):
        raise RawMetadataError(
            "The metadata must be one JSON object of keys and values, in { }."
        )

    held: Dict[str, str] = {}
    for key, value in parsed:
        if key in held:
            raise RawMetadataError(f'The key "{key}" appears more than once.')
        if not isinstance(value, str):
            raise RawMetadataError(
                f'The value of "{key}" is not text. Every value must be a '
                "string, in quotes."
            )
        if key not in shown_keys:
            _check_new_key(key)
        held[key] = value
    return held


def _check_new_key(key: str):
    if not key.strip():
        raise RawMetadataError("A key is needed: one of the keys is empty.")
    if key != key.strip():
        raise RawMetadataError(f'The key "{key}" has spaces at its start or end.')
    if is_reserved_key(key):
        raise RawMetadataError(
            f'"{key}" is not a ModelSpec field, and keys starting with '
            f'"{MODELSPEC_PREFIX}" belong to the ModelSpec. Choose another key.'
        )


def changes(shown: Dict[str, str], edited: Dict[str, str]) -> RawChanges:
    """What the user changed: keys removed, added, renamed, or given a value
    other than the one shown. Order is no change."""
    result = RawChanges()
    added = [key for key in edited if key not in shown]
    for key in shown:
        if key in edited:
            if edited[key] != shown[key]:
                result.values[key] = edited[key]
            continue
        # The first added key holding the value this key showed is its new name
        new_key = next((new for new in added if edited[new] == shown[key]), None)
        if new_key is None:
            result.removed.append(key)
        else:
            added.remove(new_key)
            result.renamed.append((key, new_key))
            result.values[new_key] = edited[new_key]
    for key in added:
        result.values[key] = edited[key]
    return result
