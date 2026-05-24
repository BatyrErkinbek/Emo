$ErrorActionPreference = "Stop"

Write-Host "DefenseMood AI bootstrap (VS Code friendly)"

$backend = Join-Path $PSScriptRoot "backend"
if (-not (Test-Path $backend)) {
  throw "Не найдена папка backend: $backend"
}

Write-Host "Запуск backend\run.ps1 ..."
Push-Location $backend
try {
  .\run.ps1
} finally {
  Pop-Location
}

