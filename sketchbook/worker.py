"""분석 작업 스레드 (UI 를 막지 않도록)."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from .capture import Capture
from .config import Config
from .crosscheck import CrossChecker, NoEngineError
from .engines import EngineError, build_engines


class AnalysisWorker(QThread):
    """캡처 1장에 대한 분석·검증 파이프라인을 돌린다."""

    stage = Signal(str)
    stageKey = Signal(str)
    succeeded = Signal(object)
    failed = Signal(str, str)

    def __init__(
        self,
        config: Config,
        capture: Capture,
        mode: str,
        question: str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.capture = capture
        self.mode = mode
        self.question = question

    def run(self) -> None:  # pragma: no cover - 스레드/네트워크
        try:
            engines = build_engines(self.config)
            checker = CrossChecker(
                engines,
                auto_cross=bool(self.config.prefs.get("auto_cross", True)),
                self_verify=bool(self.config.prefs.get("self_verify", True)),
                on_stage=lambda key, message: self._stage(key, message),
                hint_level=str(self.config.prefs.get("hint_level", "hint") or "hint"),
            )
            result = checker.run(self.capture, self.mode, self.question)
        except NoEngineError as exc:
            self.failed.emit(str(exc), "설정에서 Gemini 무료 키를 먼저 넣어 주세요.")
            return
        except EngineError as exc:
            self.failed.emit(str(exc), exc.user_hint())
            return
        except Exception as exc:  # 방어적: 어떤 오류도 UI 에 알린다
            self.failed.emit(f"분석 중 문제가 생겼습니다: {exc}", "")
            return
        self.succeeded.emit(result)

    def _stage(self, key: str, message: str) -> None:
        """진행 문구와 단계 키를 함께 알린다(공장 로봇 동작이 단계를 따른다)."""
        self.stageKey.emit(str(key))
        self.stage.emit(message)
