@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title Sketchbook

echo.
echo   Sketchbook - 화면을 함께 보는 AI
echo   ---------------------------------------------
echo   처음 실행하면 필요한 패키지를 자동으로 설치합니다.
echo.

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo   [X] Python 을 찾지 못했습니다.
  echo       https://www.python.org/downloads/ 에서 설치하고,
  echo       설치 첫 화면의 "Add python.exe to PATH" 를 꼭 체크해 주세요.
  echo.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo   [1/3] 가상환경을 만드는 중...
  %PY% -m venv .venv
  if errorlevel 1 goto :fail
) else (
  echo   [1/3] 가상환경 확인 완료
)

call ".venv\Scripts\activate.bat"

echo   [2/3] 필요한 패키지 확인 중...
python -c "import PySide6, mss, PIL, requests" >nul 2>nul
if errorlevel 1 (
  python -m pip install --upgrade pip >nul
  python -m pip install -r requirements.txt
  if errorlevel 1 goto :fail
)

echo   [3/3] Sketchbook 실행!
echo.
echo   * 이 창을 닫으면 앱도 함께 종료됩니다.
echo   * 화면 오른쪽 아래 작은 로봇 아이콘을 누르거나 Ctrl+Shift+A 를 누르세요.
echo.
python main.py
if errorlevel 1 goto :fail
exit /b 0

:fail
echo.
echo   [X] 실행 중 문제가 생겼습니다. 위 메시지를 확인해 주세요.
echo       자세한 기록은 logs\sketchbook.log 에 있습니다.
echo.
pause
exit /b 1
