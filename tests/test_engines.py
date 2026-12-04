"""엔진(제공자) 요청/응답 처리 테스트 — 실제 네트워크는 쓰지 않는다."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest import mock

from PIL import Image

import sketchbook.engines as engines_module
from sketchbook.capture import Capture, encode_jpeg
from sketchbook.config import Config
from sketchbook.engines import (
    ClaudeEngine,
    EngineError,
    GeminiEngine,
    OpenAIEngine,
    build_engines,
)


class FakeResponse:
    def __init__(self, status_code: int, payload: dict | None = None, text: str | None = None) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text if text is not None else json.dumps(payload or {})

    def json(self) -> dict:
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class FakeSession:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []

    def post(self, url, headers=None, json=None, timeout=None):  # noqa: A002 - requests 시그니처
        self.calls.append({"url": url, "headers": headers or {}, "json": json, "timeout": timeout})
        if not self.responses:
            return FakeResponse(200, {"ok": True})
        return self.responses.pop(0)


def make_capture() -> Capture:
    image = Image.new("RGB", (320, 180), (12, 14, 20))
    jpeg = encode_jpeg(image, 80)
    return Capture(image=image, jpeg=jpeg, monitor=1, source_size=(1280, 720), captured_at=0.0)


def test_gemini_request_shape_and_parse() -> None:
    session = FakeSession(
        [FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "지금은 후퇴"}]}}]})]
    )
    engine = GeminiEngine("g-key", "gemini-2.5-flash", session=session)
    reply = engine.generate("시스템", "프롬프트", make_capture())

    assert reply.text == "지금은 후퇴"
    assert reply.provider == "gemini"
    call = session.calls[0]
    assert "models/gemini-2.5-flash:generateContent" in call["url"]
    assert call["headers"]["x-goog-api-key"] == "g-key"
    parts = call["json"]["contents"][0]["parts"]
    assert parts[0]["text"] == "프롬프트"
    assert parts[1]["inlineData"]["mimeType"] == "image/jpeg"
    assert call["json"]["systemInstruction"]["parts"][0]["text"] == "시스템"


def test_gemini_text_only_has_no_image_part() -> None:
    session = FakeSession([FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})])
    engine = GeminiEngine("k", "gemini-2.5-flash", session=session)
    engine.generate("s", "p", None)
    assert len(session.calls[0]["json"]["contents"][0]["parts"]) == 1


def test_gemini_blocked_response_raises_helpful_error() -> None:
    session = FakeSession([FakeResponse(200, {"promptFeedback": {"blockReason": "SAFETY"}})])
    engine = GeminiEngine("k", "m", session=session)
    try:
        engine.generate("s", "p", None)
    except EngineError as exc:
        assert exc.kind == "blocked"
        assert "SAFETY" in str(exc)
    else:
        raise AssertionError("EngineError 필요")


def test_openai_request_shape_and_parse() -> None:
    session = FakeSession([FakeResponse(200, {"choices": [{"message": {"content": "GPT 답변"}}]})])
    engine = OpenAIEngine("o-key", "gpt-4o-mini", session=session)
    reply = engine.generate("시스템", "질문", make_capture())

    assert reply.text == "GPT 답변"
    body = session.calls[0]["json"]
    assert body["model"] == "gpt-4o-mini"
    assert body["messages"][0]["role"] == "system"
    content = body["messages"][1]["content"]
    assert content[0]["type"] == "text"
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert session.calls[0]["headers"]["Authorization"] == "Bearer o-key"


def test_claude_request_shape_and_parse() -> None:
    session = FakeSession(
        [FakeResponse(200, {"content": [{"type": "text", "text": "Claude 답변"}]})]
    )
    engine = ClaudeEngine("c-key", "claude-sonnet-4-5", session=session)
    reply = engine.generate("시스템", "질문", make_capture())

    assert reply.text == "Claude 답변"
    headers = session.calls[0]["headers"]
    assert headers["x-api-key"] == "c-key"
    assert headers["anthropic-version"] == "2023-06-01"
    blocks = session.calls[0]["json"]["messages"][0]["content"]
    assert blocks[0]["type"] == "image"
    assert blocks[1]["type"] == "text"


def test_auth_error_mapping() -> None:
    session = FakeSession([FakeResponse(401, {"error": {"message": "invalid key"}})])
    engine = GeminiEngine("bad", "m", session=session)
    try:
        engine.generate("s", "p", None)
    except EngineError as exc:
        assert exc.kind == "auth" and exc.status == 401
        assert "Gemini" in str(exc)
        assert "키" in exc.user_hint()
    else:
        raise AssertionError("EngineError 필요")


def test_quota_error_retries_once() -> None:
    session = FakeSession([FakeResponse(429, {"error": {"message": "rate"}}), FakeResponse(429, {"error": {"message": "rate"}})])
    engine = GeminiEngine("k", "m", session=session)
    with mock.patch("sketchbook.engines.time.sleep", return_value=None):
        try:
            engine.generate("s", "p", None)
        except EngineError as exc:
            assert exc.kind == "quota"
            assert len(session.calls) == 2  # 재시도 1회
        else:
            raise AssertionError("EngineError 필요")


def test_empty_response_is_parse_error() -> None:
    session = FakeSession([FakeResponse(200, {"candidates": [{"content": {"parts": []}}]})])
    engine = GeminiEngine("k", "m", session=session)
    try:
        engine.generate("s", "p", None)
    except EngineError as exc:
        assert exc.kind == "parse"
    else:
        raise AssertionError("EngineError 필요")


def test_network_error_is_reported() -> None:
    class BrokenSession:
        def post(self, *args, **kwargs):
            raise engines_module.requests.RequestException("boom")

    engine = GeminiEngine("k", "m", session=BrokenSession())
    with mock.patch("sketchbook.engines.time.sleep", return_value=None):
        try:
            engine.generate("s", "p", None)
        except EngineError as exc:
            assert exc.kind == "network"
        else:
            raise AssertionError("EngineError 필요")


def test_build_engines_only_configured_and_in_priority_order() -> None:
    base = Path(tempfile.mkdtemp(prefix="sk-eng-"))
    config = Config(base_dir=base)
    config.save(keys={"gemini": "g", "anthropic": "c", "openai": ""}, prefs={"model_anthropic": "claude-haiku-4-5"})
    built = build_engines(config)
    assert list(built) == ["gemini", "anthropic"]
    assert built["anthropic"].model == "claude-haiku-4-5"
    assert built["gemini"].model == "gemini-2.5-flash"
