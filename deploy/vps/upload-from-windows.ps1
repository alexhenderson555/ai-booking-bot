#Requires -Version 5.1
param(
    [string]$ServerIP = "82.23.248.224",
    [string]$KeyPath = "$env:USERPROFILE\.ssh\id_ed25519_hostkey",
    [string]$RemoteDir = "/opt/ai-booking-bot",
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
)

$ErrorActionPreference = "Stop"
Write-Host "Project: $ProjectRoot"
Write-Host "Target:  root@${ServerIP}:${RemoteDir}"

if (-not (Test-Path $KeyPath)) {
    Write-Error "SSH key not found: $KeyPath"
}

# Exclude heavy / local-only paths
$items = @(
    "bot", "config", "docs", "landing", "tests", "tools",
    "requirements.txt", "requirements-dev.txt", "README.md",
    "docker-compose.yml", "Dockerfile", ".env.example", "deploy"
)
$missing = $items | Where-Object { -not (Test-Path (Join-Path $ProjectRoot $_)) }
if ($missing) {
    Write-Error "Missing under repo: $($missing -join ', ')"
}

$ssh = @("-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new", "-i", $KeyPath, "root@${ServerIP}")

& ssh @ssh "mkdir -p $RemoteDir"
if ($LASTEXITCODE -ne 0) { throw "ssh mkdir failed (check key and root access)." }

foreach ($name in $items) {
    $src = Join-Path $ProjectRoot $name
    $dst = if ($name -eq "deploy") { "$RemoteDir/deploy" } else { "$RemoteDir/$name" }
    Write-Host "scp: $name -> $dst"
    # -C включает сжатие — реже рвётся длинная передача больших каталогов (например bot/)
    & scp -r -C -o BatchMode=yes -o StrictHostKeyChecking=accept-new -i $KeyPath $src "root@${ServerIP}:$dst"
    if ($LASTEXITCODE -ne 0) { throw "scp failed for '$name'. Fix SSH, then re-run." }
}

# Windows CRLF breaks bash "set -o pipefail" on Linux
& ssh @ssh "sed -i 's/\r$//' $RemoteDir/deploy/vps/*.sh 2>/dev/null || true"

Write-Host ""
Write-Host "Done. Next:"
Write-Host "  scp -i `"$KeyPath`" .env root@${ServerIP}:${RemoteDir}/.env"
Write-Host "  ssh -i `"$KeyPath`" root@${ServerIP} `"chmod +x $RemoteDir/deploy/vps/install.sh && sudo bash $RemoteDir/deploy/vps/install.sh api.YOURDOMAIN.ru`""
