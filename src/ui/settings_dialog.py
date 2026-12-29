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
        self.setMinimumWidth(440)
        form = QFormLayout()

        # 转录模型
        self.model_combo = QComboBox()
        self.model_combo.addItems(MODEL_CHOICES)
        self.model_combo.setCurrentText(settings.get("whisper_model", "small"))
        form.addRow("转录模型", self.model_combo)

        # 转录语言
        self.lang_combo = QComboBox()
        for label, _v in LANG_CHOICES:
            self.lang_combo.addItem(label)
        lang = settings.get("whisper_language")
        self.lang_combo.setCurrentIndex(next((i for i, (_l, v) in enumerate(LANG_CHOICES) if v == lang), 0))
        form.addRow("转录语言", self.lang_combo)

        # 录音保留
        self.retention_combo = QComboBox()
        for label, _v in RETENTION_CHOICES:
            self.retention_combo.addItem(label)
        ret = settings.get("recording_retention_days")
        self.retention_combo.setCurrentIndex(next((i for i, (_l, v) in enumerate(RETENTION_CHOICES) if v == ret), 0))
        form.addRow("录音保留", self.retention_combo)

        # AI 摘要
        self.ai_check = QCheckBox("启用 AI 摘要")
        self.ai_check.setChecked(bool(settings.get("ai_summary_enabled")))
        form.addRow("", self.ai_check)
        self.ollama_url = QLineEdit(settings.get("ollama_base_url") or "")
        self.ollama_model = QLineEdit(settings.get("ollama_model") or "")
        form.addRow("Ollama 地址", self.ollama_url)
        form.addRow("Ollama 模型", self.ollama_model)
        self.openai_url = QLineEdit(settings.get("openai_base_url") or "")
        self.openai_key = QLineEdit(settings.get("openai_api_key") or "")
        self.openai_model = QLineEdit(settings.get("openai_model") or "")
        form.addRow("OpenAI 地址", self.openai_url)
        form.addRow("OpenAI 密钥", self.openai_key)
        form.addRow("OpenAI 模型", self.openai_model)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        hint = QLabel("转录模型变更后需重新加载；AI 摘要默认关闭，仅在启用后联网。")
        hint.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(buttons)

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
