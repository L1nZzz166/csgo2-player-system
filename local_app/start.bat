@echo off
title CSGO2 Player System - Local
cd /d "%~dp0"
set "PY=%~dp0..\backend\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "%~dp0server.py" %*
if errorlevel 1 (
  echo.
  echo [Exit] code=%errorlevel%
)
pause
