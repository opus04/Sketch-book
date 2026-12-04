"""QPainter 로 그리는 작은 로봇과 공장 소품들.

앱 아이콘의 로봇(흰 몸체 + 검은 바이저 + `^ ^` 시안 눈 + 둥근 헤드셋 귀)을
검푸른 배경에서도 또렷하게 읽히도록 단순화해 그린다.

로봇은 하는 일에 따라 다른 소품을 든다:
  - ``gear`` · ``cube`` · ``bubble``   기본 운반
  - ``wrench`` · ``magnifier`` · ``code`` · ``doc``   과제/코딩(엔지니어)
  - ``shield`` · ``target`` · ``holo``   게임(정찰·전술)
  - ``chip``   교차 검증(데이터 조각)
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

BODY_TOP = QColor("#FBFDFF")
BODY_BOTTOM = QColor("#D7E1F6")
BODY_EDGE = QColor("#A9BEE2")
VISOR = QColor("#070B18")
EAR = QColor("#C7D4EF")
EYE = QColor(ROBOT_BLUE)
EYE_ALT = QColor("#9FE6FF")


# --- 로봇 --------------------------------------------------------------------
def draw_robot(
    painter: QPainter,
    rect: QRectF,
    *,
    t: float = 0.0,
    carrying: str | None = None,
    blink: float = 0.0,
    eyes_open: bool = True,
    tint: QColor | None = None,
    eye_color: QColor | None = None,
    facing: int = 1,
    glow: bool = True,
) -> None:
    """``rect`` 안에 로봇 한 마리를 그린다. ``t`` 는 애니메이션 시간(초).

    ``tint`` 는 몸체 아래쪽·귀 색조(팀 구분), ``eye_color`` 는 눈 색,
    ``facing`` 은 +1(오른쪽) / -1(왼쪽) — 마주 보는 협업 장면에서 쓴다.
    """
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if facing < 0:  # 왼쪽을 보게 좌우 반전
        painter.translate(rect.left() + rect.right(), 0.0)
        painter.scale(-1.0, 1.0)

    w = rect.width()
    h = rect.height()
    body = QRectF(rect.left() + w * 0.07, rect.top() + h * 0.33, w * 0.86, h * 0.57)
    base = tint if tint is not None else BODY_BOTTOM
    eye = eye_color if eye_color is not None else EYE

    # 바닥 그림자
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(4, 8, 20, 90))
    painter.drawEllipse(QRectF(body.left() + w * 0.06, body.bottom() - h * 0.03, body.width() * 0.88, h * 0.10))

    # 귀(헤드셋)
    ear_r = max(1.8, w * 0.085)
    painter.setPen(QPen(QColor("#8FA6D2"), max(0.6, w * 0.012)))
    painter.setBrush(base.lighter(115))
    painter.drawEllipse(QPointF(body.left() + w * 0.015, body.center().y()), ear_r, ear_r)
    painter.drawEllipse(QPointF(body.right() - w * 0.015, body.center().y()), ear_r, ear_r)

    # 몸체
    grad = QLinearGradient(body.topLeft(), body.bottomLeft())
    grad.setColorAt(0.0, BODY_TOP)
    grad.setColorAt(0.62, BODY_TOP)
    grad.setColorAt(1.0, base)
    painter.setBrush(grad)
    painter.setPen(QPen(BODY_EDGE, max(0.6, w * 0.010)))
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
            if glow:
                halo = QPen(QColor(eye.red(), eye.green(), eye.blue(), 80))
                halo.setWidthF(max(2.0, eye_h * 0.75))
                halo.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(halo)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)
            line = QPen(eye.lighter(112))
            line.setWidthF(max(1.2, eye_h * 0.30))
            line.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(line)
            painter.drawPath(path)
        else:
            line = QPen(eye.lighter(112))
            line.setWidthF(max(1.2, eye_h * 0.30))
            line.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(line)
            painter.drawLine(QPointF(cx - eye_w / 2, eye_y), QPointF(cx + eye_w / 2, eye_y))

    # 가슴 표시등
    painter.setPen(Qt.PenStyle.NoPen)
    lamp = eye.lighter(120)
    lamp.setAlpha(200)
    painter.setBrush(lamp)
    painter.drawEllipse(QPointF(body.center().x(), body.bottom() - body.height() * 0.16), max(1.0, w * 0.022), max(1.0, w * 0.022))

    # 안테나
    painter.setPen(QPen(QColor("#9FB4DE"), max(0.8, w * 0.012)))
    painter.drawLine(
        QPointF(body.center().x(), body.top()),
        QPointF(body.center().x() + w * 0.02, body.top() - h * 0.06),
    )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(eye.red(), eye.green(), eye.blue(), 210))
    painter.drawEllipse(QPointF(body.center().x() + w * 0.02, body.top() - h * 0.06), max(1.0, w * 0.018), max(1.0, w * 0.018))

    # 팔
    arm_pen = QPen(QColor(base.darker(108)), max(1.2, w * 0.055), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(arm_pen)
    if carrying in ("wrench", "magnifier", "code", "doc"):
        # 한 팔은 소품을 든 채 조금 들고, 반대 팔만 흔든다
        swing = math.sin(t * 2.4) * h * 0.03
        painter.drawLine(
            QPointF(body.left() + w * 0.10, body.center().y()),
            QPointF(body.left() + w * 0.01, body.top() + h * 0.02),
        )
        painter.drawLine(
            QPointF(body.right() - w * 0.10, body.center().y()),
            QPointF(body.right() - w * 0.02, body.bottom() - h * 0.02 - swing),
        )
    else:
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
        _draw_carried(painter, rect, carrying, t=t, tint=tint, facing=facing)


def _carried_rect(rect: QRectF) -> QRectF:
    w, h = rect.width(), rect.height()
    return QRectF(rect.center().x() - w * 0.17, rect.top() - h * 0.04, w * 0.34, h * 0.26)


def _draw_carried(painter: QPainter, rect: QRectF, carrying: str, *, t: float, tint: QColor | None, facing: int) -> None:
    item = _carried_rect(rect)
    side = min(item.width(), item.height())
    if carrying == "gear":
        draw_gear(painter, item.center(), item.width() * 0.5, angle=t * 60, color=QColor("#B9D2FF"))
    elif carrying == "cube":
        draw_cube(painter, item, t=t, color=QColor("#9FC7FF"))
    elif carrying == "bubble":
        draw_speech_bubble(painter, item, t=t)
    elif carrying == "wrench":
        draw_wrench(painter, item.center(), item.width() * 0.95, angle=-28 + math.sin(t * 2.0) * 12, color=QColor("#CFE2FF"))
    elif carrying == "magnifier":
        draw_magnifier(painter, item.center(), item.width() * 0.82, angle=18 + math.sin(t * 1.7) * 10, color=QColor("#BDEBFF"))
    elif carrying == "code":
        draw_code_card(painter, item, t=t, color=QColor("#9FE6FF"))
    elif carrying == "doc":
        draw_doc_card(painter, item, t=t)
    elif carrying == "shield":
        draw_shield(painter, item.center(), item.width() * 1.05, color=QColor("#9FC3FF"))
    elif carrying == "target":
        draw_target(painter, item.center(), item.width() * 0.52, t=t, color=QColor("#FFC978"))
    elif carrying == "holo":
        draw_holo_cube(painter, item, t=t, color=QColor("#7FE3FF"))
    elif carrying == "chip":
        draw_data_chip(painter, item, t=t, color=QColor("#B39DFF" if facing < 0 else "#7FE3FF"))
    elif carrying == "spark":
        draw_spark(painter, item.center(), side * 0.6, t=t)


# --- 소품 --------------------------------------------------------------------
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
    base = color or QColor("#B9D2FF")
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
        painter.setBrush(QColor(15, 24, 45, 230))
        painter.drawEllipse(QRectF(-radius * 0.28, -radius * 0.28, radius * 0.56, radius * 0.56))
    painter.restore()


def draw_cube(painter: QPainter, rect: QRectF, *, t: float = 0.0, color: QColor | None = None) -> None:
    """살짝 떠 있는 빛나는 큐브."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#9FC7FF")
    side = min(rect.width(), rect.height())
    box = QRectF(rect.center().x() - side / 2, rect.center().y() - side / 2, side, side)
    glow = QRadialGradient(box.center(), side * 0.95)
    glow.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), 130))
    glow.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(box.adjusted(-side * 0.45, -side * 0.45, side * 0.45, side * 0.45))
    painter.setBrush(base)
    painter.drawRoundedRect(box, side * 0.18, side * 0.18)
    painter.setBrush(QColor(255, 255, 255, 160))
    painter.drawRoundedRect(box.adjusted(side * 0.16, side * 0.16, -side * 0.16, -side * 0.16), side * 0.10, side * 0.10)
    painter.restore()


def draw_speech_bubble(painter: QPainter, rect: QRectF, *, t: float = 0.0) -> None:
    """작은 말풍선(점 세 개)."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(QColor("#3A5B96"), 1.0))
    painter.setBrush(QColor(226, 239, 255, 238))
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
        painter.setBrush(QColor(78, 118, 178, 230))
        painter.drawEllipse(QPointF(x, body.center().y()), dot, dot)
    painter.restore()


def draw_wrench(painter: QPainter, center: QPointF, size: float, *, angle: float = 0.0, color: QColor | None = None) -> None:
    """렌치 — 머리(열린 C) + 손잡이."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#CFE2FF")
    painter.translate(center)
    painter.rotate(angle)
    pen = QPen(base, max(1.4, size * 0.16), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.drawLine(QPointF(0, -size * 0.02), QPointF(0, size * 0.48))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    head = QPen(base, max(1.4, size * 0.15), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(head)
    painter.drawArc(QRectF(-size * 0.26, -size * 0.52, size * 0.52, size * 0.52), int(40 * 16), int(280 * 16))
    painter.restore()


def draw_magnifier(painter: QPainter, center: QPointF, size: float, *, angle: float = 0.0, color: QColor | None = None) -> None:
    """돋보기 — 고리 + 손잡이 + 렌즈 반짝임."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#BDEBFF")
    painter.translate(center)
    painter.rotate(angle)
    r = size * 0.26
    painter.setPen(QPen(base, max(1.4, size * 0.11)))
    painter.setBrush(QColor(base.red(), base.green(), base.blue(), 40))
    painter.drawEllipse(QPointF(-size * 0.06, -size * 0.14), r, r)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(240, 250, 255, 200), max(0.8, size * 0.05)))
    painter.drawArc(QRectF(-size * 0.06 - r * 0.7, -size * 0.14 - r * 0.7, r * 1.4, r * 1.4), int(110 * 16), int(60 * 16))
    painter.setPen(QPen(base, max(1.6, size * 0.14), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(size * 0.12, size * 0.02), QPointF(size * 0.34, size * 0.30))
    painter.restore()


def draw_code_card(painter: QPainter, rect: QRectF, *, t: float = 0.0, color: QColor | None = None) -> None:
    """코드 블록 카드 — 어두운 판 위에 시안 코드 줄."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#9FE6FF")
    card = QRectF(rect.left(), rect.top() + rect.height() * 0.1, rect.width(), rect.height() * 0.62)
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 170), max(0.7, rect.width() * 0.035)))
    painter.setBrush(QColor(12, 22, 44, 235))
    painter.drawRoundedRect(card, card.height() * 0.22, card.height() * 0.22)
    widths = (0.62, 0.42, 0.72, 0.34)
    painter.setPen(Qt.PenStyle.NoPen)
    for i, ratio in enumerate(widths):
        alpha = 120 + 70 * (0.5 + 0.5 * math.sin(t * 2.6 - i * 0.9))
        painter.setBrush(QColor(base.red(), base.green(), base.blue(), int(alpha)))
        y = card.top() + card.height() * (0.24 + i * 0.19)
        painter.drawRoundedRect(
            QRectF(card.left() + card.width() * 0.12, y, card.width() * ratio * 0.72, max(1.0, card.height() * 0.07)),
            1,
            1,
        )
    painter.restore()


def draw_doc_card(painter: QPainter, rect: QRectF, *, t: float = 0.0) -> None:
    """문서 카드 — 흰 종이에 접힌 모서리와 회색 줄."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    page = QRectF(rect.left() + rect.width() * 0.06, rect.top(), rect.width() * 0.72, rect.height() * 0.72)
    fold = page.width() * 0.26
    path = QPainterPath()
    path.moveTo(page.topLeft())
    path.lineTo(page.right() - fold, page.top())
    path.lineTo(page.right(), page.top() + fold)
    path.lineTo(page.right(), page.bottom())
    path.lineTo(page.left(), page.bottom())
    path.closeSubpath()
    painter.setPen(QPen(QColor("#7FA2D8"), max(0.6, rect.width() * 0.03)))
    painter.setBrush(QColor(233, 242, 255, 240))
    painter.drawPath(path)
    painter.setPen(QPen(QColor("#8FB0DE"), max(0.6, rect.width() * 0.03)))
    painter.drawLine(QPointF(page.right() - fold, page.top()), QPointF(page.right() - fold, page.top() + fold))
    painter.drawLine(QPointF(page.right() - fold, page.top() + fold), QPointF(page.right(), page.top() + fold))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(120, 152, 200, 220))
    for i in range(3):
        painter.drawRoundedRect(
            QRectF(
                page.left() + page.width() * 0.14,
                page.top() + page.height() * (0.40 + i * 0.16),
                page.width() * (0.62 if i != 2 else 0.40),
                max(1.0, page.height() * 0.055),
            ),
            1,
            1,
        )
    painter.restore()


def draw_shield(painter: QPainter, center: QPointF, size: float, *, color: QColor | None = None) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#9FC3FF")
    path = QPainterPath()
    path.moveTo(center.x(), center.y() - size * 0.40)
    path.quadTo(center.x() + size * 0.46, center.y() - size * 0.30, center.x() + size * 0.40, center.y() + size * 0.06)
    path.quadTo(center.x() + size * 0.34, center.y() + size * 0.32, center.x(), center.y() + size * 0.46)
    path.quadTo(center.x() - size * 0.34, center.y() + size * 0.32, center.x() - size * 0.40, center.y() + size * 0.06)
    path.quadTo(center.x() - size * 0.46, center.y() - size * 0.30, center.x(), center.y() - size * 0.40)
    path.closeSubpath()
    painter.setPen(QPen(base, max(0.9, size * 0.07)))
    painter.setBrush(QColor(base.red(), base.green(), base.blue(), 60))
    painter.drawPath(path)
    painter.setPen(QPen(QColor(240, 248, 255, 200), max(0.7, size * 0.05)))
    painter.drawLine(QPointF(center.x(), center.y() - size * 0.14), QPointF(center.x(), center.y() + size * 0.16))
    painter.restore()


def draw_target(painter: QPainter, center: QPointF, radius: float, *, t: float = 0.0, color: QColor | None = None) -> None:
    """조준 마커 — 이중 고리 + 네 방향 눈금 + 도는 점."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#FFC978")
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(base, max(1.0, radius * 0.14)))
    painter.drawEllipse(center, radius, radius)
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 150), max(0.8, radius * 0.10)))
    painter.drawEllipse(center, radius * 0.52, radius * 0.52)
    painter.setPen(QPen(base, max(0.8, radius * 0.10)))
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        painter.drawLine(
            QPointF(center.x() + dx * radius * 0.58, center.y() + dy * radius * 0.58),
            QPointF(center.x() + dx * radius * 1.02, center.y() + dy * radius * 1.02),
        )
    angle = t * 2.4
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 220))
    painter.drawEllipse(
        QPointF(center.x() + math.cos(angle) * radius * 0.76, center.y() + math.sin(angle) * radius * 0.76),
        max(0.8, radius * 0.11),
        max(0.8, radius * 0.11),
    )
    painter.restore()


def draw_holo_cube(painter: QPainter, rect: QRectF, *, t: float = 0.0, color: QColor | None = None) -> None:
    """전술 홀로그램 큐브 — 원근 와이어프레임 + 위아래 빛."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#7FE3FF")
    side = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    half = side * 0.34
    depth = side * 0.16
    glow = QRadialGradient(QPointF(cx, cy), side * 0.85)
    glow.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), 80))
    glow.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(QRectF(cx - side * 0.5, cy - side * 0.5, side, side))
    pen = QPen(QColor(base.red(), base.green(), base.blue(), 210), max(0.7, side * 0.035))
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    front = QRectF(cx - half, cy - half * 0.85, half * 2, half * 1.7)
    back = front.translated(depth * 0.8, -depth)
    painter.drawRoundedRect(front, side * 0.06, side * 0.06)
    painter.drawRoundedRect(back, side * 0.06, side * 0.06)
    for fx, fy in ((front.left(), front.top()), (front.right(), front.top()), (front.left(), front.bottom()), (front.right(), front.bottom())):
        painter.drawLine(QPointF(fx, fy), QPointF(fx + depth * 0.8, fy - depth))
    # 내부 스캔선
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 120), max(0.6, side * 0.02)))
    yy = front.top() + (front.height() * ((t * 0.5) % 1.0))
    painter.drawLine(QPointF(front.left() + 1, yy), QPointF(front.right() - 1, yy))
    painter.restore()


def draw_data_chip(painter: QPainter, rect: QRectF, *, t: float = 0.0, color: QColor | None = None) -> None:
    """데이터 조각 — 작은 회로 칩(다리 포함)."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#7FE3FF")
    side = min(rect.width(), rect.height()) * 0.62
    chip = QRectF(rect.center().x() - side / 2, rect.center().y() - side / 2, side, side)
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 200), max(0.7, side * 0.06)))
    painter.setBrush(QColor(14, 26, 50, 240))
    painter.drawRoundedRect(chip, side * 0.18, side * 0.18)
    painter.setPen(Qt.PenStyle.NoPen)
    pulse = 0.55 + 0.45 * math.sin(t * 3.2)
    painter.setBrush(QColor(base.red(), base.green(), base.blue(), int(90 + 150 * pulse)))
    painter.drawRoundedRect(chip.adjusted(side * 0.28, side * 0.28, -side * 0.28, -side * 0.28), side * 0.07, side * 0.07)
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 170), max(0.6, side * 0.05)))
    for i in range(3):
        y = chip.top() + side * (0.24 + i * 0.26)
        painter.drawLine(QPointF(chip.left() - side * 0.14, y), QPointF(chip.left(), y))
        painter.drawLine(QPointF(chip.right(), y), QPointF(chip.right() + side * 0.14, y))
    painter.restore()


def draw_spark(painter: QPainter, center: QPointF, size: float, *, t: float = 0.0, color: QColor | None = None) -> None:
    """체크 스파크 — 짧은 빛줄기 여러 개."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#FFC978")
    pulse = 0.5 + 0.5 * math.sin(t * 7.0)
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), int(120 + 120 * pulse)), max(0.8, size * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for i in range(5):
        ang = t * 1.6 + i * (math.tau / 5)
        r0 = size * (0.16 + 0.06 * pulse)
        r1 = size * (0.34 + 0.12 * pulse)
        painter.drawLine(
            QPointF(center.x() + math.cos(ang) * r0, center.y() + math.sin(ang) * r0),
            QPointF(center.x() + math.cos(ang) * r1, center.y() + math.sin(ang) * r1),
        )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, int(160 + 80 * pulse)))
    painter.drawEllipse(center, max(0.9, size * 0.07), max(0.9, size * 0.07))
    painter.restore()


# --- 드론 · 스캔 --------------------------------------------------------------
def draw_drone(painter: QPainter, rect: QRectF, *, t: float = 0.0, tint: QColor | None = None, eye_color: QColor | None = None) -> None:
    """공중 정찰 드론 — 둥근 몸체 + 양쪽 로터 + 아래 스캐너 눈."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    w, h = rect.width(), rect.height()
    base = tint if tint is not None else QColor("#C7D4EF")
    eye = eye_color if eye_color is not None else QColor(ROBOT_BLUE)
    center = QPointF(rect.center().x(), rect.top() + h * 0.55)

    # 로터 바 + 회전 잔상
    painter.setPen(QPen(QColor("#8FA6D2"), max(1.0, w * 0.035), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(center.x() - w * 0.46, center.y() - h * 0.05), QPointF(center.x() + w * 0.46, center.y() - h * 0.05))
    for sign in (-1, 1):
        rc = QPointF(center.x() + sign * w * 0.46, center.y() - h * 0.12)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(180, 205, 245, 70))
        painter.drawEllipse(rc, w * 0.17, h * 0.055)
        painter.setPen(QPen(QColor(200, 224, 255, 150), max(0.6, w * 0.02)))
        painter.drawArc(QRectF(rc.x() - w * 0.17, rc.y() - h * 0.07, w * 0.34, h * 0.14), int((t * 540) % 360 * 16), int(120 * 16))
        painter.drawLine(QPointF(rc.x(), rc.y() + h * 0.04), QPointF(rc.x(), center.y() - h * 0.02))

    # 몸체
    body = QRectF(center.x() - w * 0.24, center.y() - h * 0.16, w * 0.48, h * 0.32)
    grad = QLinearGradient(body.topLeft(), body.bottomLeft())
    grad.setColorAt(0.0, BODY_TOP)
    grad.setColorAt(1.0, base)
    painter.setPen(QPen(BODY_EDGE, max(0.6, w * 0.02)))
    painter.setBrush(grad)
    painter.drawRoundedRect(body, body.height() * 0.55, body.height() * 0.55)

    # 스캐너 눈
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(VISOR)
    eye_box = QRectF(body.center().x() - body.width() * 0.22, body.center().y() - body.height() * 0.16, body.width() * 0.44, body.height() * 0.32)
    painter.drawRoundedRect(eye_box, eye_box.height() * 0.5, eye_box.height() * 0.5)
    halo = QColor(eye)
    halo.setAlpha(120)
    painter.setBrush(halo)
    painter.drawEllipse(eye_box.center(), eye_box.width() * 0.30, eye_box.height() * 0.30)
    painter.setBrush(eye.lighter(120))
    painter.drawEllipse(eye_box.center(), eye_box.width() * 0.16, eye_box.height() * 0.16)

    # 아래 빛
    painter.setPen(Qt.PenStyle.NoPen)
    glow = QLinearGradient(QPointF(body.center().x(), body.bottom()), QPointF(body.center().x(), body.bottom() + h * 0.20))
    glow.setColorAt(0.0, QColor(eye.red(), eye.green(), eye.blue(), 110))
    glow.setColorAt(1.0, QColor(eye.red(), eye.green(), eye.blue(), 0))
    painter.setBrush(glow)
    painter.drawEllipse(QRectF(body.center().x() - w * 0.10, body.bottom() - h * 0.02, w * 0.20, h * 0.20))
    painter.restore()


def draw_scan_beam(
    painter: QPainter,
    origin: QPointF,
    length: float,
    *,
    angle: float = 0.0,
    spread: float = 0.14,
    color: QColor | None = None,
) -> None:
    """부채꼴 스캔 빔(아주 옅은 그라데이션).

    ``angle`` 은 도(degree) 단위로 **0 = 아래**, 양수면 오른쪽, 음수면 왼쪽으로 기운다.
    ``spread`` 는 반폭(라디안).
    """
    base = color or QColor(ROBOT_BLUE)
    path = QPainterPath()
    path.moveTo(origin)
    center = math.radians(angle)
    steps = 12
    for i in range(steps + 1):
        a = center - spread + (2 * spread) * i / steps
        path.lineTo(origin.x() + math.sin(a) * length, origin.y() + math.cos(a) * length)
    path.closeSubpath()
    grad = QRadialGradient(origin, length)
    grad.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), 110))
    grad.setColorAt(0.55, QColor(base.red(), base.green(), base.blue(), 42))
    grad.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(grad)
    painter.drawPath(path)
    painter.restore()


def draw_radar(painter: QPainter, rect: QRectF, *, t: float = 0.0, color: QColor | None = None) -> None:
    """레이더 — 반원 고리 세 겹 + 도는 빔 + 점 접촉."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor(ROBOT_BLUE)
    center = QPointF(rect.center().x(), rect.bottom())
    radius = rect.width() * 0.5
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 90), 1.0))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for ratio in (0.38, 0.70, 1.0):
        painter.drawArc(
            QRectF(center.x() - radius * ratio, center.y() - radius * ratio, radius * ratio * 2, radius * ratio * 2),
            0,
            int(180 * 16),
        )
    sweep = (t * 55.0) % 180.0
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 200), max(1.0, rect.width() * 0.008)))
    painter.drawLine(center, QPointF(center.x() + math.cos(math.radians(sweep)) * radius, center.y() - math.sin(math.radians(sweep)) * radius))
    painter.setPen(Qt.PenStyle.NoPen)
    for i, (deg, ratio) in enumerate(((32, 0.7), (118, 0.55), (152, 0.85))):
        if abs(((sweep - deg + 540) % 360) - 180) > 150:
            continue
        painter.setBrush(QColor(255, 255, 255, 200))
        painter.drawEllipse(
            QPointF(center.x() + math.cos(math.radians(deg)) * radius * ratio, center.y() - math.sin(math.radians(deg)) * radius * ratio),
            max(0.8, radius * 0.035),
            max(0.8, rect.width() * 0.035),
        )
    painter.restore()


def draw_holo_ring(painter: QPainter, center: QPointF, radius: float, *, t: float = 0.0, color: QColor | None = None) -> None:
    """합체 지점의 빛 고리 — 점선이 돌고 위아래로 왕복한다."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    base = color or QColor("#A98BFF")
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(QColor(base.red(), base.green(), base.blue(), 200), max(1.0, radius * 0.06))
    pen.setDashPattern([3, 2])
    painter.setPen(pen)
    painter.drawEllipse(center, radius, radius * 0.42)
    painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 110), max(0.8, radius * 0.04)))
    painter.drawEllipse(QPointF(center.x(), center.y() - radius * 0.42), radius * 0.7, radius * 0.26)
    pulse = 0.5 + 0.5 * math.sin(t * 3.0)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, int(90 + 100 * pulse)))
    painter.drawEllipse(center, radius * 0.10, radius * 0.10)
    painter.restore()
