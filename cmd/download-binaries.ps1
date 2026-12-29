$ErrorActionPreference = 'Stop'

if (-not $PSScriptRoot) {
    throw 'Cannot determine script directory; run download-binaries.ps1 from the repository.'
}

$localScript = Join-Path $PSScriptRoot '..\subscribe\binaries.py'
if (-not (Test-Path -LiteralPath $localScript -PathType Leaf)) {
    throw "Local subscribe/binaries.py not found next to cmd directory: $localScript"
}
$localScript = (Resolve-Path -LiteralPath $localScript).Path

$pythonExe = ''
$launcherArgs = @()
$candidates = @(
    @{ Exe = 'python'; Args = @() },
    @{ Exe = 'python3'; Args = @() },
    @{ Exe = 'py'; Args = @('-3') }
)
foreach ($item in $candidates) {
    $cmd = Get-Command $item.Exe -ErrorAction SilentlyContinue
    if (-not $cmd) { continue }
    try {
        $savedPref = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $null = & $item.Exe @($item.Args) --version 2>$null
        $code = $LASTEXITCODE
        $ErrorActionPreference = $savedPref
        if ($code -eq 0) {
            $pythonExe = $item.Exe
            $launcherArgs = @($item.Args)
            break
        }
    } catch {
        $ErrorActionPreference = 'Stop'
    }
}
if (-not $pythonExe) {
    throw 'Python 3 is required but was not found in PATH.'
}

& $pythonExe @launcherArgs $localScript @args
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    Write-Error "Binary preparation failed with exit code $exitCode"
}
