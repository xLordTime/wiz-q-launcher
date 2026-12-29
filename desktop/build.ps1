# Run from a PowerShell with Qt 6.8 MSVC x64 (bin), Cargo, Python and CMake in PATH.
$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
function Invoke-Checked([string]$Tool, [string[]]$Arguments) {
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed ($LASTEXITCODE)" }
}
$qt = Split-Path (Split-Path (Get-Command windeployqt.exe).Source)
Invoke-Checked cargo @('test','--locked','--manifest-path','desktop/Cargo.toml')
Invoke-Checked cargo @('test','--locked','--manifest-path','desktop/backend/Cargo.toml')
Invoke-Checked cargo @('build','--release','--locked','--manifest-path','desktop/backend/Cargo.toml')
Invoke-Checked cmake @('-S','desktop','-B','build/desktop',"-DCMAKE_PREFIX_PATH=$qt",'-A','x64')
Invoke-Checked cmake @('--build','build/desktop','--config','Release')
$out = "dist/WizQDesktop"
New-Item -ItemType Directory -Force "$out/service" | Out-Null
Copy-Item build/desktop/Release/WizQDesktop.exe $out -Force
Invoke-Checked windeployqt @('--release','--qmldir','desktop',"$out/WizQDesktop.exe")
Invoke-Checked python @('-m','PyInstaller','--noconfirm','--clean','--onedir','--console',
    '--name=WizQAdapter','--hidden-import=wizq_native','--hidden-import=wizq.desktop_tools',
    '--hidden-import=PySide6.QtSvg','--hidden-import=pypresence',
    '--add-data=documentation;documentation','--add-data=icon.ico;.','main.py')
Copy-Item desktop/backend/target/release/wizq-service.exe "$out/service/WizQService.exe" -Force
Copy-Item dist/WizQAdapter/* "$out/service/" -Recurse -Force
Invoke-Checked python @('-m','scripts.smoke_desktop',"$out/service/WizQService.exe")
Copy-Item LICENSE*,THIRD_PARTY.md,desktop/README.md $out -Force
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QUICK_BACKEND = 'software'
$test = Start-Process "$out/WizQDesktop.exe" -ArgumentList '--smoke-test' -Wait -PassThru
if ($test.ExitCode -ne 0) { throw "Desktop smoke test failed" }
