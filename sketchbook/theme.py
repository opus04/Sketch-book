"""Sketchbook 색·글꼴·스타일.

피클 채팅처럼 따뜻한 크림/베이지 톤 + 흰/베이지 말풍선 카드 + 진한 차콜 글자.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QLinearGradient, QPainter
from PySide6.QtCore import QRectF, Qt

# --- 색 ---------------------------------------------------------------------
CREAM_TOP = "#FAF6F0"
CREAM_BOTTOM = "#F3ECE1"
BUBBLE_AI = "#FFFFFF"
BUBBLE_USER = "#EFE6D8"
BUBBLE_ERROR = "#FDF1EC"
INK = "#2B2623"
INK_SOFT = "#6A5F55"
INK_MUTED = "#9C9083"
BORDER = "#EADFD0"
BORDER_SOFT = "#F0E7DA"
ACCENT = "#C6A87C"
ACCENT_DARK = "#A5824F"
ACCENT_SOFT = "#F5EBDC"
CHIP_BG = "#F6EEE2"
ROBOT_BLUE = "#6C93F5"
ROBOT_BLUE_DIM = "#A9C0FA"
ERROR_ACCENT = "#C2704F"
SHADOW = (128, 105, 80)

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


def cream_gradient(rect: QRectF) -> QLinearGradient:
    gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    gradient.setColorAt(0.0, color(CREAM_TOP))
    gradient.setColorAt(1.0, color(CREAM_BOTTOM))
    return gradient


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
    QPushButton#Ghost:hover {{ background: {CHIP_BG}; color: {INK}; }}

    QPushButton#ModePill {{
        background: transparent;
        color: {INK_SOFT};
        border: 1px solid {BORDER};
        border-radius: 14px;
        padding: 6px 14px;
        font-size: 12px;
    }}
    QPushButton#ModePill:hover {{ background: #FFFDFA; }}
    QPushButton#ModePill:checked {{
        background: {ACCENT_SOFT};
        border: 1px solid {ACCENT};
        color: {ACCENT_DARK};
        font-weight: 700;
    }}

    QPushButton#Primary {{
        background: {ACCENT};
        color: #FFFFFF;
        border-radius: 15px;
        padding: 9px 16px;
        font-size: 12px;
        font-weight: 700;
    }}
    QPushButton#Primary:hover {{ background: {ACCENT_DARK}; }}
    QPushButton#Primary:disabled {{ background: #DCCCB4; color: #FFF9F1; }}

    QPushButton#Chip {{
        background: {CHIP_BG};
        color: {ACCENT_DARK};
        border: 1px solid #EFE3D2;
        border-radius: 10px;
        padding: 4px 10px;
        font-size: 11px;
    }}
    QPushButton#Chip:hover {{ background: {ACCENT_SOFT}; }}

    QLineEdit {{
        background: #FFFFFF;
        border: 1px solid {BORDER};
        border-radius: 16px;
        padding: 9px 14px;
        font-size: 12px;
        color: {INK};
        selection-background-color: {ACCENT_SOFT};
        selection-color: {INK};
    }}
    QLineEdit:focus {{ border: 1px solid {ACCENT}; }}

    QScrollArea {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #DFD2BE; border-radius: 3px; min-height: 24px; }}
    QScrollBar::handle:vertical:hover {{ background: #CDBB9F; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

    QMenu {{
        background: #FFFDFA;
        border: 1px solid {BORDER};
        border-radius: 12px;
        padding: 6px;
        font-size: 12px;
        color: {INK};
    }}
    QMenu::item {{ padding: 6px 18px; border-radius: 8px; }}
    QMenu::item:selected {{ background: {ACCENT_SOFT}; }}
    QMenu::separator {{ height: 1px; background: {BORDER_SOFT}; margin: 4px 8px; }}

    QToolTip {{
        background: #FFFDFA;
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
    QDialog {{ background: {CREAM_TOP}; }}
    QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 14px; background: #FFFFFF; }}
    QTabBar::tab {{
        background: transparent;
        color: {INK_SOFT};
        padding: 8px 16px;
        margin-right: 4px;
        border-radius: 10px;
        font-size: 12px;
    }}
    QTabBar::tab:selected {{ background: {ACCENT_SOFT}; color: {ACCENT_DARK}; font-weight: 700; }}
    QGroupBox {{
        border: 1px solid {BORDER};
        border-radius: 14px;
        margin-top: 14px;
        padding: 12px;
        background: #FFFDFA;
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
        background: #FFFFFF;
        border: 1px solid {BORDER};
        border-radius: 10px;
        padding: 5px 9px;
        min-height: 20px;
        font-size: 12px;
    }}
    QComboBox::drop-down {{ border: none; width: 18px; }}
    QCheckBox {{ font-size: 12px; color: {INK_SOFT}; spacing: 8px; }}
    QCheckBox::indicator {{
        width: 16px; height: 16px; border-radius: 5px;
        border: 1px solid {BORDER}; background: #FFFFFF;
    }}
    QCheckBox::indicator:checked {{ background: {ACCENT}; border: 1px solid {ACCENT_DARK}; }}
    QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
    QSlider::handle:horizontal {{
        background: {ACCENT}; width: 14px; margin: -6px 0; border-radius: 7px;
    }}
    QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
    """
    )
