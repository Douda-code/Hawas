#Requires -Version 5.1
<#
.SYNOPSIS
  Build a diversified tourism NER corpus (Wikipedia + Wikivoyage, variants, augment, ratio cap).

.DESCRIPTION
  Resolves Python like run.bat: %LOCALAPPDATA%\venvs\hawas, then .venv, then py -3.
  From repo root:
    .\scripts\build_corpus_diverse.ps1

  Pass-through (optional): any extra arguments are forwarded to build_tourism_dataset.py.
  If you pass at least one argument, ONLY those are used (no merge with defaults).

  Examples:
    .\scripts\build_corpus_diverse.ps1
    .\scripts\build_corpus_diverse.ps1 --scrape --wikivoyage --cache --variants 2 --augment --max-synthetic-ratio 0.45 --youtube --max-youtube-ratio 0.35 --elnerdz

  --youtube requires $env:YOUTUBE_API_KEY in this shell.

.NOTES
  If scripts are blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
#>

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PassThrough = @()
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$pyExt = Join-Path $env:LOCALAPPDATA "venvs\hawas\Scripts\python.exe"
$pyLocal = Join-Path $RepoRoot ".venv\Scripts\python.exe"

[string] $PythonExe = ""

if (Test-Path -LiteralPath $pyExt) {
    $PythonExe = $pyExt
}
elseif (Test-Path -LiteralPath $pyLocal) {
    $PythonExe = $pyLocal
}

$BuildScript = Join-Path $RepoRoot "scripts\build_tourism_dataset.py"

# Core diversified recipe (matches README "recommended full build")
$BuildArgs = @(
    "--scrape",
    "--wikivoyage",
    "--cache",
    "--variants", "2",
    "--augment",
    "--max-synthetic-ratio", "0.45"
)

# Optional: uncomment to enable (YouTube: set $env:YOUTUBE_API_KEY in this shell first)
# $BuildArgs += "--instagram"
$BuildArgs += "--youtube"
$BuildArgs += "--max-youtube-ratio", "0.35"
$BuildArgs += "--elnerdz"

if ($PassThrough.Count -gt 0) {
    $InvokeArgs = $PassThrough
}
else {
    $InvokeArgs = $BuildArgs
}

Write-Host "Repo: $RepoRoot"
if ($PythonExe) {
    Write-Host "Python: $PythonExe"
    & $PythonExe $BuildScript @InvokeArgs
}
else {
    Write-Host "Python: py -3 (no venv found under AppData or .venv)"
    & py -3 $BuildScript @InvokeArgs
}

exit $LASTEXITCODE
