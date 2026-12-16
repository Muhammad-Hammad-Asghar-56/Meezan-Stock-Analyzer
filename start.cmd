@echo off
cd /d "%~dp0"
echo Open http://127.0.0.1:8765 in your browser
".venv\Scripts\python.exe" -m backend.server
if errorlevel 1 pause
