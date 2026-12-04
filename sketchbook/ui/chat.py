"""채팅 영역: 크림 배경 + (작업 중일 때) 로봇 공장 애니메이션 + 말풍선 목록.

공장 애니메이션은 말풍선 뒤에 깔리는 별도 자식 위젯(``FactoryBackdrop``)이라
z 순서상 항상 말풍선 아래에 있다(가독성 보장).
"""

from __future__ import annotations

import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..crosscheck import AnalysisResult
from ..theme import panel_gradient
from ..version import APP_NAME
from .bubbles import BUBBLE_QSS, Bubble, SystemNote, TypingBubble, badge, chip_button
from .factory import FactoryScene, normalize_mode, stage_mode

FPS_INTERVAL_MS = 33  # ~30fps


class FactoryBackdrop(QWidget):
    """말풍선 뒤에서 도는 로봇 공장(반투명, 클릭 통과)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.scene = FactoryScene()
        self.intensity = 0.0

    def set_mode(self, mode_id: str | None) -> str:
        return self.scene.set_mode(mode_id)

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.intensity <= 0.01:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect())
        painter.setOpacity(0.92 * self.intensity)
        self.scene.paint(painter, rect)
        painter.setOpacity(1.0)
        # 검푸른 안개로 한 번 더 눌러 글자 대비를 지킨다
        painter.fillRect(rect, QColor(9, 14, 30, int(58 * self.intensity)))
        painter.end()


class ChatArea(QWidget):
    """말풍선이 쌓이는 스크롤 영역."""

    actionRequested = Signal(str, object)
    settingsRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet(BUBBLE_QSS)

        self._busy = False
        self._last_tick = time.monotonic()
        self._bubbles: list[Bubble] = []
        self._typing: TypingBubble | None = None
        self._panel_mode = "game"

        self._backdrop = FactoryBackdrop(self)

        self._timer = QTimer(self)
        self._timer.setInterval(FPS_INTERVAL_MS)
        self._timer.timeout.connect(self._tick)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        self.scroll.viewport().setAutoFillBackground(False)

        self._content = QWidget()
        self._content.setStyleSheet("background: transparent;")
        self._vbox = QVBoxLayout(self._content)
        self._vbox.setContentsMargins(14, 12, 14, 10)
        self._vbox.setSpacing(9)
        self._vbox.addStretch(1)
        self.scroll.setWidget(self._content)
        self.scroll.raise_()

    # --- 배경 ----------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        rect = QRectF(self.rect())
        painter.fillRect(rect, panel_gradient(rect))
        painter.end()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._backdrop.setGeometry(self.rect())
        self.scroll.setGeometry(self.rect())
        self.scroll.raise_()
        for bubble in self._bubbles:
            bubble.set_content_width(self._bubble_width(bubble.role))
            bubble.sync_height()
        if self._typing is not None:
            self._typing.set_content_width(self._bubble_width("ai"))
            self._typing.sync_height()
        self._fit_content()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        if not self._timer.isActive():
            self._last_tick = time.monotonic()
            self._timer.start()

    def set_factory_mode(self, mode_id: str | None) -> str:
        """공장 로봇들이 할 일(게임/과제/질문/검증)."""
        self._panel_mode = normalize_mode(mode_id)
        return self._backdrop.set_mode(self._panel_mode)

    def set_factory_stage(self, stage_key: str | None) -> str:
        """분석 진행 단계에 맞춰 동작을 바꾼다(검토·합성 → 협업/합체)."""
        override = stage_mode(stage_key)
        return self._backdrop.set_mode(override or self._panel_mode)

    @property
    def factory_mode(self) -> str:
        return self._backdrop.scene.mode

    @property
    def busy(self) -> bool:
        return self._busy

    def _tick(self, dt: float | None = None) -> None:
        now = time.monotonic()
        if dt is None:
            dt = min(0.2, now - self._last_tick)
        self._last_tick = now
        self._backdrop.scene.advance(dt)
        target = 1.0 if self._busy else 0.0
        current = self._backdrop.intensity
        current += (target - current) * min(1.0, dt * 4.5)
        if not self._busy and current < 0.02:
            current = 0.0
            self._timer.stop()
        if abs(current - self._backdrop.intensity) > 1e-4:
            self._backdrop.intensity = current
            self._backdrop.update()
        elif self._busy:
            self._backdrop.update()

    # --- 말풍선 --------------------------------------------------------------
    def _insert(self, widget: QWidget, align: Qt.AlignmentFlag) -> None:
        self._vbox.insertWidget(self._vbox.count() - 1, widget, 0, align)
        if isinstance(widget, Bubble):
            self._bubbles.append(widget)
            widget.set_content_width(self._bubble_width(widget.role))
            widget.sync_height()
        self._fit_content()
        self._scroll_soon()

    def _bubble_width(self, role: str) -> int:
        margins = self._vbox.contentsMargins()
        viewport = max(200, self.scroll.viewport().width() or self.width())
        available = max(160, viewport - margins.left() - margins.right())
        if role == "user":
            return int(available * 0.82)
        return available

    def _scroll_soon(self) -> None:
        QTimer.singleShot(0, self._scroll_bottom)
        QTimer.singleShot(60, self._scroll_bottom)

    def _fit_content(self) -> None:
        """말풍선 높이가 바뀌면 스크롤 영역이 그만큼 늘어나도록 맞춘다."""
        self._vbox.activate()
        hint = self._vbox.sizeHint().height()
        if hint > 0:
            self._content.setMinimumHeight(hint)

    def _scroll_bottom(self) -> None:
        self._fit_content()
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    # --- 추가 API ------------------------------------------------------------
    def add_system(self, text: str) -> None:
        self._insert(SystemNote(text), Qt.AlignmentFlag.AlignHCenter)

    def add_user(self, text: str, preview: QPixmap | None = None) -> Bubble:
        bubble = Bubble("user", body_width=self._bubble_width("user"))
        if preview is not None and not preview.isNull():
            bubble.set_thumbnail(preview, width=140)
        bubble.set_text(text)
        self._insert(bubble, Qt.AlignmentFlag.AlignRight)
        return bubble

    def add_error(self, message: str, hint: str = "", allow_settings: bool = False) -> Bubble:
        bubble = Bubble("error")
        title = QLabel("알림")
        title.setObjectName("BubbleTitle")
        bubble.set_header(title)
        bubble.set_text(message + (f"\n{hint}" if hint else ""))
        if allow_settings:
            button = chip_button("설정 열기")
            button.clicked.connect(self.settingsRequested.emit)
            bubble.add_row([button])
        self._insert(bubble, Qt.AlignmentFlag.AlignLeft)
        return bubble

    def add_result(self, result: AnalysisResult, action_specs) -> Bubble:
        bubble = Bubble("ai", body_width=self._bubble_width("ai"))
        title = QLabel(APP_NAME)
        title.setObjectName("BubbleTitle")
        header = [title, badge(result.badge, blue=result.cross_verified)]
        if result.confidence:
            header.append(badge(f"확신 {result.confidence}%"))
        evidence = getattr(result, "evidence_label", "")
        if evidence and evidence != result.badge:
            header.append(badge(evidence))
        bubble.set_header(*header)
        bubble.set_text(result.final or "…")

        if result.verdicts:
            chips = []
            for verdict in result.verdicts[:3]:
                chip = QLabel(f"{verdict.provider} {verdict.verdict} {verdict.confidence}%")
                chip.setObjectName("Verdict")
                chips.append(chip)
            bubble.add_row(chips)

        buttons = []
        for spec in action_specs:
            button = chip_button(spec.label, spec.hint)
            button.clicked.connect(
                lambda _checked=False, action_id=spec.id: self.actionRequested.emit(action_id, result)
            )
            buttons.append(button)
        bubble.add_row(buttons)

        stamp = time.strftime("%H:%M", time.localtime(result.created_at))
        confidence = f" · 확신 {result.confidence}%" if result.confidence else ""
        bubble.set_foot(f"{result.engine_label}{confidence} · {result.elapsed:.1f}초 · {stamp}")
        if result.warnings:
            warn = QLabel(" · ".join(result.warnings)[:200])
            warn.setObjectName("Foot")
            warn.setWordWrap(True)
            warn.setMaximumWidth(max(180, self._bubble_width("ai") - 30))
            bubble.add_note(warn)
        self._insert(bubble, Qt.AlignmentFlag.AlignLeft)
        return bubble

    # --- 작업 중 표시 --------------------------------------------------------
    def start_typing(self, text: str = "화면을 읽는 중") -> None:
        self.finish_typing()
        self._typing = TypingBubble(body_width=self._bubble_width("ai"))
        self._typing.set_stage(text)
        self._typing.setParent(self._content)
        self._vbox.insertWidget(self._vbox.count() - 1, self._typing, 0, Qt.AlignmentFlag.AlignLeft)
        self._typing.show()
        self._scroll_soon()

    def update_typing(self, text: str) -> None:
        if self._typing is not None:
            self._typing.set_stage(text)
            self._scroll_soon()

    def finish_typing(self) -> None:
        if self._typing is not None:
            self._typing.stop()
            self._typing.setParent(None)
            self._typing.deleteLater()
            self._typing = None

    def clear(self) -> None:
        self.finish_typing()
        for bubble in self._bubbles:
            bubble.setParent(None)
            bubble.deleteLater()
        self._bubbles.clear()
        while self._vbox.count() > 1:
            item = self._vbox.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._content.setMinimumHeight(0)
        self._fit_content()

    def bubble_count(self) -> int:
        return len(self._bubbles)


