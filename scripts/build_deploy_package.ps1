$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$archivePath = Join-Path $projectRoot "meal-picker-deploy.zip"
$stagingPath = Join-Path ([IO.Path]::GetTempPath()) ("meal-picker-deploy-" + [guid]::NewGuid())

$deployItems = @(
    ".dockerignore",
    ".env.example",
    ".gitignore",
    "assets",
    "bot.py",
    "cogs",
    "config.py",
    "database.py",
    "DEPLOY.md",
    "deploy",
    "docker-compose.yml",
    "Dockerfile",
    "embeds.py",
    "google_images_api.py",
    "myserver.py",
    "Procfile",
    "render.yaml",
    "README.md",
    "requirements.txt",
    "scripts",
    "SECURITY.md",
    "ui.py"
)

try {
    New-Item -ItemType Directory -Path $stagingPath | Out-Null
    foreach ($item in $deployItems) {
        $source = Join-Path $projectRoot $item
        if (-not (Test-Path -LiteralPath $source)) {
            throw "Missing deploy item: $item"
        }
        Copy-Item -LiteralPath $source -Destination $stagingPath -Recurse -Force
    }

    Get-ChildItem -Path $stagingPath -Recurse -Directory -Filter "__pycache__" |
        Remove-Item -Recurse -Force
    Get-ChildItem -Path $stagingPath -Recurse -File -Include "*.pyc", "*.log", "*.db", "*.db-shm", "*.db-wal" |
        Remove-Item -Force

    New-Item -ItemType Directory -Path (Join-Path $stagingPath "data") | Out-Null
    New-Item -ItemType File -Path (Join-Path $stagingPath "data\.gitkeep") | Out-Null

    if (Test-Path -LiteralPath $archivePath) {
        Remove-Item -LiteralPath $archivePath -Force
    }

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory(
        $stagingPath,
        $archivePath,
        [IO.Compression.CompressionLevel]::Optimal,
        $false
    )

    $archive = [IO.Compression.ZipFile]::OpenRead($archivePath)
    try {
        $forbidden = $archive.Entries | Where-Object {
            $name = $_.FullName.Replace("\", "/")
            $name -eq ".env" -or
            $name -match "(^|/)(__pycache__|\.venv|venv)(/|$)" -or
            $name -match "\.(db|db-shm|db-wal|log|pyc)$"
        }
        if ($forbidden) {
            throw "Unsafe files found in archive: $($forbidden.FullName -join ', ')"
        }
    }
    finally {
        $archive.Dispose()
    }

    $sizeMb = [math]::Round((Get-Item -LiteralPath $archivePath).Length / 1MB, 2)
    Write-Host "Created $archivePath ($sizeMb MB)"
}
finally {
    if (Test-Path -LiteralPath $stagingPath) {
        $resolvedStaging = (Resolve-Path -LiteralPath $stagingPath).Path
        $resolvedTemp = (Resolve-Path -LiteralPath ([IO.Path]::GetTempPath())).Path
        if ($resolvedStaging.StartsWith($resolvedTemp, [StringComparison]::OrdinalIgnoreCase)) {
            Remove-Item -LiteralPath $resolvedStaging -Recurse -Force
        }
    }
}
