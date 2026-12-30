# Keep the wrapper ASCII so stock Windows PowerShell can read a UTF-8 checkout.
$ErrorActionPreference = 'Stop'
$entry = Join-Path $PSScriptRoot 'saki.py'
$engine = $env:SAKI_ENGINE
$pass = @($args)
$pos = [Array]::IndexOf($pass, '--engine')
if ($pos -ge 0 -and $pos + 1 -lt $pass.Length) {
    $engine = $pass[$pos + 1]
} elseif (-not $engine) {
    foreach ($base in @($env:USERPROFILE, $env:ProgramFiles)) {
        if (-not $base) { continue }
        $guess = Join-Path $base 'Epic Games/UE_5.9/Engine'
        if (Test-Path -LiteralPath (Join-Path $guess 'Build/Build.version')) {
            $engine = $guess
            $pass += @('--engine', $engine)
            break
        }
    }
}
if ($engine) {
    if (Test-Path -LiteralPath (Join-Path $engine 'Engine/Build/Build.version')) {
        $engine = Join-Path $engine 'Engine'
    }
    $base = Join-Path $engine 'Binaries/ThirdParty/Python3'
    foreach ($version in @('3.13', '3.12', '3.11', '')) {
        $python = Join-Path $base ($version + '/Win64/python.exe')
        if (Test-Path -LiteralPath $python -PathType Leaf) {
            & $python -B $entry @pass
            exit $LASTEXITCODE
        }
    }
}
if (Get-Command -Name py.exe -ErrorAction SilentlyContinue) {
    & py.exe -3 -B $entry @pass
    exit $LASTEXITCODE
}
$python = Get-Command -Name python.exe -ErrorAction SilentlyContinue
if ($python -and $python.Source -notmatch 'WindowsApps') {
    & $python.Source -B $entry @pass
    exit $LASTEXITCODE
}
throw 'Use python 3.11+ to run saki.py, or supply --engine pointing to a trusted UE installation.'
