import logging
from enum import Enum
from functools import lru_cache
from typing import Any, Callable, List, Optional, Set, Union

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QWidget

from ..models.metadata import ChangeSource
from ..widgets.optional_date_time_edit import NO_DATE
from .utility import metadata_value_as_string

logger = logging.getLogger(__name__)


def singleton(cls):
    @lru_cache(maxsize=1)
    def get_instance(*args, **kwargs):
        return cls(*args, **kwargs)

    return get_instance


class BindingType(Enum):
    TWO_WAY = "two_way"
    ONE_WAY = "one_way"
    ONE_WAY_TO_SOURCE = "one_way_to_source"


# A binding's getter or setter: the name of a method of its widget, or a
# callable that reads or shows the value for it
Accessor = Union[str, Callable]


def _resolve(widget: QWidget, accessor: Accessor) -> Callable:
    return getattr(widget, accessor) if isinstance(accessor, str) else accessor


class FieldBinding:
    def __init__(
        self,
        field_key: str,
        widget: QWidget,
        getter: Accessor,
        setter: Accessor,
        signal: str,
        binding_type: BindingType = BindingType.TWO_WAY,
        to_metadata_converter: Optional[Callable] = None,
        from_metadata_converter: Optional[Callable] = None,
    ):
        self.field_key = field_key
        self.widget = widget
        self.getter = getter
        self.setter = setter
        self.signal = signal
        self.binding_type = binding_type

        # Converter functions for data transformation
        self.to_metadata_converter = to_metadata_converter or (lambda x: x)
        self.from_metadata_converter = from_metadata_converter or (lambda x: x)


@singleton
class WidgetBindingService:
    def __init__(self):
        self._metadata_service = None  # Lazy reference - set later
        self._bindings: List[FieldBinding] = []
        logger.debug("WidgetBindingService initialized (metadata service not yet set)")

    def set_metadata_service(self, metadata_service):
        if (
            self._metadata_service is not None
            and self._metadata_service is not metadata_service
        ):
            logger.warning(
                "Metadata service is being changed! This might indicate an architectural issue."
            )

        self._metadata_service = metadata_service
        logger.debug("Metadata service set on WidgetBindingService")

    def _ensure_metadata_service(self):
        if self._metadata_service is None:
            raise RuntimeError(
                "WidgetBindingService: No metadata service set! "
                "Call set_metadata_service() before using the binding service."
            )

    def add_binding(self, binding: FieldBinding) -> None:
        self._bindings.append(binding)

        # Connect widget signal for bindings that widget -> model updates
        if binding.binding_type in [BindingType.TWO_WAY, BindingType.ONE_WAY_TO_SOURCE]:
            signal = getattr(binding.widget, binding.signal)
            signal.connect(lambda: self._on_widget_changed(binding))

        logger.debug(
            f"Added binding: {binding.field_key} -> {binding.widget.__class__.__name__} ({binding.binding_type.value})"
        )

    def _on_widget_changed(self, binding: FieldBinding) -> None:
        try:
            # Ensure metadata service is available
            self._ensure_metadata_service()

            # Get value from widget
            getter = _resolve(binding.widget, binding.getter)
            raw_value = getter()

            # Convert value if needed
            converted_value = binding.to_metadata_converter(raw_value)

            # A cleared form field holds no key (FLOW-EDIT-FORM-R02)
            if converted_value == "":
                self._metadata_service.remove_value(  # type: ignore
                    binding.field_key,
                    source=ChangeSource.USER,
                    source_widget=binding.widget,
                )
            else:
                self._metadata_service.set_value(  # type: ignore
                    binding.field_key,
                    converted_value,
                    source=ChangeSource.USER,
                    source_widget=binding.widget,
                )

            logger.debug(f"Widget changed: {binding.field_key} = {converted_value}")

        except Exception as e:
            logger.error(
                f"Error updating metadata from widget {binding.field_key}: {e}"
            )

    def bound_keys(self) -> Set[str]:
        """The metadata keys the form's widgets show."""
        return {binding.field_key for binding in self._bindings}

    def initialize_widgets_from_metadata(self) -> None:
        logger.debug("Initializing all widgets from metadata")
        for binding in self._bindings:
            self.update_widget_from_metadata(binding.field_key)

    def update_widget_from_metadata(
        self, field_key: str, exclude_widget: Optional[QWidget] = None
    ) -> None:
        logger.debug(f"Updating widget for field: {field_key}")

        # Ensure metadata service is available
        self._ensure_metadata_service()

        for binding in self._bindings:
            if binding.field_key == field_key:
                # Only update widgets that allow model → widget updates
                if binding.binding_type == BindingType.ONE_WAY_TO_SOURCE:
                    continue

                # Skip if this is the widget that triggered the change
                if exclude_widget is not None and binding.widget is exclude_widget:
                    logger.debug(f"Skipping source widget for field: {field_key}")
                    continue

                try:
                    # Block signals to prevent feedback during update
                    binding.widget.blockSignals(True)

                    # Get value from metadata
                    raw_value = self._metadata_service.get_value(binding.field_key, "")  # type: ignore

                    # A value that is not a string shows as its JSON text,
                    # which is what saving will store
                    raw_value = metadata_value_as_string(raw_value)

                    # Convert value if needed
                    converted_value = binding.from_metadata_converter(raw_value)

                    # Set value on widget
                    setter = _resolve(binding.widget, binding.setter)
                    setter(converted_value)

                    logger.debug(
                        f"Updated widget: {binding.field_key} = {converted_value}"
                    )

                except Exception as e:
                    logger.error(f"Error updating widget {binding.field_key}: {e}")
                finally:
                    # Re-enable signals
                    binding.widget.blockSignals(False)

    def clear_all_widgets(self) -> None:
        logger.debug("Clearing all widgets")

        for binding in self._bindings:
            try:
                binding.widget.blockSignals(True)

                # Set appropriate empty/default value based on widget type
                setter = _resolve(binding.widget, binding.setter)
                if binding.setter == "setDateTime":
                    setter(NO_DATE)
                elif binding.setter == "setCurrentIndex":
                    # For comboboxes, set to first item (usually "Unknown")
                    setter(0)
                else:
                    # Text fields and anything else show an empty string
                    setter("")

            except Exception as e:
                logger.error(f"Error clearing widget {binding.field_key}: {e}")
            finally:
                binding.widget.blockSignals(False)


# Converter functions for common data types. Every value they give the
# metadata is a string; an empty string removes the key.
def datetime_to_iso_string(dt: QDateTime) -> str:
    if isinstance(dt, QDateTime):
        if dt == NO_DATE:
            return ""
        return dt.toString(Qt.DateFormat.ISODateWithMs)
    return str(dt)


def iso_string_to_datetime(value: Any) -> QDateTime:
    if isinstance(value, str) and value:
        # Attempt to parse ISO 8601 format
        dt = QDateTime.fromString(value, Qt.DateFormat.ISODateWithMs)
        if not dt.isValid():
            # Fallback for format without milliseconds
            dt = QDateTime.fromString(value, Qt.DateFormat.ISODate)
        if dt.isValid():
            return dt
    # No date, or one the widget cannot show: show that none is set
    return NO_DATE


def normalize_tags(value: str) -> str:
    """Return typed tags as one comma-separated string."""
    tags = (tag.strip() for tag in value.split(","))
    return ", ".join(tag for tag in tags if tag)
