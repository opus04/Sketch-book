"""접고 펴는 컴팩트 분석 패널 (말풍선 채팅 UI)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import paths
from ..config import Config
from ..crosscheck import AnalysisResult
from ..prompts import MODES, mode_of
from ..theme import ACCENT, BORDER, RADIUS_PANEL, base_qss, panel_gradient, soft_shadow
from ..version import APP_NAME
from .bubbles import rounded_pixmap
from .chat import ChatArea

SHADOW_MARGIN = 18
PANEL_WIDTH = 424
PANEL_HEIGHT = 596


class HeaderBar(QWidget):
    """드래그로 창을 옮길 수 있는 헤더."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._offset: QPoint | None = None
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._offset = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._offset)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._offset = None
        event.accept()


class AnalysisPanel(QWidget):
    """플로팅 아이콘에서 펼쳐지는 분석 패널."""

    analyzeRequested = Signal(str)
    modeChanged = Signal(str)
    settingsRequested = Signal()
    hideRequested = Signal()
    actionRequested = Signal(str, object)
    positionChanged = Signal(QPoint)

    def __init__(self, config: Config, action_specs, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self._action_specs = action_specs
        self._busy = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(base_qss())

        scale = float(config.prefs.get("ui_scale", 1.0) or 1.0)
        self._width = int(PANEL_WIDTH * scale)
        self._height = int(PANEL_HEIGHT * scale)
        self.resize(self._width + SHADOW_MARGIN * 2, self._height + SHADOW_MARGIN * 2)

        self._build_ui()
        self.set_mode(str(config.prefs.get("mode", "game")))
        self.apply_opacity(float(config.prefs.get("opacity", 0.98) or 0.98))

    # --- UI ------------------------------------------------------------------
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN, SHADOW_MARGIN)

        body = QWidget(self)
        body.setObjectName("PanelBody")
        outer.addWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(9)

        # 헤더 ------------------------------------------------------------
        self.header = HeaderBar(body)
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        self.avatar = QLabel(self.header)
        face = QPixmap(str(paths.asset("robot_face.png")))
        if not face.isNull():
            self.avatar.setPixmap(rounded_pixmap(face, QSize(30, 30), 15))
        self.avatar.setFixedSize(30, 30)
        header_layout.addWidget(self.avatar)

        title_box = QVBoxLayout()
        title_box.setContentsMargins(0, 0, 0, 0)
        title_box.setSpacing(0)
        self.title = QLabel(APP_NAME)
        self.title.setObjectName("Title")
        self.subtitle = QLabel("화면을 함께 보는 AI")
        self.subtitle.setObjectName("Subtitle")
        title_box.addWidget(self.title)
        title_box.addWidget(self.subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch(1)

        self.settings_button = QPushButton("설정")
        self.settings_button.setObjectName("Ghost")
        self.settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_button.clicked.connect(self.settingsRequested.emit)
        header_layout.addWidget(self.settings_button)

        self.hide_button = QPushButton("–")
        self.hide_button.setObjectName("Ghost")
        self.hide_button.setToolTip("접기 (Esc)")
        self.hide_button.clicked.connect(self._request_hide)
        header_layout.addWidget(self.hide_button)

        self.close_button = QPushButton("×")
        self.close_button.setObjectName("Ghost")
        self.close_button.setToolTip("접기 (앱은 트레이에 남습니다)")
        self.close_button.clicked.connect(self._request_hide)
        header_layout.addWidget(self.close_button)

        layout.addWidget(self.header)

        # 모드 ------------------------------------------------------------
        mode_row = QHBoxLayout()
        mode_row.setContentsMargins(0, 0, 0, 0)
        mode_row.setSpacing(6)
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        self._mode_buttons: dict[str, QPushButton] = {}
        for mode in MODES.values():
            button = QPushButton(mode.label)
            button.setObjectName("ModePill")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(mode.hint)
            button.clicked.connect(lambda _checked=False, mid=mode.id: self._on_mode_clicked(mid))
            self._mode_group.addButton(button)
            self._mode_buttons[mode.id] = button
            mode_row.addWidget(button)
        mode_row.addStretch(1)
        layout.addLayout(mode_row)

        # 대화 ------------------------------------------------------------
        self.chat = ChatArea(body)
        self.chat.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.chat.actionRequested.connect(self.actionRequested.emit)
        self.chat.settingsRequested.connect(self.settingsRequested.emit)
        layout.addWidget(self.chat, 1)

        # 입력 ------------------------------------------------------------
        composer = QHBoxLayout()
        composer.setContentsMargins(0, 0, 0, 0)
        composer.setSpacing(7)
        self.input = QLineEdit(body)
        self.input.setPlaceholderText(mode_of("game").placeholder)
        self.input.returnPressed.connect(self._on_send)
        composer.addWidget(self.input, 1)

        self.send_button = QPushButton("분석")
        self.send_button.setObjectName("Primary")
        self.send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_button.setToolTip("현재 화면을 찍어 분석합니다 (Enter)")
        self.send_button.clicked.connect(self._on_send)
        composer.addWidget(self.send_button)
        layout.addLayout(composer)

        # 상태 ------------------------------------------------------------
        status_row = QHBoxLayout()
        status_row.setContentsMargins(2, 0, 2, 0)
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        status_row.addWidget(self.status)
        status_row.addStretch(1)
        self.hotkey_hint = QLabel("")
        self.hotkey_hint.setObjectName("Muted")
        status_row.addWidget(self.hotkey_hint)
        layout.addLayout(status_row)

        self.body = body

    # --- 그리기 --------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        card = QRectF(
            SHADOW_MARGIN,
            SHADOW_MARGIN,
            self.width() - SHADOW_MARGIN * 2,
            self.height() - SHADOW_MARGIN * 2,
        )
        soft_shadow(painter, card, RADIUS_PANEL, spread=18, alpha=120)
        # 바깥으로 번지는 검푸른 테두리 빛
        painter.setPen(QPen(QColor(60, 107, 224, 60), 5.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(card.adjusted(1, 1, -1, -1), RADIUS_PANEL, RADIUS_PANEL)
        painter.setPen(QPen(QColor(BORDER), 1.0))
        painter.setBrush(panel_gradient(card))
        painter.drawRoundedRect(card, RADIUS_PANEL, RADIUS_PANEL)
        # 위쪽 가장자리의 은은한 하이라이트(아이콘의 빛 반사)
        highlight = QRectF(card.left() + RADIUS_PANEL * 0.6, card.top() + 1, card.width() - RADIUS_PANEL * 1.2, 1.6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(ACCENT))
        painter.setOpacity(0.22)
        painter.drawRoundedRect(highlight, 1, 1)
        painter.setOpacity(1.0)
        painter.end()

    # --- 동작 ----------------------------------------------------------------
    def _on_mode_clicked(self, mode_id: str) -> None:
        self.set_mode(mode_id)
        self.modeChanged.emit(mode_id)

    def set_mode(self, mode_id: str) -> None:
        mode = mode_of(mode_id)
        button = self._mode_buttons.get(mode.id)
        if button is not None:
            button.setChecked(True)
        self.input.setPlaceholderText(mode.placeholder)
        self.subtitle.setText(f"{mode.hint}")
        self.chat.set_factory_mode(mode.id)

    def _on_send(self) -> None:
        if self._busy:
            return
        text = self.input.text().strip()
        self.input.clear()
        self.analyzeRequested.emit(text)

    def _request_hide(self) -> None:
        self.hideRequested.emit()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.chat.set_busy(busy)
        self.send_button.setEnabled(not busy)
        self.input.setEnabled(not busy)
        self.send_button.setText("분석 중…" if busy else "분석")
        # 분석은 시작할 때의 모드로 돌아가므로, 진행 중에는 모드가 바뀌지 않게 잠근다.
        for button in self._mode_buttons.values():
            button.setEnabled(not busy)

    def set_factory_stage(self, stage_key: str | None) -> str:
        """분석 단계(analyze/review/merge/self…)에 맞춰 공장 동작을 바꾼다."""
        return self.chat.set_factory_stage(stage_key)

    def apply_opacity(self, value: float) -> None:
        self.setWindowOpacity(max(0.55, min(1.0, float(value))))

    def set_status(self, text: str) -> None:
        self.status.setText(text)

    def set_hotkey_hint(self, text: str) -> None:
        self.hotkey_hint.setText(text)

    # --- 편의 메서드 ---------------------------------------------------------
    def add_user(self, text: str, preview: QPixmap | None = None):
        return self.chat.add_user(text, preview)

    def start_typing(self, text: str = "화면을 읽는 중") -> None:
        self.chat.start_typing(text)

    def update_typing(self, text: str) -> None:
        self.chat.update_typing(text)

    def finish_typing(self) -> None:
        self.chat.finish_typing()

    def add_result(self, result: AnalysisResult) -> None:
        self.chat.add_result(result, self._action_specs)

    def add_error(self, message: str, hint: str = "", allow_settings: bool = False) -> None:
        self.chat.add_error(message, hint, allow_settings)

    def add_system(self, text: str) -> None:
        self.chat.add_system(text)

    def refresh_status(self) -> None:
        configured = self.config.configured()
        if not configured:
            self.set_status("AI 키 없음 · 설정에서 Gemini 무료 키를 넣어 주세요")
            return
        labels = []
        for provider_id in configured:
            label = {"gemini": "Gemini 무료", "openai": "GPT", "anthropic": "Claude"}.get(provider_id, provider_id)
            labels.append(label)
        cross = "교차 검증 켜짐" if len(configured) > 1 and self.config.prefs.get("auto_cross", True) else "자체 검증"
        self.set_status(" · ".join(labels) + f" · {cross}")

    # --- 위치 ----------------------------------------------------------------
    def show_near(self, anchor: QRect) -> None:
        """플로팅 아이콘 옆에 붙여 보여 준다(화면 밖으로 나가지 않게)."""
        screen = self.screen()
        area = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
        x = anchor.left() - self.width() + SHADOW_MARGIN
        if x < area.left():
            x = anchor.right() - SHADOW_MARGIN
        y = anchor.center().y() - self.height() // 2
        x = max(area.left() - SHADOW_MARGIN, min(x, area.right() - self.width() + SHADOW_MARGIN))
        y = max(area.top() - SHADOW_MARGIN, min(y, area.bottom() - self.height() + SHADOW_MARGIN))
        self.move(int(x), int(y))

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self._request_hide()
        super().keyPressEvent(event)

    def focus_input(self) -> None:
        self.input.setFocus(Qt.FocusReason.ShortcutFocusReason)
