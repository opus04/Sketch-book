"""Sketchbook 색·글꼴·스타일.

앱 아이콘(`assets/app_icon.png`)의 **검푸른(딥 네이비 / 미드나잇 블루)** 색감에 맞춘다.
밤하늘 같은 남색 바탕 위에 아이스화이트 글자, 시안·블루 네온 포인트, 은은한 보라.
말풍선·설정 창·칩·배지까지 한 가지 팔레트로 통일한다.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QLinearGradient, QPainter
from PySide6.QtCore import QRectF, QPointF, Qt

# --- 바탕(검푸른 남색) ---------------------------------------------------------
BG_TOP = "#0B1021"
BG_BOTTOM = "#121A33"
BG_DEEP = "#070B17"
SURFACE = "#101A33"
SURFACE_ALT = "#0E1730"

# --- 말풍선 -------------------------------------------------------------------
BUBBLE_AI = "#16203E"
BUBBLE_USER = "#1E2C54"
BUBBLE_ERROR = "#2A1A2B"

# --- 글자 ---------------------------------------------------------------------
INK = "#EEF4FF"
INK_SOFT = "#B9C6E4"
INK_MUTED = "#7E8DB0"
INK_DIM = "#5C6C92"

# --- 선 -----------------------------------------------------------------------
BORDER = "#26345A"
BORDER_SOFT = "#1E2A49"
BORDER_GLOW = "#3C6BE0"

# --- 포인트(시안·블루 네온) ----------------------------------------------------
ACCENT = "#5CE1FF"
ACCENT_DARK = "#8FB4FF"
ACCENT_SOFT = "#16233F"
ACCENT_GLOW = "#3BA9FF"
ACCENT_VIOLET = "#A98BFF"
ACCENT_WARM = "#FFC978"

CHIP_BG = "#17223F"
CHIP_BORDER = "#2B3C66"

ROBOT_BLUE = "#5CE1FF"
ROBOT_BLUE_DIM = "#8FB4FF"
ROBOT_VIOLET = "#A98BFF"
ERROR_ACCENT = "#FF8A9B"
OK_ACCENT = "#7BE0A6"

SHADOW = (2, 5, 16)

# --- 예전 이름(호환) -----------------------------------------------------------
CREAM_TOP = BG_TOP
CREAM_BOTTOM = BG_BOTTOM

RADIUS_PANEL = 24
RADIUS_BUBBLE = 16
RADIUS_CHIP = 11

FONT_STACK = "'Malgun Gothic', 'Noto Sans KR', 'Pretendard', 'Apple SD Gothic Neo', sans-serif"
FONT_FAMILIES = ["Malgun Gothic", "Noto Sans KR", "Pretendard", "Apple SD Gothic Neo", "Segoe UI"]


def color(hex_value: str, alpha: int | None = None) -> QColor:
    c = QColor(hex_value)
    if alpha is not None:
        c.setAlpha(alpha)
    return c


def app_font(size: int = 12, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont()
    available = set(QFontDatabase.families())
    for family in FONT_FAMILIES:
        if family in available:
            font.setFamily(family)
            break
    font.setPointSize(size)
    font.setWeight(weight)
    return font


def panel_gradient(rect: QRectF) -> QLinearGradient:
    """패널 바탕: 위는 짙은 남색, 아래로 갈수록 살짝 푸른 미드나잇."""
    gradient = QLinearGradient(QPointF(rect.topLeft()), QPointF(rect.bottomLeft()))
    gradient.setColorAt(0.0, color(BG_TOP))
    gradient.setColorAt(0.55, QColor("#101830"))
    gradient.setColorAt(1.0, color(BG_BOTTOM))
    return gradient


# 예전 코드 호환
cream_gradient = panel_gradient


def soft_shadow(painter: QPainter, rect: QRectF, radius: float, spread: int = 16, alpha: int = 26) -> None:
    """테두리 바깥으로 퍼지는 부드러운 그림자(여러 겹)."""
    if spread <= 0:
        return
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    for i in range(spread, 0, -1):
        step_alpha = max(1, int(alpha * (1.0 - i / (spread + 1)) ** 2.2))
        painter.setBrush(QColor(SHADOW[0], SHADOW[1], SHADOW[2], step_alpha))
        painter.drawRoundedRect(
            rect.adjusted(-i, -i + 2, i, i + 2), radius + i, radius + i
        )
    painter.restore()


# --- QSS --------------------------------------------------------------------
def base_qss() -> str:
    return f"""
    * {{ font-family: {FONT_STACK}; color: {INK}; }}
    QWidget#PanelBody {{ background: transparent; }}
    QLabel {{ background: transparent; color: {INK}; }}
    QLabel#Title {{ font-size: 15px; font-weight: 700; color: {INK}; }}
    QLabel#Subtitle {{ font-size: 11px; color: {INK_MUTED}; }}
    QLabel#Hint {{ font-size: 11px; color: {INK_MUTED}; }}
    QLabel#Muted {{ font-size: 11px; color: {INK_MUTED}; }}

    QPushButton {{
        border: none;
        background: transparent;
        color: {INK_SOFT};
        font-size: 12px;
        padding: 6px 10px;
        border-radius: 10px;
    }}
    QPushButton:hover {{ background: {ACCENT_SOFT}; color: {INK}; }}
    QPushButton#Ghost {{ color: {INK_MUTED}; font-size: 15px; padding: 2px 7px; border-radius: 9px; }}
    QPushButton#Ghost:hover {{ background: {CHIP_BG}; color: {ACCENT}; }}

    QPushButton#ModePill {{
        background: #141F38;
        color: {INK_SOFT};
        border: 1px solid {BORDER};
        border-radius: 14px;
        padding: 6px 14px;
        font-size: 12px;
    }}
    QPushButton#ModePill:hover {{ background: {ACCENT_SOFT}; border: 1px solid {BORDER_GLOW}; color: {INK}; }}
    QPushButton#ModePill:checked {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #12294A, stop:1 #1B2C5E);
        border: 1px solid {ACCENT};
        color: {ACCENT};
        font-weight: 700;
    }}

    QPushButton#Primary {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT_DARK});
        color: #04101F;
        border-radius: 15px;
        padding: 9px 16px;
        font-size: 12px;
        font-weight: 700;
    }}
    QPushButton#Primary:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8CEEFF, stop:1 #B9CDFF);
    }}
    QPushButton#Primary:disabled {{ background: #24314F; color: {INK_DIM}; }}

    QPushButton#Chip {{
        background: {CHIP_BG};
        color: {ACCENT_DARK};
        border: 1px solid {CHIP_BORDER};
        border-radius: 10px;
        padding: 4px 10px;
        font-size: 11px;
    }}
    QPushButton#Chip:hover {{ background: {ACCENT_SOFT}; border: 1px solid {ACCENT}; color: {ACCENT}; }}

    QLineEdit {{
        background: {SURFACE_ALT};
        border: 1px solid {BORDER};
        border-radius: 16px;
        padding: 9px 14px;
        font-size: 12px;
        color: {INK};
        placeholder-text-color: {INK_DIM};
        selection-background-color: #24406E;
        selection-color: {INK};
    }}
    QLineEdit:focus {{ border: 1px solid {ACCENT}; background: #0F1B38; }}

    QScrollArea {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #2C3C63; border-radius: 3px; min-height: 24px; }}
    QScrollBar::handle:vertical:hover {{ background: #3E5488; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

    QMenu {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 12px;
        padding: 6px;
        font-size: 12px;
        color: {INK};
    }}
    QMenu::item {{ padding: 6px 18px; border-radius: 8px; }}
    QMenu::item:selected {{ background: {ACCENT_SOFT}; color: {ACCENT}; }}
    QMenu::separator {{ height: 1px; background: {BORDER_SOFT}; margin: 4px 8px; }}

    QToolTip {{
        background: {BUBBLE_AI};
        color: {INK};
        border: 1px solid {BORDER};
        padding: 5px 8px;
        border-radius: 8px;
    }}
    """


def dialog_qss() -> str:
    return (
        base_qss()
        + f"""
    QDialog {{ background: {BG_TOP}; }}
    QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 14px; background: {SURFACE}; }}
    QTabBar::tab {{
        background: transparent;
        color: {INK_SOFT};
        padding: 8px 16px;
        margin-right: 4px;
        border-radius: 10px;
        font-size: 12px;
    }}
    QTabBar::tab:selected {{ background: {ACCENT_SOFT}; color: {ACCENT}; font-weight: 700; }}
    QGroupBox {{
        border: 1px solid {BORDER};
        border-radius: 14px;
        margin-top: 14px;
        padding: 12px;
        background: #111B36;
        font-size: 12px;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
        color: {ACCENT_DARK};
        font-weight: 700;
    }}
    QComboBox, QSpinBox, QDoubleSpinBox {{
        background: {SURFACE_ALT};
        border: 1px solid {BORDER};
        border-radius: 10px;
        padding: 5px 9px;
        min-height: 20px;
        font-size: 12px;
        color: {INK};
    }}
    QComboBox::drop-down {{ border: none; width: 18px; }}
    QComboBox QAbstractItemView {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        color: {INK};
        selection-background-color: {ACCENT_SOFT};
        selection-color: {ACCENT};
    }}
    QCheckBox {{ font-size: 12px; color: {INK_SOFT}; spacing: 8px; }}
    QCheckBox::indicator {{
        width: 16px; height: 16px; border-radius: 5px;
        border: 1px solid {BORDER_GLOW}; background: {SURFACE_ALT};
    }}
    QCheckBox::indicator:checked {{ background: {ACCENT}; border: 1px solid {ACCENT}; }}
    QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
    QSlider::handle:horizontal {{
        background: {ACCENT}; width: 14px; margin: -6px 0; border-radius: 7px;
    }}
    QSlider::sub-page:horizontal {{ background: {ACCENT_GLOW}; border-radius: 2px; }}
    """
    )
