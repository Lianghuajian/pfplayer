@echo off
cd /d "%~dp0"
if "%~1"=="" (
echo Drag a local video onto this file.
) else (
".venv\Scripts\python.exe" subtitles.py "%~1"
)
pause
