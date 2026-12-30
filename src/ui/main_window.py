"""主窗口：顶栏 + 左侧月历面板 + 右侧当日面板。"""
from __future__ import annotations

import datetime
import threading

from PySide6.QtCore import QDate, QEvent, Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..db import Database
from ..settings import load_settings, save_settings
from ..transcriber import Transcriber
from . import theme
from .day_view import DayView
from .month_view import MonthView
from .settings_dialog import SettingsDialog


class SearchDialog(QDialog):
    """搜索结果对话框。"""

    def __init__(self, results: list[dict], parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setWindowTitle("搜索结果")
        self.setMinimumSize(520, 420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)
        title = QLabel(f"搜索到 {len(results)} 条记录")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        self.list_widget = QListWidget()
        self.list_widget.setWordWrap(True)
        for r in results:
            date = r["entry_date"]
            text = (r["transcript"] or "").replace("\n", " ") or "(空)"
            snippet = text[:100] + ("…" if len(text) > 100 else "")
            self.list_widget.addItem(QListWidgetItem(f"{date}\n{snippet}"))
        layout.addWidget(self.list_widget, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class MainWindow(QMainWindow):
    def __init__(self, db: Database | None = None, transcriber: Transcriber | None = None) -> None:
        super().__init__()
        self.setWindowTitle("AI 日记")
        self.resize(1060, 700)
        self.setMinimumSize(880, 600)
        self.db = db or Database()
        self.settings = load_settings()
        self.transcriber = transcriber or Transcriber(
            model_size=self.settings["whisper_model"],
            language=self.settings["whisper_language"],
        )
        self.dark = bool(self.settings.get("dark_mode", False))
        self._compact_mode = False
        self._expanded_geometry = None
        self._drag_offset = None
        self._bar_pos = None

        # 顶栏
        top_bar = QWidget()
        top_bar.setObjectName("topBar")
        self.top_bar = top_bar
        top = QHBoxLayout(top_bar)
        top.setContentsMargins(16, 10, 16, 10)
        top.setSpacing(8)
        brand = QLabel("AI 日记")
        brand.setObjectName("appTitle")
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("全文搜索（回车）…")
        self.search_edit.setMinimumWidth(240)
        self.search_edit.setMaximumWidth(380)
        self.search_edit.returnPressed.connect(self._on_search)
        self.export_btn = QPushButton("导出当月")
        self.export_btn.clicked.connect(self._on_export)
        self.backup_btn = QPushButton("备份")
        self.backup_btn.clicked.connect(self._on_backup)
        self.settings_btn = QPushButton("设置")
        self.settings_btn.clicked.connect(self._on_settings)
        self.theme_btn = QPushButton("🌙 深色")
        self.theme_btn.setObjectName("ghostBtn")
        self.theme_btn.clicked.connect(self._toggle_theme)
        top.addWidget(brand)
        top.addSpacing(8)
        top.addWidget(self.search_edit)
        top.addStretch()
        top.addWidget(self.export_btn)
        top.addWidget(self.backup_btn)
        top.addWidget(self.settings_btn)
        top.addWidget(self.theme_btn)

        # 左：月历 + 统计
        left_panel = QWidget()
        left_panel.setObjectName("panel")
        self.left_panel = left_panel
        left_panel.setMinimumWidth(340)
        left_panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(8)
        self.calendar = MonthView()
        self.stat_label = QLabel("")
        self.stat_label.setObjectName("statLabel")
        legend = QHBoxLayout()
        legend.setSpacing(6)
        t = theme.tokens(False)
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {t['accent_text']}; font-size: 10px;")
        legend_text = QLabel("有记录的日子")
        legend_text.setObjectName("faint")
        legend.addWidget(dot)
        legend.addWidget(legend_text)
        legend.addStretch()
        left_layout.addWidget(self.calendar)
        left_layout.addWidget(self.stat_label)
        left_layout.addLayout(legend)
        left_layout.addStretch()

        # 右：当日面板
        self.day_view = DayView(self.db, self.transcriber)

        content = QWidget()
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(16, 14, 16, 16)
        content_layout.setSpacing(14)
        self.content_layout = content_layout
        content_layout.addWidget(left_panel, 0)
        content_layout.addWidget(self.day_view, 1)

        page = QWidget()
        page.setObjectName("page")
        self.page = page
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)
        page_layout.addWidget(top_bar)
        page_layout.addWidget(content, 1)
        self.setCentralWidget(page)

        # 信号
        self.calendar.pageChanged.connect(self._on_page_changed)
        self.calendar.dateChanged.connect(self.day_view.set_date)
        self.day_view.entryChanged.connect(self._refresh_current_month)
        self.day_view.dateChanged.connect(lambda _d: None)  # 保持引用
        self.day_view.compactChanged.connect(self._apply_compact_window)
        self.day_view.compactSizeChanged.connect(self._fit_compact_window)
        self.day_view.compact_bar.installEventFilter(self)

        # 默认选中今天
        today = QDate.currentDate()
        self.calendar.setSelectedDate(today)
        self.day_view.set_date(today.toString("yyyy-MM-dd"))
        self._refresh_current_month()

        # 恢复紧凑模式
        compact = bool(self.settings.get("compact_mode", False))
        self.day_view.apply_compact(compact)
        self._apply_compact_window(compact, remember=False)
        if self.dark:
            self.calendar.apply_theme(True)
            self.day_view.apply_theme(True)
            self.theme_btn.setText("☀️ 亮色")

        # O2：启动时清理超过保留期的过期录音
        removed = self.db.cleanup_old_recordings(self.settings["recording_retention_days"])
        if removed:
            self._refresh_current_month()

        # O5：后台预热 Whisper 模型（低优先级线程，不抢占 UI，启动不卡）
        self._start_preload()

    # ---- 紧凑单行窗口 ----
    def _apply_compact_window(self, compact: bool, remember: bool = True) -> None:
        """紧凑模式：整个窗口收成无边框单行小框；否则恢复完整窗口。"""
        was_visible = self.isVisible()
        if compact:
            if remember:
                self._expanded_geometry = self.geometry()
            self._compact_mode = True
            self.top_bar.hide()
            self.left_panel.hide()
            self.content_layout.setContentsMargins(0, 0, 0, 0)
            self.content_layout.setSpacing(0)
            self.page.setObjectName("pageCompact")
            theme.repolish(self.page)
            self.setAttribute(Qt.WA_TranslucentBackground, True)
            self.setWindowFlags(
                self.windowFlags() | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
            )
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            shell = self.day_view.compact_shell
            shell.ensurePolished()
            shell.layout().activate()
            hint = shell.sizeHint()
            self.setFixedSize(max(hint.width(), 200), hint.height())
            if remember and self._bar_pos is not None:
                self.move(self._bar_pos)
            else:
                self._place_top_center()
        else:
            self._compact_mode = False
            self.setAttribute(Qt.WA_TranslucentBackground, False)
            self.setWindowFlags(
                self.windowFlags() & ~(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
            )
            self.page.setStyleSheet("")
            self.page.setObjectName("page")
            theme.repolish(self.page)
            self.top_bar.show()
            self.left_panel.show()
            self.content_layout.setContentsMargins(16, 14, 16, 16)
            self.content_layout.setSpacing(14)
            self.setMaximumSize(16777215, 16777215)
            self.setMinimumSize(880, 600)
            if self._expanded_geometry is not None:
                self.setGeometry(self._expanded_geometry)
            else:
                self.resize(1060, 700)
        if was_visible:
            self.show()

    def _fit_compact_window(self) -> None:
        """按紧凑小框内容重新计算窗口尺寸（状态文字出现/消失时）。"""
        if not self._compact_mode:
            return
        shell = self.day_view.compact_shell
        shell.layout().invalidate()
        shell.layout().activate()
        hint = shell.sizeHint()
        old_w = self.width()
        new_w = max(hint.width(), 200)
        new_h = hint.height()
        if new_w == old_w and new_h == self.height():
            return
        self.setFixedSize(new_w, new_h)
        # 以中心为锚点缩放，保持在原位置附近
        self.move(self.x() - (new_w - old_w) // 2, self.y())
        self._bar_pos = self.pos()

    def _place_top_center(self) -> None:
        """把紧凑小框放到屏幕上方中间。"""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = avail.left() + (avail.width() - self.width()) // 2
        y = avail.top() + 32
        self.move(x, y)

    def eventFilter(self, obj, event) -> bool:  # noqa: ANN001
        """无边框单行模式下，按住空白处拖动窗口。"""
        if obj is self.day_view.compact_bar and self._compact_mode:
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.MouseMove and self._drag_offset is not None:
                self.move(event.globalPosition().toPoint() - self._drag_offset)
                self._bar_pos = self.pos()
                return True
            if event.type() == QEvent.MouseButtonRelease:
                self._drag_offset = None
        return super().eventFilter(obj, event)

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
        out = out_dir / f"ai-diary_{year}-{month:02d}.md"
        lines = [f"# AI 日记 {year}-{month:02d}", ""]
        entries = self.db.get_all_entries()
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
        dest = config.BACKUP_DIR / f"ai-diary_{stamp}"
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
        merged = load_settings()
        merged.update(dlg.values())
        self.settings = merged
        save_settings(merged)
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
        theme.apply_theme(QApplication.instance(), self.dark)
        self.calendar.apply_theme(self.dark)
        self.day_view.apply_theme(self.dark)
        self.theme_btn.setText("☀️ 亮色" if self.dark else "🌙 深色")
        merged = load_settings()
        merged["dark_mode"] = self.dark
        self.settings = merged
        save_settings(merged)
