@echo off
rem Your own client of VRChat, also while hers is open: Steam takes hers for yours and
rem shows Stop instead of Play.
set "GAME=%ProgramFiles(x86)%\Steam\steamapps\common\VRChat"
start "" /d "%GAME%" "%GAME%\launch.exe" --no-vr
