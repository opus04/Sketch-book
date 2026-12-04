@echo off
chcp 65001 >nul
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title Sketchbook

echo.
echo   Sketchbook - 화면을 함께 보는 AI   (v1.1)
echo   ---------------------------------------------
echo   처음 실행할 때만 이 창에서 설치를 진행합니다.
echo   설치가 끝나면 창은 닫히고, 화면 가장자리에 작은 로봇 아이콘만 남습니다.
echo.

set "PY="
set "PYVER="

rem ===========================================================================
rem  1) 쓸 수 있는 Python 찾기
rem     - `where python` 만 믿지 않는다. 실제로 `-c` 코드가 돌아야 인정한다.
rem     - Microsoft Store 의 가짜 실행 파일(WindowsApps\python.exe)은 걸러 낸다.
rem ===========================================================================
py -3 -c "import sys, venv" >nul 2>nul
if not errorlevel 1 (
  set "PY=py -3"
  goto :check_version
)

for /f "delims=" %%P in ('where python 2^>nul') do (
  echo %%P | find /i "\WindowsApps\" >nul
  if errorlevel 1 (
    set "PY=python"
    goto :check_version
  )
)

rem --- 여기까지 왔다면 파이썬이 없거나 Store 스텁만 있는 상태 ---
goto :no_python

:check_version
rem 찾은 명령이 실제로 실행되는지 한 번 더 확인 (스텁은 여기서 걸린다)
%PY% -c "import sys, venv" >nul 2>nul
if errorlevel 1 goto :no_python

%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if errorlevel 1 (
  echo   [X] Python 버전이 너무 낮습니다. 3.9 이상이 필요합니다.
  echo       설치된 버전을 확인하려면:  %PY% --version
  echo       최신 Python: https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)

for /f "delims=" %%V in ('%PY% -c "import sys; print(sys.version.split()[0])" 2^>nul') do set "PYVER=%%V"
if not defined PYVER set "PYVER=?"
echo   [OK] Python !PYVER! 을(를) 찾았습니다.  (%PY%)

rem ===========================================================================
rem  2) 가상환경 (처음 한 번만, 이때는 이 창에서 진행 상황을 봅니다)
rem ===========================================================================
set "VENV_PY=.venv\Scripts\python.exe"
set "VENV_PYW=.venv\Scripts\pythonw.exe"

if not exist "%VENV_PY%" (
  echo   [1/3] 가상환경을 만드는 중... (1~2분)
  %PY% -m venv .venv
  if errorlevel 1 goto :venv_fail
  if not exist "%VENV_PY%" goto :venv_fail
) else (
  echo   [1/3] 가상환경 확인 완료
)

rem ===========================================================================
rem  3) 패키지
rem ===========================================================================
echo   [2/3] 필요한 패키지 확인 중...
"%VENV_PY%" -c "import PySide6, mss, PIL, requests" >nul 2>nul
if errorlevel 1 (
  echo         처음 한 번만 설치합니다. 잠시 기다려 주세요...
  "%VENV_PY%" -m pip install --upgrade pip --quiet --disable-pip-version-check
  "%VENV_PY%" -m pip install -r requirements.txt --disable-pip-version-check
  if errorlevel 1 (
    echo.
    echo   [X] 패키지 설치에 실패했습니다.
    echo       * 인터넷 연결을 확인해 주세요.
    echo       * 회사/학교 네트워크라면 프록시 때문에 막힐 수 있습니다.
    echo       직접 설치:
    echo         "%VENV_PY%" -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
  )
)

rem ===========================================================================
rem  4) 실행
rem     기본: 콘솔 없는 pythonw.exe 로 띄우고 이 창은 바로 닫는다.
rem     디버그: `run.bat --console` 이면 이 창에서 그대로 실행한다.
rem ===========================================================================
if /i "%~1"=="--console" goto :run_console
if /i "%~1"=="-c" goto :run_console

if not exist "%VENV_PYW%" (
  echo   [3/3] Sketchbook 실행! (콘솔 유지 모드)
  "%VENV_PY%" -m sketchbook
  if errorlevel 1 goto :fail
  exit /b 0
)

echo   [3/3] Sketchbook 실행! 이 창은 잠시 뒤 저절로 닫힙니다.
echo         화면 가장자리에 작은 로봇 아이콘이 생기면 준비 끝입니다.
echo         다음부터는 바탕화면 아이콘으로 바로 열 수 있어요.
echo         (바탕화면 아이콘 만들기: make_shortcut.bat 을 한 번 실행)
echo.
start "" "%VENV_PYW%" -m sketchbook

rem 창이 닫히기 전에 앱이 살아 있는지 한 번만 확인한다
ping -n 3 127.0.0.1 >nul 2>nul
tasklist /fi "imagename eq pythonw.exe" 2>nul | find /i "pythonw.exe" >nul
if errorlevel 1 (
  echo   [X] 앱이 바로 종료되었습니다. 아래 기록을 확인해 주세요.
  echo       logs\sketchbook.log
  echo.
  if exist "logs\sketchbook.log" powershell -NoProfile -Command "Get-Content -Tail 12 'logs\sketchbook.log'" 2>nul
  echo.
  pause
  exit /b 1
)
exit /b 0

:run_console
echo   [3/3] Sketchbook 실행! (콘솔 유지 · --console)
echo         * 이 창을 닫으면 앱도 함께 종료됩니다.
echo         * 화면 오른쪽 아래 작은 로봇 아이콘을 누르거나 Ctrl+Shift+A 를 누르세요.
echo.
"%VENV_PY%" -m sketchbook
if errorlevel 1 goto :fail
exit /b 0


rem ===========================================================================
rem  안내 문구
rem ===========================================================================
:no_python
echo   [X] Python이 설치되어 있지 않습니다.
echo       (Microsoft Store 의 'Python' 바로가기만 있는 경우도 여기에 해당합니다.)
echo.
echo   방법 1) 명령 한 줄로 설치 (Windows 10/11)
echo       winget install -e --id Python.Python.3.12
echo.
echo   방법 2) 직접 설치
echo       https://www.python.org/downloads/
echo       설치 첫 화면에서 "Add python.exe to PATH" 를 꼭 체크하세요.
echo.
echo   설치 후 이 창을 닫고 run.bat 을 다시 실행해 주세요.
echo.
pause
exit /b 1

:venv_fail
echo.
echo   [X] 가상환경(.venv)을 만들지 못했습니다.
echo       * 위에 나온 Python 오류 메시지를 먼저 확인해 주세요.
echo       * Python 이 제대로 설치되어 있다면 폴더 권한 문제일 수 있습니다.
echo         (다운로드/바탕화면처럼 쓰기 가능한 폴더에 두고 다시 실행)
echo.
echo       수동으로 해 보기:
echo         %PY% -m venv .venv
echo         .venv\Scripts\python.exe -m pip install -r requirements.txt
echo         .venv\Scripts\pythonw.exe -m sketchbook
echo.
pause
exit /b 1

:fail
echo.
echo   [X] 실행 중 문제가 생겼습니다. 위 메시지를 확인해 주세요.
echo       자세한 기록은 logs\sketchbook.log 에 있습니다.
echo.
pause
exit /b 1
