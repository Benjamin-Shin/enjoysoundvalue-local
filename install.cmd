@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 (
  echo.
  echo 설치에 실패했습니다.
  pause
  exit /b 1
)
exit /b 0
