"""Custom fields: the metadata keys ModelSpec 1.0.1 does not define."""

from typing import Any, Collection, Dict, List, Optional, Tuple

from .modelspec import ModelSpec

MODELSPEC_PREFIX = "modelspec."


def custom_fields(metadata: Dict[str, Any]) -> List[Tuple[str, Any]]:
    """Every custom field the metadata holds, as (key, value), in its order."""
    modelspec_keys = ModelSpec.field_keys()
    return [
        (key, value) for key, value in metadata.items() if key not in modelspec_keys
    ]


def is_reserved_key(key: str) -> bool:
    """Whether key is under the ModelSpec's prefix but no ModelSpec field: a
    key a later ModelSpec could define, so the user may not create it."""
    return key.startswith(MODELSPEC_PREFIX) and key not in ModelSpec.field_keys()


def check_key(
    typed: str,
    held_keys: Collection[str],
    form_keys: Collection[str],
    own_key: Optional[str] = None,
) -> Tuple[str, Optional[str]]:
    """Check a key typed for a new field, or for the field held as own_key.

    Returns the key with spaces removed from both ends, and why it is refused,
    or None when it is accepted. Keys compare exactly, letter case included.
    """
    key = typed.strip()
    if not key:
        return key, "A key is needed."
    if key == own_key:
        # The field keeps its own key: no change
        return key, None
    if key in ModelSpec.field_keys():
        name = key.removeprefix(MODELSPEC_PREFIX)
        where = (
            "Edit it in the form."
            if key in form_keys
            else "Edit it in the raw metadata view (View > View Raw Metadata)."
        )
        return key, f'"{key}" is the ModelSpec field {name}. {where}'
    if is_reserved_key(key):
        return key, (
            f'Keys starting with "{MODELSPEC_PREFIX}" belong to the ModelSpec. '
            "Choose another key."
        )
    if key in held_keys:
        return key, f'The key "{key}" already exists.'
    return key, None
