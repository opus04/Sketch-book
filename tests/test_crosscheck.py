"""교차 검증 파이프라인 테스트 (가짜 엔진)."""

from __future__ import annotations

from PIL import Image

from sketchbook.capture import Capture, encode_jpeg
from sketchbook.crosscheck import CrossChecker, NoEngineError
from sketchbook.engines import EngineError


class FakeEngine:
    def __init__(self, provider: str, label: str, *, behavior: str = "normal", fail_review: bool = False):
        self.provider = provider
        self.label = label
        self.model = f"{provider}-model"
        self.behavior = behavior
        self.fail_review = fail_review
        self.calls: list[str] = []

    def generate(self, system: str, prompt: str, capture=None):
        from sketchbook.engines import EngineReply

        if "검증자" in system:
            self.calls.append("review")
            if self.fail_review:
                raise EngineError(self.provider, "검토 실패(테스트)", kind="server")
            text = (
                "VERDICT: AGREE\nCONFIDENCE: 88\nNOTES: 수치가 화면과 일치\n"
                f"FINAL: {self.label}가 다듬은 최종 답변"
            )
        elif "편집자" in system:
            self.calls.append("synthesis")
            text = "CONFIDENCE: 91\nFINAL: 합쳐진 최종 답변입니다."
        else:
            self.calls.append("analyze")
            text = "1차 분석 초안입니다."
        return EngineReply(text=text, provider=self.provider, model=self.model, elapsed=0.01)


def make_capture() -> Capture:
    image = Image.new("RGB", (640, 360), (20, 22, 30))
    return Capture(image=image, jpeg=encode_jpeg(image, 80), monitor=1, source_size=(1920, 1080), captured_at=0.0)


def test_no_engines_raises() -> None:
    checker = CrossChecker({})
    try:
        checker.run(make_capture(), "game", "질문")
    except NoEngineError:
        pass
    else:
        raise AssertionError("NoEngineError 필요")


def test_single_engine_self_verification() -> None:
    gemini = FakeEngine("gemini", "Gemini")
    stages: list[str] = []
    checker = CrossChecker({"gemini": gemini}, auto_cross=True, self_verify=True, on_stage=lambda k, m: stages.append(k))
    result = checker.run(make_capture(), "game", "뭐 해?")

    assert result.cross_verified is False
    assert result.self_reviewed is True
    assert result.final == "Gemini가 다듬은 최종 답변"
    assert result.confidence == 88
    assert gemini.calls == ["analyze", "review"]
    assert "analyze" in stages and "self" in stages


def test_single_engine_without_self_verify_returns_draft() -> None:
    gemini = FakeEngine("gemini", "Gemini")
    checker = CrossChecker({"gemini": gemini}, auto_cross=True, self_verify=False)
    result = checker.run(make_capture(), "game", None)
    assert result.final == "1차 분석 초안입니다."
    assert result.self_reviewed is False
    assert result.cross_verified is False
    assert result.confidence == 70


def test_multi_engine_cross_verification() -> None:
    gemini = FakeEngine("gemini", "Gemini")
    gpt = FakeEngine("openai", "GPT")
    claude = FakeEngine("anthropic", "Claude")
    checker = CrossChecker({"gemini": gemini, "openai": gpt, "anthropic": claude})
    result = checker.run(make_capture(), "study", "이 오류 뭐야?")

    assert result.cross_verified is True
    assert result.final == "합쳐진 최종 답변입니다."
    assert result.confidence == 91
    assert len(result.verdicts) == 2
    assert [v.provider for v in result.verdicts] == ["GPT", "Claude"]
    assert result.engines == ["Gemini", "GPT", "Claude"]
    assert gemini.calls == ["analyze", "synthesis"]
    assert result.question == "이 오류 뭐야?"
    assert "1560" not in result.screen_meta  # 캡처 크기를 그대로 기록
    assert "640x360" in result.screen_meta


def test_reviewer_failure_falls_back_to_self_verification() -> None:
    gemini = FakeEngine("gemini", "Gemini")
    gpt = FakeEngine("openai", "GPT", fail_review=True)
    checker = CrossChecker({"gemini": gemini, "openai": gpt}, self_verify=True)
    result = checker.run(make_capture(), "game", None)

    assert result.cross_verified is False
    assert result.self_reviewed is True
    assert any("GPT" in w for w in result.warnings)
    assert result.final


def test_synthesis_failure_falls_back_to_best_verdict() -> None:
    class FlakyGemini(FakeEngine):
        def generate(self, system: str, prompt: str, capture=None):
            if "편집자" in system:
                self.calls.append("synthesis")
                raise EngineError("gemini", "합성 실패(테스트)", kind="server")
            return super().generate(system, prompt, capture)

    gemini = FlakyGemini("gemini", "Gemini")
    gpt = FakeEngine("openai", "GPT")
    checker = CrossChecker({"gemini": gemini, "openai": gpt})
    result = checker.run(make_capture(), "game", None)

    assert result.cross_verified is True
    assert "GPT" in result.final
    assert any("합성 실패" in w for w in result.warnings)


def test_auto_cross_disabled_uses_draft() -> None:
    gemini = FakeEngine("gemini", "Gemini")
    gpt = FakeEngine("openai", "GPT")
    checker = CrossChecker({"gemini": gemini, "openai": gpt}, auto_cross=False, self_verify=False)
    result = checker.run(make_capture(), "free", "설명해 줘")
    assert gpt.calls == []
    assert result.final == "1차 분석 초안입니다."


def test_result_badges() -> None:
    gemini = FakeEngine("gemini", "Gemini")
    result = CrossChecker({"gemini": gemini}).run(make_capture(), "game", None)
    assert result.badge == "자체 검증"
    result.cross_verified = True
    assert result.badge == "교차 검증"


def test_formal_agree_without_evidence_is_softened() -> None:
    class SilentAgree(FakeEngine):
        def generate(self, system: str, prompt: str, capture=None):
            from sketchbook.engines import EngineReply

            if "검증자" in system:
                self.calls.append("review")
                return EngineReply(
                    text="VERDICT: AGREE\nCONFIDENCE: 97\nFINAL: 그대로 좋아 보여.",
                    provider=self.provider,
                    model=self.model,
                    elapsed=0.01,
                )
            return super().generate(system, prompt, capture)

    gemini = FakeEngine("gemini", "Gemini")
    gpt = SilentAgree("openai", "GPT")
    result = CrossChecker({"gemini": gemini, "openai": gpt}).run(make_capture(), "game", None)
    verdict = result.verdicts[0]
    assert verdict.verdict == "AGREE"
    assert verdict.confidence == 75  # 근거 없는 동의는 확신도를 낮춰 표시
    assert "근거" in verdict.notes


def test_evidence_label_reflects_verdicts() -> None:
    gemini = FakeEngine("gemini", "Gemini")
    gpt = FakeEngine("openai", "GPT")
    result = CrossChecker({"gemini": gemini, "openai": gpt}).run(make_capture(), "game", None)
    assert result.evidence_label == "화면 근거 확인됨"

    from sketchbook.prompts import ReviewVerdict

    result.verdicts = [ReviewVerdict("GPT", "m", "DISAGREE", 70, "", "")]
    assert result.evidence_label == "검증 이견 있음"
    result.verdicts = [ReviewVerdict("GPT", "m", "PARTIAL", 70, "", "")]
    assert result.evidence_label == "일부 확인"


def test_fallback_prefers_disagree_answer() -> None:
    class FailingSynthesis(FakeEngine):
        def generate(self, system: str, prompt: str, capture=None):
            from sketchbook.engines import EngineError

            if "편집자" in system:
                raise EngineError("gemini", "합성 실패(테스트)", kind="server")
            return super().generate(system, prompt, capture)

    class DisagreeingGpt(FakeEngine):
        def generate(self, system: str, prompt: str, capture=None):
            from sketchbook.engines import EngineReply

            if "검증자" in system:
                return EngineReply(
                    text="VERDICT: DISAGREE\nCONFIDENCE: 64\nNOTES: 체력 30로 보임\nFINAL: 지금은 물러나야 해.",
                    provider=self.provider,
                    model=self.model,
                    elapsed=0.01,
                )
            return super().generate(system, prompt, capture)

    checker = CrossChecker({"gemini": FailingSynthesis("gemini", "Gemini"), "openai": DisagreeingGpt("openai", "GPT")})
    result = checker.run(make_capture(), "game", None)
    assert result.final == "지금은 물러나야 해."
    assert any("합성 실패" in w for w in result.warnings)
