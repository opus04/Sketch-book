r"""실행 스크립트(run.bat) 점검: Python 감지·안내 문구가 갖춰져 있는지.

윈도우에서 `where python` 만 믿었다가 Microsoft Store 스텁(WindowsApps\python.exe)에
걸려 "[1/3] 가상환경..." 직후 실패하던 문제를 막기 위한 최소 보증 장치다.
(윈도우 배치 파일은 리눅스에서 실행할 수 없으므로 내용만 검사한다.)
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN_BAT = ROOT / "run.bat"
SHORTCUT_BAT = ROOT / "make_shortcut.bat"
SHORTCUT_PS1 = ROOT / "tools" / "make_desktop_shortcut.ps1"


def _text() -> str:
    assert RUN_BAT.exists(), "run.bat 이 없습니다"
    return RUN_BAT.read_text(encoding="utf-8")


def test_python_detection_actually_runs_python() -> None:
    text = _text()
    # `where` 만으로 판단하지 않고 실제로 -c 코드를 돌려 확인한다
    assert 'py -3 -c "import sys, venv"' in text
    assert 'python -c "import sys, venv"' in text or '%PY% -c "import sys, venv"' in text


def test_store_stub_is_filtered_out() -> None:
    text = _text()
    assert "WindowsApps" in text
    assert "find /i" in text.lower()


def test_missing_python_prints_korean_guidance_with_winget() -> None:
    text = _text()
    assert "Python이 설치되어 있지 않습니다" in text
    assert "winget install -e --id Python.Python.3.12" in text
    assert "https://www.python.org/downloads/" in text
    assert "Add python.exe to PATH" in text


def test_venv_failure_has_manual_steps() -> None:
    text = _text()
    assert ":venv_fail" in text
    assert "%PY% -m venv .venv" in text
    assert "requirements.txt" in text


def test_requires_python_39_or_newer() -> None:
    text = _text()
    assert "sys.version_info >= (3, 9)" in text


def test_launch_uses_pythonw_and_closes_console() -> None:
    text = _text()
    # 콘솔 없는 pythonw.exe + `start` 로 띄우고 배치 창은 끝난다
    assert "pythonw.exe" in text
    assert 'start "" "%VENV_PYW%" -m sketchbook' in text
    assert "디버그: `run.bat --console`" in text or "--console" in text
    # 예전처럼 콘솔을 붙잡고 있지 않다
    assert '"%VENV_PY%" main.py' not in text


def test_desktop_shortcut_helper_makes_icon_shortcut() -> None:
    assert SHORTCUT_BAT.exists()
    assert SHORTCUT_PS1.exists()
    ps1 = SHORTCUT_PS1.read_text(encoding="utf-8-sig")
    assert "pythonw.exe" in ps1
    assert "-m sketchbook" in ps1
    assert "app_icon.ico" in ps1
    assert "Desktop" in ps1
    assert '$Name.lnk' in ps1

    bat = SHORTCUT_BAT.read_text(encoding="utf-8")
    assert "make_desktop_shortcut.ps1" in bat
    assert ".venv\\Scripts\\pythonw.exe" in bat
