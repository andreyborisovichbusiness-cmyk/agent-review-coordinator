@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
python -B -X utf8 -m agent_coordinator studio --lang ru --open
if errorlevel 1 pause
endlocal
