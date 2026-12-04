"""화면 위에 떠 있는 플로팅 미니 아이콘.

- 항상 위, 프레임 없음, 작업표시줄에 안 잡히는 툴 창
- 드래그로 이동, 클릭(또는 Ctrl+Shift+A)으로 패널 접기/펴기
- 우클릭 메뉴: 모드, 투명도, 설정, 종료
- 작업 중에는 아이콘 둘레에 도는 표시가 생긴다
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .. import paths
from ..config import Config
from ..prompts import MODES
from ..theme import ACCENT, BORDER, CHIP_BG, INK_SOFT, SURFACE
from ..version import APP_NAME

BASE_SIZE = 64


class FloatingIcon(QWidget):
    clicked = Signal()
    settingsRequested = Signal()
    quitRequested = Signal()
    modeSelected = Signal(str)
    opacitySelected = Signal(float)
    positionChanged = Signal(QPoint)

    def __init__(self, config: Config, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{APP_NAME} — 클릭해서 열기 (Ctrl+Shift+A)")

        self._size = int(BASE_SIZE * float(config.prefs.get("ui_scale", 1.0) or 1.0))
        self.resize(self._size, self._size)

        self._pixmap = QPixmap(str(paths.asset("app_icon.png")))
        self._busy = False
        self._hover = 0.0
        self._hover_target = 0.0
        self._angle = 0.0
        self._drag_offset: QPoint | None = None
        self._dragged = False

        self._anim = QTimer(self)
        self._anim.setInterval(33)
        self._anim.timeout.connect(self._tick)

        self._restore_position()

    # --- 위치 ----------------------------------------------------------------
    def _restore_position(self) -> None:
        pos = self.config.prefs.get("pos_icon") or {}
        screen = QApplication.primaryScreen()
        if isinstance(pos, dict) and "x" in pos and "y" in pos:
            self.move(int(pos["x"]), int(pos["y"]))
            if screen is not None and not screen.availableGeometry().contains(self.frameGeometry().topLeft()):
                self._default_position()
            return
        self._default_position()

    def _default_position(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        self.move(area.right() - self._size - 22, area.bottom() - self._size - 96)

    # --- 상태 ----------------------------------------------------------------
    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        if busy and not self._anim.isActive():
            self._anim.start()
        elif not busy:
            self._anim.start()  # hover/사라짐 애니메이션 마무리용
        self.update()

    def apply_scale(self, scale: float) -> None:
        self._size = int(BASE_SIZE * max(0.7, min(2.0, scale)))
        self.resize(self._size, self._size)
        self.update()

    def _tick(self) -> None:
        changed = False
        if abs(self._hover_target - self._hover) > 0.01:
            self._hover += (self._hover_target - self._hover) * 0.25
            changed = True
        else:
            self._hover = self._hover_target
        if self._busy:
            self._angle = (self._angle + 9.0) % 360.0
            changed = True
        if not changed and not self._busy:
            self._anim.stop()
        self.update()

    # --- 그리기 --------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        size = float(self._size)
        pad = size * 0.09
        box = QRectF(pad, pad, size - pad * 2, size - pad * 2)
        grow = 1.0 + 0.05 * self._hover
        if grow != 1.0:
            center = box.center()
            box = QRectF(
                center.x() - box.width() * grow / 2,
                center.y() - box.height() * grow / 2,
                box.width() * grow,
                box.height() * grow,
            )

        # 부드러운 그림자 (검푸른 밤 위에서)
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(5, 0, -1):
            alpha = int(26 + 7 * (5 - i))
            painter.setBrush(QColor(2, 5, 16, alpha))
            painter.drawRoundedRect(box.adjusted(-i, -i + 2, i, i + 2), size * 0.26 + i, size * 0.26 + i)

        # 아이콘
        target = QSize(int(box.width()), int(box.height()))
        if not self._pixmap.isNull():
            painter.drawPixmap(box.toRect(), self._pixmap.scaled(
                target,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))

        # 작업 중 표시: 둘레를 도는 호
        if self._busy:
            ring = box.adjusted(-size * 0.07, -size * 0.07, size * 0.07, size * 0.07)
            pen = QPen(QColor(ACCENT), max(2.0, size * 0.045))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(ring, int(-self._angle * 16), int(110 * 16))

        painter.end()

    # --- 마우스 --------------------------------------------------------------
    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover_target = 1.0
        if not self._anim.isActive():
            self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_target = 0.0
        if not self._anim.isActive():
            self._anim.start()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._dragged = False
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            if (new_pos - self.pos()).manhattanLength() > 3:
                self._dragged = True
            self.move(new_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._dragged:
                self.clicked.emit()
            else:
                self.positionChanged.emit(self.pos())
            self._drag_offset = None
            event.accept()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        menu.setStyleSheet(
            f"QMenu {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:12px; padding:6px; }}"
            f"QMenu::item {{ padding:6px 18px; border-radius:8px; color:{INK_SOFT}; font-size:12px; }}"
            f"QMenu::item:selected {{ background:{CHIP_BG}; color:{ACCENT}; }}"
            f"QMenu::separator {{ height:1px; background:{BORDER}; margin:4px 8px; }}"
        )

        open_action = QAction("패널 열기 / 접기", menu)
        open_action.triggered.connect(self.clicked.emit)
        menu.addAction(open_action)
        menu.addSeparator()

        mode_menu = menu.addMenu("모드")
        group = QActionGroup(mode_menu)
        group.setExclusive(True)
        current = self.config.prefs.get("mode", "game")
        for mode in MODES.values():
            action = QAction(f"{mode.label} — {mode.hint}", mode_menu)
            action.setCheckable(True)
            action.setChecked(mode.id == current)
            action.triggered.connect(lambda _checked=False, mid=mode.id: self.modeSelected.emit(mid))
            group.addAction(action)
            mode_menu.addAction(action)

        opacity_menu = menu.addMenu("투명도")
        for value in (1.0, 0.95, 0.88, 0.75):
            action = QAction(f"{int(value * 100)}%", opacity_menu)
            action.setCheckable(True)
            action.setChecked(abs(float(self.config.prefs.get("opacity", 0.98)) - value) < 0.01)
            action.triggered.connect(lambda _checked=False, v=value: self.opacitySelected.emit(v))
            opacity_menu.addAction(action)

        menu.addSeparator()
        settings_action = QAction("설정", menu)
        settings_action.triggered.connect(self.settingsRequested.emit)
        menu.addAction(settings_action)

        quit_action = QAction("종료", menu)
        quit_action.triggered.connect(self.quitRequested.emit)
        menu.addAction(quit_action)

        menu.exec(event.globalPos())
