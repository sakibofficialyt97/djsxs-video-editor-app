# One-time setup for the beat-sync 4K video editor (Windows 10/11).
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File .\setup_windows.ps1
# Installs: Python 3.12 (python.org via winget), FFmpeg full build (Gyan.FFmpeg via winget), librosa + numpy.
# Running winget accepts the winget source terms and the package licenses (PSF for Python, GPL for FFmpeg).

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Test-Cmd($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

if (-not (Test-Cmd winget)) { throw "winget not found. Install 'App Installer' from the Microsoft Store first." }

# --- Python 3.12 ---
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Installing Python 3.12 ..."
    winget install --id Python.Python.3.12 -e --scope user --silent --accept-source-agreements --accept-package-agreements --disable-interactivity
}
if (-not (Test-Path $py)) { throw "Python install failed (expected $py)" }

# put Python (and its Scripts dir) at the front of the USER PATH, ahead of the Microsoft Store alias
$pyDir = Split-Path $py
$up = [Environment]::GetEnvironmentVariable('Path','User')
$parts = @($up -split ';' | Where-Object { $_ -and $_ -ne $pyDir -and $_ -ne "$pyDir\Scripts" })
[Environment]::SetEnvironmentVariable('Path', ((@($pyDir, "$pyDir\Scripts") + $parts) -join ';'), 'User')

# --- FFmpeg full build ---
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
if (-not (Test-Cmd ffmpeg)) {
    Write-Host "Installing FFmpeg (full build) ..."
    winget install --id Gyan.FFmpeg -e --silent --accept-source-agreements --accept-package-agreements --disable-interactivity
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
}

# --- Python packages ---
& $py -m pip install --upgrade pip --quiet
& $py -m pip install -r requirements.txt --quiet

# --- folders ---
foreach ($d in 'audio','channel_downloads','output') { New-Item -ItemType Directory -Force $d | Out-Null }

# --- check ---
Write-Host ""
& $py --version
& $py -c "import librosa, numpy; print('librosa', librosa.__version__, '| numpy', numpy.__version__)"
$ff = (& ffmpeg -hide_banner -version | Select-Object -First 1)
Write-Host $ff
$enc = (& ffmpeg -hide_banner -encoders 2>$null | Select-String "h264_nvenc")
if ($enc) { Write-Host "GPU encoder: h264_nvenc available (fast)" } else { Write-Host "GPU encoder: not available - CPU x264 will be used (slower)" }
& $py tools\editor.py --help | Select-Object -First 3
Write-Host ""
Write-Host "Setup done. Open a NEW terminal, put your footage in channel_downloads\ and a song in audio\, then open this folder in Claude Code and say start."
