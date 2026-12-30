"""当日面板：录音、转写、回放、编辑、删除、文字日记。"""
from __future__ import annotations

import datetime
import math
import time
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPainterPath, QPen, QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..db import Database
from ..settings import load_settings, save_settings
from ..transcriber import Transcriber
from . import theme

if TYPE_CHECKING:  # 仅类型检查时导入，避免启动即加载 sounddevice
    from ..recorder import Recorder

_WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


class TranscribeThread(QThread):
    """后台转写，避免阻塞 UI。"""

    done = Signal(str, float, str)  # (wav_path, duration, text)
    failed = Signal(str)

    def __init__(self, transcriber: Transcriber, wav_path: str, duration: float) -> None:
        super().__init__()
        self.transcriber = transcriber
        self.wav_path = wav_path
        self.duration = duration

    def run(self) -> None:  # noqa: D102
        try:
            text = self.transcriber.transcribe(self.wav_path)
            self.done.emit(self.wav_path, self.duration, text)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class EntryDialog(QDialog):
    """编辑一条记录的文字与标签。"""

    def __init__(self, transcript: str, tags: str, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setWindowTitle("编辑记录")
        self.setMinimumSize(440, 340)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)
        title = QLabel("编辑记录")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        self.text_edit = QTextEdit()
        self.text_edit.setPlainText(transcript or "")
        self.text_edit.setPlaceholderText("记录内容…")
        self.tag_edit = QLineEdit(tags or "")
        self.tag_edit.setPlaceholderText("标签，逗号分隔（如 工作,想法）")
        layout.addWidget(QLabel("内容"))
        layout.addWidget(self.text_edit, 1)
        layout.addWidget(QLabel("标签"))
        layout.addWidget(self.tag_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, str]:
        return self.text_edit.toPlainText().strip(), self.tag_edit.text().strip()


class EntryCard(QWidget):
    """一条记录的卡片：类型徽标、时间、正文、标签、摘要。"""

    def __init__(self, entry: dict, dark: bool = False, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setObjectName("entryCard")
        t = theme.tokens(dark)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(8)
        is_voice = entry["entry_type"] == "voice"
        badge = QLabel("语音" if is_voice else "文字")
        badge.setStyleSheet(
            f"background: {t['accent_soft']}; color: {t['accent_text']};"
            " border-radius: 4px; padding: 1px 8px; font-size: 11px; font-weight: 600;"
        )
        head.addWidget(badge)
        created = str(entry.get("created_at") or "")
        hhmm = created[11:16] if len(created) >= 16 else ""
        meta = hhmm
        if is_voice and entry.get("duration_s"):
            meta = f"{meta} · {entry['duration_s']:.1f}s".strip(" ·")
        meta_label = QLabel(meta)
        meta_label.setObjectName("faint")
        head.addWidget(meta_label)
        head.addStretch()
        layout.addLayout(head)

        text = (entry.get("transcript") or "").strip() or "（空）"
        body = QLabel(text[:160] + ("…" if len(text) > 160 else ""))
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(body)

        summary = (entry.get("summary") or "").strip()
        if summary:
            sum_label = QLabel(f"AI 摘要 · {summary[:120]}")
            sum_label.setObjectName("muted")
            sum_label.setWordWrap(True)
            layout.addWidget(sum_label)

        tags = [x.strip() for x in (entry.get("tags") or "").split(",") if x.strip()]
        if tags:
            tag_label = QLabel("  ".join(f"#{x}" for x in tags))
            tag_label.setStyleSheet(f"color: {t['accent_text']}; font-size: 12px;")
            layout.addWidget(tag_label)


class EntryList(QListWidget):
    """按实际宽度计算卡片高度的列表，避免换行文本被裁切。"""

    # 列表项 QSS 的上下 margin(2*2) + border(1*2)
    _ITEM_OVERHEAD = 6

    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802
        super().resizeEvent(event)
        self.relayout_cards()

    def relayout_cards(self) -> None:
        content_w = max(1, self.viewport().width() - self._ITEM_OVERHEAD)
        for i in range(self.count()):
            item = self.item(i)
            card = self.itemWidget(item)
            if card is None:
                continue
            # 换行标签的 sizeHint 会按理想宽度高估，这里按实际可用宽度计算
            need = card.layout().heightForWidth(content_w)
            if need <= 0:
                need = card.sizeHint().height()
            item.setSizeHint(QSize(0, need + self._ITEM_OVERHEAD))


class WaveformBox(QWidget):
    """紧凑小框里的语音波形框：录音时随音量跳动，等待时轻轻流动。"""

    BARS = 28

    def __init__(self, dark: bool = False, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setObjectName("waveBox")
        self.setFixedSize(100, 28)
        self._dark = dark
        self._state = "idle"
        self._level = 0.0
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def set_state(self, state: str) -> None:
        if state == self._state:
            return
        self._state = state
        if state in ("recording", "busy"):
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self._level = 0.0
        self.update()

    def set_level(self, level: float) -> None:
        target = max(0.0, min(1.0, level))
        self._level = self._level * 0.6 + target * 0.4
        if self._state == "recording":
            self.update()

    def apply_theme(self, dark: bool) -> None:
        self._dark = dark
        self.update()

    def _tick(self) -> None:
        self._phase += 0.28
        self.update()

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802
        t = theme.tokens(self._dark)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        recording = self._state == "recording"
        p.fillPath(path, QColor(t["accent_soft"] if recording else t["surface2"]))
        p.setPen(QPen(QColor(t["accent_border"] if recording else t["border"]), 1))
        p.drawPath(path)
        p.setClipPath(path)

        w = 3.0
        gap = 4.0
        # 按实际宽度决定柱子数量，避免状态文字出现时溢出
        n = max(6, min(self.BARS, int((self.width() - 16) // (w + gap))))
        total = n * w + (n - 1) * gap
        x0 = (self.width() - total) / 2
        cy = self.height() / 2
        max_h = self.height() - 10
        p.setPen(Qt.NoPen)
        for i in range(n):
            if recording:
                wave = abs(math.sin(self._phase + i * 0.45))
                energy = min(1.0, 0.15 + self._level * 2.4 + 0.1 * abs(math.sin(self._phase * 1.7 + i * 0.9)))
                h = max(3.0, min(max_h, max_h * (0.12 + 0.88 * wave * energy)))
                color = QColor(t["accent"])
            elif self._state == "busy":
                wave = abs(math.sin(self._phase * 0.8 + i * 0.55))
                h = max(3.0, max_h * (0.10 + 0.5 * wave))
                color = QColor(t["faint"])
            else:
                h = 3.0
                color = QColor(t["border_strong"])
            p.setBrush(color)
            x = x0 + i * (w + gap)
            p.drawRoundedRect(QRectF(x, cy - h / 2, w, h), w / 2, w / 2)
        p.end()


class DayView(QWidget):
    """右侧当日面板。信号通知外部刷新月历与统计。"""

    entryChanged = Signal()  # 当日记录有增删改
    dateChanged = Signal(str)  # 当前显示的日期变化
    compactChanged = Signal(bool)  # 紧凑模式切换
    compactSizeChanged = Signal()  # 紧凑小框内容宽度变化

    def __init__(self, db: Database, transcriber: Transcriber, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.db = db
        self.transcriber = transcriber
        self.recorder: Recorder | None = None
        self.current_date = ""
        self.compact = False
        self._dark = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_rec_ui)
        self._rec_started = 0.0
        self._thread: TranscribeThread | None = None
        self._player = QMediaPlayer(self)
        self._audio_out = QAudioOutput(self)
        self._player.setAudioOutput(self._audio_out)
        self._build_ui()
        # 草稿自动保存：输入停顿后写盘，防丢字
        self._draft_timer = QTimer(self)
        self._draft_timer.setSingleShot(True)
        self._draft_timer.timeout.connect(self._save_draft)
        self._bar_recording = False
        self._compact_status_timer = QTimer(self)
        self._compact_status_timer.setSingleShot(True)
        self._compact_status_timer.timeout.connect(lambda: self._set_compact_status("", "idle"))
        self.note_edit.textChanged.connect(self._on_note_changed)
        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self.note_edit)
        shortcut.activated.connect(self._on_save_note)
        self._set_status("点击录音，说话后停止", "idle")

    # ---- UI 构建 ----
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # 顶部：日期 + 星期 + 今天 + 紧凑切换
        self.header_box = QWidget()
        self.header_box.setObjectName("panel")
        self.header_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.top_row = QHBoxLayout(self.header_box)
        self.top_row.setContentsMargins(16, 12, 16, 12)
        self.top_row.setSpacing(10)
        self.date_label = QLabel("未选择日期")
        self.date_label.setObjectName("pageTitle")
        self.weekday_label = QLabel("")
        self.weekday_label.setObjectName("muted")
        self.today_btn = QPushButton("今天")
        self.today_btn.setObjectName("ghostBtn")
        self.today_btn.clicked.connect(lambda: self.set_date(self._today()))
        self.compact_btn = QPushButton("⇕ 紧凑")
        self.compact_btn.setObjectName("ghostBtn")
        self.compact_btn.setCheckable(True)
        self.compact_btn.setToolTip("折叠成单行，保留录音和提示")
        self.compact_btn.clicked.connect(self._on_compact_clicked)
        self.top_row.addWidget(self.date_label)
        self.top_row.addWidget(self.weekday_label)
        self.top_row.addStretch()
        self.top_row.addWidget(self.today_btn)
        self.top_row.addWidget(self.compact_btn)
        root.addWidget(self.header_box)

        # 录音区
        self.rec_card = QWidget()
        self.rec_card.setObjectName("recCard")
        self.rec_row = QHBoxLayout(self.rec_card)
        self.rec_row.setContentsMargins(14, 10, 14, 10)
        self.rec_row.setSpacing(10)
        self.record_btn = QPushButton("● 开始录音")
        self.record_btn.setObjectName("recordBtn")
        self.record_btn.setCheckable(True)
        self.record_btn.toggled.connect(self._on_record_toggled)
        self.status_wrap = QWidget()
        sw = QHBoxLayout(self.status_wrap)
        sw.setContentsMargins(0, 0, 0, 0)
        sw.setSpacing(6)
        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("statusDot")
        self.status_dot.setProperty("state", "idle")
        self.rec_status = QLabel("点击录音，说话后停止")
        self.rec_status.setObjectName("muted")
        sw.addWidget(self.status_dot)
        sw.addWidget(self.rec_status)
        self.rec_hint = QLabel("静音约 2 秒自动停止")
        self.rec_hint.setObjectName("faint")
        self.rec_row.addWidget(self.record_btn)
        self.rec_row.addWidget(self.status_wrap)
        self.rec_row.addStretch()
        self.rec_row.addWidget(self.rec_hint)
        root.addWidget(self.rec_card)

        # 记录区标题
        list_head = QHBoxLayout()
        self.list_label = QLabel("当日记录")
        self.list_label.setObjectName("sectionTitle")
        self.count_label = QLabel("")
        self.count_label.setObjectName("faint")
        list_head.addWidget(self.list_label)
        list_head.addWidget(self.count_label)
        list_head.addStretch()
        root.addLayout(list_head)

        # 空状态
        self.empty_state = QWidget()
        empty_layout = QVBoxLayout(self.empty_state)
        empty_layout.setContentsMargins(20, 28, 20, 28)
        empty_layout.setSpacing(6)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_title = QLabel("这一天还没有记录")
        empty_title.setObjectName("emptyTitle")
        empty_title.setAlignment(Qt.AlignCenter)
        empty_body = QLabel("点击「开始录音」说几句，或在下方写点文字。")
        empty_body.setObjectName("emptyBody")
        empty_body.setAlignment(Qt.AlignCenter)
        empty_body.setWordWrap(True)
        empty_body.setMinimumWidth(340)
        empty_layout.addWidget(empty_title)
        empty_layout.addWidget(empty_body)
        root.addWidget(self.empty_state, 1)

        # 记录列表
        self.entry_list = EntryList()
        self.entry_list.setObjectName("entryList")
        self.entry_list.setSpacing(2)
        self.entry_list.itemDoubleClicked.connect(self._on_edit)
        self.entry_list.itemSelectionChanged.connect(self._update_ops_state)
        root.addWidget(self.entry_list, 1)

        # 记录操作按钮
        self.ops_box = QWidget()
        ops = QHBoxLayout(self.ops_box)
        ops.setContentsMargins(0, 0, 0, 0)
        ops.setSpacing(8)
        self.play_btn = QPushButton("播放")
        self.edit_btn = QPushButton("编辑")
        self.del_btn = QPushButton("删除")
        self.del_btn.setObjectName("dangerBtn")
        self.summary_btn = QPushButton("AI 摘要")
        self.play_btn.clicked.connect(self._on_play)
        self.edit_btn.clicked.connect(self._on_edit)
        self.del_btn.clicked.connect(self._on_delete)
        self.summary_btn.clicked.connect(self._on_summary)
        for b in (self.play_btn, self.edit_btn, self.del_btn, self.summary_btn):
            b.setEnabled(False)
            ops.addWidget(b)
        ops.addStretch()
        root.addWidget(self.ops_box)

        # 文字日记区
        self.composer = QWidget()
        self.composer.setObjectName("card")
        self.composer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        comp = QVBoxLayout(self.composer)
        comp.setContentsMargins(14, 12, 14, 12)
        comp.setSpacing(8)
        comp_head = QHBoxLayout()
        comp_head.setSpacing(8)
        self.note_label = QLabel("写文字日记")
        self.note_label.setObjectName("sectionTitle")
        self.draft_hint = QLabel("草稿已自动保存")
        self.draft_hint.setObjectName("draftHint")
        self.draft_hint.setVisible(False)
        self.note_tags = QLineEdit()
        self.note_tags.setPlaceholderText("标签（可选，逗号分隔）")
        self.note_tags.setMaximumWidth(180)
        self.save_note_btn = QPushButton("保存")
        self.save_note_btn.setObjectName("primaryBtn")
        self.save_note_btn.clicked.connect(self._on_save_note)
        comp_head.addWidget(self.note_label)
        comp_head.addWidget(self.draft_hint)
        comp_head.addStretch()
        comp_head.addWidget(self.note_tags)
        comp_head.addWidget(self.save_note_btn)
        comp.addLayout(comp_head)
        self.note_edit = QTextEdit()
        self.note_edit.setPlaceholderText("写点什么…  Ctrl+Enter 保存")
        self.note_edit.setFixedHeight(96)
        comp.addWidget(self.note_edit)
        root.addWidget(self.composer)

        # 紧凑栏：无边框单行小框（红点录音 + 波形 + 展开/关闭）
        self.compact_shell = QWidget()
        self.compact_shell.setObjectName("compactShell")
        shell_layout = QVBoxLayout(self.compact_shell)
        shell_layout.setContentsMargins(14, 14, 14, 14)
        shell_layout.setSpacing(0)
        self.compact_bar = QWidget()
        self.compact_bar.setObjectName("compactBar")
        self.compact_bar.setFixedHeight(44)
        cb = QHBoxLayout(self.compact_bar)
        cb.setContentsMargins(8, 8, 8, 8)
        cb.setSpacing(8)
        self.dot_btn = QPushButton("")
        self.dot_btn.setObjectName("dotRecBtn")
        self.dot_btn.setCheckable(True)
        self.dot_btn.setToolTip("开始录音")
        self.dot_btn.toggled.connect(self._on_record_toggled)
        self.dot_btn.setFixedSize(30, 30)
        self.wave = WaveformBox()
        self.compact_status = QLabel("")
        self.compact_status.setObjectName("compactStatus")
        self.compact_status.setVisible(False)
        self.expand_btn = QPushButton("⤢")
        self.expand_btn.setObjectName("iconBtn")
        self.expand_btn.setToolTip("展开完整界面")
        self.expand_btn.clicked.connect(lambda: self.compact_btn.click())
        self.expand_btn.setFixedSize(30, 30)
        cb.addWidget(self.dot_btn)
        cb.addWidget(self.wave)
        cb.addWidget(self.compact_status)
        cb.addWidget(self.expand_btn)
        shell_layout.addWidget(self.compact_bar)
        self.compact_shell.setVisible(False)
        root.addWidget(self.compact_shell)

        shadow = QGraphicsDropShadowEffect(self.compact_bar)
        shadow.setBlurRadius(22)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(0, 0, 0, 70))
        self.compact_bar.setGraphicsEffect(shadow)
        self._compact_shadow = shadow

        # 紧凑模式时隐藏的控件
        self._compact_hidden = [
            self.header_box,
            self.rec_card,
            self.list_label,
            self.count_label,
            self.empty_state,
            self.entry_list,
            self.ops_box,
            self.composer,
        ]

    # ---- 主题 ----
    def apply_theme(self, dark: bool) -> None:
        self._dark = dark
        self.wave.apply_theme(dark)
        self._compact_shadow.setColor(QColor(0, 0, 0, 150 if dark else 70))
        self._refresh_list()

    # ---- 紧凑模式 ----
    def _on_compact_clicked(self, checked: bool) -> None:
        self.compact = checked
        self._apply_compact_ui()
        s = load_settings()
        s["compact_mode"] = self.compact
        save_settings(s)
        self.compactChanged.emit(self.compact)

    def apply_compact(self, compact: bool) -> None:
        """恢复紧凑状态（启动时调用，不写设置）。"""
        self.compact = compact
        self.compact_btn.setChecked(compact)
        self._apply_compact_ui()

    def _apply_compact_ui(self) -> None:
        if self.compact:
            for w in self._compact_hidden:
                w.setVisible(False)
            self.compact_shell.setVisible(True)
            self.layout().setAlignment(Qt.AlignTop)
        else:
            self.compact_shell.setVisible(False)
            for w in self._compact_hidden:
                w.setVisible(True)
            self.layout().setAlignment(Qt.Alignment())
            self._refresh_list()
        self.compact_btn.setText("⇕ 展开" if self.compact else "⇕ 紧凑")
        self.compact_btn.setToolTip(
            "展开完整界面" if self.compact else "折叠成单行，保留录音和提示"
        )

    # ---- 状态提示 ----
    def _set_status(self, text: str, state: str = "idle") -> None:
        self.rec_status.setText(text)
        self.status_dot.setProperty("state", state)
        theme.repolish(self.status_dot)
        self._set_compact_status(text, state)

    def _set_compact_status(self, text: str, state: str) -> None:
        """把状态同步到紧凑小框：波形框状态 + 状态文字。"""
        self.wave.set_state(state)
        recording = state == "recording"
        if recording != self._bar_recording:
            self._bar_recording = recording
            self.compact_bar.setProperty("recording", "true" if recording else "false")
            theme.repolish(self.compact_bar)
        if state == "idle":
            was_visible = self.compact_status.isVisible()
            self.compact_status.setVisible(False)
            if was_visible:
                self.compactSizeChanged.emit()
            return
        if recording:
            elapsed = max(0.0, time.monotonic() - self._rec_started)
            text = f"{int(elapsed) // 60}:{int(elapsed) % 60:02d}"
        elif state == "busy":
            if "首次加载" in text or "下载" in text:
                text = "加载模型…"
            elif "静音" in text:
                text = "自动停止…"
            elif "转写" in text:
                text = "转写中…"
        elif state == "ok":
            text = text.replace("（", " ").replace("）", "")
        elif state == "error" and "保存失败" in text:
            text = "保存失败"
        t = theme.tokens(self._dark)
        color = {"error": t["danger"], "ok": t["accent_text"]}.get(state, t["muted"])
        self.compact_status.setStyleSheet(f"color: {color}; font-size: 12px;")
        changed = not self.compact_status.isVisible() or self.compact_status.text() != text
        self.compact_status.setText(text)
        self.compact_status.setVisible(True)
        if changed:
            self.compactSizeChanged.emit()
        if state == "ok":
            self._compact_status_timer.start(3200)
        else:
            self._compact_status_timer.stop()

    # ---- 日期 ----
    @staticmethod
    def _today() -> str:
        return datetime.date.today().isoformat()

    def set_date(self, date_str: str) -> None:
        self._save_draft()  # 先保存旧日期的草稿
        self.current_date = date_str
        self.date_label.setText(date_str)
        try:
            wd = datetime.date.fromisoformat(date_str).weekday()
            self.weekday_label.setText(_WEEKDAYS[wd])
        except ValueError:
            self.weekday_label.setText("")
        self.dateChanged.emit(date_str)
        self.note_edit.clear()
        self._load_draft(date_str)
        self._refresh_list()

    # ---- 录音 ----
    def _get_recorder(self) -> "Recorder":
        """懒加载录音器：首次录音才导入 sounddevice，加快启动。"""
        if self.recorder is None:
            from ..recorder import Recorder

            self.recorder = Recorder()
        return self.recorder

    def _on_record_toggled(self, checked: bool) -> None:
        if checked:
            if self._thread is not None and self._thread.isRunning():
                # 上一条还在转写，避免并发覆盖线程引用
                self._sync_record_buttons(False)
                self._set_status("正在转写上一条，请稍候", "busy")
                return
            if not self.current_date:
                self._sync_record_buttons(False)
                return
            self._sync_record_buttons(True)
            self.record_btn.setText("■ 停止并转录")
            self.dot_btn.setText("■")
            self.dot_btn.setToolTip("停止并转录")
            self._set_status("正在录音…", "recording")
            self._get_recorder().start()
            self._rec_started = time.monotonic()
            self._timer.start(200)
        else:
            self._timer.stop()
            if not self.transcriber.is_loaded:
                self._set_status("首次加载模型并转写…（需下载，请稍候）", "busy")
            else:
                self._set_status("正在转写…", "busy")
            self.record_btn.setEnabled(False)
            self.dot_btn.setEnabled(False)
            result = self._get_recorder().stop(self._temp_wav())
            if result is None:
                self._reset_record_btn()
                self._set_status("未录到声音，已取消", "idle")
                return
            wav_path, duration = result
            self._start_transcribe(wav_path, duration)

    def _temp_wav(self) -> Path:
        return config.RECORDINGS_DIR / f"{self.current_date}_{int(time.time())}.wav"

    def _update_rec_ui(self) -> None:
        elapsed = time.monotonic() - self._rec_started
        self._set_status(f"正在录音… {elapsed:.1f}s", "recording")
        if self.recorder is not None:
            self.wave.set_level(getattr(self.recorder, "level", 0.0))
        if self._get_recorder().auto_stop():
            self._set_status("检测到静音，自动停止…", "busy")
            self._sync_record_buttons(False)

    def _reset_record_btn(self) -> None:
        for b in (self.record_btn, self.dot_btn):
            b.setEnabled(True)
        self._sync_record_buttons(False)
        self.record_btn.setText("● 开始录音")
        self.dot_btn.setText("")
        self.dot_btn.setToolTip("开始录音")

    def _sync_record_buttons(self, checked: bool) -> None:
        """同步完整界面录音按钮与紧凑栏红点的选中状态，避免信号回环。"""
        for b in (self.record_btn, self.dot_btn):
            b.blockSignals(True)
            b.setChecked(checked)
            b.blockSignals(False)

    def _start_transcribe(self, wav_path: str, duration: float) -> None:
        thread = TranscribeThread(self.transcriber, wav_path, duration)
        self._thread = thread
        thread.done.connect(self._on_transcribed)
        thread.failed.connect(self._on_transcribe_failed)
        thread.finished.connect(lambda t=thread: self._on_thread_finished(t))
        thread.start()

    def _on_thread_finished(self, thread: TranscribeThread) -> None:
        """转写线程结束，仅在仍是当前线程时清引用（避免误清新线程）。"""
        if self._thread is thread:
            self._thread = None

    def _on_transcribed(self, wav_path: str, duration: float, text: str) -> None:
        try:
            self.db.add_entry(
                entry_date=self.current_date,
                entry_type="voice",
                transcript=text,
                audio_path=Path(wav_path).name,
                duration_s=duration,
            )
        except Exception as e:  # noqa: BLE001
            # 保存失败也必须复位，否则界面永久卡在"正在转写…"
            self._reset_record_btn()
            self._set_status("转写完成但保存失败", "error")
            QMessageBox.warning(self, "保存失败", str(e))
            return
        self._reset_record_btn()
        self._set_status(f"已保存（{duration:.1f}s）", "ok")
        self._refresh_list()
        self.entryChanged.emit()

    def _on_transcribe_failed(self, msg: str) -> None:
        self._reset_record_btn()
        self._set_status("转写失败", "error")
        QMessageBox.warning(self, "转写失败", msg)

    # ---- 列表 ----
    def _refresh_list(self) -> None:
        self.entry_list.clear()
        if not self.current_date:
            self.count_label.setText("")
            self.empty_state.setVisible(False)
            self.entry_list.setVisible(True)
            self._update_ops_state()
            if self.compact:
                for w in self._compact_hidden:
                    w.setVisible(False)
            return
        entries = self.db.get_entries(self.current_date)
        self.count_label.setText(f"{len(entries)} 条" if entries else "")
        self.empty_state.setVisible(not entries)
        self.entry_list.setVisible(bool(entries))
        self.ops_box.setVisible(bool(entries))
        for e in entries:
            item = QListWidgetItem()
            item.setData(1, e["id"])  # 记录 id 存 UserRole+1
            card = EntryCard(e, self._dark)
            self.entry_list.addItem(item)
            self.entry_list.setItemWidget(item, card)
        self.entry_list.relayout_cards()
        self._update_ops_state()
        if self.compact:
            for w in self._compact_hidden:
                w.setVisible(False)

    def _update_ops_state(self) -> None:
        has = self.entry_list.currentItem() is not None
        for b in (self.play_btn, self.edit_btn, self.del_btn, self.summary_btn):
            b.setEnabled(has)

    # ---- 草稿自动保存 ----
    def _draft_path(self, date_str: str) -> Path:
        return config.DATA_DIR / "drafts" / f"{date_str}.txt"

    def _on_note_changed(self) -> None:
        if self.current_date:
            self._draft_timer.start(800)

    def _save_draft(self) -> None:
        if not self.current_date:
            return
        path = self._draft_path(self.current_date)
        text = self.note_edit.toPlainText().strip()
        if text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            self.draft_hint.setVisible(True)
        else:
            self.draft_hint.setVisible(False)
            if path.exists():
                try:
                    path.unlink()
                except OSError:
                    pass

    def _load_draft(self, date_str: str) -> None:
        path = self._draft_path(date_str)
        if path.exists():
            self.note_edit.setPlainText(path.read_text(encoding="utf-8"))
            self.draft_hint.setVisible(True)
        else:
            self.draft_hint.setVisible(False)

    def _clear_draft(self) -> None:
        self.draft_hint.setVisible(False)
        if not self.current_date:
            return
        path = self._draft_path(self.current_date)
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass

    def _selected_entry(self) -> dict | None:
        item = self.entry_list.currentItem()
        if item is None:
            return None
        eid = item.data(1)
        return self.db.get_entry(eid)

    # ---- 播放 / 编辑 / 删除 / 摘要 ----
    def _on_play(self) -> None:
        e = self._selected_entry()
        if not e or not e["audio_path"]:
            QMessageBox.information(self, "播放", "该记录没有音频文件")
            return
        path = config.RECORDINGS_DIR / e["audio_path"]
        if not path.exists():
            QMessageBox.warning(self, "播放", "音频文件不存在")
            return
        self._player.setSource(QUrl.fromLocalFile(str(path)))
        self._player.play()

    def _on_edit(self, *_args) -> None:  # noqa: ANN002
        e = self._selected_entry()
        if not e:
            return
        dlg = EntryDialog(e["transcript"], e["tags"] or "", self)
        if dlg.exec():
            text, tags = dlg.values()
            self.db.update_entry(e["id"], transcript=text or "", tags=tags or None)
            self._refresh_list()
            self.entryChanged.emit()

    def _on_delete(self) -> None:
        e = self._selected_entry()
        if not e:
            return
        if QMessageBox.question(self, "删除", "确定删除这条记录吗？") != QMessageBox.Yes:
            return
        self.db.delete_entry(e["id"])
        if e["audio_path"]:
            p = config.RECORDINGS_DIR / e["audio_path"]
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass
        self._refresh_list()
        self.entryChanged.emit()

    def _on_summary(self) -> None:
        e = self._selected_entry()
        if not e:
            return
        if not (e["transcript"] or "").strip():
            QMessageBox.information(self, "AI 摘要", "该记录没有文字内容")
            return
        self._set_status("正在生成 AI 摘要…", "busy")
        try:
            from .. import ai_summary

            summary = ai_summary.summarize(e["transcript"])
            self.db.update_entry(e["id"], summary=summary)
            self._set_status("摘要已保存", "ok")
            self._refresh_list()
            QMessageBox.information(self, "AI 摘要", summary)
        except Exception as ex:  # noqa: BLE001
            self._set_status("AI 摘要不可用", "error")
            QMessageBox.warning(
                self,
                "AI 摘要",
                f"摘要不可用：{ex}\n\n如需启用，请配置 config.py 中的 AI 设置。",
            )

    # ---- 文字日记 ----
    def _on_save_note(self) -> None:
        text = self.note_edit.toPlainText().strip()
        if not text:
            return
        if not self.current_date:
            QMessageBox.information(self, "保存", "请先选择日期")
            return
        self.db.add_entry(
            entry_date=self.current_date,
            entry_type="text",
            transcript=text,
            tags=self.note_tags.text().strip() or None,
        )
        self.note_edit.clear()
        self.note_tags.clear()
        self._clear_draft()
        self._refresh_list()
        self._set_status("文字日记已保存", "ok")
        self.entryChanged.emit()
