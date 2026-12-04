"""Sketchbook 실행 진입점.

    python main.py            # 실행
    python main.py --version  # 버전만 출력
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    if any(arg in ("--version", "-v") for arg in sys.argv[1:]):
        from sketchbook.version import APP_NAME, __version__

        print(f"{APP_NAME} {__version__}")
        return 0
    from sketchbook.app import main as run

    return run()


if __name__ == "__main__":
    raise SystemExit(main())
