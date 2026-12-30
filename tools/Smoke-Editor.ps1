[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Engine)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (Test-Path -LiteralPath (Join-Path $Engine 'Engine/Build/Build.version')) {
    $Engine = Join-Path $Engine 'Engine'
}
$editor = (Resolve-Path -LiteralPath (Join-Path $Engine 'Binaries/Win64/UnrealEditor-Cmd.exe')).Path
$project = (Resolve-Path -LiteralPath (Join-Path $root 'Lab/SakiLab.uproject')).Path
# Unreal unescapes \t and \n in the Python command-line argument.
$probe = (Join-Path $PSScriptRoot 'editor_smoke.py').Replace('\', '/')
$id = [Guid]::NewGuid().ToString('N')
$logDir = Join-Path $root 'Lab/Saved/Logs'
[void][IO.Directory]::CreateDirectory($logDir)
$log = Join-Path $logDir "SakiSmoke-$id.log"
$flags = @(
    ('"{0}"' -f $project), ('-ExecutePythonScript="{0}"' -f $probe), ('-abslog="{0}"' -f $log),
    '-unattended', '-nosplash', '-nullrhi', '-NoSound', '-NoLiveCoding', '-NoAnalytics',
    '-NoP4', '-NoLoadingScreen', '-NoRestoreOpenAssetTabs', '-DisablePlugins=ModelContextProtocol'
)
$proc = Start-Process -FilePath $editor -WorkingDirectory $root -ArgumentList $flags -WindowStyle Hidden -PassThru
Write-Output "SakiLab editor PID $($proc.Id). Log $log"
if (-not $proc.WaitForExit(300000)) {
    if (-not $proc.HasExited) { $proc.Kill() }
    throw "SakiLab timed out. See $log"
}
$proc.Refresh()
$lines = Get-Content -LiteralPath $log -Encoding UTF8
$lines | Select-String -Pattern 'SAKI_|LogPython: Error:' | ForEach-Object { $_.Line }
if ($proc.ExitCode -ne 0 -or -not ($lines -match 'LogPython:.*SAKI_MENU_READY') -or
    -not ($lines -match 'LogPython:.*SAKI_SMOKE_PASS') -or ($lines -match 'LogPython: Error:')) {
    throw "SakiLab check failed (exit $($proc.ExitCode)). See $log"
}
