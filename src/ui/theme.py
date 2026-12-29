"""亮/暗主题 QSS。"""
from __future__ import annotations

from PySide6.QtWidgets import QApplication

LIGHT_QSS = """
QMainWindow, QWidget { background: #f7f8fa; color: #1f2329; }
QCalendarWidget QWidget { alternate-background-color: #eef1f5; }
QPushButton { padding: 6px 14px; border-radius: 6px; border: 1px solid #d0d5dd; background: #ffffff; }
QPushButton:hover { background: #eef1f5; }
QPushButton#recordBtn { background: #e5484d; color: #fff; border: none; font-weight: bold; }
QPushButton#recordBtn:checked { background: #8e1616; }
QListWidget, QTextEdit, QLineEdit { border: 1px solid #d0d5dd; border-radius: 6px; background: #ffffff; }
QLabel#statLabel { color: #667085; }
"""

DARK_QSS = """
QMainWindow, QWidget { background: #1b1f27; color: #e6e8ec; }
QCalendarWidget QWidget { alternate-background-color: #242a35; }
QPushButton { padding: 6px 14px; border-radius: 6px; border: 1px solid #3a4250; background: #242a35; color: #e6e8ec; }
QPushButton:hover { background: #2e3644; }
QPushButton#recordBtn { background: #e5484d; color: #fff; border: none; font-weight: bold; }
QPushButton#recordBtn:checked { background: #8e1616; }
QListWidget, QTextEdit, QLineEdit { border: 1px solid #3a4250; border-radius: 6px; background: #242a35; color: #e6e8ec; }
QLabel#statLabel { color: #98a2b3; }
"""


def apply_theme(app: QApplication, dark: bool = False) -> None:
    app.setStyleSheet(DARK_QSS if dark else LIGHT_QSS)
