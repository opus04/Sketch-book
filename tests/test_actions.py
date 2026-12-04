"""PC 액션(복사·검색·메모) 테스트."""

from __future__ import annotations

import tempfile
from pathlib import Path

from sketchbook.actions import ActionRouter
from sketchbook.crosscheck import AnalysisResult


def make_result(question: str = "이 상황에서 뭐 해야 해?") -> AnalysisResult:
    return AnalysisResult(
        mode="game",
        question=question,
        final="**한 줄 요약**\n- 항목 하나\n- 항목 둘",
        engines=["Gemini"],
        elapsed=1.2,
    )


def test_copy_writes_clipboard_without_confirmation() -> None:
    copied: list[str] = []
    router = ActionRouter(
        notes_file=Path(tempfile.mkdtemp()) / "notes.md",
        clipboard=lambda text: copied.append(text) or True,
    )
    outcome = router.run("copy", make_result())
    assert outcome.ok
    assert copied and "한 줄 요약" in copied[0]
    assert "*" not in copied[0]  # 마크다운 기호 제거


def test_copy_summary_is_short() -> None:
    copied: list[str] = []
    router = ActionRouter(
        notes_file=Path(tempfile.mkdtemp()) / "notes.md",
        clipboard=lambda text: copied.append(text) or True,
    )
    router.run("copy_summary", make_result())
    assert copied[0] == "한 줄 요약"


def test_search_requires_confirmation_and_respects_cancel() -> None:
    opened: list[str] = []
    asked: list[tuple[str, str]] = []

    def confirmer(title: str, text: str) -> bool:
        asked.append((title, text))
        return False

    router = ActionRouter(
        notes_file=Path(tempfile.mkdtemp()) / "notes.md",
        opener=lambda url: opened.append(url) or True,
        confirmer=confirmer,
    )
    outcome = router.run("search", make_result("발로란트 오멘 스모크 팁"))
    assert outcome.ok is False
    assert "취소" in outcome.message
    assert asked and "발로란트" in asked[0][1]
    assert opened == []


def test_search_opens_encoded_url_when_confirmed() -> None:
    opened: list[str] = []
    router = ActionRouter(
        notes_file=Path(tempfile.mkdtemp()) / "notes.md",
        opener=lambda url: opened.append(url) or True,
        confirmer=lambda title, text: True,
    )
    outcome = router.run("search", make_result("오멘 스모크"))
    assert outcome.ok
    assert opened[0].startswith("https://www.google.com/search?q=")
    assert "%" in opened[0]  # URL 인코딩


def test_naver_search_engine_option() -> None:
    router = ActionRouter(notes_file=Path(tempfile.mkdtemp()) / "n.md", search_engine="naver")
    assert router.search_url("테스트").startswith("https://search.naver.com/search.naver?query=")


def test_note_appends_with_header() -> None:
    notes = Path(tempfile.mkdtemp()) / "notes.md"
    router = ActionRouter(notes_file=notes)
    router.run("note", make_result("첫 질문"))
    router.run("note", make_result("둘째 질문"))
    text = notes.read_text(encoding="utf-8")
    assert text.startswith("# Sketchbook 메모")
    assert text.count("## ") == 2
    assert "첫 질문" in text and "둘째 질문" in text


def test_unknown_action_is_safe() -> None:
    router = ActionRouter(notes_file=Path(tempfile.mkdtemp()) / "n.md")
    outcome = router.run("nope", make_result())
    assert outcome.ok is False
    assert "알 수 없는" in outcome.message


def test_custom_action_registration() -> None:
    from sketchbook.actions import ActionOutcome, ActionSpec

    router = ActionRouter(notes_file=Path(tempfile.mkdtemp()) / "n.md")

    def handler(result) -> ActionOutcome:
        return ActionOutcome(True, "커스텀 실행됨")

    router.register(ActionSpec("custom", "커스텀"), handler)
    assert any(spec.id == "custom" for spec in router.specs())
    assert router.run("custom", make_result()).message == "커스텀 실행됨"


def test_query_falls_back_to_answer_when_no_question() -> None:
    router = ActionRouter(notes_file=Path(tempfile.mkdtemp()) / "n.md")
    assert router.build_query(make_result("")) == "한 줄 요약"
