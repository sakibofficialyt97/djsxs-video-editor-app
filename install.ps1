# One-line installer, no Git and no GitHub account needed. In PowerShell:
#   irm https://raw.githubusercontent.com/sakibofficialyt97/djsxs-video-editor-app/main/install.ps1 | iex
# Optional: set $env:BEATSYNC_DIR first to choose the folder.
$Repo = "sakibofficialyt97/djsxs-video-editor-app"
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

if ($env:BEATSYNC_DIR) { $Dir = $env:BEATSYNC_DIR }
elseif (Test-Path "D:\") { $Dir = "D:\DJ SXS Editor" }
else { $Dir = Join-Path $HOME "DJ SXS Editor" }
Write-Host "Installing into: $Dir"
New-Item -ItemType Directory -Force -Path (Join-Path $Dir "tools") | Out-Null

$upd = Join-Path $Dir "tools\update_app.ps1"
Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/$Repo/main/tools/update_app.ps1" -OutFile $upd
& powershell -NoProfile -ExecutionPolicy Bypass -File $upd -Dir $Dir -Force
if (-not (Test-Path (Join-Path $Dir "tools\editor.py"))) { throw "download failed - check the internet connection and run again" }

Write-Host ""
Write-Host "Installing Python 3.12 + FFmpeg + packages (first time only, a few minutes) ..."
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Dir "setup_windows.ps1")

Write-Host ""
Write-Host "DONE. Next:"
Write-Host "  1. Put footage videos in:  $Dir\channel_downloads"
Write-Host "  2. Put songs in:           $Dir\audio"
Write-Host "  3. Open the folder '$Dir' in Claude Code and say: start"
Write-Host "Updates install themselves every time a Claude session starts in that folder."
