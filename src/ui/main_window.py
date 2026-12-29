"""主窗口：左侧月历 + 右侧当日面板，顶部搜索/导出/主题。"""
from __future__ import annotations

import datetime
import threading

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..db import Database
from ..settings import load_settings, save_settings
from ..transcriber import Transcriber
from .day_view import DayView
from .month_view import MonthView
from .settings_dialog import SettingsDialog
from .theme import apply_theme


class SearchDialog(QDialog):
    """搜索结果对话框。"""

    def __init__(self, results: list[dict], parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setWindowTitle("搜索结果")
        self.setMinimumSize(460, 360)
        layout = QVBoxLayout(self)
        self.list_widget = QListWidget()
        for r in results:
            date = r["entry_date"]
            text = (r["transcript"] or "").replace("\n", " ") or "(空)"
            self.list_widget.addItem(QListWidgetItem(f"{date}  {text[:80]}"))
        layout.addWidget(self.list_widget)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class MainWindow(QMainWindow):
    def __init__(self, db: Database | None = None, transcriber: Transcriber | None = None) -> None:
        super().__init__()
        self.setWindowTitle("语音记事本")
        self.resize(980, 640)
        self.db = db or Database()
        self.settings = load_settings()
        self.transcriber = transcriber or Transcriber(
            model_size=self.settings["whisper_model"],
            language=self.settings["whisper_language"],
        )
        self.dark = False

        # 顶部栏
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("全文搜索（回车）…")
        self.search_edit.returnPressed.connect(self._on_search)
        self.export_btn = QPushButton("导出当月")
        self.export_btn.clicked.connect(self._on_export)
        self.backup_btn = QPushButton("备份")
        self.backup_btn.clicked.connect(self._on_backup)
        self.settings_btn = QPushButton("设置")
        self.settings_btn.clicked.connect(self._on_settings)
        self.theme_btn = QPushButton("🌙 深色")
        self.theme_btn.clicked.connect(self._toggle_theme)
        top = QHBoxLayout()
        top.addWidget(self.search_edit, 1)
        top.addWidget(self.export_btn)
        top.addWidget(self.backup_btn)
        top.addWidget(self.settings_btn)
        top.addWidget(self.theme_btn)

        # 左：月历 + 统计
        self.calendar = MonthView()
        self.stat_label = QLabel("")
        self.stat_label.setObjectName("statLabel")
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self.calendar)
        left_layout.addWidget(self.stat_label)

        # 右：当日面板
        self.day_view = DayView(self.db, self.transcriber)

        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(self.day_view)
        splitter.setSizes([420, 560])

        central = QWidget()
        central_layout = QVBoxLayout(central)
        central_layout.addLayout(top)
        central_layout.addWidget(splitter)
        self.setCentralWidget(central)

        # 信号
        self.calendar.pageChanged.connect(self._on_page_changed)
        self.calendar.dateChanged.connect(self.day_view.set_date)
        self.day_view.entryChanged.connect(self._refresh_current_month)
        self.day_view.dateChanged.connect(lambda _d: None)  # 保持引用

        # 默认选中今天
        today = QDate.currentDate()
        self.calendar.setSelectedDate(today)
        self.day_view.set_date(today.toString("yyyy-MM-dd"))
        self._refresh_current_month()

        # O2：启动时清理超过保留期的过期录音
        removed = self.db.cleanup_old_recordings(self.settings["recording_retention_days"])
        if removed:
            self._refresh_current_month()

        # O5：后台预热 Whisper 模型（低优先级线程，不抢占 UI，启动不卡）
        self._start_preload()

    def _start_preload(self) -> None:
        """后台预热 Whisper 模型；线程设低于正常优先级，避免抢占 UI 导致卡顿。"""
        t = threading.Thread(target=self.transcriber.preload, daemon=True)
        t.start()
        try:
            import ctypes

            # 0x0020 = THREAD_SET_INFORMATION；-1 = THREAD_PRIORITY_BELOW_NORMAL
            handle = ctypes.windll.kernel32.OpenThread(0x0020, False, t.ident)
            if handle:
                ctypes.windll.kernel32.SetThreadPriority(handle, -1)
                ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:  # noqa: BLE001
            pass

    # ---- 月份着色与统计 ----
    def _current_page(self) -> tuple[int, int]:
        d = self.calendar.selectedDate()
        return d.year(), d.month()

    def _refresh_current_month(self) -> None:
        year, month = self._current_page()
        dates = self.db.dates_in_month(year, month)
        self.calendar.refresh(year, month, dates)
        stats = self.db.month_stats(year, month)
        self.stat_label.setText(
            f"{year}-{month:02d} 月：记录 {stats['record_days']} 天 / 共 {stats['total_entries']} 条"
        )

    def _on_page_changed(self, year: int, month: int) -> None:
        dates = self.db.dates_in_month(year, month)
        self.calendar.refresh(year, month, dates)
        stats = self.db.month_stats(year, month)
        self.stat_label.setText(
            f"{year}-{month:02d} 月：记录 {stats['record_days']} 天 / 共 {stats['total_entries']} 条"
        )

    # ---- 搜索 ----
    def _on_search(self) -> None:
        kw = self.search_edit.text().strip()
        if not kw:
            return
        results = self.db.search_entries(keyword=kw)
        if not results:
            self.search_edit.setPlaceholderText(f"无结果：{kw}")
            return
        SearchDialog(results, self).exec()

    # ---- 导出当月 ----
    def _on_export(self) -> None:
        year, month = self._current_page()
        out_dir = config.DATA_DIR / "exports"
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"voice-notepad_{year}-{month:02d}.md"
        lines = [f"# 语音记事本 {year}-{month:02d}", ""]
        entries = self.db.get_all_entries()
        # 按日期分组当月
        by_date: dict[str, list[dict]] = {}
        for e in entries:
            if e["entry_date"].startswith(f"{year}-{month:02d}-"):
                by_date.setdefault(e["entry_date"], []).append(e)
        for d in sorted(by_date):
            lines.append(f"## {d}")
            for e in by_date[d]:
                kind = "语音" if e["entry_type"] == "voice" else "文字"
                tag = f"（{e['tags']}）" if e["tags"] else ""
                lines.append(f"- [{kind}{tag}] {(e['transcript'] or '').strip()}")
            lines.append("")
        out.write_text("\n".join(lines), encoding="utf-8")
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(self, "导出", f"已导出到：\n{out}")

    # ---- 备份 ----
    def _on_backup(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = config.BACKUP_DIR / f"voice-notepad_{stamp}"
        try:
            self.db.backup_to(dest)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "备份", f"备份失败：{e}")
            return
        QMessageBox.information(self, "备份", f"已备份到：\n{dest}")

    # ---- 设置 ----
    def _on_settings(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        dlg = SettingsDialog(self.settings, self)
        if not dlg.exec():
            return
        self.settings = dlg.values()
        save_settings(self.settings)
        # 重建转录器以应用模型/语言
        self.transcriber = Transcriber(
            model_size=self.settings["whisper_model"],
            language=self.settings["whisper_language"],
        )
        self.day_view.transcriber = self.transcriber
        self._start_preload()
        QMessageBox.information(self, "设置", "设置已保存并应用")

    # ---- 主题 ----
    def _toggle_theme(self) -> None:
        self.dark = not self.dark
        apply_theme(self.window(), self.dark)
        self.theme_btn.setText("☀️ 亮色" if self.dark else "🌙 深色")
