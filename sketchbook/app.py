"""앱 조립: 플로팅 아이콘 + 패널 + 설정 + 트레이 + 전역 단축키."""

from __future__ import annotations

import logging
import sys
import time
from io import BytesIO

from PySide6.QtCore import QPoint
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import paths
from .actions import ActionRouter
from .capture import CaptureError, capture_screen
from .config import Config
from .hotkey import GlobalHotkey, hotkey_label
from .theme import app_font, base_qss
from .ui.floating_icon import FloatingIcon
from .ui.panel import AnalysisPanel
from .ui.settings_dialog import SettingsDialog
from .version import APP_NAME, __version__
from .worker import AnalysisWorker

log = logging.getLogger(__name__)


def pil_to_pixmap(image) -> QPixmap:
    buffer = BytesIO()
    image.save(buffer, "PNG")
    pixmap = QPixmap()
    pixmap.loadFromData(buffer.getvalue(), "PNG")
    return pixmap


class AppController:
    """앱의 두뇌: 위젯들을 엮고 분석 흐름을 관리한다."""

    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.config = Config()

        self.router = ActionRouter(confirmer=self._confirm, search_engine=str(self.config.prefs.get("search_engine", "google") or "google"))
        self.icon = FloatingIcon(self.config)
        self.panel = AnalysisPanel(self.config, self.router.specs())
        self.panel.setStyleSheet(base_qss())
        self.panel.apply_opacity(float(self.config.prefs.get("opacity", 0.98) or 0.98))
        self.panel.refresh_status()
        self.panel.set_hotkey_hint(hotkey_label(str(self.config.prefs.get("hotkey", "ctrl+shift+a"))))
        self.panel.set_mode(str(self.config.prefs.get("mode", "game")))

        self._worker: AnalysisWorker | None = None
        self._busy = False
        self._capture_excluded = False

        self._wire()
        self._setup_tray()
        self._setup_hotkey()
        self._first_run()

    # --- 연결 ----------------------------------------------------------------
    def _wire(self) -> None:
        self.icon.clicked.connect(self.toggle_panel)
        self.icon.settingsRequested.connect(self.open_settings)
        self.icon.quitRequested.connect(self.quit)
        self.icon.modeSelected.connect(self.set_mode)
        self.icon.opacitySelected.connect(self.set_opacity)
        self.icon.positionChanged.connect(self.save_icon_position)

        self.panel.analyzeRequested.connect(self.analyze)
        self.panel.modeChanged.connect(self.set_mode)
        self.panel.settingsRequested.connect(self.open_settings)
        self.panel.hideRequested.connect(self.hide_panel)
        self.panel.actionRequested.connect(self.run_action)

    def _setup_tray(self) -> None:
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon(str(paths.asset("app_icon.png")))
        self.tray = QSystemTrayIcon(icon, self.app)
        self.tray.setToolTip(f"{APP_NAME} — 화면을 함께 보는 AI")
        menu = QMenu()
        menu.setStyleSheet(base_qss())
        open_action = QAction("패널 열기 / 접기", menu)
        open_action.triggered.connect(self.toggle_panel)
        menu.addAction(open_action)
        settings_action = QAction("설정", menu)
        settings_action.triggered.connect(self.open_settings)
        menu.addAction(settings_action)
        menu.addSeparator()
        quit_action = QAction("종료", menu)
        quit_action.triggered.connect(self.quit)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_panel()

    def _setup_hotkey(self) -> None:
        spec = str(self.config.prefs.get("hotkey", "ctrl+shift+a"))
        self.hotkey = GlobalHotkey(spec)
        self.hotkey.activated.connect(self.toggle_panel)
        self.hotkey.failed.connect(self._on_hotkey_failed)
        self.hotkey.start()

    def _on_hotkey_failed(self, message: str) -> None:
        log.warning("hotkey: %s", message)
        self.panel.set_hotkey_hint("단축키 사용 불가 · 아이콘 클릭")

    def _first_run(self) -> None:
        has_key = bool(self.config.configured())
        if not has_key:
            self.panel.add_system(f"{APP_NAME} {__version__}")
            self.panel.add_error(
                "아직 AI 키가 없어서 화면을 읽을 수 없어요.",
                "Gemini 무료 키를 넣으면 바로 시작할 수 있어요. (카드 등록 없이 무료)",
                allow_settings=True,
            )
            self.show_panel()
        else:
            self.panel.add_system("화면을 찍어 물어보면 바로 분석해 줄게요.")

    # --- 창 ------------------------------------------------------------------
    def _exclude_from_capture(self) -> None:
        """패널·아이콘이 캡처에 찍히지 않게 한다.

        찍히면 AI가 Will의 이전 답변을 '화면 내용'으로 읽는다. Windows 10 2004 이상은
        SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)로 숨기지 않고 뺄 수 있고,
        지원하지 않으면 analyze() 에서 잠깐 숨겼다 찍는 방식으로 대신한다.
        """
        if sys.platform != "win32" or self._capture_excluded:
            return
        try:
            import ctypes

            user32 = ctypes.windll.user32
            flag = 0x11  # WDA_EXCLUDEFROMCAPTURE
            ok = True
            for widget in (self.panel, self.icon):
                try:
                    if not user32.SetWindowDisplayAffinity(int(widget.winId()), flag):
                        ok = False
                except Exception:
                    ok = False
            self._capture_excluded = ok
            log.info("캡처에서 제외: %s", ok)
        except Exception:
            self._capture_excluded = False

    def show_panel(self) -> None:
        if self.panel.isVisible():
            self.panel.raise_()
            return
        self.panel.resize(self.panel.size())
        self.panel.show_near(self.icon.frameGeometry())
        self.panel.show()
        self.panel.raise_()
        self._exclude_from_capture()

    def hide_panel(self) -> None:
        self.panel.hide()

    def toggle_panel(self) -> None:
        if self.panel.isVisible():
            self.hide_panel()
        else:
            self.show_panel()

    def save_icon_position(self, pos: QPoint) -> None:
        try:
            self.config.save(prefs={"pos_icon": {"x": pos.x(), "y": pos.y()}})
        except Exception as exc:  # 저장 실패는 치명적이지 않다
            log.warning("icon position save failed: %s", exc)

    def set_mode(self, mode_id: str) -> None:
        self.panel.set_mode(mode_id)
        self.icon.config.prefs["mode"] = mode_id
        try:
            self.config.save(prefs={"mode": mode_id})
        except Exception as exc:
            log.warning("mode save failed: %s", exc)

    def set_opacity(self, value: float) -> None:
        self.panel.apply_opacity(value)
        try:
            self.config.save(prefs={"opacity": round(float(value), 2)})
        except Exception as exc:
            log.warning("opacity save failed: %s", exc)

    # --- 설정 ----------------------------------------------------------------
    def open_settings(self) -> None:
        dialog = SettingsDialog(self.config, self.panel)
        dialog.applied.connect(self._on_settings_applied)
        dialog.exec()

    def _on_settings_applied(self) -> None:
        self.panel.apply_opacity(float(self.config.prefs.get("opacity", 0.98) or 0.98))
        self.icon.apply_scale(float(self.config.prefs.get("ui_scale", 1.0) or 1.0))
        self.panel.refresh_status()
        new_spec = str(self.config.prefs.get("hotkey", "ctrl+shift+a"))
        if new_spec != self.hotkey.spec:
            self.hotkey.stop()
            self.hotkey = GlobalHotkey(new_spec)
            self.hotkey.activated.connect(self.toggle_panel)
            self.hotkey.failed.connect(self._on_hotkey_failed)
            self.hotkey.start()
        self.panel.set_hotkey_hint(hotkey_label(new_spec))
        self.panel.add_system("설정을 저장했어요.")

    # --- 분석 ----------------------------------------------------------------
    def analyze(self, question: str = "") -> None:
        if self._busy:
            return
        if not self.config.configured():
            self.panel.add_error(
                "AI 키가 없어서 분석할 수 없어요.",
                "설정에서 Gemini 무료 키를 먼저 넣어 주세요.",
                allow_settings=True,
            )
            return

        monitor = int(self.config.prefs.get("monitor", 1) or 1)
        max_side = int(self.config.prefs.get("max_image_side", 1560) or 1560)
        quality = int(self.config.prefs.get("jpeg_quality", 85) or 85)
        hidden = False
        try:
            if not self._capture_excluded:
                # 캡처 제외가 안 되는 환경: 찰나에 숨기고 찍는다.
                hidden = True
                self.panel.hide()
                self.icon.hide()
                self.app.processEvents()
                time.sleep(0.12)
            capture = capture_screen(monitor=monitor, max_side=max_side, quality=quality)
        except CaptureError as exc:
            self.panel.add_error(str(exc), "다른 앱이 전체 화면을 독점하고 있으면 잠시 후 다시 시도해 주세요.")
            return
        except Exception as exc:
            self.panel.add_error(f"화면을 찍지 못했습니다: {exc}")
            return
        finally:
            if hidden:
                self.icon.show()
                self.panel.show()
                self.panel.raise_()

        self.panel.add_user(question or "지금 화면 봐 줘", pil_to_pixmap(capture.image))
        self.panel.start_typing("화면을 읽는 중")
        self.panel.set_factory_stage("analyze")
        self._set_busy(True)

        worker = AnalysisWorker(
            self.config,
            capture,
            str(self.config.prefs.get("mode", "game")),
            question,
        )
        worker.stage.connect(self.panel.update_typing)
        worker.stageKey.connect(self.panel.set_factory_stage)
        worker.succeeded.connect(self._on_analysis_ok)
        worker.failed.connect(self._on_analysis_failed)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.panel.set_busy(busy)
        self.icon.set_busy(busy)

    def _on_analysis_ok(self, result) -> None:
        self.panel.finish_typing()
        self.panel.add_result(result)
        self._set_busy(False)
        self._worker = None

    def _on_analysis_failed(self, message: str, hint: str) -> None:
        self.panel.finish_typing()
        self.panel.add_error(message, hint, allow_settings=("키" in message or "설정" in hint))
        self._set_busy(False)
        self._worker = None

    def run_action(self, action_id: str, result) -> None:
        outcome = self.router.run(action_id, result)
        self.panel.add_system(outcome.message)

    def _confirm(self, title: str, text: str) -> bool:
        box = QMessageBox(self.panel)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(QMessageBox.Icon.Question)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.button(QMessageBox.StandardButton.Yes).setText("열기")
        box.button(QMessageBox.StandardButton.No).setText("취소")
        box.setStyleSheet(base_qss())
        return box.exec() == QMessageBox.StandardButton.Yes

    # --- 종료 ----------------------------------------------------------------
    def stop_hotkey(self) -> None:
        try:
            self.hotkey.stop()
        except Exception:
            pass

    def quit(self) -> None:
        self.stop_hotkey()
        if self.tray is not None:
            self.tray.hide()
        self.icon.hide()
        self.panel.hide()
        self.app.quit()

    def start(self) -> None:
        self.icon.show()
        if self.panel.isVisible():
            self.panel.raise_()


def main(argv: list[str] | None = None) -> int:
    from .logsetup import setup_logging

    setup_logging()
    log.info("%s %s 시작", APP_NAME, __version__)

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setFont(app_font(10))

    icon_file = paths.asset("app_icon.ico")
    if not icon_file.exists():
        icon_file = paths.asset("app_icon.png")
    app.setWindowIcon(QIcon(str(icon_file)))

    guard = None
    try:
        from .single_instance import SingleInstance

        guard = SingleInstance()
        if not guard.acquire():
            log.info("이미 실행 중인 %s 이 있어 새로 띄우지 않습니다", APP_NAME)
            return 0
    except Exception:  # 잠금 실패로 앱이 못 뜨는 일은 없게
        log.warning("단일 실행 잠금을 건너뜁니다", exc_info=True)
        guard = None

    controller = AppController(app)
    if guard is not None:
        guard.activate = controller.show_panel
    controller.start()
    app.aboutToQuit.connect(controller.stop_hotkey)
    try:
        return app.exec()
    finally:
        if guard is not None:
            guard.close()
