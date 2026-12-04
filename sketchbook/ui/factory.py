"""채팅창 뒤에서 돌아가는 '작은 로봇 공장' 애니메이션.

AI가 일하는 동안(분석·교차 검증) 말풍선 뒤로 은은하게 보인다.
컨베이어 위를 로봇들이 오가며 기어·큐브·말풍선을 나르고, 기어가 돌고,
큐브가 반짝인다. 30fps 로 부드럽게 움직이되 색을 옅게 써서 가독성을 해치지 않는다.

``FactoryScene`` 은 QWidget 과 무관하게 QPainter 로만 그리므로 테스트도 쉽다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient

from .robot_art import draw_cube, draw_gear, draw_robot, draw_speech_bubble

BELT_LINE = QColor(224, 212, 194)
BELT_FILL = QColor(238, 229, 214)
PIPE = QColor(228, 217, 200)
SPARK = QColor(232, 196, 140)


@dataclass
class Walker:
    start: float
    speed: float
    phase: float
    carrying: str | None = None
    scale: float = 1.0


@dataclass
class FactoryScene:
    """시간에 따라 스스로 움직이는 공장 장면(순수 그리기)."""

    t: float = 0.0
    walkers: list[Walker] = field(
        default_factory=lambda: [
            Walker(start=0.02, speed=0.055, phase=0.0, carrying="gear", scale=1.0),
            Walker(start=0.40, speed=0.040, phase=1.7, carrying="cube", scale=0.92),
            Walker(start=0.72, speed=0.062, phase=3.1, carrying="bubble", scale=1.05),
        ]
    )

    def advance(self, dt: float) -> None:
        self.t = (self.t + max(0.0, min(dt, 0.2))) % 3600.0

    # --- 그리기 --------------------------------------------------------------
    def paint(self, painter: QPainter, rect: QRectF) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = rect.width(), rect.height()

        self._paint_pipes(painter, rect, w, h)
        self._paint_gears(painter, rect, w, h)
        self._paint_props(painter, rect, w, h)
        self._paint_floaters(painter, rect, w, h)
        self._paint_belt(painter, rect, w, h)
        self._paint_walkers(painter, rect, w, h)

        painter.restore()

    def _paint_pipes(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        """천장에 매달린 작업등의 아주 옅은 빛무리(경계선처럼 보이지 않게)."""
        lamp_x = rect.left() + w * 0.74
        top = rect.top() + h * 0.02
        glow = QRadialGradient(QPointF(lamp_x, top + h * 0.05), w * 0.10)
        glow.setColorAt(0.0, QColor(255, 238, 200, 60))
        glow.setColorAt(1.0, QColor(255, 238, 200, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(lamp_x, top + h * 0.05), w * 0.10, w * 0.10)

    def _paint_props(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        """바닥에 쌓인 상자와 작은 제어판."""
        p.setPen(Qt.PenStyle.NoPen)
        for i, (fx, fy, fw, fh) in enumerate(((0.035, 0.80, 0.075, 0.055), (0.052, 0.755, 0.055, 0.045))):
            box = QRectF(rect.left() + w * fx, rect.top() + h * fy, w * fw, h * fh)
            p.setBrush(QColor(234, 222, 204))
            p.drawRoundedRect(box, 2, 2)
            p.setPen(QPen(QColor(214, 199, 178), 1))
            p.drawLine(box.topLeft() + QPointF(0, box.height() * 0.45), box.topRight() + QPointF(0, box.height() * 0.45))
            p.setPen(Qt.PenStyle.NoPen)
        panel = QRectF(rect.left() + w * 0.90, rect.top() + h * 0.70, w * 0.07, h * 0.10)
        p.setBrush(QColor(236, 226, 210))
        p.drawRoundedRect(panel, 3, 3)
        p.setBrush(QColor(180, 208, 235, 200))
        p.drawEllipse(panel.center(), w * 0.008, w * 0.008)

    def _paint_gears(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        draw_gear(
            p,
            QPointF(rect.left() + w * 0.115, rect.top() + h * 0.205),
            w * 0.062,
            angle=self.t * 14,
            color=QColor(236, 223, 202),
            teeth=9,
        )
        draw_gear(
            p,
            QPointF(rect.left() + w * 0.855, rect.top() + h * 0.255),
            w * 0.045,
            angle=-self.t * 20,
            color=QColor(238, 226, 207),
            teeth=8,
        )
        # 작은 불꽃 (기어 옆에서 톡톡)
        pulse = (math.sin(self.t * 6.0) + 1.0) / 2.0
        p.setPen(QPen(QColor(SPARK.red(), SPARK.green(), SPARK.blue(), int(120 + 80 * pulse)), max(1.0, w * 0.004)))
        cx = rect.left() + w * 0.185
        cy = rect.top() + h * 0.235
        for i in range(3):
            ang = -0.5 + i * 0.5 + math.sin(self.t * 2 + i) * 0.1
            length = w * (0.012 + 0.008 * pulse) * (1 + 0.2 * i)
            p.drawLine(
                QPointF(cx, cy),
                QPointF(cx + math.cos(ang) * length, cy - math.sin(ang) * length - w * 0.004),
            )

    def _paint_floaters(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        for i, (fx, base) in enumerate(((0.30, 0.42), (0.66, 0.35), (0.50, 0.62))):
            rise = (math.sin(self.t * 0.6 + i * 2.0) + 1.0) / 2.0
            size = w * (0.030 + 0.006 * i)
            cx = rect.left() + w * fx
            cy = rect.top() + h * (base - 0.05 * rise)
            alpha = int(70 + 60 * (1.0 - rise))
            draw_cube(
                p,
                QRectF(cx - size / 2, cy - size / 2, size, size),
                t=self.t,
                color=QColor(190, 211, 250, alpha),
            )

    def _paint_belt(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        belt = QRectF(rect.left() + w * 0.02, rect.top() + h * 0.815, w * 0.96, h * 0.055)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(BELT_FILL)
        p.drawRoundedRect(belt, belt.height() * 0.5, belt.height() * 0.5)
        p.setBrush(BELT_LINE)
        p.drawRoundedRect(QRectF(belt.left(), belt.bottom() - h * 0.012, belt.width(), h * 0.012), 3, 3)

        # 움직이는 이음매
        p.setPen(QPen(QColor(255, 255, 255, 170), max(1.0, w * 0.004)))
        spacing = w * 0.075
        offset = (self.t * w * 0.05) % spacing
        x = belt.left() + offset
        while x < belt.right() - 2:
            p.drawLine(QPointF(x, belt.top() + 2), QPointF(x - w * 0.012, belt.bottom() - 2))
            x += spacing

        # 롤러
        p.setPen(Qt.PenStyle.NoPen)
        for fx in (0.06, 0.32, 0.58, 0.84):
            p.setBrush(QColor(226, 214, 196))
            p.drawEllipse(QPointF(belt.left() + w * fx, belt.bottom() + h * 0.012), w * 0.012, w * 0.012)

    def _paint_walkers(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        belt_y = rect.top() + h * 0.815
        for walker in self.walkers:
            progress = (walker.start + walker.speed * self.t) % 1.14 - 0.07
            cx = rect.left() + w * progress
            bob = math.sin(self.t * 3.0 + walker.phase) * h * 0.006
            rw = w * 0.118 * walker.scale
            rh = h * 0.150 * walker.scale
            box = QRectF(cx - rw / 2, belt_y - rh + bob, rw, rh)
            # 발밑 그림자
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(200, 186, 166, 60))
            p.drawEllipse(QRectF(cx - rw * 0.32, belt_y - h * 0.004, rw * 0.64, h * 0.010))
            draw_robot(p, box, t=self.t + walker.phase, carrying=walker.carrying)

        # 말풍선 하나는 가끔 톡 하고 나타난다
        blink = (math.sin(self.t * 1.4) + 1.0) / 2.0
        if blink > 0.55:
            size = w * 0.075
            draw_speech_bubble(
                p,
                QRectF(
                    rect.left() + w * 0.62,
                    rect.top() + h * 0.60 - size * 0.4,
                    size * 1.5,
                    size,
                ),
                t=self.t,
            )
