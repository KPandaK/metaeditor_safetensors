from PySide6.QtCore import QDate, QDateTime, QEvent, QObject, QTime
from PySide6.QtWidgets import QDateTimeEdit

# The value that stands for "no date": the widget's minimum, shown as text.
NO_DATE = QDateTime(QDate(1752, 9, 14), QTime(0, 0))


class OptionalDateTimeEdit(QDateTimeEdit):
    """A date and time edit that can also show that no date is set."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumDateTime(NO_DATE)
        self.setSpecialValueText("No date")
        self.setCalendarPopup(True)
        self.setDateTime(NO_DATE)
        self.calendarWidget().installEventFilter(self)

    def has_date(self) -> bool:
        return self.dateTime() != NO_DATE

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # With no date set, open the calendar on today's month, not on 1752.
        if (
            watched is self.calendarWidget()
            and event.type() == QEvent.Type.Show
            and not self.has_date()
        ):
            today = QDate.currentDate()
            self.calendarWidget().setCurrentPage(today.year(), today.month())
        return super().eventFilter(watched, event)
