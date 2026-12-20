# Spareroom client wrapper for Windows (PowerShell).
# Usage:
#   .\spareroom.ps1 init
#   .\spareroom.ps1 backup <path> [path...]
#   .\spareroom.ps1 snapshots | check | prune
#   .\spareroom.ps1 restore <id|latest> <target-dir>
param(
    [Parameter(Position=0)][string]$Cmd,
    [Parameter(Position=1, ValueFromRemainingArguments)][string[]]$Args
)

$envFile = Join-Path $PSScriptRoot "spareroom.env.ps1"
if (-not (Test-Path $envFile)) {
    Write-Error "Missing $envFile (copy spareroom.env.ps1.example and edit it)."
    exit 1
}
. $envFile

if (-not $env:RESTIC_REPOSITORY) { Write-Error "RESTIC_REPOSITORY missing in $envFile"; exit 1 }

switch ($Cmd) {
    "init"      { restic init }
    "backup"    {
        if (-not $Args) { Write-Error "usage: spareroom.ps1 backup <path>"; exit 1 }
        restic backup @Args --tag "spareroom:$env:COMPUTERNAME"
    }
    "snapshots" { restic snapshots }
    "check"     { restic check --read-data-subset=10% }
    "prune"     { restic forget --keep-daily 7 --keep-weekly 5 --keep-monthly 12 --prune }
    "restore"   {
        if ($Args.Count -lt 2) { Write-Error "usage: spareroom.ps1 restore <id|latest> <target-dir>"; exit 1 }
        restic restore $Args[0] --target $Args[1]
    }
    default     {
        Write-Error "Unknown command: $Cmd. Commands: init backup snapshots check prune restore"
        exit 1
    }
}
