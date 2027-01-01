@echo off
rem Lets her turn the stream on and off herself. Close this window to take that away.
cd /d "%~dp0"
.venv\Scripts\python.exe -u stage.py --host vanessa
pause
