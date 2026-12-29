"""月历视图：有记录的日期高亮，无记录的日期灰显。"""
from __future__ import annotations

from PySide6.QtCore import QDate, Signal
from PySide6.QtGui import QColor, QTextCharFormat
from PySide6.QtWidgets import QCalendarWidget


class MonthView(QCalendarWidget):
    """QCalendarWidget 子类，按月给有记录的日期着色。

    信号:
        dateChanged(str): 选中日期变化，参数为 'YYYY-MM-DD'
        pageChanged(int, int): 翻页变化，参数为 (year, month)
    """

    dateChanged = Signal(str)  # type: ignore[assignment]
    pageChanged = Signal(int, int)  # type: ignore[assignment]

    def __init__(self, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._highlighted: set[str] = set()
        self.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.setGridVisible(False)
        self.setNavigationBarVisible(True)
        self.currentPageChanged.connect(self._on_page_changed)
        self.selectionChanged.connect(self._on_selection)

    # ---- 着色 ----
    def set_recorded_dates(self, dates: set[str]) -> None:
        """dates: 当月有记录的日期集合，如 {'2026-12-03'}。"""
        empty = QTextCharFormat()
        for d in self._highlighted:
            self.setDateTextFormat(QDate.fromString(d, "yyyy-MM-dd"), empty)
        self._highlighted = set()
        fmt = QTextCharFormat()
        fmt.setBackground(QColor("#2e9e5b"))
        fmt.setForeground(QColor("#ffffff"))
        for d in dates:
            self.setDateTextFormat(QDate.fromString(d, "yyyy-MM-dd"), fmt)
            self._highlighted.add(d)

    # ---- 信号转发 ----
    def _on_page_changed(self, year: int, month: int) -> None:
        self.pageChanged.emit(year, month)

    def _on_selection(self) -> None:
        self.dateChanged.emit(self.selectedDate().toString("yyyy-MM-dd"))

    def refresh(self, year: int, month: int, dates: set[str]) -> None:
        self.set_recorded_dates(dates)
