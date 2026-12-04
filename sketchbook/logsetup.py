"""로그 설정: 파일(회전) + 콘솔(있을 때만).

`pythonw.exe` 로 실행하면 콘솔이 없어 `sys.stderr` 가 None 이다. 그때는
콘솔 핸들러를 붙이지 않고 파일에만 기록한다.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from . import paths

_CONFIGURED = False


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    global _CONFIGURED
    logger = logging.getLogger("sketchbook")
    if _CONFIGURED:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")

    if sys.stderr is not None:
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        logger.addHandler(console)

    try:
        logs = paths.logs_dir()
        logs.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            logs / "sketchbook.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        logger.warning("로그 파일을 열지 못했습니다(콘솔에만 기록)")

    _CONFIGURED = True
    return logger
