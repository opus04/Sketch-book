"""테스트 실행기 (pytest 없이도 동작).

    python tests/run_all.py            # 전체
    python tests/run_all.py test_config test_prompts
"""

from __future__ import annotations

import importlib
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

MODULES = [
    "test_config",
    "test_capture",
    "test_prompts",
    "test_engines",
    "test_crosscheck",
    "test_actions",
    "test_markdown",
    "test_hotkey",
    "test_launcher",
    "test_single_instance",
    "test_factory_modes",
    "test_ui_smoke",
]


def run_module(name: str) -> tuple[int, int]:
    module = importlib.import_module(name)
    tests = sorted(fn for fn in dir(module) if fn.startswith("test_") and callable(getattr(module, fn)))
    passed = failed = 0
    for test_name in tests:
        func = getattr(module, test_name)
        try:
            func()
        except Exception:
            failed += 1
            print(f"  FAIL  {name}.{test_name}")
            traceback.print_exc(limit=4)
        else:
            passed += 1
            print(f"  ok    {name}.{test_name}")
    return passed, failed


def main(argv: list[str]) -> int:
    names = argv or MODULES
    total_pass = total_fail = 0
    for name in names:
        print(f"[{name}]")
        p, f = run_module(name)
        total_pass += p
        total_fail += f
    print(f"\n{total_pass} passed, {total_fail} failed")
    return 1 if total_fail else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
