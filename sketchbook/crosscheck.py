"""교차 검증 엔진.

흐름:
  1) 1차 분석 — 우선순위가 가장 높은(무료 Gemini 우선) 엔진이 화면을 읽는다.
  2) 교차 검증 — 키가 더 있는 다른 엔진들이 1차 분석을 검토한다(VERDICT/CONFIDENCE/FINAL).
  3) 합성 — 1차 엔진이 검증 의견을 반영해 최종 답변 하나로 정리한다.
키가 하나뿐이면 같은 모델의 2단계 자체 검증으로 대신한다(설정에서 끌 수 있음).

UI 없이도 돌아가도록 콜백(on_stage)으로 진행 상황만 알려 준다.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .capture import Capture
from .engines import BaseEngine, EngineError
from .prompts import (
    ReviewVerdict,
    build_analysis_prompt,
    build_self_review_prompt,
    build_review_prompt,
    build_synthesis_prompt,
    clean_answer,
    mode_of,
    parse_review,
    system_prompt,
)
import re

_CONF_RE = re.compile(r"CONFIDENCE\s*[:：]\s*(\d{1,3})", re.IGNORECASE)


class NoEngineError(RuntimeError):
    """키가 하나도 설정되지 않았을 때."""


@dataclass
class AnalysisResult:
    mode: str
    question: str
    final: str
    draft: str = ""
    verdicts: list[ReviewVerdict] = field(default_factory=list)
    confidence: int = 0
    engines: list[str] = field(default_factory=list)
    cross_verified: bool = False
    self_reviewed: bool = False
    elapsed: float = 0.0
    screen_meta: str = ""
    capture_size: str = ""
    warnings: list[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)

    @property
    def badge(self) -> str:
        if self.cross_verified:
            return "교차 검증"
        if self.self_reviewed:
            return "자체 검증"
        return "1차 분석"

    @property
    def evidence_label(self) -> str:
        """숫자 대신 보여 주는 검증 상태(사용자가 바로 이해하는 말)."""
        if self.cross_verified and self.verdicts:
            if any(v.verdict == "DISAGREE" for v in self.verdicts):
                return "검증 이견 있음"
            if any(v.verdict == "PARTIAL" for v in self.verdicts):
                return "일부 확인"
            if all(v.confidence < 60 for v in self.verdicts):
                return "확인 어려움"
            return "화면 근거 확인됨"
        if self.self_reviewed:
            return "자체 검증"
        return ""

    @property
    def engine_label(self) -> str:
        return " · ".join(self.engines) if self.engines else ""

    def verdict_summary(self) -> str:
        if not self.verdicts:
            return ""
        return " / ".join(f"{v.provider} {v.verdict} {v.confidence}%" for v in self.verdicts)


def _screen_meta(capture: Capture) -> str:
    w, h = capture.image.size
    sw, sh = capture.source_size
    stamp = time.strftime("%H:%M:%S", time.localtime(capture.captured_at))
    scaled = f" (원본 {sw}x{sh}에서 축소)" if (w, h) != (sw, sh) else ""
    return f"{w}x{h}{scaled}, 캡처 시각 {stamp}"


class CrossChecker:
    """여러 엔진을 엮어 '검증된 답'을 만드는 조정자."""

    def __init__(
        self,
        engines: dict[str, BaseEngine],
        auto_cross: bool = True,
        self_verify: bool = True,
        on_stage=None,
        hint_level: str = "hint",
    ) -> None:
        self.engines = engines
        self.auto_cross = auto_cross
        self.self_verify = self_verify
        self._on_stage = on_stage
        self.hint_level = hint_level or "hint"

    # --- 진행 알림 ------------------------------------------------------------
    def _stage(self, key: str, message: str) -> None:
        if self._on_stage:
            try:
                self._on_stage(key, message)
            except Exception:  # UI 콜백 오류로 분석이 죽지 않게
                pass

    # --- 메인 ----------------------------------------------------------------
    def run(
        self,
        capture: Capture,
        mode: str,
        question: str | None = None,
        hint_level: str | None = None,
    ) -> AnalysisResult:
        if not self.engines:
            raise NoEngineError("AI 엔진 키가 없습니다. 설정에서 Gemini 무료 키를 먼저 넣어 주세요.")

        started = time.time()
        primary_id, primary = next(iter(self.engines.items()))
        mode_obj = mode_of(mode)
        question = (question or "").strip()
        screen_meta = _screen_meta(capture)
        system = system_prompt(mode_obj.id, hint_level or self.hint_level)
        prompt = build_analysis_prompt(mode_obj.id, question, screen_meta)

        self._stage("analyze", f"{primary.label}가 화면을 읽는 중")
        draft = primary.generate(system, prompt, capture).text

        result = AnalysisResult(
            mode=mode_obj.id,
            question=question,
            final="",
            draft=draft,
            engines=[primary.label],
            screen_meta=screen_meta,
            capture_size=f"{capture.image.size[0]}x{capture.image.size[1]}",
        )

        verdicts: list[ReviewVerdict] = []
        if self.auto_cross:
            others = [(pid, eng) for pid, eng in self.engines.items() if pid != primary_id]
            for _, engine in others:
                self._stage("review", f"{engine.label}가 원본 화면과 대조하는 중")
                try:
                    reply = engine.generate(
                        "너는 다른 AI의 분석을 검증하는 검증자다. 1차 분석의 결론을 미리 믿지 않고 "
                        "원본 화면부터 다시 확인해 주장마다 근거를 대조한다.",
                        build_review_prompt(mode_obj.id, question, draft, f"{engine.label} 검증자"),
                        capture,
                    )
                    verdict = parse_review(reply.text, engine.label, engine.model)
                    self._soften_formal_agree(verdict)
                    if verdict.ok or verdict.notes:
                        verdicts.append(verdict)
                        result.engines.append(engine.label)
                except EngineError as exc:
                    result.warnings.append(f"{engine.label} 검증 실패: {exc}")

        if verdicts:
            self._stage("merge", "검증 의견을 하나로 합치는 중")
            try:
                synthesis = primary.generate(
                    "너는 여러 AI의 의견을 하나로 정리하는 편집자다.",
                    build_synthesis_prompt(
                        mode_obj.id,
                        question,
                        draft,
                        [f"[{v.provider} / {v.verdict} / {v.confidence}%]\n{v.raw}" for v in verdicts],
                    ),
                    capture,
                ).text
                answer = clean_answer(synthesis)
                if answer:
                    result.final = answer
                    result.confidence = self._parse_confidence(synthesis, verdicts)
                else:
                    result.warnings.append("합성 응답이 비어 1차 분석을 그대로 씁니다.")
            except EngineError as exc:
                result.warnings.append(f"합성 실패: {exc}")

            if not result.final:
                result.final = self._fallback_answer(verdicts, draft)
            result.cross_verified = True
            result.verdicts = verdicts

        elif self.auto_cross and len(self.engines) > 1:
            result.warnings.append("다른 엔진 검증이 모두 실패해 1차 분석을 자체 검증으로 다시 봅니다.")

        if not result.final and self.self_verify:
            self._stage("self", "한 번 더 스스로 검토하는 중")
            try:
                reply = primary.generate(
                    "너는 자기 답변을 냉정하게 검토하는 검증자다.",
                    build_self_review_prompt(mode_obj.id, question, draft),
                    capture,
                )
                verdict = parse_review(reply.text, primary.label, primary.model)
                self._soften_formal_agree(verdict)
                result.verdicts = [verdict]
                result.final = verdict.answer or clean_answer(reply.text) or draft
                result.confidence = verdict.confidence if verdict.answer else 70
                result.self_reviewed = True
            except EngineError as exc:
                result.warnings.append(f"자체 검증 실패: {exc}")

        if not result.final:
            result.final = draft
            result.confidence = 70

        result.elapsed = time.time() - started
        self._stage("done", "정리 완료")
        return result

    @staticmethod
    def _soften_formal_agree(verdict: ReviewVerdict) -> ReviewVerdict:
        """화면 근거 없이 '동의'만 한 판정은 확신도를 낮춰 표시한다.

        검증 모델이 실제로 대조하지 않고 AGREE 만 내놓는 경우를 걸러 내는 최소한의 장치다.
        """
        if verdict.verdict == "AGREE" and not verdict.notes.strip():
            verdict.confidence = min(verdict.confidence, 75)
            verdict.notes = "화면 근거를 적지 않은 동의(확신도 낮춤)"
        return verdict

    @staticmethod
    def _fallback_answer(verdicts: list[ReviewVerdict], draft: str) -> str:
        """합성이 실패했을 때 쓸 답을 고른다.

        1차 분석이 틀렸다고 본(DISAGREE) 검증자의 답을 먼저 쓰고, 없으면 확신도가 높은 쪽을 쓴다.
        """
        usable = [v for v in verdicts if v.ok]
        if not usable:
            return draft
        disagree = [v for v in usable if v.verdict == "DISAGREE"]
        if disagree:
            return max(disagree, key=lambda v: v.confidence).answer
        return max(usable, key=lambda v: v.confidence).answer

    @staticmethod
    def _parse_confidence(text: str, verdicts: list[ReviewVerdict]) -> int:
        match = _CONF_RE.search(text or "")
        if match:
            try:
                return max(0, min(100, int(match.group(1))))
            except ValueError:
                pass
        if verdicts:
            return int(sum(v.confidence for v in verdicts) / len(verdicts))
        return 0
