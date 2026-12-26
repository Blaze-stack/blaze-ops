param(
  [string]$Owner = "Blaze-stack",
  [string]$GitExe = "C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\TeamFoundation\Team Explorer\Git\cmd\git.exe"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $GitExe)) {
  throw "Git was not found at $GitExe"
}

$root = Split-Path -Parent $PSScriptRoot
$manifestPath = Join-Path $root "stack-manifest.json"
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$vendor = Join-Path $root "vendor"
New-Item -ItemType Directory -Force -Path $vendor | Out-Null

foreach ($service in $manifest.services) {
  $target = Join-Path $root $service.context
  if (Test-Path -LiteralPath $target) {
    Write-Host "updating $($service.name)"
    Push-Location $target
    try {
      & $GitExe pull --ff-only
    } finally {
      Pop-Location
    }
  } else {
    Write-Host "cloning $($service.name)"
    & $GitExe clone $service.repo $target
  }
}

python (Join-Path $root "tools\render_compose.py") --manifest $manifestPath --output (Join-Path $root "docker-compose.generated.yml")
