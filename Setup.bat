@echo off
rem Run once after cloning with Git LFS. Everything is in the repository except Epic's own template files,
rem which may not be published: this copies them from your own Unreal 5.9.0 and builds our cars, Will and controls on them.
cd /d "%~dp0"
if not defined UE_ROOT set "UE_ROOT=C:\Program Files\Epic Games\UE_5.9"
set "PY=%UE_ROOT%\Engine\Binaries\ThirdParty\Python3\Win64\python.exe"
if not exist "%PY%" (echo Unreal Engine 5.9 was not found in "%UE_ROOT%". & goto bad)
"%PY%" tools\unreal\get_engine_content.py || goto bad
"%PY%" tools\unreal\run.py game cars,will,control || goto bad
if not exist "Content\Pinehollow\Logic\BP_Game.uasset" goto bad
echo Done. Double-click Play.bat.
if not defined QUIET pause
exit /b 0
:bad
echo Setup did not finish. The log is Saved\run_game.log
if not defined QUIET pause
exit /b 1
