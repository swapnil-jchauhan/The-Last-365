@echo off
rem Double-click to play. Needs Unreal Engine 5.9.0; on a second PC run Setup.bat once first.
if not defined UE_ROOT set "UE_ROOT=C:\Program Files\Epic Games\UE_5.9"
set "UE=%UE_ROOT%\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%UE%" (echo Unreal Engine 5.9 was not found in "%UE_ROOT%". & pause & exit /b 1)
if not exist "%~dp0Content\Pinehollow\Logic\BP_Game.uasset" (echo Run Setup.bat once first. & pause & exit /b 1)
start "" "%UE%" "%~dp0TheLast365.uproject" -game -fullscreen -ResX=1920 -ResY=1080
