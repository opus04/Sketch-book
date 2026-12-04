"""QPainter 로 그리는 작은 로봇과 공장 소품들.

앱 아이콘의 로봇(흰 몸체 + 검은 바이저 + `^ ^` 파란 눈 + 둥근 헤드셋 귀)을
작은 크기에서도 읽히도록 단순화해 그린다. 말풍선 배경 애니메이션과
헤더 아바타 등에서 함께 쓴다.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

from ..theme import ROBOT_BLUE

BODY_TOP = QColor("#FFFFFF")
BODY_BOTTOM = QColor("#E6E9F5")
VISOR = QColor("#151823")
EAR = QColor("#DDE3F3")


def draw_robot(
    painter: QPainter,
    rect: QRectF,
    *,
    t: float = 0.0,
    carrying: str | None = None,
    blink: float = 0.0,
    eyes_open: bool = True,
) -> None:
    """``rect`` 안에 로봇 한 마리를 그린다. ``t`` 는 애니메이션 시간(초)."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    w = rect.width()
    h = rect.height()
    body = QRectF(rect.left() + w * 0.07, rect.top() + h * 0.33, w * 0.86, h * 0.57)

    # 그림자
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(120, 105, 85, 30))
    painter.drawEllipse(QRectF(body.left() + w * 0.08, body.bottom() - h * 0.02, body.width() * 0.84, h * 0.09))

    # 귀(헤드셋)
    ear_r = max(1.8, w * 0.085)
    painter.setPen(QPen(QColor("#DFE4F2"), max(0.6, w * 0.012)))
    painter.setBrush(EAR)
    painter.drawEllipse(QPointF(body.left() + w * 0.015, body.center().y()), ear_r, ear_r)
    painter.drawEllipse(QPointF(body.right() - w * 0.015, body.center().y()), ear_r, ear_r)

    # 몸체
    grad = QLinearGradient(body.topLeft(), body.bottomLeft())
    grad.setColorAt(0.0, BODY_TOP)
    grad.setColorAt(1.0, BODY_BOTTOM)
    painter.setBrush(grad)
    painter.setPen(QPen(QColor("#E2E6F2"), max(0.6, w * 0.010)))
    painter.drawRoundedRect(body, body.height() * 0.48, body.height() * 0.48)

    # 바이저
    visor = body.adjusted(w * 0.115, h * 0.075, -w * 0.115, -h * 0.095)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(VISOR)
    painter.drawRoundedRect(visor, visor.height() * 0.44, visor.height() * 0.44)

    # 눈 (^ ^) — 위로 솟은 둥근 아치
    eye_w = max(3.0, visor.width() * 0.19)
    eye_h = max(2.2, visor.height() * 0.32)
    eye_y = visor.center().y() - eye_h * 0.05
    for sign in (-1, 1):
        cx = visor.center().x() + sign * visor.width() * 0.205
        path = QPainterPath()
        path.moveTo(cx - eye_w / 2, eye_y + eye_h * 0.45)
        path.quadTo(cx, eye_y - eye_h * 0.70, cx + eye_w / 2, eye_y + eye_h * 0.45)
        if eyes_open:
            glow = QPen(QColor(ROBOT_BLUE))
            glow.setWidthF(max(2.0, eye_h * 0.62))
            glow.setCapStyle(Qt.PenCapStyle.RoundCap)
            c = QColor(ROBOT_BLUE)
            c.setAlpha(90)
            glow.setColor(c)
            painter.setPen(glow)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

            line = QPen(QColor("#8FB4FF"))
            line.setWidthF(max(1.2, eye_h * 0.30))
            line.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(line)
            painter.drawPath(path)
        else:
            line = QPen(QColor("#8FB4FF"))
            line.setWidthF(max(1.2, eye_h * 0.30))
            line.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(line)
            painter.drawLine(QPointF(cx - eye_w / 2, eye_y), QPointF(cx + eye_w / 2, eye_y))

    # 팔
    painter.setPen(QPen(QColor("#E3E7F2"), max(1.2, w * 0.055), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    arm_swing = math.sin(t * 2.2) * h * 0.06
    painter.drawLine(
        QPointF(body.left() + w * 0.10, body.center().y()),
        QPointF(body.left() + w * 0.02, body.bottom() - h * 0.02 + arm_swing),
    )
    painter.drawLine(
        QPointF(body.right() - w * 0.10, body.center().y()),
        QPointF(body.right() - w * 0.02, body.bottom() - h * 0.02 - arm_swing),
    )

    painter.restore()

    if carrying:
        item = QRectF(rect.center().x() - w * 0.16, rect.top() - h * 0.02, w * 0.32, h * 0.24)
        if carrying == "gear":
            draw_gear(painter, item.center(), item.width() * 0.5, angle=t * 60, color=QColor("#EBCFA4"))
        elif carrying == "cube":
            draw_cube(painter, item, t=t, color=QColor("#BBD0FA"))
        elif carrying == "bubble":
            draw_speech_bubble(painter, item, t=t)


def draw_gear(
    painter: QPainter,
    center: QPointF,
    radius: float,
    *,
    angle: float = 0.0,
    color: QColor | None = None,
    teeth: int = 8,
    hole: bool = True,
) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#E8D9C0")
    painter.translate(center)
    painter.rotate(angle)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(base)
    path = QPainterPath()
    for i in range(teeth * 2):
        r = radius if i % 2 == 0 else radius * 0.76
        a = math.pi * i / teeth
        pt = QPointF(math.cos(a) * r, math.sin(a) * r)
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    painter.drawPath(path)
    if hole:
        painter.setBrush(QColor(250, 246, 240))
        painter.drawEllipse(QRectF(-radius * 0.28, -radius * 0.28, radius * 0.56, radius * 0.56))
    painter.restore()


def draw_cube(painter: QPainter, rect: QRectF, *, t: float = 0.0, color: QColor | None = None) -> None:
    """살짝 떠 있는 빛나는 큐브."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#C3D6FF")
    side = min(rect.width(), rect.height())
    box = QRectF(rect.center().x() - side / 2, rect.center().y() - side / 2, side, side)
    glow = QRadialGradient(box.center(), side * 0.95)
    glow.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), 120))
    glow.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(box.adjusted(-side * 0.45, -side * 0.45, side * 0.45, side * 0.45))
    painter.setBrush(base)
    painter.drawRoundedRect(box, side * 0.18, side * 0.18)
    painter.setBrush(QColor(255, 255, 255, 150))
    painter.drawRoundedRect(box.adjusted(side * 0.16, side * 0.16, -side * 0.16, -side * 0.16), side * 0.10, side * 0.10)
    painter.restore()


def draw_speech_bubble(painter: QPainter, rect: QRectF, *, t: float = 0.0) -> None:
    """작은 말풍선(점 세 개)."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(QColor("#D9CDBA"), 1.0))
    painter.setBrush(QColor(255, 255, 255, 235))
    body = QRectF(rect.left(), rect.top(), rect.width(), rect.height() * 0.78)
    painter.drawRoundedRect(body, body.height() * 0.45, body.height() * 0.45)
    tail = QPainterPath()
    tail.moveTo(body.left() + body.width() * 0.28, body.bottom() - 1)
    tail.lineTo(body.left() + body.width() * 0.22, rect.bottom())
    tail.lineTo(body.left() + body.width() * 0.46, body.bottom() - 1)
    tail.closeSubpath()
    painter.drawPath(tail)
    painter.setPen(Qt.PenStyle.NoPen)
    dot = max(1.2, body.height() * 0.10)
    for i in range(3):
        x = body.center().x() + (i - 1) * body.width() * 0.22
        painter.setBrush(QColor(190, 175, 152, 220))
        painter.drawEllipse(QPointF(x, body.center().y()), dot, dot)
    painter.restore()
