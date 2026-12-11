import logging
import os
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

from ..models.custom_fields import check_key, custom_fields
from ..models.metadata import ChangeSource, Metadata
from ..models.raw_metadata import (
    RawMetadataError,
    changes,
    read_text,
    shown_values,
    to_text,
)
from ..services.config_service import ConfigService
from ..services.modelspec_service import ModelSpecService
from ..services.safetensors_service import SafetensorsService, to_string_metadata
from ..services.theme_service import ThemeService
from ..services.thumbnail_worker import ThumbnailWorker
from ..services.utility import (
    data_uri_to_pixmap,
    downscale_to_limit,
    megabytes_apart,
    metadata_value_as_string,
    non_string_keys,
    prepare_thumbnail,
)
from ..services.widget_binding_service import WidgetBindingService
from ..views.about_dialog import AboutDialog
from ..views.main_view import MainView
from ..views.raw_metadata_dialog import RawMetadataDialog
from ..views.settings_dialog import SettingsDialog
from ..views.thumbnail_dialog import ThumbnailDialog

logger = logging.getLogger(__name__)

HASH_KEY = "modelspec.hash_sha256"
SAVE_IN_PROGRESS = "Save operation already in progress."


def _ignore_result(result: Any) -> None:
    pass


class ThumbnailSizeChoice(Enum):
    """The answers to the offer made for a thumbnail over the size limit."""

    DOWNSCALE = "downscale"
    KEEP = "keep"
    CANCEL = "cancel"


class MainController(QObject):
    # Type annotations for instance attributes
    _current_file: Optional[str]
    _computed_hash: Optional[str]
    _after_save: Optional[Callable[[], object]]

    def __init__(
        self,
        model: Metadata,
        view: MainView,
        config_service: ConfigService,
        safetensors_service: SafetensorsService,
        theme_service: ThemeService,
        modelspec_service: ModelSpecService,
    ):
        super().__init__()
        self._model = model
        self._view = view
        self._config_service = config_service
        self._safetensor_service = safetensors_service
        self._theme_service = theme_service
        self._modelspec_service = modelspec_service
        self._current_file = None

        # Hash of the current file's tensor data, once the background check ends
        self._computed_hash = None
        self._hash_running = False
        # Whether the running hash check reports in the status bar when done
        self._hash_announced = True

        # Whether a save has started and not yet reported success or failure
        self._saving = False

        # The thumbnail work running on its own thread, if any
        self._thumbnail_worker: Optional[ThumbnailWorker] = None
        # Saves started so far, so thumbnail work can tell one started meanwhile
        self._saves_started = 0
        # Abandoned thumbnail work, kept until its thread is done
        self._abandoned_thumbnail_workers: List[ThumbnailWorker] = []
        self._on_thumbnail_work_done: Callable[[Any], None] = _ignore_result

        # What to do once a save the user chose in the unsaved-changes prompt ends
        self._after_save = None

        # Register for recent files changes
        self._config_service.add_recent_files_observer(self._on_recent_files_changed)

        # Register for theme changes
        self._theme_service.add_theme_changed_observer(self._on_theme_changed)

        # Register for metadata changes to update UI
        self._model.add_observer(self._on_metadata_changed)

        # Register status widget as ModelSpec observer for automatic updates
        self._modelspec_service.add_observer(
            self._view.status_widget.on_compliance_changed
        )

        # Connect the view's signals to the controller's slots.
        self._connect_signals()

        # Apply initial theme preference
        preferred_theme = config_service.get_theme_preference()
        self._theme_service.apply_theme(preferred_theme)

    def _connect_signals(self):
        self._view.open_file_requested.connect(self.on_open_file_requested)
        self._view.file_dropped.connect(self.on_file_dropped)
        self._view.save_requested.connect(self.on_save_requested)
        self._view.save_as_requested.connect(self.on_save_as_requested)
        self._view.settings_requested.connect(self.on_settings_requested)
        self._view.about_requested.connect(self.on_about_requested)
        self._view.exit_requested.connect(self.on_exit_requested)

        # Connect recent files signals
        self._view.recent_file_triggered.connect(self.on_recent_file_triggered)
        self._view.clear_recent_requested.connect(self.on_clear_recent_requested)

        # Connect thumbnail actions
        self._view.set_thumbnail_requested.connect(self.on_set_thumbnail_requested)
        self._view.clear_thumbnail_requested.connect(self.on_clear_thumbnail_requested)
        self._view.view_thumbnail_requested.connect(self.on_view_thumbnail_requested)

        self._view.set_hash_requested.connect(self.on_set_hash_requested)
        self._view.raw_metadata_requested.connect(self.on_raw_metadata_requested)

        custom_fields = self._view.ui.custom_fields
        custom_fields.field_added.connect(self.on_custom_field_added)
        custom_fields.key_changed.connect(self.on_custom_key_changed)
        custom_fields.value_changed.connect(self.on_custom_value_changed)
        custom_fields.field_removed.connect(self.on_custom_field_removed)
        self._view.set_close_guard(self.can_close)

    def run(self):
        self._view.show()
        self._view.set_all_fields_enabled(False)
        self._view.set_status_message("Ready. Please open a safetensors file to begin.")

        self._on_recent_files_changed(self._config_service.get_recent_files())

    @Slot()
    def on_open_file_requested(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self._view,
            "Open Safetensors File",
            "",
            "Safetensors Files (*.safetensors);;All Files (*)",
        )
        if filepath:
            self._open_file(filepath)

    @Slot(str)
    def on_file_dropped(self, filepath: str):
        if filepath:
            self._open_file(filepath)

    @Slot(str)
    def on_recent_file_triggered(self, filepath: str):
        # Check if file still exists
        if not os.path.exists(filepath):
            self._view.set_status_message(f"File no longer exists: {filepath}")
            # Remove from recent files list
            self._config_service.remove_recent_file(filepath)
            return

        self._open_file(filepath)

    def _open_file(self, filepath: str):
        if self._confirm_unsaved_changes(lambda: self._load_file(filepath)):
            self._load_file(filepath)

    def _load_file(self, filepath: str):
        self._cancel_hash_check()
        self._abandon_thumbnail_work()
        self._computed_hash = None
        self._current_file = filepath
        try:
            self._view.set_status_message(f"Reading metadata from {filepath}...")
            metadata = self._safetensor_service.read_metadata(filepath)
            self._view.ui.custom_fields.clear()
            self._model.load_data(metadata)

            self.update_view()

            # Add to recent files
            self._config_service.add_recent_file(filepath)

            self._start_hash_check()

        except Exception as e:
            self._view.set_status_message(f"Error loading file: {e}")
            self._current_file = None
            self._model.load_data({})
            self.update_view()

    # --- Unsaved changes ---

    def _ask_unsaved_changes(self) -> QMessageBox.StandardButton:
        return QMessageBox.question(
            self._view,
            "Unsaved Changes",
            "The metadata has unsaved changes. Save them first?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )

    def _confirm_unsaved_changes(self, after_save: Callable[[], object]) -> bool:
        """Whether to go on now with something that would lose unsaved changes.

        Asks the user when there are any. If they choose to save, returns
        False and calls after_save once the save has succeeded.
        """
        if self._saving:
            self._view.set_status_message("Please wait for the save to finish.")
            return False

        if not self._enter_typed_fields():
            return False
        if not self._model.is_dirty():
            return True

        choice = self._ask_unsaved_changes()
        if choice == QMessageBox.StandardButton.Discard:
            return True
        if choice == QMessageBox.StandardButton.Save:
            self._after_save = after_save
            if not self._save_current_file():
                self._after_save = None
        return False

    def can_close(self) -> bool:
        """Whether the window may close now; asks first about unsaved changes."""
        return self._confirm_unsaved_changes(self._view.close)

    # --- Hash check ---

    def _start_hash_check(self, announce: bool = True):
        """Hash the open file in the background. Unless announce is set, keep
        the status bar's message (such as a save's result) while it runs."""
        if not self._current_file:
            return
        self._hash_running = True
        self._hash_announced = announce
        self._update_hash_offer()
        self._view.show_progress_bar()
        if announce:
            self._view.set_status_message(
                f"Loaded file: {self._current_file}. Checking hash..."
            )
        self._safetensor_service.compute_hash_async(
            self._current_file,
            progress_callback=self._on_hash_progress,
            success_callback=self._on_hash_finished,
            error_callback=self._on_hash_error,
        )

    def _cancel_hash_check(self):
        if self._hash_running:
            self._hash_running = False
            self._view.hide_progress_bar()
        self._safetensor_service.cancel_hash()

    @Slot(int)
    def _on_hash_progress(self, progress: int):
        if self._hash_running:
            self._view.set_progress_value(progress)

    @Slot(str, str)
    def _on_hash_finished(self, filepath: str, file_hash: str):
        if not self._hash_running or filepath != self._current_file:
            return
        self._hash_running = False
        self._computed_hash = file_hash
        self._view.hide_progress_bar()
        self._update_hash_offer()
        if not self._hash_announced:
            return
        if self._hash_offered():
            self._view.set_status_message(
                "The stored hash is missing or does not match the file. "
                "Use Set Hash to store the correct one."
            )
        else:
            self._view.set_status_message(f"Loaded file: {filepath}", 5000)

    @Slot(str, str)
    def _on_hash_error(self, filepath: str, error_message: str):
        if not self._hash_running or filepath != self._current_file:
            return
        self._hash_running = False
        self._view.hide_progress_bar()
        self._view.set_status_message(f"Could not check the hash: {error_message}")

    def _hash_offered(self) -> bool:
        return self._computed_hash is not None and not (
            self._safetensor_service.hashes_match(
                self._model.get_value(HASH_KEY, None), self._computed_hash
            )
        )

    def _update_hash_offer(self):
        self._view.show_hash_offer(
            self._computed_hash if self._hash_offered() else None
        )

    @Slot()
    def on_set_hash_requested(self):
        if self._hash_offered():
            self._model.set_value(
                HASH_KEY, self._computed_hash, source=ChangeSource.PROGRAMMATIC
            )
            self._view.set_status_message("Hash set. Save to store it.", 5000)

    @Slot()
    def on_clear_recent_requested(self):
        self._config_service.clear_recent_files()
        self._view.set_status_message("Recent files cleared.", 3000)

    def on_settings_requested(self):
        if not self._theme_service:
            self._view.set_status_message("Theme service not available", 3000)
            return

        # Create and configure settings dialog
        settings_dialog = SettingsDialog(self._view)
        settings_dialog.set_services(self._theme_service, self._config_service)

        # Connect settings dialog signals
        settings_dialog.theme_changed.connect(self._on_settings_theme_changed)

        # Show dialog
        result = settings_dialog.exec()

        if result == QDialog.DialogCode.Accepted:
            self._view.set_status_message("Settings saved successfully", 2000)

    def on_about_requested(self):
        AboutDialog(self._view).exec()

    def _on_settings_theme_changed(self, theme_id: str):
        success = self._theme_service.apply_theme(theme_id)
        if success:
            self._view.set_status_message(f"Theme changed to: {theme_id}", 2000)

    def _on_recent_files_changed(self, recent_files: List[str]):
        self._view.update_recent_files_menu(recent_files)

    def _on_theme_changed(self, theme):
        self._config_service.set_theme_preference(theme.config.theme_id)

    def _on_metadata_changed(
        self, field=None, source=ChangeSource.PROGRAMMATIC, source_widget=None
    ):
        self._update_window_title()
        self._update_hash_offer()
        self._update_model_type()
        self._update_non_string_notice()
        self._update_custom_fields()

        # Update widgets based on change source and field
        binding_service = WidgetBindingService()

        if field is not None:
            if source == ChangeSource.USER and source_widget is not None:
                # User change - update other widgets for the same field, excluding source widget
                binding_service.update_widget_from_metadata(
                    field, exclude_widget=source_widget
                )
            elif source == ChangeSource.PROGRAMMATIC:
                # Programmatic change - update all widgets for this field (no exclusion needed)
                binding_service.update_widget_from_metadata(field)

    def _update_model_type(self):
        # Shown only: the model type is detected, never written to the file
        self._view.set_model_type(
            self._modelspec_service.get_compliance_result().model_category
        )

    def _update_custom_fields(self):
        fields = self._view.ui.custom_fields
        fields.set_fields(
            [
                (key, metadata_value_as_string(value))
                for key, value in custom_fields(self._model.get_all_data())
            ]
        )
        # A key refused before may be accepted now, or refused for another reason
        for held_key, typed_key in fields.refused_keys():
            fields.show_error(held_key, self._check_custom_key(typed_key, held_key)[1])

    def _enter_typed_fields(self) -> bool:
        """Enter what was typed in the list and not yet entered, as Enter or
        Add would, so it counts before anything checks for unsaved changes.

        Returns False, saying so, when a key typed is refused: the save, open
        or close asking must not go ahead, or what was typed would be lost.
        """
        fields = self._view.ui.custom_fields
        entered = True
        for held_key, typed_key in fields.typed_keys():
            entered = self.on_custom_key_changed(held_key, typed_key) and entered
        new_field = fields.typed_new_field()
        if new_field is not None:
            entered = self.on_custom_field_added(*new_field) and entered
        if not entered:
            self._view.set_status_message(
                "A custom field's key was refused. Correct it, or clear what "
                "you typed, first."
            )
        return entered

    # --- Custom fields ---

    def _check_custom_key(self, typed: str, own_key: Optional[str] = None):
        return check_key(
            typed,
            self._model.get_all_data().keys(),
            WidgetBindingService().bound_keys(),
            own_key,
        )

    @Slot(str, str)
    def on_custom_field_added(self, typed_key: str, value: str) -> bool:
        """Add the field typed; False when its key is refused."""
        custom_fields = self._view.ui.custom_fields
        key, error = self._check_custom_key(typed_key)
        if error:
            custom_fields.show_error(None, error)
            return False
        self._model.set_value(
            key, value, source=ChangeSource.USER, source_widget=custom_fields
        )
        custom_fields.clear_new_field()
        return True

    @Slot(str, str)
    def on_custom_key_changed(self, held_key: str, typed_key: str) -> bool:
        """Rename the field held as held_key; False when the key is refused."""
        custom_fields = self._view.ui.custom_fields
        key, error = self._check_custom_key(typed_key, own_key=held_key)
        if error:
            custom_fields.show_error(held_key, error)
            return False
        if key == held_key:
            # Only spaces were added around the key it is held under
            custom_fields.show_key(held_key)
            return True
        self._model.rename_key(
            held_key, key, source=ChangeSource.USER, source_widget=custom_fields
        )
        return True

    @Slot(str, str)
    def on_custom_value_changed(self, key: str, value: str):
        self._model.set_value(
            key,
            value,
            source=ChangeSource.USER,
            source_widget=self._view.ui.custom_fields,
        )

    @Slot(str)
    def on_custom_field_removed(self, key: str):
        self._model.remove_value(
            key, source=ChangeSource.USER, source_widget=self._view.ui.custom_fields
        )

    # --- Raw metadata view ---

    @Slot()
    def on_raw_metadata_requested(self):
        if not self._current_file or self._saving:
            return
        # What was typed in the custom fields list is entered first. A refused
        # key stays typed in the list and the view opens without it, since
        # that is where the list sends ModelSpec fields it refuses.
        if not self._enter_typed_fields():
            self._view.set_status_message(
                "A custom field's key was refused, so it is left out of the raw "
                "metadata. It stays typed in the list."
            )
        shown = shown_values(self._model.get_all_data())
        dialog = RawMetadataDialog(to_text(shown), self._view)
        dialog.set_close_guard(
            lambda: not dialog.is_edited() or self._ask_discard_raw_edits(dialog)
        )
        dialog.apply_requested.connect(
            lambda text: self._apply_raw_metadata(dialog, shown, text)
        )
        dialog.finished.connect(dialog.deleteLater)
        # Window-modal: the form waits until the view closes
        dialog.open()

    def _ask_discard_raw_edits(self, dialog: RawMetadataDialog) -> bool:
        choice = QMessageBox.question(
            dialog,
            "Discard Edits",
            "Discard your edits to the raw metadata?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return choice == QMessageBox.StandardButton.Discard

    def _apply_raw_metadata(
        self, dialog: RawMetadataDialog, shown: Dict[str, str], text: str
    ):
        if shown_values(self._model.get_all_data()) != shown:
            # Only if something reached the metadata past the modal view
            dialog.show_error(
                "The metadata changed while this view was open. Copy your "
                "edits, close the view and open it again."
            )
            return
        try:
            edited = read_text(text, shown.keys())
        except RawMetadataError as error:
            dialog.show_error(str(error))
            return
        # Only what the user changed: a key left as shown keeps what it held
        change = changes(shown, edited)
        for key in change.removed:
            self._model.remove_value(key)
        for old_key, new_key in change.renamed:
            self._model.rename_key(old_key, new_key)
        for key, value in change.values.items():
            self._model.set_value(key, value)
        dialog.accept()

    def _update_non_string_notice(self):
        self._view.show_non_string_notice(non_string_keys(self._model.get_all_data()))

    def _update_window_title(self):
        is_dirty = self._model.is_dirty()
        title = ""

        if self._current_file:
            filename = os.path.basename(self._current_file)
            title += f"{filename}"

        # Show dirty indicator if there are unsaved changes
        if is_dirty:
            title += " *"  # Add an asterisk to indicate unsaved changes

        self._view.set_window_title(title)

    @Slot()
    def on_set_thumbnail_requested(self):
        if self._thumbnail_worker is not None:
            return
        filepath = self._pick_thumbnail_file()
        if not filepath:
            return
        # Read at each pick, so a limit changed in Settings applies next time
        limit = self._config_service.get_thumbnail_size_limit()
        saves_at_pick = self._saves_started
        self._view.set_status_message("Preparing the thumbnail...")
        self._run_thumbnail_work(
            lambda is_cancelled: prepare_thumbnail(filepath),
            lambda prepared: self._on_thumbnail_prepared(
                prepared, limit, saves_at_pick
            ),
        )

    def _on_thumbnail_prepared(
        self, prepared: Tuple[QImage, str], limit: int, saves_at_pick: int
    ):
        if self._dropped_for_save(saves_at_pick):
            return
        image, data_uri = prepared
        stored_size = len(data_uri)
        if stored_size <= limit:
            self._hold_thumbnail(data_uri, saves_at_pick)
            return
        choice = self._ask_thumbnail_size(
            "This image would add {} to the model file's metadata, above the "
            "thumbnail size limit of {}.".format(*megabytes_apart(stored_size, limit))
        )
        if choice == ThumbnailSizeChoice.KEEP:
            self._hold_thumbnail(data_uri, saves_at_pick)
        elif choice == ThumbnailSizeChoice.DOWNSCALE:
            self._view.set_status_message("Downscaling the thumbnail...")
            self._run_thumbnail_work(
                lambda is_cancelled: downscale_to_limit(
                    image, stored_size, limit, is_cancelled
                ),
                lambda downscaled: self._hold_thumbnail(downscaled, saves_at_pick),
            )
        else:
            self._view.set_status_message("Thumbnail unchanged.", 3000)

    def _hold_thumbnail(self, data_uri: str, saves_at_pick: int):
        if self._dropped_for_save(saves_at_pick):
            return
        self._model.set_value(
            "modelspec.thumbnail", data_uri, source=ChangeSource.PROGRAMMATIC
        )
        self._view.set_status_message("Thumbnail set.", 3000)

    def _dropped_for_save(self, saves_at_pick: int) -> bool:
        """Whether a save ran at any time since the image was picked, in which
        case the image is not held (FLOW-SET-THUMBNAIL-R17)."""
        if (
            self._saves_started == saves_at_pick
            and not self._safetensor_service.is_saving()
        ):
            return False
        self._view.set_status_message(
            "Thumbnail not set: a save started while it was being prepared."
        )
        return True

    def _run_thumbnail_work(
        self,
        work: Callable[[Callable[[], bool]], Any],
        on_finished: Callable[[Any], None],
    ):
        """Run work on a worker thread, then on_finished with its result on
        this one. Work stopped by opening another file or closing reports
        nothing."""
        worker = ThumbnailWorker(work)
        self._thumbnail_worker = worker
        self._on_thumbnail_work_done = on_finished
        # Slots of this object, so they run on its thread, not the worker's
        worker.finished.connect(self._on_thumbnail_work_finished)
        worker.error.connect(self._on_thumbnail_work_failed)
        worker.done.connect(self._on_thumbnail_worker_done)
        worker.start()

    @Slot(object)
    def _on_thumbnail_work_finished(self, result: Any):
        on_finished = self._on_thumbnail_work_done
        if self._end_thumbnail_work(self.sender()):
            on_finished(result)

    @Slot(str)
    def _on_thumbnail_work_failed(self, message: str):
        if self._end_thumbnail_work(self.sender()):
            logger.warning(f"Could not set the thumbnail: {message}")
            self._view.set_status_message(
                "Could not set the thumbnail: the image cannot be read."
            )

    def _end_thumbnail_work(self, worker: Any) -> bool:
        """Whether worker's report is still wanted; ends its thread if so."""
        if worker is None or worker is not self._thumbnail_worker:
            return False
        self._thumbnail_worker.stop()
        self._thumbnail_worker = None
        self._forget_thumbnail_work_done()
        return True

    def _forget_thumbnail_work_done(self):
        # The continuation refers back to this controller: dropping it keeps
        # the two out of a reference cycle, which Python would free at a
        # moment of its own choosing, in the middle of other Qt work
        self._on_thumbnail_work_done = _ignore_result

    @Slot()
    def _on_thumbnail_worker_done(self):
        worker = self.sender()
        if worker in self._abandoned_thumbnail_workers:
            worker.stop()
            self._abandoned_thumbnail_workers.remove(worker)

    def _abandon_thumbnail_work(self):
        """Drop the running thumbnail work's report without waiting for it,
        so the window stays responsive."""
        if self._thumbnail_worker is not None:
            self._thumbnail_worker.abandon()
            self._abandoned_thumbnail_workers.append(self._thumbnail_worker)
            self._thumbnail_worker = None
            self._forget_thumbnail_work_done()

    def _stop_thumbnail_work(self):
        """Stop all thumbnail work and wait for it: only when closing."""
        self._abandon_thumbnail_work()
        for worker in self._abandoned_thumbnail_workers:
            worker.stop()
        self._abandoned_thumbnail_workers.clear()

    def _pick_thumbnail_file(self) -> str:
        filepath, _ = QFileDialog.getOpenFileName(
            self._view,
            "Select Thumbnail Image",
            "",
            "Image Files (*.png *.jpg *.jpeg *.bmp *.gif *.tiff *.tif *.webp *.svg *.ico);;All Files (*)",
        )
        return filepath

    def _ask_thumbnail_size(self, text: str) -> ThumbnailSizeChoice:
        """Offer to downscale a thumbnail over the size limit, keep it as
        chosen, or cancel."""
        box = QMessageBox(self._view)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Large Thumbnail")
        box.setText(text)
        downscale = box.addButton("Downscale", QMessageBox.ButtonRole.AcceptRole)
        keep = box.addButton("Keep as Chosen", QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(downscale)
        box.setEscapeButton(cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked is downscale:
            return ThumbnailSizeChoice.DOWNSCALE
        if clicked is keep:
            return ThumbnailSizeChoice.KEEP
        return ThumbnailSizeChoice.CANCEL

    @Slot()
    def on_clear_thumbnail_requested(self):
        self._model.remove_value(
            "modelspec.thumbnail", source=ChangeSource.PROGRAMMATIC
        )

        self._view.set_status_message("Thumbnail cleared.", 3000)

    @Slot()
    def on_view_thumbnail_requested(self):
        data_uri = self._model.get_value("modelspec.thumbnail")
        if data_uri:
            pixmap = data_uri_to_pixmap(data_uri)
            if pixmap and not pixmap.isNull():
                dialog = ThumbnailDialog(pixmap, self._view)

                # Center the dialog over the main window
                main_window_geometry = self._view.geometry()
                dialog_geometry = dialog.geometry()
                x = int(
                    main_window_geometry.x()
                    + (main_window_geometry.width() - dialog_geometry.width()) / 2
                )
                y = int(
                    main_window_geometry.y()
                    + (main_window_geometry.height() - dialog_geometry.height()) / 2
                )

                # Ensure the dialog is not off-screen
                screen_geometry = QApplication.primaryScreen().availableGeometry()
                if x < screen_geometry.x():
                    x = screen_geometry.x()
                if y < screen_geometry.y():
                    y = screen_geometry.y()
                if x + dialog_geometry.width() > screen_geometry.right():
                    x = screen_geometry.right() - dialog_geometry.width()
                if y + dialog_geometry.height() > screen_geometry.bottom():
                    y = screen_geometry.bottom() - dialog_geometry.height()

                dialog.move(int(x), int(y))
                dialog.exec()
            else:
                self._view.set_status_message("Invalid or empty thumbnail image.")
        else:
            self._view.set_status_message("No thumbnail to view.")

    @Slot()
    def on_save_requested(self):
        if not self._current_file:
            self._view.set_status_message("Please open a file first.")
            return
        if self._refuse_while_saving():
            return

        if not self._enter_typed_fields():
            return
        if not self._model.is_dirty():
            self._view.set_status_message("No changes to save.")
            return

        self._save_current_file()

    def _refuse_while_saving(self) -> bool:
        """Whether a save is running, in which case say so: a save started
        now must not wait on it, or ask for a file it could not write."""
        if self._saving:
            self._view.set_status_message(SAVE_IN_PROGRESS)
        return self._saving

    def _save_current_file(self) -> bool:
        if not self._current_file:
            return False
        return self._start_save(self._current_file, None, self._on_save_success)

    def _start_save(
        self,
        filepath: str,
        source_filepath: Optional[str],
        success_callback: Callable[[str], None],
    ) -> bool:
        # Prevent multiple save operations
        if self._safetensor_service.is_saving():
            self._view.set_status_message(SAVE_IN_PROGRESS)
            return False

        self._saves_started += 1

        # The hash check holds the file open, which would block replacing it
        self._cancel_hash_check()

        # Disable UI elements during save
        self._view.set_all_fields_enabled(False)
        self._view.show_progress_bar()
        self._view.set_status_message(f"Saving to {filepath}...")

        # Start async save operation
        success = self._safetensor_service.write_metadata_async(
            filepath=filepath,
            metadata=self._model.get_all_data(),
            progress_callback=self._on_save_progress,
            success_callback=success_callback,
            error_callback=self._on_save_error,
            source_filepath=source_filepath,
        )

        if not success:
            self._view.set_status_message(SAVE_IN_PROGRESS)
            self._view.set_all_fields_enabled(True)
            self._view.hide_progress_bar()
        self._saving = success
        return success

    @Slot()
    def on_save_as_requested(self):
        if not self._current_file:
            self._view.set_status_message("Please open a file first.")
            return
        if self._refuse_while_saving():
            return

        if not self._enter_typed_fields():
            return

        # Show save file dialog in the current file's directory
        filepath, _ = QFileDialog.getSaveFileName(
            self._view,
            "Save As",
            os.path.dirname(self._current_file),
            "Safetensors Files (*.safetensors);;All Files (*)",
        )

        if not filepath:
            return  # User cancelled dialog

        # Ensure file has .safetensors extension
        if not filepath.lower().endswith(".safetensors"):
            filepath += ".safetensors"
            # The dialog asked only about replacing the name as typed
            if os.path.exists(filepath) and not self._ask_replace_file(filepath):
                self._view.set_status_message("Not saved: nothing was replaced.", 5000)
                return

        # The session moves to the new file only once it has been written
        self._start_save(filepath, self._current_file, self._on_save_as_success)

    def _ask_replace_file(self, filepath: str) -> bool:
        choice = QMessageBox.question(
            self._view,
            "Replace File",
            f"{filepath} already exists. Replace it?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return choice == QMessageBox.StandardButton.Yes

    @Slot(str)
    def _on_save_as_success(self, filepath: str):
        self._current_file = filepath
        self._on_save_success(filepath)

        # Add new file to recent files
        self._config_service.add_recent_file(filepath)

    @Slot(int)
    def _on_save_progress(self, progress: int):
        self._view.set_progress_value(progress)

    @Slot(str)
    def _on_save_success(self, filepath: str):
        self._saving = False
        self._view.set_status_message(f"Successfully saved to {filepath}", 5000)
        # The file now holds every value as a string; so does the session
        self._model.load_data(to_string_metadata(self._model.get_all_data()))
        self.update_view()
        self._view.set_all_fields_enabled(True)
        self._view.hide_progress_bar()

        after_save, self._after_save = self._after_save, None
        if after_save is not None:
            after_save()
        elif self._computed_hash is None:
            # The save interrupted the hash check: tensor data is unchanged,
            # so check the file that is now open.
            self._start_hash_check(announce=False)

    @Slot(str)
    def _on_save_error(self, error_message: str):
        self._saving = False
        self._after_save = None
        self._view.set_status_message(f"Save failed: {error_message}")
        self._view.set_all_fields_enabled(True)
        self._view.hide_progress_bar()

        if self._computed_hash is None:
            # The save interrupted the hash check; finish it
            self._start_hash_check(announce=False)

    def shutdown(self):
        self._stop_thumbnail_work()
        self._safetensor_service.shutdown()
        self._config_service.remove_recent_files_observer(self._on_recent_files_changed)
        self._theme_service.remove_theme_changed_observer(self._on_theme_changed)
        self._model.remove_observer(self._on_metadata_changed)

    @Slot()
    def on_exit_requested(self):
        # Closing the window asks about unsaved changes first (can_close)
        self._view.close()

    def update_view(self):
        is_dirty = self._model.is_dirty()
        title = ""

        if self._current_file:
            filename = os.path.basename(self._current_file)
            title += f"{filename}"

        # Show dirty indicator if there are unsaved changes
        if is_dirty:
            title += " *"  # Add an asterisk to indicate unsaved changes

        self._view.set_window_title(title)

        binding_service = WidgetBindingService()
        binding_service.initialize_widgets_from_metadata()
        self._update_model_type()
        self._update_non_string_notice()
        self._update_custom_fields()

        # Enable fields only if a file is loaded
        self._view.set_all_fields_enabled(self._current_file is not None)
        if self._current_file is None:
            # With no file open there is nothing to be compliant or not
            self._view.status_widget.on_compliance_changed(None)
