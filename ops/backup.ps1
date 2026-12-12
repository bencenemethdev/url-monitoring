[CmdletBinding()]
param(
    [string]$OutputPath = (Join-Path "backups" ("uptime-{0}.dump" -f (Get-Date -Format "yyyyMMdd-HHmmss")))
)

$ErrorActionPreference = "Stop"

$resolvedOutput = [System.IO.Path]::GetFullPath($OutputPath)
$workspace = (Get-Location).Path
if (-not $resolvedOutput.StartsWith($workspace, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "The backup path must stay inside the repository workspace."
}

$backupDirectory = Split-Path -Parent $resolvedOutput
New-Item -ItemType Directory -Force $backupDirectory | Out-Null
$backupFileName = Split-Path -Leaf $resolvedOutput

Write-Host "Creating PostgreSQL backup: $resolvedOutput"
docker compose --profile ops run --rm db-tools "pg_dump --format=custom --file=/backups/$backupFileName"
if ($LASTEXITCODE -ne 0) {
    throw "pg_dump failed with exit code $LASTEXITCODE."
}

if (-not (Test-Path -LiteralPath $resolvedOutput)) {
    throw "pg_dump completed but the backup file was not created."
}

Write-Host "Backup created successfully."
