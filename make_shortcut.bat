@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
title Sketchbook - 바탕화면 아이콘 만들기

echo.
echo   Sketchbook 바탕화면 아이콘 만들기
echo   ---------------------------------------------
echo.

if not exist ".venv\Scripts\pythonw.exe" (
  echo   [!] 먼저 run.bat 을 한 번 실행해 주세요.
  echo       (가상환경과 패키지가 준비된 뒤에 아이콘을 만들 수 있습니다.)
  echo.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\make_desktop_shortcut.ps1" -AppDir "%~dp0"
if errorlevel 1 (
  echo.
  echo   [X] 바로가기를 만들지 못했습니다.
  echo       PowerShell 실행이 막혀 있다면 직접 만들어도 됩니다:
  echo       대상: "%~dp0.venv\Scripts\pythonw.exe" -m sketchbook
  echo       아이콘: "%~dp0assets\app_icon.ico"
  echo.
  pause
  exit /b 1
)

echo.
pause
exit /b 0
