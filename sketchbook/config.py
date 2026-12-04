"""설정과 API 키 관리.

- API 키는 프로젝트 폴더의 ``.env`` 파일에만 저장한다(깃에 올라가지 않음).
- UI/동작 설정은 ``config.json`` 에 저장한다.
- ``.env`` 를 직접 손으로 고쳐도 되도록, 기존 줄과 주석을 최대한 보존하며 갱신한다.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .paths import app_dir


class ConfigError(RuntimeError):
    """설정 파일을 읽거나 쓸 수 없을 때."""


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    env_key: str
    default_model: str
    key_url: str
    models: tuple[str, ...] = ()
    note: str = ""


PROVIDERS: tuple[Provider, ...] = (
    Provider(
        id="gemini",
        label="Gemini",
        env_key="GEMINI_API_KEY",
        default_model="gemini-2.5-flash",
        key_url="https://aistudio.google.com/apikey",
        models=("gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"),
        note="무료 티어로 시작할 수 있는 기본 엔진",
    ),
    Provider(
        id="openai",
        label="GPT",
        env_key="OPENAI_API_KEY",
        default_model="gpt-4o-mini",
        key_url="https://platform.openai.com/api-keys",
        models=("gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"),
        note="키를 넣으면 교차 검증에 자동 참여",
    ),
    Provider(
        id="anthropic",
        label="Claude",
        env_key="ANTHROPIC_API_KEY",
        default_model="claude-sonnet-4-5",
        key_url="https://console.anthropic.com/settings/keys",
        models=("claude-sonnet-4-5", "claude-haiku-4-5", "claude-opus-4-1"),
        note="키를 넣으면 교차 검증에 자동 참여",
    ),
)

PROVIDER_BY_ID: dict[str, Provider] = {p.id: p for p in PROVIDERS}

PREF_DEFAULTS: dict = {
    "mode": "game",
    "monitor": 1,
    "max_image_side": 1560,
    "jpeg_quality": 85,
    "opacity": 0.98,
    "ui_scale": 1.0,
    "hotkey": "ctrl+shift+a",
    "self_verify": True,
    "auto_cross": True,
    "align_right": True,
}


def parse_env(text: str) -> dict[str, str]:
    """``KEY=VALUE`` 형식 .env 를 dict 로. 주석·빈 줄은 무시한다."""
    result: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            result[key] = value
    return result


def update_env_text(text: str, updates: dict[str, str]) -> str:
    """기존 .env 본문에서 ``updates`` 의 키만 바꾼 새 본문을 만든다.

    값이 빈 문자열이면 그 줄을 지운다. 주석과 순서는 그대로 둔다.
    """
    lines = text.splitlines()
    out: list[str] = []
    seen: set[str] = set()
    for line in lines:
        m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if m and m.group(1) in updates:
            key = m.group(1)
            seen.add(key)
            value = updates[key]
            if value:
                out.append(f"{key}={value}")
            continue
        out.append(line)
    for key, value in updates.items():
        if key not in seen and value:
            out.append(f"{key}={value}")
    body = "\n".join(out).strip("\n")
    return (body + "\n") if body else ""


def mask_key(key: str) -> str:
    """화면에 보여 줄 때 쓰는 가림 처리."""
    if not key:
        return ""
    if len(key) <= 8:
        return key[:2] + "*" * max(0, len(key) - 2)
    return f"{key[:4]}{'*' * 6}{key[-4:]}"


@dataclass
class Config:
    """앱 설정 묶음."""

    base_dir: Path | None = None
    keys: dict[str, str] = field(default_factory=dict)
    env_overrides: set[str] = field(default_factory=set)
    prefs: dict = field(default_factory=lambda: dict(PREF_DEFAULTS))
    load_error: str | None = None

    def __post_init__(self) -> None:
        self.base_dir = Path(self.base_dir) if self.base_dir else app_dir()
        self.reload()

    # --- 경로 -----------------------------------------------------------------
    @property
    def env_path(self) -> Path:
        return self.base_dir / ".env"

    @property
    def json_path(self) -> Path:
        return self.base_dir / "config.json"

    # --- 읽기 -----------------------------------------------------------------
    def reload(self) -> None:
        self.load_error = None
        env: dict[str, str] = {}
        try:
            if self.env_path.exists():
                env = parse_env(self.env_path.read_text(encoding="utf-8"))
        except OSError as exc:  # 권한 등
            self.load_error = f".env 를 읽지 못했습니다: {exc}"

        self.keys = {}
        self.env_overrides = set()
        for provider in PROVIDERS:
            value = env.get(provider.env_key, "").strip()
            if not value:
                from_env = os.environ.get(provider.env_key, "").strip()
                if from_env:
                    value = from_env
                    self.env_overrides.add(provider.id)
            if value:
                self.keys[provider.id] = value

        prefs = dict(PREF_DEFAULTS)
        try:
            if self.json_path.exists():
                loaded = json.loads(self.json_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    prefs.update({k: v for k, v in loaded.items() if v is not None})
        except (OSError, ValueError) as exc:
            self.load_error = f"config.json 을 읽지 못했습니다: {exc}"
        self.prefs = prefs

    # --- 키 -------------------------------------------------------------------
    def key(self, provider_id: str) -> str:
        return self.keys.get(provider_id, "")

    def has_key(self, provider_id: str) -> bool:
        return bool(self.key(provider_id))

    def configured(self) -> list[str]:
        """키가 있는 엔진을 우선순위(무료 우선) 순서로."""
        return [p.id for p in PROVIDERS if self.has_key(p.id)]

    def model(self, provider_id: str) -> str:
        provider = PROVIDER_BY_ID[provider_id]
        return str(self.prefs.get(f"model_{provider_id}") or provider.default_model)

    # --- 쓰기 -----------------------------------------------------------------
    def save(
        self,
        keys: dict[str, str] | None = None,
        prefs: dict | None = None,
    ) -> None:
        """키는 .env 로, 설정은 config.json 으로 저장한다."""
        if keys:
            updates = {}
            for provider in PROVIDERS:
                if provider.id in keys:
                    updates[provider.env_key] = str(keys[provider.id] or "").strip()
            if updates:
                self._write_env(updates)
        if prefs:
            merged = dict(self.prefs)
            merged.update(prefs)
            self._write_json(merged)
        self.reload()

    def _write_env(self, updates: dict[str, str]) -> None:
        try:
            current = self.env_path.read_text(encoding="utf-8") if self.env_path.exists() else ""
            new_text = update_env_text(current, updates)
            if not current.strip():
                header = (
                    "# Sketchbook 로컬 설정 — 이 파일은 절대 깃에 올리지 마세요.\n"
                    "# 키는 여기에만 저장되고, 앱은 이 파일을 읽어서 씁니다.\n\n"
                )
                new_text = header + new_text
            self._atomic_write(self.env_path, new_text)
        except OSError as exc:
            raise ConfigError(f".env 에 저장하지 못했습니다: {exc}") from exc

    def _write_json(self, data: dict) -> None:
        try:
            self._atomic_write(
                self.json_path, json.dumps(data, ensure_ascii=False, indent=2) + "\n"
            )
        except OSError as exc:
            raise ConfigError(f"config.json 에 저장하지 못했습니다: {exc}") from exc

    @staticmethod
    def _atomic_write(path: Path, text: str) -> None:
        """같은 폴더의 임시 파일에 쓴 뒤 교체해, 중간에 깨지지 않게 한다."""
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
