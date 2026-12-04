"""PC 액션 헬퍼.

분석 결과에 붙는 버튼(복사·검색·메모)을 담당한다.
- 앱 밖으로 나가는 동작(브라우저 열기)은 사용자 확인을 거친다.
- 클립보드 복사와 로컬 메모는 되돌리기 쉬우므로 바로 실행한다.
- 새 액션은 ``register()`` 로 추가하면 UI 에 자동으로 붙는다.
"""

from __future__ import annotations

import time
import urllib.parse
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import paths
from .markdown_lite import first_sentence, to_plain
from .version import APP_NAME


@dataclass(frozen=True)
class ActionSpec:
    id: str
    label: str
    needs_confirm: bool = False
    hint: str = ""


@dataclass
class ActionOutcome:
    ok: bool
    message: str


class ActionRouter:
    """결과 객체에 붙일 액션들을 모아 실행한다."""

    def __init__(
        self,
        notes_file: Path | None = None,
        opener: Callable[[str], bool] | None = None,
        clipboard: Callable[[str], bool] | None = None,
        confirmer: Callable[[str, str], bool] | None = None,
        search_engine: str = "google",
    ) -> None:
        self.notes_file = Path(notes_file) if notes_file else paths.notes_path()
        self._open = opener or self._default_open
        self._clipboard = clipboard
        self._confirm = confirmer
        self.search_engine = search_engine
        self._specs: list[ActionSpec] = [
            ActionSpec("copy", "답변 복사"),
            ActionSpec("copy_summary", "한 줄만 복사"),
            ActionSpec("search", "웹에서 더 찾아보기", needs_confirm=True),
            ActionSpec("note", "메모에 저장"),
        ]
        self._handlers: dict[str, Callable[[object], ActionOutcome]] = {
            "copy": self._copy,
            "copy_summary": self._copy_summary,
            "search": self._search,
            "note": self._note,
        }

    # --- 확장 지점 -----------------------------------------------------------
    def register(self, spec: ActionSpec, handler: Callable[[object], ActionOutcome]) -> None:
        self._specs.append(spec)
        self._handlers[spec.id] = handler

    def specs(self) -> list[ActionSpec]:
        return list(self._specs)

    # --- 실행 ----------------------------------------------------------------
    def run(self, action_id: str, result) -> ActionOutcome:
        handler = self._handlers.get(action_id)
        if handler is None:
            return ActionOutcome(False, f"알 수 없는 동작: {action_id}")
        try:
            return handler(result)
        except Exception as exc:  # 액션 실패로 앱이 죽지 않게
            return ActionOutcome(False, f"실행하지 못했습니다: {exc}")

    # --- 개별 액션 -----------------------------------------------------------
    def _copy(self, result) -> ActionOutcome:
        text = to_plain(getattr(result, "final", "") or "")
        if not text:
            return ActionOutcome(False, "복사할 답변이 없습니다.")
        ok = self._set_clipboard(text)
        return ActionOutcome(ok, "답변을 복사했습니다." if ok else "클립보드에 복사하지 못했습니다.")

    def _copy_summary(self, result) -> ActionOutcome:
        text = first_sentence(getattr(result, "final", "") or "", 120)
        if not text:
            return ActionOutcome(False, "복사할 요약이 없습니다.")
        ok = self._set_clipboard(text)
        return ActionOutcome(ok, "한 줄 요약을 복사했습니다." if ok else "클립보드에 복사하지 못했습니다.")

    def _search(self, result) -> ActionOutcome:
        query = self.build_query(result)
        if not query:
            return ActionOutcome(False, "검색어를 만들지 못했습니다.")
        url = self.search_url(query)
        if self._confirm and not self._confirm("웹에서 더 찾아보기", f"브라우저에서 검색할까요?\n\n{query}"):
            return ActionOutcome(False, "검색을 취소했습니다.")
        opened = bool(self._open(url))
        return ActionOutcome(opened, "브라우저에서 열었습니다." if opened else "브라우저를 열지 못했습니다.")

    def _note(self, result) -> ActionOutcome:
        text = to_plain(getattr(result, "final", "") or "")
        if not text:
            return ActionOutcome(False, "저장할 답변이 없습니다.")
        question = getattr(result, "question", "") or "(화면 분석)"
        stamp = time.strftime("%Y-%m-%d %H:%M")
        block = f"## {stamp} — {question}\n\n{text}\n\n"
        self.notes_file.parent.mkdir(parents=True, exist_ok=True)
        header = "" if self.notes_file.exists() else f"# {APP_NAME} 메모\n\n"
        with self.notes_file.open("a", encoding="utf-8") as fh:
            fh.write(header + block)
        return ActionOutcome(True, f"메모에 저장했습니다 ({self.notes_file.name})")

    # --- 도우미 --------------------------------------------------------------
    def build_query(self, result) -> str:
        question = (getattr(result, "question", "") or "").strip()
        if question:
            return question
        return first_sentence(getattr(result, "final", "") or "", 60)

    def search_url(self, query: str) -> str:
        q = urllib.parse.quote_plus(query)
        if self.search_engine == "naver":
            return f"https://search.naver.com/search.naver?query={q}"
        return f"https://www.google.com/search?q={q}"

    def _set_clipboard(self, text: str) -> bool:
        if self._clipboard:
            return bool(self._clipboard(text))
        try:
            from PySide6.QtWidgets import QApplication

            app = QApplication.instance()
            if app is None:
                return False
            app.clipboard().setText(text)
            return True
        except Exception:
            return False

    @staticmethod
    def _default_open(url: str) -> bool:
        return bool(webbrowser.open(url))
