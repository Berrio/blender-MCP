param(
    [string]$Version = '4.5.10'
)

$ErrorActionPreference = 'Stop'
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$toolsDirectory = Join-Path $repositoryRoot '.tools'
$archiveName = "blender-$Version-windows-x64.zip"
$archivePath = Join-Path $toolsDirectory $archiveName
$checksumPath = Join-Path $toolsDirectory "blender-$Version.sha256"
$versionFamily = ($Version -split '\.')[0..1] -join '.'
$baseUrl = "https://download.blender.org/release/Blender$versionFamily"
$blenderDirectory = Join-Path $toolsDirectory "blender-$Version-windows-x64"
$blenderExecutable = Join-Path $blenderDirectory 'blender.exe'

New-Item -ItemType Directory -Path $toolsDirectory -Force | Out-Null

if (-not (Test-Path -LiteralPath $archivePath)) {
    & curl.exe -L "$baseUrl/$archiveName" -o $archivePath
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo descargar Blender.' }
}

& curl.exe -L "$baseUrl/blender-$Version.sha256" -o $checksumPath
if ($LASTEXITCODE -ne 0) { throw 'No se pudo descargar la suma SHA-256.' }

$expectedLine = Get-Content -LiteralPath $checksumPath | Where-Object { $_ -match [regex]::Escape($archiveName) }
if (-not $expectedLine) { throw "El manifiesto oficial no contiene $archiveName." }
$expectedHash = ($expectedLine -split '\s+')[0].ToLowerInvariant()
$actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $archivePath).Hash.ToLowerInvariant()
if ($actualHash -ne $expectedHash) {
    throw "La suma SHA-256 de Blender no coincide. Esperada: $expectedHash; obtenida: $actualHash"
}

if (-not (Test-Path -LiteralPath $blenderExecutable)) {
    Expand-Archive -LiteralPath $archivePath -DestinationPath $toolsDirectory
}

if (-not (Test-Path -LiteralPath $blenderExecutable)) {
    throw "No se encontró Blender después de extraer $archivePath."
}

Write-Output $blenderExecutable
