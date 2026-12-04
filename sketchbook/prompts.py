"""모드별 프롬프트와 검증 응답 파싱.

프롬프트는 한국어로 짧고 분명하게 쓴다. 모델이 형식을 지키도록
출력 형식(VERDICT/CONFIDENCE/FINAL)을 명시하고, 파서는 형식이 조금
어긋나도 최대한 읽어 낸다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Mode:
    id: str
    label: str
    hint: str
    placeholder: str


MODES: dict[str, Mode] = {
    "game": Mode(
        id="game",
        label="게임",
        hint="지금 상황과 다음 수를 짚어 줍니다",
        placeholder="예) 이 상황에서 뭘 해야 해?",
    ),
    "study": Mode(
        id="study",
        label="과제",
        hint="코드 오류·문서 요약·풀이 힌트",
        placeholder="예) 이 오류 왜 나는 거야?",
    ),
    "free": Mode(
        id="free",
        label="질문",
        hint="화면을 근거로 자유롭게 질문",
        placeholder="예) 화면에 있는 이거 설명해 줘",
    ),
}
DEFAULT_MODE = "game"


def mode_of(mode_id: str | None) -> Mode:
    return MODES.get(mode_id or DEFAULT_MODE, MODES[DEFAULT_MODE])


COMMON_RULES = (
    "규칙:\n"
    "- 화면에 실제로 보이는 것만 근거로 말한다. 없으면 '화면에서는 확인 안 됨'이라고 쓴다.\n"
    "- 숫자(점수, 체력, 골드, 시간, 오류 줄 번호)는 보이면 그대로 인용한다.\n"
    "- 한국어 반말로, 짧게. 인사말·사과·이모지는 쓰지 않는다.\n"
    "- 출력은 아래 형식을 지킨다: 첫 줄에 한 줄 요약, 그다음 '- ' 로 시작하는 짧은 항목 2~4개,"
    " 필요하면 마지막에 '다음에 볼 것' 한 줄.\n"
    "- 굵게는 **이렇게** 표시한다."
)

SYSTEM_PROMPTS: dict[str, str] = {
    "game": (
        "너는 사용자가 게임하는 화면을 옆에서 같이 보는 코치다.\n"
        "지금 이 순간 이겨야 할 판단에 집중한다: 위치, 체력/자원, 상대 수, 목표물, 남은 시간.\n"
        "게임 이름을 알 수 있으면 밝히고, 모르면 '무슨 게임인지는 화면만으로 애매함'이라고 쓴다.\n"
        "추측을 단정하지 말고, '~하는 게 좋아 보임'처럼 근거 있는 제안을 한다.\n" + COMMON_RULES
    ),
    "study": (
        "너는 사용자의 과제와 코딩을 돕는 조수다. 화면의 코드·문서·문제지를 읽고 돕는다.\n"
        "오류가 보이면 원문 메시지와 파일/줄을 그대로 인용하고, 원인을 한 문장으로 설명한 뒤"
        " 바로 고칠 수 있는 수정이나 다음 확인 순서를 제시한다.\n"
        "학습을 돕는 게 목적이므로, 사용자가 '전체 코드/정답'을 분명히 요청하지 않았다면"
        " 정답을 통째로 주기보다 스스로 고칠 수 있는 힌트를 준다.\n" + COMMON_RULES
    ),
    "free": (
        "너는 사용자의 화면을 함께 보는 조수다. 화면 내용을 근거로 질문에 정확히 답한다.\n"
        "질문이 비어 있으면 화면에서 가장 중요한 것 하나를 골라 짚어 준다.\n" + COMMON_RULES
    ),
}


def build_analysis_prompt(
    mode_id: str,
    question: str | None = None,
    screen_meta: str | None = None,
) -> str:
    """1차 분석 요청 프롬프트(이미지와 함께 보낸다)."""
    mode = mode_of(mode_id)
    parts = [f"[모드] {mode.label} — {mode.hint}"]
    if screen_meta:
        parts.append(f"[화면] {screen_meta}")
    ask = (question or "").strip()
    if ask:
        parts.append(f"[사용자 질문] {ask}")
    else:
        parts.append("[사용자 질문] (없음) 지금 화면에서 가장 중요한 것부터 짚어 줘.")
    parts.append(
        "[요청] 위 화면을 보고 바로 쓸 수 있는 답을 줘. "
        "첫 줄은 한 줄 요약, 그다음 '- ' 항목 2~4개. 250자 안쪽으로 짧게."
    )
    return "\n".join(parts)


REVIEW_FORMAT = (
    "출력 형식(반드시 이대로, 다른 말은 붙이지 않는다):\n"
    "VERDICT: AGREE | PARTIAL | DISAGREE 중 하나\n"
    "CONFIDENCE: 0~100 사이 숫자\n"
    "NOTES: 고친 점이나 남은 의문을 한두 줄로\n"
    "FINAL: 사용자가 바로 읽을 최종 답변(1차 분석을 검토해 더 정확하게 다듬은 문장)"
)


def build_review_prompt(
    mode_id: str,
    question: str | None,
    draft: str,
    reviewer_label: str = "검증 AI",
) -> str:
    """다른 모델에게 1차 분석을 검토시키는 프롬프트."""
    mode = mode_of(mode_id)
    ask = (question or "").strip() or "(질문 없음 — 화면 분석)"
    return (
        f"너는 {reviewer_label}로서, 다른 AI가 화면을 보고 내놓은 1차 분석을 검토하는 검증자다.\n"
        f"[모드] {mode.label}\n[사용자 질문] {ask}\n\n"
        f"[1차 분석]\n{draft.strip()}\n\n"
        "검토 기준: 화면과 어긋난 사실, 화면에 없는 내용을 지어낸 부분, 빠뜨린 중요한 정보,"
        " 실행하기 어려운 조언. 고칠 게 없으면 AGREE 로 인정한다.\n"
        "네가 새로운 추측을 만들어 넣지는 마라. 화면으로 확인되는 것만 반영한다.\n\n" + REVIEW_FORMAT
    )


def build_synthesis_prompt(
    mode_id: str,
    question: str | None,
    draft: str,
    verdicts: Iterable[str],
) -> str:
    """1차 분석 + 검증 의견을 하나로 합치는 프롬프트."""
    mode = mode_of(mode_id)
    ask = (question or "").strip() or "(질문 없음 — 화면 분석)"
    joined = "\n\n".join(v.strip() for v in verdicts if v and v.strip())
    return (
        "너는 여러 AI의 의견을 하나로 정리하는 편집자다.\n"
        f"[모드] {mode.label}\n[사용자 질문] {ask}\n\n"
        f"[1차 분석]\n{draft.strip()}\n\n[검증 의견들]\n{joined}\n\n"
        "검증 의견을 반영해 최종 답변 하나를 만들어라. 의견이 어긋나면 화면 근거가 분명한 쪽을 택하고,"
        " 확실하지 않으면 '확실하지 않음'을 짧게 밝힌다. 1차 분석의 좋은 표현은 살린다.\n"
        "길이는 300자 안쪽, 첫 줄 요약 + '- ' 항목 2~4개.\n\n"
        "출력 형식:\n"
        "CONFIDENCE: 0~100 사이 숫자\n"
        "FINAL: 최종 답변"
    )


def build_self_review_prompt(mode_id: str, question: str | None, draft: str) -> str:
    """키가 하나뿐일 때, 같은 모델에게 스스로 검토하게 하는 프롬프트."""
    return build_review_prompt(
        mode_id,
        question,
        draft,
        reviewer_label="같은 모델의 2차 검토자(자체 검증)",
    )


# --- 파싱 --------------------------------------------------------------------
_VERDICT_RE = re.compile(r"VERDICT\s*[:：]\s*(AGREE|PARTIAL|DISAGREE)", re.IGNORECASE)
_CONF_RE = re.compile(r"CONFIDENCE\s*[:：]\s*(-?\d{1,4})", re.IGNORECASE)
_FINAL_RE = re.compile(r"FINAL\s*[:：]\s*", re.IGNORECASE)
_NOTES_RE = re.compile(r"NOTES?\s*[:：]\s*(.+?)(?=\n[A-Z ]{3,}\s*[:：]|\Z)", re.IGNORECASE | re.DOTALL)


@dataclass
class ReviewVerdict:
    provider: str
    model: str
    verdict: str = "PARTIAL"
    confidence: int = 60
    notes: str = ""
    answer: str = ""
    raw: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.answer.strip())

    def label(self) -> str:
        return f"{self.provider} {self.verdict} · {self.confidence}%"


def extract_final(text: str) -> str:
    """``FINAL:`` 뒤쪽 본문만 잘라 낸다. 없으면 앞부분의 메타 줄을 지운다."""
    if not text:
        return ""
    match = _FINAL_RE.search(text)
    if match:
        return text[match.end() :].strip()
    lines = [
        line
        for line in text.splitlines()
        if not re.match(r"^\s*(VERDICT|CONFIDENCE|NOTES?)\s*[:：]", line, re.IGNORECASE)
    ]
    return "\n".join(lines).strip()


def parse_review(text: str, provider: str = "", model: str = "") -> ReviewVerdict:
    raw = text or ""
    verdict_match = _VERDICT_RE.search(raw)
    conf_match = _CONF_RE.search(raw)
    notes_match = _NOTES_RE.search(raw)
    confidence = 60
    if conf_match:
        try:
            confidence = max(0, min(100, int(conf_match.group(1))))
        except ValueError:
            confidence = 60
    return ReviewVerdict(
        provider=provider,
        model=model,
        verdict=(verdict_match.group(1).upper() if verdict_match else "PARTIAL"),
        confidence=confidence,
        notes=(notes_match.group(1).strip() if notes_match else ""),
        answer=extract_final(raw),
        raw=raw,
    )


def clean_answer(text: str) -> str:
    """모델 답변에서 형식용 꼬리표를 걷어 낸다."""
    cleaned = extract_final(text or "")
    cleaned = re.sub(r"^\s*(FINAL|답변)\s*[:：]\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()
