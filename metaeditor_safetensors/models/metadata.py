import copy
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set


class ChangeSource(Enum):
    USER = "user"
    PROGRAMMATIC = "programmatic"


class Metadata:
    def __init__(self):
        self._data: Dict[str, Any] = {}
        self._original_data: Dict[str, Any] = {}
        self._observers: List[Callable] = []

    def load_data(self, data: Dict[str, Any]):
        self._data = copy.deepcopy(data)
        self._original_data = copy.deepcopy(data)
        self._notify_observers(source=ChangeSource.PROGRAMMATIC)

    def get_all_data(self) -> Dict[str, Any]:
        return copy.deepcopy(self._data)

    def get_value(self, key: str, default: Any = "") -> Any:
        return self._data.get(key, default)

    def has_key(self, key: str) -> bool:
        return key in self._data

    def set_value(
        self,
        key: str,
        value: Any,
        source: ChangeSource = ChangeSource.PROGRAMMATIC,
        source_widget: Any = None,
    ):
        """Hold value under key exactly as given, an empty value included."""
        if key in self._data and self._data[key] == value:
            return

        self._data[key] = value
        self._notify_observers(field=key, source=source, source_widget=source_widget)

    def remove_value(
        self,
        key: str,
        source: ChangeSource = ChangeSource.PROGRAMMATIC,
        source_widget: Any = None,
    ):
        """Hold no value under key, as if the file never had it."""
        if key not in self._data:
            return

        del self._data[key]
        self._notify_observers(field=key, source=source, source_widget=source_widget)

    def rename_key(
        self,
        old_key: str,
        new_key: str,
        source: ChangeSource = ChangeSource.PROGRAMMATIC,
        source_widget: Any = None,
    ):
        """Move old_key's value to new_key, in old_key's place.

        The caller checks that new_key is not already held.
        """
        if old_key == new_key or old_key not in self._data:
            return
        if new_key in self._data:
            raise KeyError(f"{new_key!r} is already held")

        self._data = {
            (new_key if key == old_key else key): value
            for key, value in self._data.items()
        }
        for field in (old_key, new_key):
            self._notify_observers(
                field=field, source=source, source_widget=source_widget
            )

    def is_dirty(self) -> bool:
        return self._data != self._original_data

    def get_dirty_fields(self) -> Set[str]:
        original_keys = set(self._original_data.keys())
        current_keys = set(self._data.keys())

        changed_keys = set()

        # Check for modified and added keys
        for key in current_keys:
            if key not in original_keys or self._data[key] != self._original_data[key]:
                changed_keys.add(key)

        # Check for removed keys
        changed_keys.update(original_keys - current_keys)

        return changed_keys

    def add_observer(self, observer: Callable):
        if observer not in self._observers:
            self._observers.append(observer)

    def remove_observer(self, observer: Callable):
        if observer in self._observers:
            self._observers.remove(observer)

    def _notify_observers(
        self,
        field: Optional[str] = None,
        source: ChangeSource = ChangeSource.PROGRAMMATIC,
        source_widget: Any = None,
    ):
        for observer in self._observers:
            # Check if observer accepts the new parameters
            try:
                observer(field=field, source=source, source_widget=source_widget)
            except TypeError:
                # Fallback for old-style observers
                observer()
