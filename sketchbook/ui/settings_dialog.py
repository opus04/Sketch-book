"""설정 창: API 키 입력(.env 저장), 모델, 캡처/모양 설정, 연결 테스트."""

from __future__ import annotations

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import paths
from ..capture import CaptureError, available_monitors
from ..config import PROVIDERS, Config, ConfigError
from ..engines import ENGINE_CLASSES, EngineError
from ..hotkey import parse_hotkey
from ..theme import ACCENT_DARK, ERROR_ACCENT, OK_ACCENT, dialog_qss
from ..version import APP_NAME


class ProbeWorker(QThread):
    """키 연결 테스트(네트워크라서 별도 스레드)."""

    done = Signal(str, bool, str)

    def __init__(self, provider_id: str, key: str, model: str, parent=None) -> None:
        super().__init__(parent)
        self.provider_id = provider_id
        self.key = key
        self.model = model

    def run(self) -> None:  # pragma: no cover - 네트워크
        try:
            engine = ENGINE_CLASSES[self.provider_id](self.key, self.model)
            reply = engine.ping()
            self.done.emit(self.provider_id, True, f"연결됨 · {reply}")
        except EngineError as exc:
            self.done.emit(self.provider_id, False, f"{exc} {exc.user_hint()}".strip())
        except Exception as exc:  # 방어적
            self.done.emit(self.provider_id, False, f"연결 실패: {exc}")


class ProviderRow(QGroupBox):
    """제공자 하나의 키/모델/테스트 UI."""

    testRequested = Signal(str)

    def __init__(self, provider, config: Config, parent=None) -> None:
        super().__init__(provider.label, parent)
        self.provider = provider
        self._workers: list[ProbeWorker] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 14, 12, 10)
        layout.setSpacing(6)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(6)

        key_row = QHBoxLayout()
        key_row.setContentsMargins(0, 0, 0, 0)
        key_row.setSpacing(6)
        self.key_edit = QLineEdit(self)
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("API 키를 붙여 넣으세요")
        self.key_edit.setText(config.key(provider.id))
        key_row.addWidget(self.key_edit, 1)
        self.reveal = QPushButton("보기")
        self.reveal.setObjectName("Chip")
        self.reveal.setCheckable(True)
        self.reveal.toggled.connect(self._toggle_reveal)
        key_row.addWidget(self.reveal)
        form.addRow("API 키", key_row)

        self.model_edit = QLineEdit(self)
        self.model_edit.setText(config.model(provider.id))
        form.addRow("모델", self.model_edit)

        layout.addLayout(form)

        links = QHBoxLayout()
        links.setContentsMargins(0, 0, 0, 0)
        self.test_button = QPushButton("연결 테스트")
        self.test_button.setObjectName("Chip")
        self.test_button.clicked.connect(lambda: self.testRequested.emit(provider.id))
        links.addWidget(self.test_button)

        self.key_link = QLabel(f'<a href="{provider.key_url}" style="color:{ACCENT_DARK};">무료 키 발급 페이지 열기</a>')
        self.key_link.setOpenExternalLinks(True)
        links.addWidget(self.key_link)
        links.addStretch(1)
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        links.addWidget(self.status)
        layout.addLayout(links)

        note = QLabel(provider.note)
        note.setObjectName("Muted")
        layout.addWidget(note)

    def _toggle_reveal(self, shown: bool) -> None:
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Normal if shown else QLineEdit.EchoMode.Password)
        self.reveal.setText("숨기기" if shown else "보기")

    def values(self) -> tuple[str, str]:
        return self.key_edit.text().strip(), self.model_edit.text().strip()

    def set_status(self, text: str, ok: bool) -> None:
        color = OK_ACCENT if ok else ERROR_ACCENT
        self.status.setText(f'<span style="color:{color};">{text}</span>')


class SettingsDialog(QDialog):
    """설정 창. 저장하면 ``applied`` 시그널."""

    applied = Signal()

    def __init__(self, config: Config, parent=None) -> None:
        super().__init__(parent)
        self.config = config
        self._rows: dict[str, ProviderRow] = {}
        self._probe: ProbeWorker | None = None

        self.setWindowTitle(f"{APP_NAME} 설정")
        self.setStyleSheet(dialog_qss())
        self.setMinimumWidth(560)
        icon = QPixmap(str(paths.asset("app_icon.png")))
        if not icon.isNull():
            self.setWindowIcon(icon)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("설정")
        title.setObjectName("Title")
        header.addWidget(title)
        header.addStretch(1)
        env_note = QLabel(f"키는 {paths.env_path().name} 에만 저장됩니다")
        env_note.setObjectName("Muted")
        header.addWidget(env_note)
        layout.addLayout(header)

        tabs = QTabWidget(self)
        tabs.addTab(self._build_engines_tab(), "AI 엔진")
        tabs.addTab(self._build_behavior_tab(), "동작 · 모양")
        layout.addWidget(tabs, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("취소")
        cancel.setObjectName("Chip")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        save = QPushButton("저장")
        save.setObjectName("Primary")
        save.clicked.connect(self._save)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def _build_engines_tab(self) -> QWidget:
        page = QWidget(self)
        scroll = QVBoxLayout(page)
        scroll.setContentsMargins(12, 12, 12, 12)
        scroll.setSpacing(10)

        intro = QLabel(
            "Gemini 무료 키 하나면 바로 시작할 수 있어요. GPT·Claude 키를 더 넣으면 "
            "분석을 서로 검토하는 교차 검증이 자동으로 켜집니다."
        )
        intro.setWordWrap(True)
        intro.setObjectName("Muted")
        scroll.addWidget(intro)

        for provider in PROVIDERS:
            row = ProviderRow(provider, self.config, page)
            row.testRequested.connect(self._test_provider)
            self._rows[provider.id] = row
            scroll.addWidget(row)

        scroll.addStretch(1)
        return page

    def _build_behavior_tab(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        capture_box = QGroupBox("화면 캡처", page)
        form = QFormLayout(capture_box)
        form.setContentsMargins(12, 14, 12, 10)
        form.setSpacing(8)

        self.monitor_combo = QComboBox(capture_box)
        for item in self._monitor_items():
            self.monitor_combo.addItem(item["label"], item["index"])
        current_monitor = int(self.config.prefs.get("monitor", 1) or 1)
        index = self.monitor_combo.findData(current_monitor)
        self.monitor_combo.setCurrentIndex(max(0, index))
        form.addRow("모니터", self.monitor_combo)

        self.max_side = QSpinBox(capture_box)
        self.max_side.setRange(800, 2560)
        self.max_side.setSingleStep(80)
        self.max_side.setValue(int(self.config.prefs.get("max_image_side", 1560) or 1560))
        self.max_side.setSuffix(" px")
        form.addRow("보내는 이미지 긴 변", self.max_side)
        layout.addWidget(capture_box)

        look_box = QGroupBox("아이콘 · 패널", page)
        look_form = QFormLayout(look_box)
        look_form.setContentsMargins(12, 14, 12, 10)
        look_form.setSpacing(8)

        self.opacity = QSlider(Qt.Orientation.Horizontal, look_box)
        self.opacity.setRange(60, 100)
        self.opacity.setValue(int(float(self.config.prefs.get("opacity", 0.98)) * 100))
        self.opacity_value = QLabel(f"{self.opacity.value()}%")
        self.opacity.valueChanged.connect(lambda v: self.opacity_value.setText(f"{v}%"))
        opacity_row = QHBoxLayout()
        opacity_row.addWidget(self.opacity, 1)
        opacity_row.addWidget(self.opacity_value)
        look_form.addRow("패널 투명도", opacity_row)

        self.scale = QSlider(Qt.Orientation.Horizontal, look_box)
        self.scale.setRange(80, 150)
        self.scale.setValue(int(float(self.config.prefs.get("ui_scale", 1.0)) * 100))
        self.scale_value = QLabel(f"{self.scale.value()}%")
        self.scale.valueChanged.connect(lambda v: self.scale_value.setText(f"{v}%"))
        scale_row = QHBoxLayout()
        scale_row.addWidget(self.scale, 1)
        scale_row.addWidget(self.scale_value)
        look_form.addRow("아이콘·글자 크기", scale_row)

        self.hotkey_edit = QLineEdit(look_box)
        self.hotkey_edit.setText(str(self.config.prefs.get("hotkey", "ctrl+shift+a")))
        self.hotkey_edit.setPlaceholderText("ctrl+shift+a")
        look_form.addRow("전역 단축키", self.hotkey_edit)

        self.hint_level = QComboBox(look_box)
        self.hint_level.addItem("힌트만 (스스로 고치기)", "hint")
        self.hint_level.addItem("수정 방향 + 짧은 예시", "fix")
        self.hint_level.addItem("전체 코드도 허용", "full")
        hint_index = self.hint_level.findData(str(self.config.prefs.get("hint_level", "hint")))
        self.hint_level.setCurrentIndex(max(0, hint_index))
        self.hint_level.setToolTip("과제 모드에서 AI가 얼마나 자세히 알려 줄지 고릅니다")
        look_form.addRow("과제 도움 수준", self.hint_level)

        self.self_verify = QCheckBox("키가 하나여도 2단계 자체 검증하기", look_box)
        self.self_verify.setChecked(bool(self.config.prefs.get("self_verify", True)))
        look_form.addRow("", self.self_verify)

        self.auto_cross = QCheckBox("키가 여러 개면 자동 교차 검증", look_box)
        self.auto_cross.setChecked(bool(self.config.prefs.get("auto_cross", True)))
        look_form.addRow("", self.auto_cross)

        layout.addWidget(look_box)
        layout.addStretch(1)
        return page

    def _monitor_items(self) -> list[dict]:
        try:
            return available_monitors()
        except CaptureError:
            return [{"index": i, "label": f"모니터 {i}"} for i in range(0, 4)]

    # --- 연결 테스트 ---------------------------------------------------------
    def _test_provider(self, provider_id: str) -> None:
        row = self._rows[provider_id]
        key, model = row.values()
        if not key:
            row.set_status("키를 먼저 넣어 주세요", False)
            return
        if not model:
            row.set_status("모델 이름이 비어 있어요", False)
            return
        row.test_button.setEnabled(False)
        row.set_status("확인 중…", True)
        worker = ProbeWorker(provider_id, key, model, self)
        worker.done.connect(self._on_probe_done)
        worker.finished.connect(worker.deleteLater)
        self._probe = worker
        worker.start()

    def _on_probe_done(self, provider_id: str, ok: bool, message: str) -> None:
        row = self._rows.get(provider_id)
        if row is None:
            return
        row.test_button.setEnabled(True)
        row.set_status(message, ok)

    # --- 저장 ----------------------------------------------------------------
    def _save(self) -> None:
        try:
            parse_hotkey(self.hotkey_edit.text())
        except ValueError as exc:
            QMessageBox.warning(self, "단축키 확인", f"{exc}\n예: ctrl+shift+a")
            return

        keys = {pid: row.values()[0] for pid, row in self._rows.items()}
        prefs = {
            "monitor": int(self.monitor_combo.currentData() or 1),
            "max_image_side": int(self.max_side.value()),
            "opacity": round(self.opacity.value() / 100.0, 2),
            "ui_scale": round(self.scale.value() / 100.0, 2),
            "hotkey": self.hotkey_edit.text().strip().lower(),
            "hint_level": str(self.hint_level.currentData() or "hint"),
            "self_verify": bool(self.self_verify.isChecked()),
            "auto_cross": bool(self.auto_cross.isChecked()),
        }
        for pid, row in self._rows.items():
            prefs[f"model_{pid}"] = row.values()[1]
        try:
            self.config.save(keys=keys, prefs=prefs)
        except ConfigError as exc:
            QMessageBox.critical(self, "저장 실패", str(exc))
            return
        self.applied.emit()
        self.accept()
