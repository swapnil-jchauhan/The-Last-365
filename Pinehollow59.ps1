# Local exploration only. Keep the shared project's normal game mode unchanged.
[CmdletBinding()]
param([string]$Engine = $env:UE_ROOT, [switch]$BuildOnly, [switch]$Motion)
$ErrorActionPreference = 'Stop'
if (!$Engine) {
    $Engine = @('D:\UnrealEngine5\UE_5.9', 'C:\Program Files\Epic Games\UE_5.9') |
        Where-Object { Test-Path "$_\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" } |
        Select-Object -First 1
}
$editor = "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
if (!(Test-Path $editor)) { throw 'Set UE_ROOT to the Unreal Engine 5.9.0 installation.' }
$v = Get-Content "$Engine\Engine\Build\Build.version" -Raw | ConvertFrom-Json
if ("$($v.MajorVersion).$($v.MinorVersion).$($v.PatchVersion)" -ne '5.9.0') {
    throw 'This project requires UE 5.9.0.'
}
$project = "$PSScriptRoot\TheLast365.uproject"
$content = "$PSScriptRoot\Content"
$env:UE_ROOT = $Engine
$templates = 'ThirdPerson','Characters','Input','Vehicles','VehicleTemplate'
$missing = @($templates | Where-Object { !(Test-Path "$content\$_") })
if ($missing.Count) {
    if ($missing.Count -ne $templates.Count) {
        throw "Incomplete template installation. Preserve existing assets and recover missing folders: $missing"
    }
    $python = "$Engine\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
    if (!(Test-Path $python)) { $python = "$Engine\Engine\Binaries\ThirdParty\Python3\Win64\python.exe" }
    & $python "$PSScriptRoot\tools\unreal\get_engine_content.py"
    if ($LASTEXITCODE) { throw 'Template copy failed.' }
}
$required = 'tmp/PH59/Walk/BP_Explore','tmp/PH59/Walk/BP_Explorer','tmp/PH59/Walk/ABP_Explore',
    'Pinehollow/Cars/BP_family','Pinehollow/Cars/BP_pickup','Pinehollow/Cars/BP_sedan','Pinehollow/Cars/BP_utility'
$mode = 'Walk'
$flags = @()
if ($Motion) {
    $mode = 'Motion'
    $required += 'tmp/PH59/Motion/BP_Explorer','tmp/PH59/Motion/BP_Explore'
    $flags += '-PHMotion'
}
function Get-MissingExplorePackage {
    $required | Where-Object { !(Test-Path "$content\$_.uasset") }
}
if ((Get-MissingExplorePackage) -or $BuildOnly) {
    $script = "$PSScriptRoot/tools/unreal/bootstrap59.py".Replace('\','/')
    & $editor $project /Engine/Maps/Entry "-ExecutePythonScript=$script" -unattended -nosound -nullrhi -NoLiveCoding @flags
    if ($LASTEXITCODE -or (Get-MissingExplorePackage)) { throw 'Exploration generation failed. See Saved\Logs.' }
}
if (!$BuildOnly) {
    Write-Host 'Pinehollow exploration mode. WASD to move, mouse to look, Space to jump, Alt+F4 to exit.'
    & $editor $project "/Game/Pinehollow/Maps/Pinehollow?game=/Game/tmp/PH59/$mode/BP_Explore.BP_Explore_C" -game -windowed -ResX=1280 -ResY=720 -NoLiveCoding
    exit $LASTEXITCODE
}
