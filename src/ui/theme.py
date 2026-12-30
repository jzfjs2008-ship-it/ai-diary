"""亮/暗主题：设计令牌 + 全局 QSS。

设计规则：单一玉青强调色；控件圆角 8px，容器圆角 10px；正文 13px。
"""
from __future__ import annotations

from PySide6.QtCore import QLibraryInfo, QTranslator
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

LIGHT = {
    "bg": "#f3f6f8",
    "surface": "#ffffff",
    "surface2": "#f7f9fb",
    "border": "#e1e7ee",
    "border_strong": "#cfd8e3",
    "text": "#17222e",
    "muted": "#5f6c7b",
    "faint": "#8b96a5",
    "accent": "#0c7c68",
    "accent_hover": "#0a6a59",
    "accent_soft": "#e2f4ef",
    "accent_text": "#0a5f50",
    "accent_border": "#9fd8cb",
    "danger": "#d64545",
    "danger_soft": "#fdecec",
    "record": "#e5484d",
    "record_checked": "#b4232b",
    "dot_idle": "#3d454e",
    "dot_idle_hover": "#2a3138",
    "selection": "#d9f0ea",
    "calendar_other": "#b3bcc8",
}

DARK = {
    "bg": "#10141a",
    "surface": "#171d25",
    "surface2": "#1d242e",
    "border": "#273140",
    "border_strong": "#354152",
    "text": "#e7edf3",
    "muted": "#9aa7b6",
    "faint": "#6c7888",
    "accent": "#128a74",
    "accent_hover": "#16a088",
    "accent_soft": "#12332c",
    "accent_text": "#7fe0c8",
    "accent_border": "#1f5e51",
    "danger": "#f07178",
    "danger_soft": "#3a1d21",
    "record": "#e5484d",
    "record_checked": "#9e1f27",
    "dot_idle": "#5b6675",
    "dot_idle_hover": "#6e7a8a",
    "selection": "#173c34",
    "calendar_other": "#4b5666",
}


def tokens(dark: bool = False) -> dict:
    return DARK if dark else LIGHT


def build_qss(t: dict) -> str:
    return f"""
* {{
    font-size: 13px;
}}
QMainWindow, QDialog, QWidget#page {{ background: {t["bg"]}; color: {t["text"]}; }}
QWidget#pageCompact {{ background: transparent; color: {t["text"]}; }}
QWidget {{ color: {t["text"]}; }}
QLabel {{ background: transparent; }}
QLabel#appTitle {{ font-size: 16px; font-weight: 700; }}
QLabel#pageTitle {{ font-size: 22px; font-weight: 700; }}
QLabel#sectionTitle {{ font-size: 13px; font-weight: 700; color: {t["muted"]}; }}
QLabel#muted {{ color: {t["muted"]}; }}
QLabel#faint {{ color: {t["faint"]}; font-size: 12px; }}
QLabel#statLabel {{ color: {t["muted"]}; font-size: 12px; }}
QLabel#draftHint {{ color: {t["accent_text"]}; font-size: 12px; }}
QLabel#statusDot {{ color: {t["faint"]}; font-size: 11px; }}
QLabel#statusDot[state="recording"] {{ color: {t["record"]}; }}
QLabel#statusDot[state="busy"] {{ color: {t["accent_text"]}; }}
QLabel#statusDot[state="ok"] {{ color: {t["accent_text"]}; }}
QLabel#statusDot[state="error"] {{ color: {t["danger"]}; }}
QLabel#emptyTitle {{ font-size: 15px; font-weight: 600; color: {t["text"]}; }}
QLabel#emptyBody {{ color: {t["muted"]}; }}

QWidget#topBar {{ background: {t["surface"]}; border-bottom: 1px solid {t["border"]}; }}
QWidget#panel, QWidget#card {{
    background: {t["surface"]};
    border: 1px solid {t["border"]};
    border-radius: 10px;
}}
QWidget#recCard {{ background: {t["surface2"]}; border: 1px solid {t["border"]}; border-radius: 10px; }}
QWidget#compactBar {{
    background: {t["surface"]};
    border: 1px solid {t["border"]};
    border-radius: 22px;
}}
QWidget#compactBar[recording="true"] {{ border-color: {t["record"]}; }}
QWidget#entryCard {{ background: transparent; }}

QPushButton {{
    padding: 6px 14px;
    min-height: 20px;
    border-radius: 8px;
    border: 1px solid {t["border_strong"]};
    background: {t["surface"]};
    color: {t["text"]};
}}
QPushButton:hover {{ background: {t["surface2"]}; border-color: {t["accent_border"]}; }}
QPushButton:pressed {{ background: {t["accent_soft"]}; }}
QPushButton:disabled {{ color: {t["faint"]}; border-color: {t["border"]}; background: {t["surface2"]}; }}
QPushButton:focus {{ border-color: {t["accent"]}; }}
QPushButton#primaryBtn {{
    background: {t["accent"]}; border: 1px solid {t["accent"]}; color: #ffffff; font-weight: 600;
}}
QPushButton#primaryBtn:hover {{ background: {t["accent_hover"]}; border-color: {t["accent_hover"]}; }}
QPushButton#primaryBtn:disabled {{ background: {t["border_strong"]}; border-color: {t["border_strong"]}; color: {t["surface"]}; }}
QPushButton#ghostBtn {{ background: transparent; border: 1px solid transparent; color: {t["muted"]}; }}
QPushButton#ghostBtn:hover {{ background: {t["surface2"]}; color: {t["text"]}; border-color: {t["border"]}; }}
QPushButton#dotRecBtn {{
    background: {t["dot_idle"]};
    border: none;
    border-radius: 11px;
    min-width: 22px; max-width: 22px;
    min-height: 22px; max-height: 22px;
    padding: 0;
    color: #ffffff;
    font-size: 9px;
    font-weight: 700;
}}
QPushButton#dotRecBtn:hover {{ background: {t["dot_idle_hover"]}; }}
QPushButton#dotRecBtn:checked {{ background: {t["record"]}; }}
QPushButton#dotRecBtn:disabled {{ background: {t["border_strong"]}; }}
QPushButton#iconBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 13px;
    color: {t["muted"]};
    padding: 0;
    min-width: 0;
    font-size: 13px;
}}
QPushButton#iconBtn:hover {{ background: {t["surface2"]}; color: {t["text"]}; border-color: {t["border"]}; }}
QLabel#compactStatus {{ color: {t["muted"]}; font-size: 12px; }}
QPushButton#recordBtn {{
    background: {t["record"]}; border: 1px solid {t["record"]}; color: #ffffff; font-weight: 700;
    padding: 8px 18px;
}}
QPushButton#recordBtn:hover {{ background: {t["record_checked"]}; border-color: {t["record_checked"]}; }}
QPushButton#recordBtn:checked {{ background: {t["record_checked"]}; border: 1px solid {t["record_checked"]}; }}
QPushButton#recordBtn:disabled {{ background: {t["border_strong"]}; border-color: {t["border_strong"]}; color: {t["surface"]}; }}
QPushButton#dangerBtn {{ color: {t["danger"]}; }}
QPushButton#dangerBtn:hover {{ background: {t["danger_soft"]}; border-color: {t["danger"]}; }}

QLineEdit, QTextEdit, QComboBox {{
    background: {t["surface"]};
    border: 1px solid {t["border_strong"]};
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: {t["accent"]};
    selection-color: #ffffff;
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{ border: 1px solid {t["accent"]}; }}
QLineEdit:disabled, QTextEdit:disabled {{ background: {t["surface2"]}; color: {t["faint"]}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {t["surface"]};
    border: 1px solid {t["border_strong"]};
    selection-background-color: {t["accent_soft"]};
    selection-color: {t["text"]};
    outline: none;
}}
QCheckBox {{ spacing: 8px; background: transparent; }}

QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{
    margin: 2px 0;
    padding: 0;
    border-radius: 10px;
    border: 1px solid transparent;
    background: {t["surface2"]};
}}
QListWidget::item:hover {{ border-color: {t["border_strong"]}; }}
QListWidget::item:selected {{ background: {t["selection"]}; border: 1px solid {t["accent_border"]}; }}

QCalendarWidget {{ background: {t["surface"]}; border: none; }}
QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: transparent; padding: 6px 4px; }}
QCalendarWidget QToolButton {{
    color: {t["text"]}; background: transparent; border: none; border-radius: 8px; padding: 4px 8px; font-weight: 600;
}}
QCalendarWidget QToolButton:hover {{ background: {t["surface2"]}; }}
QCalendarWidget QAbstractItemView {{
    background: {t["surface"]};
    alternate-background-color: {t["surface"]};
    selection-background-color: {t["accent"]};
    selection-color: #ffffff;
    outline: none;
    color: {t["text"]};
}}
QCalendarWidget QAbstractItemView:disabled {{ color: {t["calendar_other"]}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t["border_strong"]}; border-radius: 4px; min-height: 28px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QSplitter::handle {{ background: transparent; }}

QToolTip {{
    background: {t["text"]}; color: {t["bg"]}; border: none; padding: 4px 8px; border-radius: 6px;
}}
"""


def _install_zh_translator(app: QApplication) -> None:
    """加载 Qt 自带中文翻译，让标准按钮（保存/取消、是/否）显示中文。"""
    if getattr(app, "_zh_translator", None) is not None:
        return
    translator = QTranslator(app)
    if translator.load("qtbase_zh_CN", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)
        app._zh_translator = translator


def apply_theme(app: QApplication, dark: bool = False) -> None:
    _install_zh_translator(app)
    font = QFont()
    font.setFamilies(["Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", "Segoe UI"])
    font.setPixelSize(13)
    app.setFont(font)
    app.setStyleSheet(build_qss(tokens(dark)))


def repolish(widget) -> None:  # noqa: ANN001
    """动态属性变化后刷新样式。"""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()
