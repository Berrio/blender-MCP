[CmdletBinding()]
param(
    [string]$CodexHome = $(
        if ($env:CODEX_HOME) { $env:CODEX_HOME }
        else { Join-Path $env:USERPROFILE '.codex' }
    ),
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$source = Join-Path $repoRoot 'skills\blender-character-pipeline'
$skillsRoot = Join-Path $CodexHome 'skills'
$destination = Join-Path $skillsRoot 'blender-character-pipeline'
$backup = $null

if (-not (Test-Path -LiteralPath (Join-Path $source 'SKILL.md') -PathType Leaf)) {
    throw "Skill source not found: $source"
}

New-Item -ItemType Directory -Path $skillsRoot -Force | Out-Null

if (Test-Path -LiteralPath $destination) {
    if (-not $Force) {
        throw "Skill already installed at $destination. Use -Force to replace it with a backup."
    }

    $timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $backup = "$destination.backup-$timestamp"
    Move-Item -LiteralPath $destination -Destination $backup
}

try {
    Copy-Item -LiteralPath $source -Destination $destination -Recurse
}
catch {
    if ($backup -and -not (Test-Path -LiteralPath $destination)) {
        Move-Item -LiteralPath $backup -Destination $destination
    }
    throw
}

Write-Output "Installed skill: $destination"
if ($backup) {
    Write-Output "Previous version preserved at: $backup"
}
