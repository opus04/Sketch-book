"""`python -m sketchbook` 진입점 (콘솔 없는 pythonw.exe 로 실행할 때 쓴다)."""

from __future__ import annotations

import sys


def main() -> int:
    if any(arg in ("--version", "-v") for arg in sys.argv[1:]):
        from .version import APP_NAME, __version__

        print(f"{APP_NAME} {__version__}")
        return 0
    from .app import main as run

    return run()


if __name__ == "__main__":
    raise SystemExit(main())
