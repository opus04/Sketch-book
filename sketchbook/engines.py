"""AI 엔진(제공자) 클라이언트.

SDK 없이 ``requests`` 로 REST API 를 직접 호출한다(설치가 가볍고 실패 지점이 적다).
- Gemini   : 무료 티어로 시작하는 기본 엔진, 이미지 입력 지원
- OpenAI   : GPT 계열
- Anthropic: Claude 계열

모든 엔진은 ``generate(system, prompt, capture)`` 하나로 쓴다.
키가 없거나 응답이 깨졌을 때는 ``EngineError`` 로 이유를 한국어로 알려 준다.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import requests

from .capture import Capture
from .config import PROVIDER_BY_ID, Config

DEFAULT_TIMEOUT = 90
MAX_OUTPUT_TOKENS = 1400


class EngineError(RuntimeError):
    """엔진 호출 실패. ``kind`` 로 원인을 구분한다."""

    def __init__(
        self,
        provider: str,
        message: str,
        status: int | None = None,
        kind: str = "error",
        detail: str = "",
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.status = status
        self.kind = kind  # auth | quota | network | server | parse | blocked | config | error
        self.detail = detail

    def user_hint(self) -> str:
        if self.kind == "auth":
            return "설정에서 API 키를 다시 확인해 주세요."
        if self.kind == "quota":
            return "잠시 뒤에 다시 시도하거나 다른 엔진 키를 넣어 주세요."
        if self.kind == "network":
            return "인터넷 연결을 확인해 주세요."
        if self.kind == "config":
            return "설정에서 키를 넣어 주세요."
        return ""


@dataclass
class EngineReply:
    text: str
    provider: str
    model: str
    elapsed: float = 0.0
    usage: dict | None = None

    @property
    def name(self) -> str:
        return f"{PROVIDER_BY_ID[self.provider].label} {self.model}" if self.provider in PROVIDER_BY_ID else self.model


def _status_message(label: str, status: int, body: str) -> tuple[str, str]:
    """HTTP 상태 → (사용자 메시지, kind)."""
    snippet = (body or "").strip().replace("\n", " ")[:180]
    if status in (401, 403):
        return f"{label} 키가 올바르지 않거나 권한이 없습니다. ({status})", "auth"
    if status == 404:
        return f"{label} 모델 이름이나 주소를 찾지 못했습니다. ({status}) {snippet}", "config"
    if status == 429:
        return f"{label} 사용 한도를 넘었습니다. ({status})", "quota"
    if 500 <= status < 600:
        return f"{label} 서버가 잠시 응답하지 않습니다. ({status})", "server"
    return f"{label} 요청이 거부되었습니다. ({status}) {snippet}", "error"


class BaseEngine:
    provider: str = ""
    label: str = "AI"
    endpoint_hint: str = ""

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: int = DEFAULT_TIMEOUT,
        session: Any | None = None,
        base_url: str | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.session = session or requests.Session()
        self.base_url = base_url

    # --- 공개 API ------------------------------------------------------------
    @property
    def name(self) -> str:
        return f"{self.label} {self.model}"

    def generate(
        self,
        system: str,
        prompt: str,
        capture: Capture | None = None,
    ) -> EngineReply:
        started = time.time()
        text = self._generate(system, prompt, capture)
        text = (text or "").strip()
        if not text:
            raise EngineError(self.provider, f"{self.label} 응답이 비어 있습니다.", kind="parse")
        return EngineReply(
            text=text,
            provider=self.provider,
            model=self.model,
            elapsed=time.time() - started,
        )

    def ping(self) -> str:
        """설정 화면의 '연결 테스트'."""
        reply = self.generate("너는 연결 확인용이다.", "핑. 'ok'라고만 답해.", None)
        return reply.text[:40]

    # --- 내부 ----------------------------------------------------------------
    def _generate(self, system: str, prompt: str, capture: Capture | None) -> str:
        raise NotImplementedError

    def _post(self, url: str, headers: dict, payload: dict) -> dict:
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                response = self.session.post(
                    url, headers=headers, json=payload, timeout=self.timeout
                )
            except requests.RequestException as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(0.8)
                    continue
                raise EngineError(
                    self.provider,
                    f"{self.label} 서버에 연결하지 못했습니다.",
                    kind="network",
                    detail=str(exc),
                ) from exc

            status = getattr(response, "status_code", 0)
            if status in (429, 500, 502, 503, 504) and attempt == 0:
                time.sleep(1.0)
                continue
            body = ""
            try:
                body = response.text or ""
            except Exception:  # pragma: no cover - 방어적
                body = ""
            if status >= 400:
                message, kind = _status_message(self.label, status, self._error_text(body))
                raise EngineError(self.provider, message, status=status, kind=kind, detail=body[:500])
            try:
                return response.json()
            except ValueError as exc:
                raise EngineError(
                    self.provider,
                    f"{self.label} 응답을 읽지 못했습니다.",
                    kind="parse",
                    detail=body[:300],
                ) from exc
        raise EngineError(
            self.provider,
            f"{self.label} 호출에 실패했습니다.",
            kind="network",
            detail=str(last_error or ""),
        )

    @staticmethod
    def _error_text(body: str) -> str:
        """오류 본문에서 사람이 읽을 메시지 추출."""
        import json

        try:
            data = json.loads(body)
        except ValueError:
            return body
        if isinstance(data, dict):
            error = data.get("error")
            if isinstance(error, dict):
                return str(error.get("message") or error)
            if isinstance(error, str):
                return error
            if isinstance(data.get("message"), str):
                return data["message"]
        return body


class GeminiEngine(BaseEngine):
    provider = "gemini"
    label = "Gemini"

    def _generate(self, system: str, prompt: str, capture: Capture | None) -> str:
        base = (self.base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        url = f"{base}/models/{self.model}:generateContent"
        parts: list[dict] = [{"text": prompt}]
        if capture is not None:
            parts.append(
                {
                    "inlineData": {
                        "mimeType": capture.mode,
                        "data": capture.b64,
                    }
                }
            )
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": 0.6,
                "maxOutputTokens": MAX_OUTPUT_TOKENS,
                "topP": 0.9,
            },
        }
        data = self._post(url, {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}, payload)

        candidates = data.get("candidates") or []
        if not candidates:
            feedback = data.get("promptFeedback") or {}
            reason = feedback.get("blockReason")
            if reason:
                raise EngineError(
                    self.provider,
                    f"Gemini 가 화면 분석을 거절했습니다(사유: {reason}).",
                    kind="blocked",
                )
            raise EngineError(self.provider, "Gemini 응답이 비어 있습니다.", kind="parse")

        candidate = candidates[0]
        finish = (candidate.get("finishReason") or "").upper()
        content = candidate.get("content") or {}
        text = "".join(
            part.get("text", "") for part in (content.get("parts") or []) if isinstance(part, dict)
        )
        if not text.strip() and finish == "SAFETY":
            raise EngineError(self.provider, "Gemini 안전 필터에 걸렸습니다.", kind="blocked")
        return text


class OpenAIEngine(BaseEngine):
    provider = "openai"
    label = "GPT"

    def _generate(self, system: str, prompt: str, capture: Capture | None) -> str:
        base = (self.base_url or "https://api.openai.com/v1").rstrip("/")
        url = f"{base}/chat/completions"
        content: list[dict] = [{"type": "text", "text": prompt}]
        if capture is not None:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": capture.data_url(), "detail": "high"},
                }
            )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            "max_tokens": MAX_OUTPUT_TOKENS,
            "temperature": 0.6,
        }
        data = self._post(
            url,
            {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            payload,
        )
        choices = data.get("choices") or []
        if not choices:
            raise EngineError(self.provider, "GPT 응답이 비어 있습니다.", kind="parse")
        message = choices[0].get("message") or {}
        raw = message.get("content")
        if isinstance(raw, list):
            text = "".join(part.get("text", "") for part in raw if isinstance(part, dict))
        else:
            text = raw or ""
        return text


class ClaudeEngine(BaseEngine):
    provider = "anthropic"
    label = "Claude"

    def _generate(self, system: str, prompt: str, capture: Capture | None) -> str:
        base = (self.base_url or "https://api.anthropic.com/v1").rstrip("/")
        url = f"{base}/messages"
        content: list[dict] = []
        if capture is not None:
            content.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": capture.mode,
                        "data": capture.b64,
                    },
                }
            )
        content.append({"type": "text", "text": prompt})
        payload = {
            "model": self.model,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "temperature": 0.6,
            "system": system,
            "messages": [{"role": "user", "content": content}],
        }
        data = self._post(
            url,
            {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            payload,
        )
        blocks = data.get("content") or []
        text = "".join(
            block.get("text", "")
            for block in blocks
            if isinstance(block, dict) and block.get("type") == "text"
        )
        if not text.strip() and data.get("stop_reason") == "refusal":
            raise EngineError(self.provider, "Claude 가 답변을 거절했습니다.", kind="blocked")
        return text


ENGINE_CLASSES: dict[str, type[BaseEngine]] = {
    "gemini": GeminiEngine,
    "openai": OpenAIEngine,
    "anthropic": ClaudeEngine,
}


def build_engines(config: Config, session: Any | None = None) -> dict[str, BaseEngine]:
    """설정에 키가 있는 엔진만 우선순위(무료 우선) 순서로 만든다."""
    engines: dict[str, BaseEngine] = {}
    for provider_id in config.configured():
        cls = ENGINE_CLASSES[provider_id]
        kwargs: dict[str, Any] = {"session": session} if session is not None else {}
        if provider_id == "openai":
            base = str(config.prefs.get("openai_base_url") or "").strip()
            if base:
                kwargs["base_url"] = base
        engines[provider_id] = cls(config.key(provider_id), config.model(provider_id), **kwargs)
    return engines
