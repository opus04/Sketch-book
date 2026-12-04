"""프롬프트 생성과 검증 응답 파싱 테스트."""

from __future__ import annotations

from sketchbook.prompts import (
    MODES,
    build_analysis_prompt,
    build_review_prompt,
    build_self_review_prompt,
    build_synthesis_prompt,
    clean_answer,
    extract_final,
    mode_of,
    parse_review,
)


def test_modes_have_korean_labels() -> None:
    assert set(MODES) == {"game", "study", "free"}
    assert MODES["game"].label == "게임"
    assert mode_of("nope").id == "game"  # 알 수 없는 값은 기본 모드


def test_analysis_prompt_contains_mode_question_and_meta() -> None:
    prompt = build_analysis_prompt("study", "이 오류 왜 나?", "1560x878, 캡처 시각 15:04")
    assert "[모드] 과제" in prompt
    assert "이 오류 왜 나?" in prompt
    assert "1560x878" in prompt
    assert "'- ' 항목" in prompt


def test_analysis_prompt_without_question_asks_for_priority() -> None:
    prompt = build_analysis_prompt("game", None, None)
    assert "(없음)" in prompt
    assert "가장 중요한 것" in prompt


def test_parse_review_full_format() -> None:
    text = (
        "VERDICT: PARTIAL\n"
        "CONFIDENCE: 81\n"
        "NOTES: 힐 팩 위치가 다르게 보임\n"
        "FINAL: 오른쪽 벽 뒤 힐 팩부터 챙기고, 궁은 아껴 둬."
    )
    verdict = parse_review(text, "GPT", "gpt-4o-mini")
    assert verdict.verdict == "PARTIAL"
    assert verdict.confidence == 81
    assert "힐 팩" in verdict.notes
    assert verdict.answer == "오른쪽 벽 뒤 힐 팩부터 챙기고, 궁은 아껴 둬."
    assert verdict.ok


def test_parse_review_tolerates_missing_fields() -> None:
    verdict = parse_review("그냥 문장만 있는 답변입니다.", "Claude", "claude")
    assert verdict.verdict == "PARTIAL"
    assert verdict.confidence == 60
    assert verdict.answer == "그냥 문장만 있는 답변입니다."


def test_parse_review_clamps_confidence() -> None:
    assert parse_review("CONFIDENCE: 250\nFINAL: 답").confidence == 100
    assert parse_review("CONFIDENCE: -3\nFINAL: 답").confidence == 0


def test_extract_final_without_marker_removes_meta_lines() -> None:
    text = "VERDICT: AGREE\nCONFIDENCE: 90\n본문만 남아야 합니다."
    assert extract_final(text) == "본문만 남아야 합니다."


def test_clean_answer_strips_answer_prefix() -> None:
    assert clean_answer("FINAL: 답변입니다") == "답변입니다"
    assert clean_answer("답변: 답변입니다") == "답변입니다"


def test_review_and_synthesis_prompts_include_draft() -> None:
    review = build_review_prompt("game", "뭐 해?", "1차 초안 내용", "GPT")
    assert "1차 초안 내용" in review
    assert "VERDICT" in review and "FINAL" in review
    assert "GPT" in review

    synthesis = build_synthesis_prompt("game", "뭐 해?", "초안", ["[GPT / AGREE]\n좋아요"])
    assert "초안" in synthesis
    assert "검증 의견" in synthesis
    assert "CONFIDENCE" in synthesis


def test_self_review_prompt_mentions_self() -> None:
    prompt = build_self_review_prompt("study", None, "초안")
    assert "자체 검증" in prompt
    assert "낯선 사람" in prompt  # 같은 모델의 되풀이를 줄이는 장치


def test_common_rules_guard_screen_instructions() -> None:
    prompt = build_analysis_prompt("game", None, None)
    from sketchbook.prompts import SYSTEM_PROMPTS

    system = SYSTEM_PROMPTS["game"]
    assert "지시문" in system  # 화면 속 지시를 따르지 않는다
    assert "캡처 한 장" in system  # 정지 화면의 한계를 밝힌다
    assert "민감" in system
    assert "[모드]" in prompt


def test_study_hint_level_changes_system_prompt() -> None:
    from sketchbook.prompts import DEFAULT_HINT_LEVEL, system_prompt

    base = system_prompt("study", None)
    assert "힌트" in base and "전체 코드 허용" not in base
    assert "전체 코드 허용" in system_prompt("study", "full")
    assert "짧은 코드 예시" in system_prompt("study", "fix")
    assert DEFAULT_HINT_LEVEL == "hint"
    # 다른 모드는 도움 수준을 붙이지 않는다
    assert "도움 수준" not in system_prompt("game", "full")


def test_parse_review_accepts_json() -> None:
    text = (
        "```json\n"
        '{"verdict": "disagree", "confidence": 42, "notes": ["체력 30이 아니라 80", "적 위치 확인 불가"],'
        ' "final": "지금은 물러나는 게 좋아 보여."}\n'
        "```"
    )
    verdict = parse_review(text, "Claude", "claude")
    assert verdict.verdict == "DISAGREE"
    assert verdict.confidence == 42
    assert "체력 30" in verdict.notes and " / " in verdict.notes
    assert verdict.answer == "지금은 물러나는 게 좋아 보여."


def test_parse_review_handles_single_line_meta() -> None:
    text = (
        "VERDICT: PARTIAL CONFIDENCE: 85 NOTES: 체력 수치가 다름 FINAL: 지금은 후퇴하는 게 좋아 보여."
    )
    verdict = parse_review(text)
    assert verdict.verdict == "PARTIAL"
    assert verdict.confidence == 85
    assert verdict.notes == "체력 수치가 다름"
    assert verdict.answer == "지금은 후퇴하는 게 좋아 보여."
