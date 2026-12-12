[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath
)

$ErrorActionPreference = "Stop"
$resolvedBackup = [System.IO.Path]::GetFullPath($BackupPath)
$workspace = (Get-Location).Path
if (-not $resolvedBackup.StartsWith($workspace, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "The backup path must stay inside the repository workspace."
}
if (-not (Test-Path -LiteralPath $resolvedBackup -PathType Leaf)) {
    throw "Backup file not found: $resolvedBackup"
}

Write-Warning "This replaces data in the configured PostgreSQL database."
if (-not $PSCmdlet.ShouldProcess($resolvedBackup, "restore PostgreSQL database")) {
    exit 0
}

$backupFileName = Split-Path -Leaf $resolvedBackup
Write-Host "Stopping API and worker..."
docker compose stop api worker
if ($LASTEXITCODE -ne 0) {
    throw "Could not stop API and worker."
}

try {
    Write-Host "Restoring PostgreSQL backup: $resolvedBackup"
    docker compose --profile ops run --rm db-tools "pg_restore --clean --if-exists --no-owner --dbname=\`"`$PGDATABASE\`" /backups/$backupFileName"
    if ($LASTEXITCODE -ne 0) {
        throw "pg_restore failed with exit code $LASTEXITCODE."
    }
}
finally {
    Write-Host "Starting API and worker..."
    docker compose start api worker | Out-Host
}

Write-Host "Restore completed successfully."
