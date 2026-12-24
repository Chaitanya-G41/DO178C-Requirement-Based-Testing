param(
    [string]$OutputDirectory = ".\dist"
)
$ErrorActionPreference = "Stop"
$project = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$destination = [IO.Path]::GetFullPath((Join-Path $project $OutputDirectory))
if (-not $destination.StartsWith($project + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "OutputDirectory must remain inside the project"
}
New-Item -ItemType Directory -Force -Path $destination | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$archive = Join-Path $destination "do178c-agents012-$stamp.zip"
Push-Location $project
try {
    python -m tools.package_project $archive --include-artifacts
    if ($LASTEXITCODE -ne 0) { throw "Packaging failed" }
} finally { Pop-Location }
Write-Output $archive
