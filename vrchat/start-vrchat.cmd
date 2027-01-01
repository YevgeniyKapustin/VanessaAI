@echo off
rem Her own client of VRChat and her body beside it.
rem Close this window and she leaves her body.
cd /d "%~dp0.."
python -X utf8 -u -m vrchat.client
python -X utf8 -u -m vrchat vanessa
pause
