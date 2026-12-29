"""AI 日记入口（单实例）。"""
from __future__ import annotations

import sys

from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow
from .ui.theme import apply_theme

# 单实例标识：Windows 上对应一条命名管道，Linux/macOS 对应一个 socket 文件
_SINGLETON_KEY = "voice-notepad-single-instance-v1"


def _activate_existing() -> bool:
    """尝试连接已有实例并请它激活窗口。返回 True 表示已有实例存在。"""
    sock = QLocalSocket()
    sock.connectToServer(_SINGLETON_KEY)
    if sock.waitForConnected(200):
        sock.write(b"activate")
        sock.flush()
        sock.waitForBytesWritten(200)
        sock.disconnectFromServer()
        return True
    return False


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("AI 日记")

    # 单实例：若已有实例在运行，激活它并退出，避免重复初始化数据库/模型
    if _activate_existing():
        return 0

    window = MainWindow()

    # 本进程成为主实例：监听后续启动请求，收到即把窗口带到前台
    QLocalServer.removeServer(_SINGLETON_KEY)
    server = QLocalServer()
    if server.listen(_SINGLETON_KEY):

        def _on_new_connection() -> None:
            conn = server.nextPendingConnection()
            if conn:
                conn.readyRead.connect(
                    lambda: (
                        window.showNormal(),
                        window.raise_(),
                        window.activateWindow(),
                        conn.disconnectFromServer(),
                    )
                )

        server.newConnection.connect(_on_new_connection)

    apply_theme(app, dark=window.dark)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
