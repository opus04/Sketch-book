"""채팅 말풍선 위젯들.

피클 채팅처럼: AI 는 흰 카드, 사용자는 베이지 카드, 오른쪽/왼쪽 정렬,
둥근 모서리(보낸 쪽 모서리만 살짝 덜 둥글게), 작은 꼬리표(모델·시간·검증 배지).

본문은 QTextBrowser(읽기 전용)로 그린다. QLabel 은 줄바꿈 높이 계산이 어긋나
말풍선 안에서 글자가 겹치는 문제가 있어, 문서(document) 크기로 높이를 직접 정한다.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ..markdown_lite import to_html
from ..theme import (
    ACCENT,
    ACCENT_DARK,
    BORDER,
    BUBBLE_AI,
    BUBBLE_ERROR,
    BUBBLE_USER,
    CHIP_BG,
    CHIP_BORDER,
    INK,
    INK_DIM,
    INK_MUTED,
    INK_SOFT,
)

BUBBLE_QSS = f"""
QFrame#AIBubble {{
    background: {BUBBLE_AI};
    border: 1px solid {BORDER};
    border-top-left-radius: 6px;
    border-top-right-radius: 16px;
    border-bottom-right-radius: 16px;
    border-bottom-left-radius: 16px;
}}
QFrame#UserBubble {{
    background: {BUBBLE_USER};
    border: 1px solid #33487F;
    border-top-left-radius: 16px;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 16px;
    border-bottom-left-radius: 16px;
}}
QFrame#ErrorBubble {{
    background: {BUBBLE_ERROR};
    border: 1px solid #6E3A4C;
    border-top-left-radius: 6px;
    border-top-right-radius: 16px;
    border-bottom-right-radius: 16px;
    border-bottom-left-radius: 16px;
}}
QLabel#BubbleTitle {{ font-size: 11px; font-weight: 700; color: {ACCENT_DARK}; }}
QLabel#Badge {{
    background: #1B2A4C; color: #B9CCF5;
    border: 1px solid {CHIP_BORDER};
    border-radius: 8px; padding: 2px 7px; font-size: 10px;
}}
QLabel#BadgeBlue {{
    background: #123049; color: {ACCENT};
    border: 1px solid #23536F;
    border-radius: 8px; padding: 2px 7px; font-size: 10px;
}}
QLabel#Foot {{ font-size: 10px; color: {INK_MUTED}; }}
QLabel#Verdict {{
    background: {CHIP_BG}; color: #A9BEE6;
    border: 1px solid {CHIP_BORDER};
    border-radius: 8px; padding: 2px 7px; font-size: 10px;
}}
QLabel#Stage {{ font-size: 11px; color: {INK_SOFT}; }}
"""


def rounded_pixmap(source: QPixmap, size: QSize, radius: int = 10) -> QPixmap:
    """모서리를 둥글게 깎은 썸네일."""
    if source.isNull():
        return source
    scaled = source.scaled(
        size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    canvas = QPixmap(size)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size.width(), size.height()), radius, radius)
    painter.setClipPath(path)
    x = (size.width() - scaled.width()) // 2
    y = (size.height() - scaled.height()) // 2
    painter.drawPixmap(QPoint(x, y), scaled)
    painter.end()
    return canvas


class RichText(QTextBrowser):
    """말풍선 본문: 문서 크기에 맞춰 스스로 높이를 잡는 읽기 전용 리치 텍스트."""

    def __init__(self, parent: QWidget | None = None, max_width: int = 300) -> None:
        super().__init__(parent)
        self._max_width = max(140, max_width)
        self._html = ""
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setOpenExternalLinks(True)
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        self.setStyleSheet(
            "QTextBrowser { background: transparent; border: none; padding: 0; }"
            "QTextBrowser::viewport { background: transparent; }"
        )
        self.viewport().setAutoFillBackground(False)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_max_width(self, width: int) -> None:
        self._max_width = max(140, width)
        self._relayout()

    def set_rich_text(self, html_body: str) -> None:
        self._html = html_body
        self._relayout()

    def _relayout(self) -> None:
        doc = self.document()
        doc.setDocumentMargin(0)
        if not self._html:
            self.setFixedSize(0, 0)
            return
        doc.setHtml(f"<div style='line-height:162%; color:{INK}'>{self._html}</div>")
        doc.setTextWidth(self._max_width - 8)
        natural = doc.idealWidth()
        width = int(min(self._max_width, max(120, natural + 12)))
        doc.setTextWidth(width - 8)  # 오른쪽에서 글자가 잘리지 않게 여유를 둔다
        height = max(14, int(math.ceil(doc.size().height())) + 2)
        self.setFixedSize(width, height)
        self.updateGeometry()


class DotsWidget(QWidget):
    """작업 중 표시(점 세 개가 차례로 밝아짐)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._phase = 0.0
        self.setFixedSize(30, 14)
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        self._phase += 0.16
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 시그니처
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(3):
            level = 0.35 + 0.65 * max(0.0, math.sin(self._phase + i * 0.8))
            painter.setBrush(QColor(92, 225, 255, int(255 * level)))
            painter.drawEllipse(QPoint(5 + i * 9, 7), 2.6, 2.6)
        painter.end()


class Bubble(QFrame):
    """말풍선 한 개. AI/사용자/오류 공통."""

    actionRequested = Signal(str, object)

    def __init__(
        self,
        role: str = "ai",
        parent: QWidget | None = None,
        body_width: int = 300,
    ) -> None:
        super().__init__(parent)
        self.role = role
        self.setObjectName({"ai": "AIBubble", "user": "UserBubble", "error": "ErrorBubble"}.get(role, "AIBubble"))
        self.setStyleSheet(BUBBLE_QSS)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Minimum)

        self._body_width = body_width
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(13, 10, 13, 10)
        self._layout.setSpacing(6)

        self.header = QHBoxLayout()
        self.header.setSpacing(6)
        self.header.setContentsMargins(0, 0, 0, 0)
        self._layout.addLayout(self.header)

        self.thumb = QLabel(self)
        self.thumb.hide()
        self._layout.addWidget(self.thumb, 0, Qt.AlignmentFlag.AlignLeft)

        self.body = RichText(self, max_width=max(140, body_width - 26))
        self._layout.addWidget(self.body, 0, Qt.AlignmentFlag.AlignLeft)

        self.extra = QVBoxLayout()
        self.extra.setSpacing(4)
        self.extra.setContentsMargins(0, 0, 0, 0)
        self._layout.addLayout(self.extra)

        self.foot = QLabel(self)
        self.foot.setObjectName("Foot")
        self.disable_wordwrap_bug(self.foot)
        self.foot.hide()
        self._layout.addWidget(self.foot)

    @staticmethod
    def disable_wordwrap_bug(label: QLabel) -> None:
        """긴 안내문이 한 줄로 늘어나지 않게 폭을 제한한다."""
        policy = label.sizePolicy()
        policy.setHorizontalPolicy(QSizePolicy.Policy.Preferred)
        label.setSizePolicy(policy)

    def set_content_width(self, width: int) -> None:
        self._body_width = max(160, width)
        self.body.set_max_width(self._body_width - 26)
        if self.foot.isVisible():
            self.foot.setMaximumWidth(self._body_width - 26)
        self.sync_height()

    def sync_height(self) -> None:
        """자식들의 실제 높이로 말풍선 높이를 확정한다.

        QLabel/QTextBrowser 처럼 내용에 따라 높이가 달라지는 위젯은
        부모 레이아웃이 늦게 갱신되어 글자와 칩이 겹치기 때문에,
        내용이 바뀔 때마다(그리고 폭이 바뀔 때마다) 직접 계산해 고정한다.
        """
        margins = self._layout.contentsMargins()
        spacing = self._layout.spacing()
        parts: list[int] = []
        if self.header.count():
            parts.append(max(self.header.sizeHint().height(), 1))
        if not self.thumb.isHidden():
            parts.append(self.thumb.height())
        if not self.body.isHidden() and self.body.width() > 0:
            parts.append(self.body.height())
        for index in range(self.extra.count()):
            item = self.extra.itemAt(index)
            if item.layout() is not None:
                parts.append(max(item.layout().sizeHint().height(), 1))
            elif item.widget() is not None and not item.widget().isHidden():
                parts.append(max(item.widget().sizeHint().height(), 1))
        if not self.foot.isHidden():
            parts.append(max(self.foot.sizeHint().height(), 1))
        if not parts:
            return
        total = margins.top() + margins.bottom() + sum(parts) + spacing * (len(parts) - 1)
        self.setMinimumHeight(total)
        self.setMaximumHeight(total)

    def set_header(self, *widgets: QWidget) -> None:
        while self.header.count():
            item = self.header.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for widget in widgets:
            self.header.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        self.header.addStretch(1)

    def set_thumbnail(self, pixmap: QPixmap, width: int = 132) -> None:
        if pixmap.isNull():
            return
        height = int(width * pixmap.height() / max(1, pixmap.width()))
        height = max(60, min(height, 110))
        self.thumb.setPixmap(rounded_pixmap(pixmap, QSize(width, height), 10))
        self.thumb.show()

    def set_text(self, markdown_text: str) -> None:
        self.body.set_rich_text(to_html(markdown_text))
        self.sync_height()

    def add_row(self, widgets: list[QWidget]) -> None:
        row = QHBoxLayout()
        row.setSpacing(6)
        row.setContentsMargins(0, 0, 0, 0)
        for widget in widgets:
            row.addWidget(widget)
        row.addStretch(1)
        self.extra.addLayout(row)
        self.sync_height()

    def add_note(self, widget: QWidget) -> None:
        self.extra.addWidget(widget)
        self.sync_height()

    def set_foot(self, text: str) -> None:
        self.foot.setText(text)
        self.foot.setMaximumWidth(max(160, self._body_width - 26))
        self.foot.show()
        self.sync_height()


def badge(text: str, blue: bool = False) -> QLabel:
    label = QLabel(text)
    label.setObjectName("BadgeBlue" if blue else "Badge")
    return label


def chip_button(text: str, tooltip: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("Chip")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    if tooltip:
        button.setToolTip(tooltip)
    return button


class TypingBubble(Bubble):
    """'지금 작업 중' 말풍선 (점 애니메이션 + 단계 설명)."""

    def __init__(self, parent: QWidget | None = None, body_width: int = 300) -> None:
        super().__init__("ai", parent=None, body_width=body_width)
        self.stage = QLabel("화면을 읽는 중", self)
        self.stage.setObjectName("Stage")
        self.stage.setWordWrap(True)
        self.stage.setMaximumWidth(max(160, body_width - 70))
        self.stage.setMinimumWidth(min(210, max(140, body_width - 90)))
        self.setMinimumWidth(min(250, max(170, body_width - 120)))
        self.dots = DotsWidget(self)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(self.dots)
        row.addWidget(self.stage, 1)
        self.body.hide()
        self.extra.addLayout(row)
        self.dots.start()
        self.sync_height()

    def set_stage(self, text: str) -> None:
        self.stage.setText(text)

    def stop(self) -> None:
        self.dots.stop()


class SystemNote(QWidget):
    """가운데 정렬된 작은 안내 문구."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        label = QLabel(text)
        label.setObjectName("Foot")
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(f"color: {INK_DIM}; font-size: 10px;")
        label.setMaximumWidth(330)
        layout.addWidget(label)
