# Runs at every Claude Code session start (hook in .claude/settings.json).
# 1) updates the app  2) checks Python/FFmpeg  3) lists new songs waiting in audio/.
# Everything printed here is read by Claude as the session-start note.
$ErrorActionPreference = "SilentlyContinue"
$Dir = Split-Path -Parent $PSScriptRoot
Set-Location $Dir

& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "update_app.ps1") -Quiet

$py = Get-Command python -ErrorAction SilentlyContinue
$pyLocal = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
$ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ff) { $ff = Get-ChildItem (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\ffmpeg.exe") }
if ((-not $py -and -not (Test-Path $pyLocal)) -or -not $ff) {
    Write-Host "SETUP NEEDED: Python 3.12 and/or FFmpeg not found. Run: powershell -ExecutionPolicy Bypass -File setup_windows.ps1"
}

$name = ""
$cfg = Join-Path $Dir "user_config.json"
if (Test-Path $cfg) { $name = (Get-Content $cfg -Raw | ConvertFrom-Json).channel_name }
if ((Test-Path $cfg) -and -not $name) { Write-Host "CHANNEL NAME NOT SET: ask the user for the channel name and save it in user_config.json." }
elseif ($name) { Write-Host "channel name: $name" }

$exts = ".mp4", ".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg", ".mkv", ".mov", ".webm"
$footage = @(Get-ChildItem (Join-Path $Dir "channel_downloads") -File | Where-Object { $exts -contains $_.Extension.ToLower() })
Write-Host "footage files in channel_downloads: $($footage.Count)"

$done = @{}
$hist = Join-Path $Dir "tools\clip_history.json"
if (Test-Path $hist) { (Get-Content $hist -Raw | ConvertFrom-Json).renders | ForEach-Object { $done[$_.song] = 1 } }
$new = @()
foreach ($s in Get-ChildItem (Join-Path $Dir "audio") -File | Where-Object { $exts -contains $_.Extension.ToLower() }) {
    $base = [IO.Path]::GetFileNameWithoutExtension($s.Name)
    $made = Get-ChildItem (Join-Path $Dir "output") -File -Filter "$base`_*_4k.mp4"
    if (-not $done.ContainsKey($s.Name) -and -not $made) { $new += $s.Name }
}
if ($new.Count -gt 0) {
    Write-Host "NEW SONGS WAITING in audio/ (no video yet): $($new -join ' | ')"
    if ($footage.Count -eq 0) { Write-Host "But channel_downloads/ has no footage yet: ask the user to add footage first." }
    else { Write-Host "Tell the user (in Bengali) which songs are waiting and start the new-song workflow in CLAUDE.md, one song at a time." }
} else {
    Write-Host "no new songs in audio/."
}
exit 0
