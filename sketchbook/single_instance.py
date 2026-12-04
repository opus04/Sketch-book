"""한 번만 실행되게 하는 잠금.

바탕화면 아이콘을 여러 번 눌러도 로봇 아이콘이 여러 개 생기지 않도록,
이미 떠 있는 앱이 있으면 새로 뜨지 않고 기존 창을 보여 준다.
(QLocalServer 는 윈도우에서 named pipe 로 동작한다.)
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstance:
    """앱 인스턴스 하나만 살아 있게 한다."""

    def __init__(self, key: str = "Sketchbook.SingleInstance.v1", activate: Callable[[], None] | None = None) -> None:
        self.key = key
        self.activate = activate
        self.server: QLocalServer | None = None

    def acquire(self) -> bool:
        """True 면 이 프로세스가 주인이 되었다는 뜻. False 면 이미 떠 있음."""
        probe = QLocalSocket()
        probe.connectToServer(self.key)
        if probe.waitForConnected(250):
            # 이미 떠 있는 앱에 "창 보여 줘" 신호만 보내고 종료한다
            probe.write(b"show")
            probe.flush()
            probe.waitForBytesWritten(250)
            probe.disconnectFromServer()
            return False

        QLocalServer.removeServer(self.key)  # 이전에 비정상 종료했을 수 있다
        self.server = QLocalServer()
        if not self.server.listen(self.key):  # 잠금을 못 잡아도 앱은 뜨게 둔다
            self.server = None
            return True
        self.server.newConnection.connect(self._on_new_connection)
        return True

    def _on_new_connection(self) -> None:
        if self.server is None:
            return
        while self.server.hasPendingConnections():
            connection = self.server.nextPendingConnection()
            if connection is None:
                continue
            connection.waitForReadyRead(120)
            connection.close()
        if self.activate is not None:
            try:
                self.activate()
            except Exception:  # 창을 못 띄워도 앱이 죽지 않게
                pass

    def close(self) -> None:
        if self.server is not None:
            self.server.close()
            self.server = None
