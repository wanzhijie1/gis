# 在「长治gis」根目录执行: .\changzhi-wind-farm\sync_from_upstream.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
python (Join-Path $PSScriptRoot "sync.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
