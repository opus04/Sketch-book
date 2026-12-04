"""설정/.env 저장 로직 테스트."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from sketchbook.config import (
    PROVIDERS,
    Config,
    mask_key,
    parse_env,
    update_env_text,
)


def test_parse_env_ignores_comments_and_quotes() -> None:
    text = """
    # 주석
    GEMINI_API_KEY=abc123
    export OPENAI_API_KEY="sk-xyz"
    ANTHROPIC_API_KEY = 'sk-ant-1'
    """
    parsed = parse_env(text)
    assert parsed["GEMINI_API_KEY"] == "abc123"
    assert parsed["OPENAI_API_KEY"] == "sk-xyz"
    assert parsed["ANTHROPIC_API_KEY"] == "sk-ant-1"


def test_update_env_text_keeps_comments_and_order() -> None:
    original = "# 머리말\nGEMINI_API_KEY=old\nOTHER=keep\n"
    updated = update_env_text(original, {"GEMINI_API_KEY": "new"})
    assert "# 머리말" in updated
    assert "GEMINI_API_KEY=new" in updated
    assert "OTHER=keep" in updated
    assert updated.index("GEMINI_API_KEY") < updated.index("OTHER")


def test_update_env_text_removes_empty_and_appends_new() -> None:
    original = "OPENAI_API_KEY=gone\n"
    updated = update_env_text(original, {"OPENAI_API_KEY": "", "ANTHROPIC_API_KEY": "sk-ant"})
    assert "OPENAI_API_KEY" not in updated
    assert "ANTHROPIC_API_KEY=sk-ant" in updated


def test_mask_key_hides_middle() -> None:
    masked = mask_key("AIzaSyABCDEFGH12345")
    assert masked.startswith("AIza")
    assert masked.endswith("2345")
    assert "*" in masked
    assert mask_key("") == ""


def test_config_save_and_reload(tmp_path: Path | None = None) -> None:
    base = Path(tempfile.mkdtemp(prefix="sk-cfg-"))
    config = Config(base_dir=base)
    assert config.configured() == []

    config.save(
        keys={"gemini": "g-key", "openai": "o-key", "anthropic": ""},
        prefs={"mode": "study", "opacity": 0.9, "model_gemini": "gemini-2.5-pro"},
    )

    env_text = (base / ".env").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=g-key" in env_text
    assert "OPENAI_API_KEY=o-key" in env_text
    assert "이 파일은 절대 깃에 올리지 마세요" in env_text

    reloaded = Config(base_dir=base)
    assert reloaded.key("gemini") == "g-key"
    assert reloaded.key("openai") == "o-key"
    assert reloaded.has_key("anthropic") is False
    assert reloaded.configured() == ["gemini", "openai"]
    assert reloaded.prefs["mode"] == "study"
    assert reloaded.prefs["opacity"] == 0.9
    assert reloaded.model("gemini") == "gemini-2.5-pro"


def test_config_json_corruption_is_tolerated() -> None:
    base = Path(tempfile.mkdtemp(prefix="sk-cfg-"))
    (base / "config.json").write_text("{broken", encoding="utf-8")
    config = Config(base_dir=base)
    assert config.load_error is not None
    assert config.prefs["mode"] == "game"  # 기본값으로 동작


def test_env_variable_override() -> None:
    base = Path(tempfile.mkdtemp(prefix="sk-cfg-"))
    os.environ["GEMINI_API_KEY"] = "from-env"
    try:
        config = Config(base_dir=base)
        assert config.key("gemini") == "from-env"
        assert "gemini" in config.env_overrides
    finally:
        os.environ.pop("GEMINI_API_KEY", None)


def test_provider_defaults_are_sane() -> None:
    ids = [p.id for p in PROVIDERS]
    assert ids[0] == "gemini"  # 무료 엔진이 우선
    for provider in PROVIDERS:
        assert provider.env_key.isupper()
        assert provider.default_model
