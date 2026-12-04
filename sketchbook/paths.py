"""앱이 쓰는 경로들 (설정·자산·로그).

PyInstaller 등으로 묶었을 때도 동작하도록 실행 파일 기준 경로를 쓴다.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def app_dir() -> Path:
    """프로젝트(또는 실행 파일) 루트."""
    override = os.environ.get("SKETCHBOOK_HOME")
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):  # PyInstaller
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def env_path() -> Path:
    return app_dir() / ".env"


def config_path() -> Path:
    return app_dir() / "config.json"


def logs_dir() -> Path:
    return app_dir() / "logs"


def notes_path() -> Path:
    return app_dir() / "notes.md"


def assets_dir() -> Path:
    """이미지 자산 폴더. 데이터 폴더와 달리 코드와 함께 둔다."""
    override = os.environ.get("SKETCHBOOK_ASSETS")
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "assets"
    return Path(__file__).resolve().parent.parent / "assets"


def asset(name: str) -> Path:
    return assets_dir() / name
