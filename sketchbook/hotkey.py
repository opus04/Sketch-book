"""윈도우 전역 단축키 (Ctrl+Shift+A 등).

``RegisterHotKey`` 는 그 단축키를 OS 차원에서 잡아 주므로, 게임이 포커스를
가지고 있어도 동작한다. 별도 스레드에서 메시지 루프를 돌리고 시그널로 알린다.
윈도우가 아니면 조용히 비활성 상태로 남는다(개발·테스트용).
"""

from __future__ import annotations

import os
import sys

try:  # Qt 없이도 파싱 함수는 쓸 수 있게
    from PySide6.QtCore import QThread, Signal
except ImportError:  # pragma: no cover - Qt 미설치 환경
    class Signal:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs) -> None:
            self._slots: list = []

        def connect(self, slot) -> None:
            self._slots.append(slot)

        def emit(self, *args, **kwargs) -> None:
            for slot in self._slots:
                slot(*args, **kwargs)

    class QThread:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs) -> None:
            pass

        def start(self) -> None:
            raise RuntimeError("Qt(PySide6)가 설치되어 있지 않습니다.")

        def wait(self, *args) -> bool:
            return True

        def isRunning(self) -> bool:  # noqa: N802 - Qt 시그니처
            return False

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
WM_HOTKEY = 0x0312

_MODIFIERS = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "meta": MOD_WIN,
}

_KEYS = {
    "space": 0x20,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "esc": 0x1B,
    "escape": 0x1B,
    "backspace": 0x08,
    "insert": 0x2D,
    "delete": 0x2E,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pagedown": 0x22,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
}


def parse_hotkey(spec: str) -> tuple[int, int]:
    """'ctrl+shift+a' → (modifiers, virtual-key). 잘못되면 ValueError."""
    tokens = [t.strip().lower() for t in (spec or "").split("+") if t.strip()]
    if not tokens:
        raise ValueError("단축키가 비어 있습니다.")
    mods = 0
    key_token = None
    for token in tokens:
        if token in _MODIFIERS:
            mods |= _MODIFIERS[token]
        else:
            key_token = token
    if key_token is None:
        raise ValueError("단축키에 키가 없습니다. 예: ctrl+shift+a")
    if key_token in _KEYS:
        vk = _KEYS[key_token]
    elif len(key_token) == 1 and key_token.isalnum():
        vk = ord(key_token.upper())
    elif key_token.startswith("f") and key_token[1:].isdigit() and 1 <= int(key_token[1:]) <= 24:
        vk = 0x6F + int(key_token[1:])
    else:
        raise ValueError(f"지원하지 않는 키: {key_token}")
    return mods, vk


def hotkey_label(spec: str) -> str:
    """'ctrl+shift+a' → 'Ctrl+Shift+A' (표시용)."""
    parts = [p.strip() for p in (spec or "").split("+") if p.strip()]
    pretty = []
    for part in parts:
        low = part.lower()
        if low in ("ctrl", "control"):
            pretty.append("Ctrl")
        elif low == "alt":
            pretty.append("Alt")
        elif low == "shift":
            pretty.append("Shift")
        elif low in ("win", "meta"):
            pretty.append("Win")
        elif len(part) == 1:
            pretty.append(part.upper())
        else:
            pretty.append(part.capitalize())
    return "+".join(pretty)


class GlobalHotkey(QThread):
    """전역 단축키 감시 스레드."""

    activated = Signal()
    failed = Signal(str)
    registered = Signal(int, int)

    HOTKEY_ID = 0xB00B

    def __init__(self, spec: str = "ctrl+shift+a", parent=None) -> None:
        super().__init__(parent)
        self.spec = spec
        self._running = True
        self._thread_id = 0
        self._ok = False

    @property
    def supported(self) -> bool:
        return sys.platform.startswith("win") and os.name == "nt"

    def run(self) -> None:  # pragma: no cover - OS 의존
        if not self.supported:
            self.failed.emit("전역 단축키는 윈도우에서만 동작합니다. 아이콘을 눌러 주세요.")
            return
        try:
            import ctypes
            from ctypes import wintypes

            mods, vk = parse_hotkey(self.spec)
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            self._thread_id = int(kernel32.GetCurrentThreadId())

            if not user32.RegisterHotKey(None, self.HOTKEY_ID, mods, vk):
                self.failed.emit(f"{hotkey_label(self.spec)} 단축키를 다른 프로그램이 쓰고 있습니다.")
                return
            self._ok = True
            self.registered.emit(mods, vk)

            msg = wintypes.MSG()
            while self._running:
                ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if ret == 0 or ret == -1:
                    break
                if msg.message == WM_HOTKEY:
                    self.activated.emit()
            user32.UnregisterHotKey(None, self.HOTKEY_ID)
            self._ok = False
        except Exception as exc:  # pragma: no cover
            self.failed.emit(f"단축키 등록 실패: {exc}")

    def stop(self) -> None:  # pragma: no cover - OS 의존
        self._running = False
        if self.supported and self._thread_id:
            try:
                import ctypes

                ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)  # WM_QUIT
            except Exception:
                pass
        self.wait(1500)
