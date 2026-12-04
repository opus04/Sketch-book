"""단일 실행 잠금: 두 번째 실행은 새 창을 만들지 않고 기존 창을 띄운다."""

from __future__ import annotations

import importlib.util
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

HAS_QT = importlib.util.find_spec("PySide6") is not None
_APP = None


def _app():
    global _APP
    from PySide6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def test_second_instance_activates_first_and_quits() -> None:
    if not HAS_QT:
        return
    app = _app()
    try:
        from sketchbook.single_instance import SingleInstance
    except Exception:  # QtNetwork 가 없는 환경
        return

    key = f"sketchbook-test-{os.getpid()}"
    activated: list[str] = []
    first = SingleInstance(key, activate=lambda: activated.append("show"))
    assert first.acquire() is True

    second = SingleInstance(key)
    assert second.acquire() is False

    deadline = time.monotonic() + 3.0
    while not activated and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    first.close()
    assert activated, "기존 인스턴스가 활성화 신호를 받지 못했습니다"


def test_lock_is_released_after_close() -> None:
    if not HAS_QT:
        return
    _app()
    try:
        from sketchbook.single_instance import SingleInstance
    except Exception:
        return

    key = f"sketchbook-test-close-{os.getpid()}"
    first = SingleInstance(key)
    assert first.acquire() is True
    first.close()

    again = SingleInstance(key)
    assert again.acquire() is True
    again.close()
