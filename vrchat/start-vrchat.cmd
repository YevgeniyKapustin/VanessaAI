@echo off
rem Her own client of VRChat and her body beside it. Yours is started from Steam as always.
rem Close this window and she leaves her body.
cd /d "%~dp0.."
set "GAME=%ProgramFiles(x86)%\Steam\steamapps\common\VRChat"
start "" /d "%GAME%" "%GAME%\launch.exe" --no-vr --profile=1 --osc=9100:127.0.0.1:9101 --fps=30 --skip-registry-install -screen-fullscreen 0 -screen-width 960 -screen-height 540
python -X utf8 -u -m vrchat vanessa
pause
