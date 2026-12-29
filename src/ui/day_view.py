"""当日面板：录音、转写、回放、编辑、删除、文字笔记。"""
from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QThread, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..db import Database
from ..transcriber import Transcriber

if TYPE_CHECKING:  # 仅类型检查时导入，避免启动即加载 sounddevice
    from ..recorder import Recorder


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
    """编辑一条记录的转录文字与标签。"""

    def __init__(self, transcript: str, tags: str, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setWindowTitle("编辑记录")
        self.setMinimumSize(420, 320)
        layout = QVBoxLayout(self)
        self.text_edit = QTextEdit()
        self.text_edit.setPlainText(transcript or "")
        self.tag_edit = QLineEdit(tags or "")
        self.tag_edit.setPlaceholderText("标签，逗号分隔（如 工作,想法）")
        layout.addWidget(QLabel("内容："))
        layout.addWidget(self.text_edit)
        layout.addWidget(QLabel("标签："))
        layout.addWidget(self.tag_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, str]:
        return self.text_edit.toPlainText().strip(), self.tag_edit.text().strip()


class DayView(QWidget):
    """右侧当日面板。信号通知外部刷新月历与统计。"""

    entryChanged = Signal()  # 当日记录有增删改
    dateChanged = Signal(str)  # 当前显示的日期变化

    def __init__(self, db: Database, transcriber: Transcriber, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.db = db
        self.transcriber = transcriber
        self.recorder: Recorder | None = None
        self.current_date = ""
        self.compact = False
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
        self.note_edit.textChanged.connect(self._on_note_changed)

    # ---- UI 构建 ----
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # 顶部：日期 + 今天
        top = QHBoxLayout()
        self.date_label = QLabel("未选择日期")
        self.date_label.setStyleSheet("font-size: 18px; font-weight: bold;")
        self.today_btn = QPushButton("今天")
        self.today_btn.clicked.connect(lambda: self.set_date(self._today()))
        self.compact_btn = QPushButton("⇕ 紧凑")
        self.compact_btn.setCheckable(True)
        self.compact_btn.setToolTip("折叠成单行，保留录音和提示")
        self.compact_btn.clicked.connect(self._toggle_compact)
        top.addWidget(self.date_label)
        top.addStretch()
        top.addWidget(self.today_btn)
        top.addWidget(self.compact_btn)
        layout.addLayout(top)

        # 录音区
        rec_row = QHBoxLayout()
        self.record_btn = QPushButton("● 开始录音")
        self.record_btn.setObjectName("recordBtn")
        self.record_btn.setCheckable(True)
        self.record_btn.toggled.connect(self._on_record_toggled)
        self.rec_status = QLabel("点击录音，说话后停止")
        rec_row.addWidget(self.record_btn)
        rec_row.addWidget(self.rec_status, 1)
        layout.addLayout(rec_row)

        # 记录列表
        self.list_label = QLabel("当日记录：")
        layout.addWidget(self.list_label)
        self.entry_list = QListWidget()
        self.entry_list.itemDoubleClicked.connect(self._on_edit)
        layout.addWidget(self.entry_list, 1)

        # 记录操作按钮
        ops = QHBoxLayout()
        self.play_btn = QPushButton("播放")
        self.edit_btn = QPushButton("编辑")
        self.del_btn = QPushButton("删除")
        self.summary_btn = QPushButton("AI 摘要")
        self.play_btn.clicked.connect(self._on_play)
        self.edit_btn.clicked.connect(self._on_edit)
        self.del_btn.clicked.connect(self._on_delete)
        self.summary_btn.clicked.connect(self._on_summary)
        for b in (self.play_btn, self.edit_btn, self.del_btn, self.summary_btn):
            ops.addWidget(b)
        ops.addStretch()
        layout.addLayout(ops)

        # 文字笔记区
        self.note_label = QLabel("直接写文字笔记（可选）：")
        layout.addWidget(self.note_label)
        note_row = QHBoxLayout()
        self.note_tags = QLineEdit()
        self.note_tags.setPlaceholderText("标签（可选）")
        self.save_note_btn = QPushButton("保存文字笔记")
        self.save_note_btn.clicked.connect(self._on_save_note)
        note_row.addWidget(self.note_tags, 1)
        note_row.addWidget(self.save_note_btn)
        layout.addLayout(note_row)
        self.note_edit = QTextEdit()
        self.note_edit.setFixedHeight(90)
        layout.addWidget(self.note_edit)

        # 紧凑模式时隐藏的控件
        self._compact_hidden = [
            self.list_label, self.entry_list, self.play_btn, self.edit_btn,
            self.del_btn, self.summary_btn, self.note_label, self.note_tags,
            self.save_note_btn, self.note_edit,
        ]

    def _toggle_compact(self) -> None:
        self.compact = not self.compact
        for w in self._compact_hidden:
            w.setVisible(not self.compact)
        self.compact_btn.setText("⇕ 展开" if self.compact else "⇕ 紧凑")
        self.compact_btn.setToolTip(
            "展开完整界面" if self.compact else "折叠成单行，保留录音和提示"
        )

    # ---- 日期 ----
    @staticmethod
    def _today() -> str:
        import datetime

        return datetime.date.today().isoformat()

    def set_date(self, date_str: str) -> None:
        self._save_draft()  # 先保存旧日期的草稿
        self.current_date = date_str
        self.date_label.setText(date_str)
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
                self.record_btn.setChecked(False)
                self.rec_status.setText("正在转写上一条，请稍候")
                return
            if not self.current_date:
                self.record_btn.setChecked(False)
                return
            self.record_btn.setText("■ 停止并转录")
            self.rec_status.setText("正在录音…")
            self._get_recorder().start()
            self._rec_started = time.monotonic()
            self._timer.start(200)
        else:
            self._timer.stop()
            if not self.transcriber.is_loaded:
                self.rec_status.setText("首次加载模型并转写…（需下载，请稍候）")
            else:
                self.rec_status.setText("正在转写…")
            self.record_btn.setEnabled(False)
            result = self._get_recorder().stop(self._temp_wav())
            if result is None:
                self._reset_record_btn()
                self.rec_status.setText("未录到声音，已取消")
                return
            wav_path, duration = result
            self._start_transcribe(wav_path, duration)

    def _temp_wav(self) -> Path:
        return config.RECORDINGS_DIR / f"{self.current_date}_{int(time.time())}.wav"

    def _update_rec_ui(self) -> None:
        elapsed = time.monotonic() - self._rec_started
        self.rec_status.setText(f"正在录音… {elapsed:.1f}s")
        if self._get_recorder().auto_stop():
            self.rec_status.setText("检测到静音，自动停止…")
            self.record_btn.setChecked(False)

    def _reset_record_btn(self) -> None:
        self.record_btn.setEnabled(True)
        self.record_btn.setChecked(False)
        self.record_btn.setText("● 开始录音")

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
            self.rec_status.setText("转写完成但保存失败")
            QMessageBox.warning(self, "保存失败", str(e))
            return
        self._reset_record_btn()
        self.rec_status.setText(f"已保存（{duration:.1f}s）")
        self._refresh_list()
        self.entryChanged.emit()

    def _on_transcribe_failed(self, msg: str) -> None:
        self._reset_record_btn()
        self.rec_status.setText("转写失败")
        QMessageBox.warning(self, "转写失败", msg)

    # ---- 列表 ----
    def _refresh_list(self) -> None:
        self.entry_list.clear()
        if not self.current_date:
            return
        for e in self.db.get_entries(self.current_date):
            icon = "🎤" if e["entry_type"] == "voice" else "📝"
            text = (e["transcript"] or "").replace("\n", " ") or "(空)"
            tag = f"  [{e['tags']}]" if e["tags"] else ""
            item = QListWidgetItem(f"{icon} {text[:60]}{tag}")
            item.setData(1, e["id"])  # 记录 id 存 UserRole+1
            self.entry_list.addItem(item)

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
        elif path.exists():
            try:
                path.unlink()
            except OSError:
                pass

    def _load_draft(self, date_str: str) -> None:
        path = self._draft_path(date_str)
        if path.exists():
            self.note_edit.setPlainText(path.read_text(encoding="utf-8"))

    def _clear_draft(self) -> None:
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
        try:
            from .. import ai_summary

            summary = ai_summary.summarize(e["transcript"])
            self.db.update_entry(e["id"], summary=summary)
            QMessageBox.information(self, "AI 摘要", summary)
        except Exception as ex:  # noqa: BLE001
            QMessageBox.warning(
                self,
                "AI 摘要",
                f"摘要不可用：{ex}\n\n如需启用，请配置 config.py 中的 AI 设置。",
            )

    # ---- 文字笔记 ----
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
        self.entryChanged.emit()
