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
    SYSTEM_PROMPTS,
    build_analysis_prompt,
    build_self_review_prompt,
    build_review_prompt,
    build_synthesis_prompt,
    clean_answer,
    mode_of,
    parse_review,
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
    ) -> None:
        self.engines = engines
        self.auto_cross = auto_cross
        self.self_verify = self_verify
        self._on_stage = on_stage

    # --- 진행 알림 ------------------------------------------------------------
    def _stage(self, key: str, message: str) -> None:
        if self._on_stage:
            try:
                self._on_stage(key, message)
            except Exception:  # UI 콜백 오류로 분석이 죽지 않게
                pass

    # --- 메인 ----------------------------------------------------------------
    def run(self, capture: Capture, mode: str, question: str | None = None) -> AnalysisResult:
        if not self.engines:
            raise NoEngineError("AI 엔진 키가 없습니다. 설정에서 Gemini 무료 키를 먼저 넣어 주세요.")

        started = time.time()
        primary_id, primary = next(iter(self.engines.items()))
        mode_obj = mode_of(mode)
        question = (question or "").strip()
        screen_meta = _screen_meta(capture)
        system = SYSTEM_PROMPTS[mode_obj.id]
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
                self._stage("review", f"{engine.label}가 1차 분석을 검토하는 중")
                try:
                    reply = engine.generate(
                        "너는 다른 AI의 분석을 검증하는 검증자다. 화면 근거만 사용한다.",
                        build_review_prompt(mode_obj.id, question, draft, f"{engine.label} 검증자"),
                        capture,
                    )
                    verdict = parse_review(reply.text, engine.label, engine.model)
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
                best = max(verdicts, key=lambda v: (v.ok, v.confidence))
                result.final = best.answer or draft
            result.cross_verified = True
            result.verdicts = verdicts

        elif self.auto_cross and len(self.engines) > 1:
            result.warnings.append("다른 엔진의 검증에 모두 실패해 1차 분석만 표시합니다.")

        if not result.final and self.self_verify:
            self._stage("self", "한 번 더 스스로 검토하는 중")
            try:
                reply = primary.generate(
                    "너는 자기 답변을 냉정하게 검토하는 검증자다.",
                    build_self_review_prompt(mode_obj.id, question, draft),
                    capture,
                )
                verdict = parse_review(reply.text, primary.label, primary.model)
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
