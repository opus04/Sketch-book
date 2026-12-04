"""채팅창 뒤에서 돌아가는 '작은 로봇 공장' 애니메이션.

AI가 일하는 동안(분석·교차 검증) 말풍선 뒤로 은은하게 보인다.
**하는 일에 따라 로봇의 동작과 소품이 달라진다.**

  - ``game``      정찰·전술: 레이더 스캔 빔, 조준 마커·방패·전술 홀로그램 큐브
  - ``study``     엔지니어: 렌치·돋보기·코드 카드·문서 카드를 조립·점검, 체크 스파크
  - ``question``  협업: 파란 팀과 보라 팀이 마주 보고 데이터 칩·말풍선을 주고받음
  - ``verifying`` 교차 검증: 두 팀이 데이터를 합체시켜 하나의 큐브로 모음

말풍선 뒤에 깔리는 위젯이라 늘 말풍선보다 아래(z-order)에 있고, 색을 옅게 써서
글자 가독성은 그대로다. ``FactoryScene`` 은 QWidget 과 무관하게 QPainter 로만
그리므로 테스트도 쉽다. 바탕은 검푸른(딥 네이비) 공장.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QRadialGradient

from .robot_art import (
    draw_code_card,
    draw_cube,
    draw_data_chip,
    draw_doc_card,
    draw_drone,
    draw_gear,
    draw_holo_cube,
    draw_holo_ring,
    draw_radar,
    draw_robot,
    draw_scan_beam,
    draw_shield,
    draw_speech_bubble,
    draw_spark,
    draw_target,
)

# --- 바탕색(검푸른 공장) -------------------------------------------------------
BELT_FILL = QColor(24, 37, 69)
BELT_EDGE = QColor(43, 62, 104)
ROLLER = QColor(31, 46, 80)
SEAM = QColor(120, 165, 230, 90)
PIPE = QColor(38, 54, 92)
CRATE = QColor(24, 36, 64)
CRATE_EDGE = QColor(44, 64, 106)
GEAR_DARK = QColor(36, 52, 88)
GEAR_LIGHT = QColor(46, 66, 110)
CYAN = QColor("#5CE1FF")
VIOLET = QColor("#A98BFF")
BLUE = QColor("#7B9CFF")
AMBER = QColor("#FFC978")

MODES = ("game", "study", "question", "verifying")

_MODE_ALIASES = {
    "game": "game",
    "study": "study",
    "task": "study",
    "homework": "study",
    "code": "study",
    "free": "question",
    "question": "question",
    "ask": "question",
    "verifying": "verifying",
    "review": "verifying",
    "merge": "verifying",
    "self": "verifying",
    "cross": "verifying",
}

# 분석 진행 단계 → 공장 모드
_STAGE_MODES = {
    "analyze": None,      # 패널에서 고른 모드 그대로
    "review": "verifying",
    "merge": "verifying",
    "self": "verifying",
    "cross": "verifying",
    "done": None,
}


def normalize_mode(mode_id: str | None) -> str:
    """모드 이름을 공장 모드(game/study/question/verifying)로 맞춘다."""
    return _MODE_ALIASES.get(str(mode_id or "").strip().lower(), "game")


def stage_mode(stage_key: str | None) -> str | None:
    """분석 단계 키를 공장 모드로. ``None`` 이면 '패널 모드 유지'."""
    return _STAGE_MODES.get(str(stage_key or "").strip().lower())


@dataclass
class Walker:
    """컨베이어 위를 걷는 지상 로봇."""

    start: float
    speed: float
    phase: float
    carrying: str | None = None
    scale: float = 1.0
    tint: str = "white"
    lane: float = 0.0  # 0 = 앞줄, 1 = 살짝 뒤(작게)
    span: tuple[float, float] | None = None  # 정해 두면 그 구간을 왕복한다


@dataclass
class Drone:
    """공중을 도는 미니 드론/스캐너 로봇."""

    fx: float          # 가로 위치(0~1)
    fy: float          # 세로 기준(0~1)
    phase: float
    scale: float = 1.0
    drift: float = 0.06
    scanning: bool = False
    tint: str = "white"


@dataclass
class CollabBot:
    """마주 보며 데이터를 주고받는 협업 로봇."""

    side: int          # -1 = 왼쪽(파랑), +1 = 오른쪽(보라)
    fx: float
    fy: float = 0.66
    scale: float = 1.0
    phase: float = 0.0
    carrying: str | None = "chip"


def _walkers_for(mode: str) -> list[Walker]:
    if mode == "study":
        return [
            Walker(0.02, 0.050, 0.0, "wrench", 1.00, "white"),
            Walker(0.20, 0.040, 1.4, "code", 0.90, "blue"),
            Walker(0.42, 0.056, 2.6, "doc", 0.96, "white"),
            Walker(0.62, 0.045, 3.7, "magnifier", 0.86, "white"),
            Walker(0.82, 0.052, 5.0, "gear", 0.94, "blue"),
        ]
    if mode == "question":
        return [
            Walker(0.02, 0.055, 0.2, "bubble", 0.96, "blue", lane=1.0, span=(0.010, 0.190)),
            Walker(0.11, 0.031, 1.8, "cube", 0.86, "white", lane=1.0, span=(0.010, 0.190)),
            Walker(0.86, 0.048, 3.0, "chip", 0.90, "violet", lane=1.0, span=(0.800, 0.980)),
            Walker(0.95, 0.033, 4.4, "bubble", 0.86, "blue", lane=1.0, span=(0.800, 0.980)),
        ]
    if mode == "verifying":
        return [
            Walker(0.02, 0.050, 0.4, "chip", 0.92, "blue", lane=1.0, span=(0.010, 0.190)),
            Walker(0.12, 0.033, 2.0, "bubble", 0.84, "violet", lane=1.0, span=(0.010, 0.190)),
            Walker(0.85, 0.052, 3.2, "cube", 0.88, "white", lane=1.0, span=(0.800, 0.980)),
            Walker(0.94, 0.037, 4.6, "chip", 0.84, "blue", lane=1.0, span=(0.800, 0.980)),
        ]
    # game
    return [
        Walker(0.02, 0.052, 0.0, "target", 1.00, "white"),
        Walker(0.20, 0.041, 1.3, "shield", 0.90, "blue"),
        Walker(0.40, 0.058, 2.5, "holo", 1.02, "white"),
        Walker(0.62, 0.046, 3.8, "target", 0.86, "white"),
        Walker(0.82, 0.055, 5.1, "cube", 0.94, "blue"),
    ]


def _drones_for(mode: str) -> list[Drone]:
    if mode == "study":
        return [
            Drone(0.30, 0.20, 0.0, 0.95, 0.09, scanning=True, tint="blue"),
            Drone(0.78, 0.14, 2.2, 0.72, 0.05),
        ]
    if mode == "game":
        return [
            Drone(0.34, 0.16, 0.0, 1.00, 0.10, scanning=True, tint="blue"),
            Drone(0.72, 0.24, 1.9, 0.80, 0.07, scanning=True, tint="white"),
        ]
    if mode == "verifying":
        return [
            Drone(0.50, 0.12, 0.0, 0.95, 0.16, scanning=True, tint="violet"),
            Drone(0.22, 0.24, 2.4, 0.70, 0.06, tint="blue"),
        ]
    return [
        Drone(0.24, 0.20, 0.5, 0.90, 0.08, tint="blue"),
        Drone(0.82, 0.16, 2.8, 0.74, 0.06),
    ]


def _collab_for(mode: str) -> list[CollabBot]:
    if mode == "verifying":
        return [
            CollabBot(-1, 0.14, 0.63, 0.96, 0.0, "chip"),
            CollabBot(-1, 0.30, 0.68, 0.82, 0.9, None),
            CollabBot(1, 0.86, 0.63, 0.96, 0.4, "chip"),
            CollabBot(1, 0.70, 0.68, 0.82, 1.5, None),
        ]
    if mode == "question":
        return [
            CollabBot(-1, 0.26, 0.64, 0.98, 0.0, None),
            CollabBot(1, 0.74, 0.64, 0.98, 0.7, None),
        ]
    return []


@dataclass
class FactoryScene:
    """시간에 따라 스스로 움직이는 공장 장면(순수 그리기)."""

    t: float = 0.0
    mode: str = "game"
    walkers: list[Walker] = field(default_factory=lambda: _walkers_for("game"))
    drones: list[Drone] = field(default_factory=lambda: _drones_for("game"))
    collab: list[CollabBot] = field(default_factory=lambda: _collab_for("game"))

    # --- 상태 ----------------------------------------------------------------
    def set_mode(self, mode_id: str | None) -> str:
        """모드에 맞춰 로봇 편성·소품을 바꾼다. 같은 모드면 그대로 둔다."""
        mode = normalize_mode(mode_id)
        if mode != self.mode:
            self.mode = mode
            self.walkers = _walkers_for(mode)
            self.drones = _drones_for(mode)
            self.collab = _collab_for(mode)
        return self.mode

    def advance(self, dt: float) -> None:
        self.t = (self.t + max(0.0, min(dt, 0.2))) % 3600.0

    def describe(self) -> dict:
        """테스트·디버그용 요약."""
        return {
            "mode": self.mode,
            "walkers": len(self.walkers),
            "drones": len(self.drones),
            "collab": len(self.collab),
            "carrying": sorted({w.carrying for w in self.walkers if w.carrying}),
            "scanning_drones": sum(1 for d in self.drones if d.scanning),
        }

    # --- 그리기 --------------------------------------------------------------
    def paint(self, painter: QPainter, rect: QRectF) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = rect.width(), rect.height()
        if w < 40 or h < 40:
            painter.restore()
            return

        self._paint_ambient(painter, rect, w, h)
        self._paint_pipes(painter, rect, w, h)
        self._paint_wall(painter, rect, w, h)
        self._paint_gears(painter, rect, w, h)
        self._paint_props(painter, rect, w, h)
        self._paint_belt(painter, rect, w, h)
        self._paint_walkers(painter, rect, w, h, back=True)   # 뒤줄 먼저
        self._paint_collab(painter, rect, w, h)
        self._paint_walkers(painter, rect, w, h, back=False)  # 앞줄은 협업 로봇 위에
        self._paint_drones(painter, rect, w, h)
        self._paint_floaters(painter, rect, w, h)
        self._paint_effects(painter, rect, w, h)

        painter.restore()

    # --- 바탕 ----------------------------------------------------------------
    def _paint_ambient(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        """위쪽 시안 빛무리 + 아주 옅은 격자(검푸른 공장 공기)."""
        glow = QRadialGradient(QPointF(rect.left() + w * 0.5, rect.top() - h * 0.05), w * 0.75)
        glow.setColorAt(0.0, QColor(60, 130, 230, 34))
        glow.setColorAt(1.0, QColor(60, 130, 230, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(rect.left() + w * 0.5, rect.top() - h * 0.05), w * 0.75, h * 0.55)

        if self.mode == "study":
            p.setPen(QPen(QColor(92, 225, 255, 20), 1.0))
            step = max(18.0, w * 0.11)
            x = rect.left()
            while x < rect.right():
                p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
                x += step
            y = rect.top()
            while y < rect.bottom():
                p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
                y += step

        if self.mode in ("question", "verifying"):
            # 좌우 팀 색의 아주 옅은 빛
            left = QRadialGradient(QPointF(rect.left() + w * 0.12, rect.top() + h * 0.55), w * 0.45)
            left.setColorAt(0.0, QColor(92, 160, 255, 30))
            left.setColorAt(1.0, QColor(92, 160, 255, 0))
            p.setBrush(left)
            p.drawEllipse(QPointF(rect.left() + w * 0.12, rect.top() + h * 0.55), w * 0.45, h * 0.45)
            right = QRadialGradient(QPointF(rect.left() + w * 0.88, rect.top() + h * 0.55), w * 0.45)
            right.setColorAt(0.0, QColor(169, 139, 255, 30))
            right.setColorAt(1.0, QColor(169, 139, 255, 0))
            p.setBrush(right)
            p.drawEllipse(QPointF(rect.left() + w * 0.88, rect.top() + h * 0.55), w * 0.45, h * 0.45)

    def _paint_pipes(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        """천장 파이프와 매달린 작업등."""
        pipe_y = rect.top() + h * 0.045
        p.setPen(QPen(PIPE, max(1.4, h * 0.012)))
        p.drawLine(QPointF(rect.left(), pipe_y), QPointF(rect.right(), pipe_y))
        p.setPen(QPen(QColor(30, 44, 78), max(1.0, h * 0.008)))
        p.drawLine(QPointF(rect.left(), pipe_y + h * 0.018), QPointF(rect.right(), pipe_y + h * 0.018))

        for fx, flicker in ((0.22, 0.0), (0.60, 1.8), (0.86, 3.4)):
            lamp_x = rect.left() + w * fx
            shade = QRectF(lamp_x - w * 0.030, pipe_y, w * 0.060, h * 0.020)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(44, 62, 100))
            p.drawRoundedRect(shade, 2, 2)
            pulse = 0.65 + 0.35 * math.sin(self.t * 0.9 + flicker)
            glow = QRadialGradient(QPointF(lamp_x, shade.bottom()), w * 0.13)
            glow.setColorAt(0.0, QColor(92, 225, 255, int(40 + 26 * pulse)))
            glow.setColorAt(1.0, QColor(92, 225, 255, 0))
            p.setBrush(glow)
            p.drawEllipse(QPointF(lamp_x, shade.bottom()), w * 0.13, w * 0.13)
            p.setBrush(QColor(180, 240, 255, int(150 + 80 * pulse)))
            p.drawEllipse(QPointF(lamp_x, shade.bottom() - h * 0.002), w * 0.008, w * 0.006)

    def _paint_wall(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        """모드별 벽면 설비: 레이더 / 설계 도면 / 홀로그램 기둥."""
        if self.mode == "game":
            draw_radar(p, QRectF(rect.left() + w * 0.04, rect.top() + h * 0.09, w * 0.17, h * 0.11), t=self.t, color=CYAN)
            # 표적 표시(먼 벽의 조준 마커)
            p.setPen(QPen(QColor(255, 201, 120, 60), 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            cx = rect.left() + w * 0.50
            cy = rect.top() + h * 0.17
            for ratio in (0.03, 0.055):
                p.drawEllipse(QPointF(cx, cy), w * ratio, w * ratio)
            p.drawLine(QPointF(cx - w * 0.07, cy), QPointF(cx + w * 0.07, cy))
            p.drawLine(QPointF(cx, cy - w * 0.07), QPointF(cx, cy + w * 0.07))
        elif self.mode == "study":
            board = QRectF(rect.left() + w * 0.06, rect.top() + h * 0.10, w * 0.30, h * 0.16)
            p.setPen(QPen(QColor(92, 225, 255, 54), 1.0))
            p.setBrush(QColor(16, 30, 56, 120))
            p.drawRoundedRect(board, 4, 4)
            # 설계 도면: 기어 단면 + 치수선
            sketch_pen = QPen(QColor(143, 180, 255, 80), 1.0)
            p.setPen(sketch_pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            hub = board.center() + QPointF(-board.width() * 0.04, board.height() * 0.04)
            radius = board.height() * 0.30
            p.drawEllipse(hub, radius, radius)
            p.drawEllipse(hub, radius * 0.38, radius * 0.38)
            for i in range(6):
                a = math.radians(i * 60)
                p.drawLine(
                    hub + QPointF(math.cos(a) * radius, math.sin(a) * radius),
                    hub + QPointF(math.cos(a) * radius * 1.22, math.sin(a) * radius * 1.22),
                )
            p.setPen(QPen(QColor(143, 180, 255, 52), 1.0))
            p.drawLine(QPointF(board.left() + board.width() * 0.08, hub.y()), QPointF(board.right() - board.width() * 0.08, hub.y()))
            p.drawLine(QPointF(hub.x(), board.top() + board.height() * 0.14), QPointF(hub.x(), board.bottom() - board.height() * 0.14))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(92, 225, 255, 70))
            p.drawEllipse(hub, w * 0.006, w * 0.006)
            # 작업대
            bench = QRectF(rect.left() + w * 0.58, rect.top() + h * 0.30, w * 0.34, h * 0.045)
            p.setBrush(QColor(26, 40, 72))
            p.setPen(QPen(CRATE_EDGE, 1.0))
            p.drawRoundedRect(bench, 3, 3)
            p.setPen(QPen(QColor(43, 62, 104), max(1.0, w * 0.008)))
            for fx in (0.60, 0.90):
                p.drawLine(
                    QPointF(rect.left() + w * fx, bench.bottom()),
                    QPointF(rect.left() + w * (fx + 0.005), bench.bottom() + h * 0.06),
                )
            draw_doc_card(p, QRectF(rect.left() + w * 0.62, bench.top() - h * 0.055, w * 0.075, h * 0.060), t=self.t)
            draw_code_card(p, QRectF(rect.left() + w * 0.74, bench.top() - h * 0.050, w * 0.080, h * 0.055), t=self.t + 0.7)
            draw_gear(p, QPointF(rect.left() + w * 0.87, bench.top() - h * 0.012), w * 0.024, angle=-self.t * 40, color=GEAR_LIGHT, teeth=7)
        elif self.mode in ("question", "verifying"):
            # 가운데 홀로그램 기둥(위에서 내려오는 빛줄기)
            cx = rect.left() + w * 0.5
            top = rect.top() + h * 0.08
            bottom = rect.top() + h * 0.58
            grad = QLinearGradient(QPointF(cx, top), QPointF(cx, bottom))
            grad.setColorAt(0.0, QColor(169, 139, 255, 26))
            grad.setColorAt(0.55, QColor(150, 180, 255, 46))
            grad.setColorAt(1.0, QColor(92, 225, 255, 16))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(cx - w * 0.030, top, w * 0.060, bottom - top), w * 0.030, w * 0.030)
            p.setPen(QPen(QColor(170, 200, 255, 60), max(0.7, w * 0.0025)))
            p.drawLine(QPointF(cx, top), QPointF(cx, bottom))

    def _paint_gears(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        draw_gear(
            p,
            QPointF(rect.left() + w * 0.105, rect.top() + h * 0.255),
            w * 0.058,
            angle=self.t * 14,
            color=GEAR_DARK,
            teeth=9,
        )
        draw_gear(
            p,
            QPointF(rect.left() + w * 0.855, rect.top() + h * 0.295),
            w * 0.042,
            angle=-self.t * 20,
            color=GEAR_DARK,
            teeth=8,
        )
        if self.mode == "study":
            draw_gear(
                p,
                QPointF(rect.left() + w * 0.150, rect.top() + h * 0.300),
                w * 0.032,
                angle=-self.t * 26,
                color=GEAR_LIGHT,
                teeth=7,
            )

    def _paint_props(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        """바닥에 쌓인 상자와 작은 제어판."""
        p.setPen(Qt.PenStyle.NoPen)
        for fx, fy, fw, fh in ((0.035, 0.795, 0.078, 0.058), (0.055, 0.748, 0.056, 0.047)):
            box = QRectF(rect.left() + w * fx, rect.top() + h * fy, w * fw, h * fh)
            p.setBrush(CRATE)
            p.drawRoundedRect(box, 3, 3)
            p.setPen(QPen(CRATE_EDGE, 1.0))
            p.drawLine(box.topLeft() + QPointF(0, box.height() * 0.45), box.topRight() + QPointF(0, box.height() * 0.45))
            p.setPen(Qt.PenStyle.NoPen)
        panel = QRectF(rect.left() + w * 0.905, rect.top() + h * 0.705, w * 0.062, h * 0.105)
        p.setBrush(QColor(22, 35, 63))
        p.setPen(QPen(CRATE_EDGE, 1.0))
        p.drawRoundedRect(panel, 3, 3)
        p.setPen(Qt.PenStyle.NoPen)
        pulse = 0.55 + 0.45 * math.sin(self.t * 2.2)
        p.setBrush(QColor(92, 225, 255, int(110 + 90 * pulse)))
        p.drawEllipse(panel.topLeft() + QPointF(panel.width() * 0.30, panel.height() * 0.34), w * 0.006, w * 0.006)
        p.setBrush(QColor(255, 201, 120, int(90 + 90 * (1 - pulse))))
        p.drawEllipse(panel.topLeft() + QPointF(panel.width() * 0.68, panel.height() * 0.34), w * 0.005, w * 0.005)
        p.setPen(QPen(QColor(70, 96, 142, 160), 1.0))
        p.drawLine(panel.topLeft() + QPointF(panel.width() * 0.22, panel.height() * 0.66), panel.topLeft() + QPointF(panel.width() * 0.78, panel.height() * 0.66))

    def _paint_belt(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        # 뒤쪽 보조 컨베이어(협업 장면에서 뒤줄 로봇이 탄다)
        if any(walker.lane > 0.5 for walker in self.walkers):
            back = QRectF(rect.left() + w * 0.05, rect.top() + h * 0.696, w * 0.90, h * 0.020)
            # 지지대(앞 컨베이어까지 이어지는 다리)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(21, 33, 60))
            for fx in (0.06, 0.50, 0.94):
                p.drawRect(QRectF(rect.left() + w * fx - w * 0.006, back.bottom(), w * 0.012, h * 0.108))
            p.setBrush(QColor(20, 32, 58))
            p.drawRoundedRect(back, back.height() * 0.5, back.height() * 0.5)
            p.setBrush(QColor(40, 58, 96))
            p.drawRoundedRect(QRectF(back.left(), back.top(), back.width(), h * 0.004), 2, 2)
            p.setPen(QPen(QColor(120, 165, 230, 42), max(0.8, w * 0.003)))
            spacing = w * 0.085
            offset = (self.t * w * 0.035) % spacing
            x = back.left() + offset
            while x < back.right() - 2:
                p.drawLine(QPointF(x, back.top() + 2), QPointF(x - w * 0.008, back.bottom() - 1))
                x += spacing

        belt = QRectF(rect.left() + w * 0.02, rect.top() + h * 0.822, w * 0.96, h * 0.050)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(BELT_FILL)
        p.drawRoundedRect(belt, belt.height() * 0.5, belt.height() * 0.5)
        p.setBrush(BELT_EDGE)
        p.drawRoundedRect(QRectF(belt.left(), belt.bottom() - h * 0.011, belt.width(), h * 0.011), 3, 3)

        # 움직이는 이음매
        p.setPen(QPen(SEAM, max(1.0, w * 0.004)))
        spacing = w * 0.072
        offset = (self.t * w * 0.05) % spacing
        x = belt.left() + offset
        while x < belt.right() - 2:
            p.drawLine(QPointF(x, belt.top() + 2), QPointF(x - w * 0.010, belt.bottom() - 3))
            x += spacing

        # 롤러
        p.setPen(Qt.PenStyle.NoPen)
        for fx in (0.06, 0.32, 0.58, 0.84):
            p.setBrush(ROLLER)
            p.drawEllipse(QPointF(belt.left() + w * fx, belt.bottom() + h * 0.010), w * 0.011, w * 0.011)

        # 바닥 반사(은은한 시안)
        grad = QLinearGradient(QPointF(0, belt.bottom() + h * 0.012), QPointF(0, rect.bottom()))
        grad.setColorAt(0.0, QColor(60, 120, 220, 24))
        grad.setColorAt(1.0, QColor(60, 120, 220, 0))
        p.setBrush(grad)
        p.drawRect(QRectF(rect.left(), belt.bottom() + h * 0.012, w, rect.bottom() - belt.bottom() - h * 0.012))

    def _walker_progress(self, walker: Walker) -> tuple[float, int]:
        """(가로 진행 0~1, 진행 방향). ``span`` 이 있으면 그 구간을 왕복한다."""
        if walker.span is not None:
            left, right = walker.span
            width = max(1e-3, right - left)
            u = (walker.start + walker.speed * self.t) % (2 * width)
            forward = u <= width
            progress = left + (u if forward else 2 * width - u)
            return progress, (1 if forward else -1)
        return (walker.start + walker.speed * self.t) % 1.14 - 0.07, 1

    def _walker_box(self, walker: Walker, rect: QRectF, w: float, h: float) -> tuple[QRectF, float, int]:
        progress, direction = self._walker_progress(walker)
        cx = rect.left() + w * progress
        bob = math.sin(self.t * 3.0 + walker.phase) * h * 0.006
        back = walker.lane > 0.5
        scale = walker.scale * (0.80 if back else 1.0)
        rw = w * 0.115 * scale
        rh = h * 0.150 * scale
        belt_y = rect.top() + h * (0.702 if back else 0.822)
        box = QRectF(cx - rw / 2, belt_y - rh + bob, rw, rh)
        return box, cx, direction

    def _paint_walkers(self, p: QPainter, rect: QRectF, w: float, h: float, back: bool = False) -> None:
        for walker in self.walkers:
            if (walker.lane > 0.5) != back:
                continue
            box, cx, direction = self._walker_box(walker, rect, w, h)
            belt_y = box.bottom()
            # 발밑 그림자
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(3, 7, 18, 110))
            p.drawEllipse(QRectF(cx - box.width() * 0.32, belt_y - h * 0.006, box.width() * 0.64, h * 0.010))
            p.save()
            if back:  # 뒤줄은 살짝 어둡게(깊이감)
                p.setOpacity(0.60)
            draw_robot(
                p,
                box,
                t=self.t + walker.phase,
                carrying=walker.carrying,
                tint=_tint(walker.tint),
                eye_color=_eye(walker.tint),
                facing=direction,
            )
            p.restore()

    def _paint_drones(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        for drone in self.drones:
            drift = math.sin(self.t * 0.28 + drone.phase) * drone.drift
            bob = math.sin(self.t * 1.7 + drone.phase) * h * 0.012
            cx = rect.left() + w * (drone.fx + drift)
            cy = rect.top() + h * drone.fy + bob
            dw = w * 0.13 * drone.scale
            dh = h * 0.085 * drone.scale
            box = QRectF(cx - dw / 2, cy - dh / 2, dw, dh)
            if drone.scanning:
                angle = math.sin(self.t * 0.9 + drone.phase) * 22.0  # 0 = 아래
                draw_scan_beam(
                    p,
                    QPointF(cx, box.bottom() - h * 0.004),
                    w * 0.30,
                    angle=angle,
                    spread=0.20,
                    color=_eye(drone.tint).lighter(110),
                )
            draw_drone(p, box, t=self.t + drone.phase, tint=_tint(drone.tint), eye_color=_eye(drone.tint))

    def _paint_collab(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        if not self.collab:
            return
        belt_y = rect.top() + h * 0.822
        # 두 팀 사이 데이터 아치(점선)
        left_hand = QPointF(rect.left() + w * 0.34, belt_y - h * 0.115)
        right_hand = QPointF(rect.left() + w * 0.66, belt_y - h * 0.115)
        arc_path = _arc_path(left_hand, right_hand, h * 0.16)
        pen = QPen(QColor(150, 180, 255, 70), max(0.9, w * 0.004))
        pen.setDashPattern([2, 3])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(arc_path)

        # 오가는 데이터 큐브(좌→우, 우→좌)
        count = 3
        for i in range(count):
            for direction in (1, -1):
                prog = ((self.t * 0.22 + i / count) % 1.0)
                if direction > 0:
                    point = _arc_point(left_hand, right_hand, h * 0.16, prog)
                    color = QColor(92, 225, 255, 210)
                else:
                    point = _arc_point(left_hand, right_hand, h * 0.16, 1.0 - prog)
                    color = QColor(169, 139, 255, 210)
                size = w * 0.026
                draw_cube(p, QRectF(point.x() - size / 2, point.y() - size / 2, size, size), t=self.t + i, color=color)

        # 합체 지점
        center = QPointF(rect.left() + w * 0.5, belt_y - h * 0.255)
        merge_size = w * (0.080 if self.mode == "verifying" else 0.060)
        draw_holo_ring(p, center + QPointF(0, h * 0.060), w * 0.095, t=self.t, color=VIOLET)
        draw_holo_cube(
            p,
            QRectF(center.x() - merge_size / 2, center.y() - merge_size / 2, merge_size, merge_size),
            t=self.t,
            color=CYAN if self.mode != "verifying" else QColor("#B9A6FF"),
        )

        # 마주 보는 로봇들
        for bot in self.collab:
            bob = math.sin(self.t * 2.6 + bot.phase) * h * 0.005
            rw = w * 0.125 * bot.scale
            rh = h * 0.160 * bot.scale
            cx = rect.left() + w * bot.fx
            box = QRectF(cx - rw / 2, belt_y - rh + bob, rw, rh)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(3, 7, 18, 110))
            p.drawEllipse(QRectF(cx - rw * 0.32, box.bottom() - h * 0.006, rw * 0.64, h * 0.010))
            tint = _tint("blue" if bot.side < 0 else "violet")
            draw_robot(
                p,
                box,
                t=self.t + bot.phase,
                carrying=bot.carrying,
                tint=tint,
                eye_color=_eye("blue" if bot.side < 0 else "violet"),
                facing=-bot.side,
            )
            # 말풍선이 번갈아 떠오른다(서로에게 건네는 말)
            for k in range(2):
                blink = (math.sin(self.t * 1.15 + bot.phase + k * 2.4) + 1.0) / 2.0
                if blink <= 0.42:
                    continue
                size = w * (0.050 + 0.010 * k)
                offset_x = (1 if bot.side < 0 else -1) * (w * 0.045 + w * 0.035 * k)
                draw_speech_bubble(
                    p,
                    QRectF(
                        cx + offset_x - w * 0.02,
                        box.top() - h * (0.052 + 0.030 * k) - blink * h * 0.012,
                        size * 1.5,
                        size,
                    ),
                    t=self.t,
                )

    def _paint_floaters(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        """모드별로 떠다니는 소품."""
        specs = ((0.30, 0.40), (0.66, 0.34), (0.50, 0.55))
        for i, (fx, base) in enumerate(specs):
            rise = (math.sin(self.t * 0.6 + i * 2.0) + 1.0) / 2.0
            cx = rect.left() + w * fx
            cy = rect.top() + h * (base - 0.05 * rise)
            size = w * (0.040 + 0.004 * i)
            box = QRectF(cx - size / 2, cy - size / 2, size, size)
            if self.mode == "study":
                if i == 1:
                    draw_code_card(p, box, t=self.t + i, color=QColor(120, 230, 255, 190))
                elif i == 2:
                    draw_doc_card(p, box.adjusted(-size * 0.2, 0, size * 0.2, 0))
                else:
                    draw_gear(p, box.center(), size * 0.42, angle=self.t * 50 + i * 30, color=QColor(90, 130, 200, 190), teeth=7)
            elif self.mode == "game":
                if i == 0:
                    draw_target(p, box.center(), size * 0.42, t=self.t, color=QColor(255, 201, 120, 190))
                elif i == 1:
                    draw_holo_cube(p, box, t=self.t, color=QColor(92, 225, 255, 180))
                else:
                    draw_shield(p, box.center(), size * 0.9, color=QColor(123, 156, 255, 180))
            elif self.mode in ("question", "verifying"):
                if i == 1:
                    draw_data_chip(p, box, t=self.t + i, color=QColor(169, 139, 255, 190))
                elif i == 2:
                    draw_data_chip(p, box, t=self.t + i, color=QColor(92, 225, 255, 190))
                else:
                    draw_cube(p, box, t=self.t + i, color=QColor(150, 180, 255, 150))
            else:
                draw_cube(p, box, t=self.t, color=QColor(160, 200, 255, 140))

    def _paint_effects(self, p: QPainter, rect: QRectF, w: float, h: float) -> None:
        """모드별 작은 효과: 체크 스파크 / 표적 핑 / 합체 파동."""
        if self.mode == "study":
            belt_y = rect.top() + h * 0.30
            pulse = (math.sin(self.t * 2.2) + 1.0) / 2.0
            draw_spark(p, QPointF(rect.left() + w * 0.86, belt_y + h * 0.012), w * (0.030 + 0.012 * pulse), t=self.t, color=AMBER)
            draw_spark(p, QPointF(rect.left() + w * 0.155, rect.top() + h * 0.315), w * (0.022 + 0.008 * pulse), t=self.t + 0.8, color=CYAN)
        elif self.mode == "game":
            # 표적 핑(번지는 고리)
            for i, (fx, fy) in enumerate(((0.30, 0.46), (0.64, 0.40), (0.50, 0.60))):
                phase = (self.t * 0.5 + i * 0.33) % 1.0
                radius = w * (0.010 + 0.038 * phase)
                alpha = int(140 * (1.0 - phase))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(255, 201, 120, alpha), max(0.8, w * 0.004)))
                p.drawEllipse(QPointF(rect.left() + w * fx, rect.top() + h * fy), radius, radius)
        elif self.mode == "verifying":
            center = QPointF(rect.left() + w * 0.5, rect.top() + h * 0.822 - h * 0.19)
            for i in range(2):
                phase = (self.t * 0.55 + i * 0.5) % 1.0
                radius = w * (0.05 + 0.10 * phase)
                alpha = int(120 * (1.0 - phase))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(169, 139, 255, alpha), max(0.9, w * 0.005)))
                p.drawEllipse(center, radius, radius * 0.55)


# --- 색 도우미 ----------------------------------------------------------------
def _tint(name: str) -> QColor:
    if name == "blue":
        return QColor("#BBD0FA")
    if name == "violet":
        return QColor("#D3C4FF")
    return QColor("#D7E1F6")


def _eye(name: str) -> QColor:
    if name == "blue":
        return QColor(CYAN)
    if name == "violet":
        return QColor(VIOLET)
    return QColor("#9FE6FF")


# --- 아치(데이터 전달 경로) ----------------------------------------------------
def _arc_point(a: QPointF, b: QPointF, lift: float, progress: float) -> QPointF:
    x = a.x() + (b.x() - a.x()) * progress
    y = a.y() + (b.y() - a.y()) * progress - math.sin(math.pi * progress) * lift
    return QPointF(x, y)


def _arc_path(a: QPointF, b: QPointF, lift: float):
    from PySide6.QtGui import QPainterPath

    path = QPainterPath()
    path.moveTo(a)
    steps = 24
    for i in range(1, steps + 1):
        path.lineTo(_arc_point(a, b, lift, i / steps))
    return path
