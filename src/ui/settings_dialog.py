"""设置对话框：可视化配置转录模型、语言、录音保留、AI。"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

MODEL_CHOICES = ["tiny", "base", "small", "medium", "large-v3"]
LANG_CHOICES = [("自动检测", None), ("中文", "zh"), ("英语", "en"), ("日语", "ja")]
RETENTION_CHOICES = [
    ("永久保留", None),
    ("1 天", 1),
    ("3 天", 3),
    ("1 周", 7),
    ("1 月", 30),
]


class SettingsDialog(QDialog):
    def __init__(self, settings: dict, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        title = QLabel("设置")
        title.setObjectName("pageTitle")
        subtitle = QLabel("所有设置保存在本机 data/settings.json。")
        subtitle.setObjectName("faint")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # ---- 转录 ----
        layout.addWidget(self._section("转录"))
        form = QFormLayout()
        form.setSpacing(8)
        self.model_combo = QComboBox()
        self.model_combo.addItems(MODEL_CHOICES)
        self.model_combo.setCurrentText(settings.get("whisper_model", "small"))
        form.addRow("转录模型", self.model_combo)

        self.lang_combo = QComboBox()
        for label, _v in LANG_CHOICES:
            self.lang_combo.addItem(label)
        lang = settings.get("whisper_language")
        self.lang_combo.setCurrentIndex(next((i for i, (_l, v) in enumerate(LANG_CHOICES) if v == lang), 0))
        form.addRow("转录语言", self.lang_combo)

        self.retention_combo = QComboBox()
        for label, _v in RETENTION_CHOICES:
            self.retention_combo.addItem(label)
        ret = settings.get("recording_retention_days")
        self.retention_combo.setCurrentIndex(next((i for i, (_l, v) in enumerate(RETENTION_CHOICES) if v == ret), 0))
        form.addRow("录音保留", self.retention_combo)
        layout.addLayout(form)

        # ---- AI 摘要 ----
        layout.addWidget(self._section("AI 摘要（可选）"))
        self.ai_check = QCheckBox("启用 AI 摘要")
        self.ai_check.setChecked(bool(settings.get("ai_summary_enabled")))
        layout.addWidget(self.ai_check)
        hint = QLabel("默认关闭，仅在启用并配置后才会联网；优先使用 OpenAI 兼容接口，否则走本地 Ollama。")
        hint.setObjectName("faint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        ai_form = QFormLayout()
        ai_form.setSpacing(8)
        self.ollama_url = QLineEdit(settings.get("ollama_base_url") or "")
        self.ollama_model = QLineEdit(settings.get("ollama_model") or "")
        ai_form.addRow("Ollama 地址", self.ollama_url)
        ai_form.addRow("Ollama 模型", self.ollama_model)
        self.openai_url = QLineEdit(settings.get("openai_base_url") or "")
        self.openai_key = QLineEdit(settings.get("openai_api_key") or "")
        self.openai_key.setEchoMode(QLineEdit.Password)
        self.openai_key.setPlaceholderText("sk-…")
        self.openai_model = QLineEdit(settings.get("openai_model") or "")
        ai_form.addRow("OpenAI 地址", self.openai_url)
        ai_form.addRow("OpenAI 密钥", self.openai_key)
        ai_form.addRow("OpenAI 模型", self.openai_model)
        layout.addLayout(ai_form)

        note = QLabel("转录模型变更后需重新加载；AI 摘要默认关闭，仅在启用后联网。")
        note.setObjectName("faint")
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        save_btn = buttons.button(QDialogButtonBox.Save)
        if save_btn is not None:
            save_btn.setObjectName("primaryBtn")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _section(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("sectionTitle")
        return label

    def values(self) -> dict:
        return {
            "whisper_model": self.model_combo.currentText(),
            "whisper_language": LANG_CHOICES[self.lang_combo.currentIndex()][1],
            "recording_retention_days": RETENTION_CHOICES[self.retention_combo.currentIndex()][1],
            "ai_summary_enabled": self.ai_check.isChecked(),
            "ollama_base_url": self.ollama_url.text().strip(),
            "ollama_model": self.ollama_model.text().strip(),
            "openai_base_url": self.openai_url.text().strip(),
            "openai_api_key": self.openai_key.text().strip(),
            "openai_model": self.openai_model.text().strip(),
        }
