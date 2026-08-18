@echo off
setlocal

set "BUNDLED_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"

where python >nul 2>nul
if %ERRORLEVEL%==0 (
  python -m research_box %*
  exit /b
)

where py >nul 2>nul
if %ERRORLEVEL%==0 (
  py -m research_box %*
  exit /b
)

if exist "%BUNDLED_PY%" (
  "%BUNDLED_PY%" -m research_box %*
  exit /b
)

echo Python executable not found. Install Python or run with a known python.exe: python -m research_box %*
exit /b 1
