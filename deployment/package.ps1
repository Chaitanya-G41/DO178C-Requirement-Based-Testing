param(
    [string]$OutputDirectory = ".\dist"
)
$ErrorActionPreference = "Stop"
$project = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$destination = [IO.Path]::GetFullPath((Join-Path $project $OutputDirectory))
if (-not $destination.StartsWith($project, [StringComparison]::OrdinalIgnoreCase)) {
    throw "OutputDirectory must remain inside the project"
}
New-Item -ItemType Directory -Force -Path $destination | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$archive = Join-Path $destination "do178c-agent01-$stamp.zip"
$items = @("agent0.py", "agent1.py", "agent1", "schemas", "tests", "deployment", "docs", "outputs", "data\ardupilot", "data\requirements", "data\evidence", "data\agent0.sqlite", "data\agent0-hybrid.sqlite", "README.md", "requirements.txt", "deep-research-report.md")
$paths = $items | ForEach-Object { Join-Path $project $_ } | Where-Object { Test-Path -LiteralPath $_ }
Compress-Archive -LiteralPath $paths -DestinationPath $archive -CompressionLevel Optimal
$hash = Get-FileHash -Algorithm SHA256 -LiteralPath $archive
"$($hash.Hash.ToLower())  $([IO.Path]::GetFileName($archive))" | Set-Content -Encoding ascii "$archive.sha256"
Write-Output $archive
