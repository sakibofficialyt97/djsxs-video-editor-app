# Update the installed app from the PUBLIC GitHub repo (no Git, no GitHub account needed).
# Replaces only app files (code, rules, docs). Never touches the user's own data:
#   tools/clip_history.json, blocked_ranges.json, exclude.txt, hook.txt, user_config.json,
#   audio/, channel_downloads/, output/  (those are created from templates/ only when missing).
#   powershell -ExecutionPolicy Bypass -File tools/update_app.ps1 [-Force] [-Quiet]
param([string]$Dir = "", [switch]$Force, [switch]$Quiet)

$Repo = "sakibofficialyt97/djsxs-video-editor-app"
if (-not $Dir) { $Dir = Split-Path -Parent $PSScriptRoot }
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
function Say($m) { if (-not $Quiet) { Write-Host $m } }

try {
    $verFile = Join-Path $Dir "VERSION.txt"
    $local = ""
    if (Test-Path $verFile) { $local = (Get-Content $verFile -TotalCount 1).Trim() }
    # raw.githubusercontent.com caches "main" for ~5 min -> ask the API for the newest commit
    # and read/download exactly that commit (falls back to "main" if the API is unreachable).
    $ref = "main"
    try { $ref = (Invoke-RestMethod -TimeoutSec 20 -Headers @{ "User-Agent" = "beatsync-updater" } `
            "https://api.github.com/repos/$Repo/commits/main").sha } catch { }
    if (-not $ref) { $ref = "main" }
    $remoteTxt = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 20 `
        "https://raw.githubusercontent.com/$Repo/$ref/VERSION.txt").Content
    $remote = ($remoteTxt -split "`n")[0].Trim()
    if ((-not $Force) -and $local -eq $remote) { Say "app is up to date (version $remote)"; exit 0 }

    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("beatsync_app_" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    $zip = Join-Path $tmp "app.zip"
    Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 "https://github.com/$Repo/archive/$ref.zip" -OutFile $zip
    Expand-Archive -Path $zip -DestinationPath (Join-Path $tmp "x") -Force
    $src = (Get-ChildItem (Join-Path $tmp "x") -Directory | Select-Object -First 1).FullName

    New-Item -ItemType Directory -Force -Path $Dir | Out-Null
    $n = 0
    Get-ChildItem $src -Recurse -File -Force | ForEach-Object {
        $rel = $_.FullName.Substring($src.Length + 1)
        if ($rel -like "templates\*") {
            $dst = Join-Path $Dir $rel.Substring(10)          # user data: only if missing
            if (Test-Path $dst) { return }
        } else { $dst = Join-Path $Dir $rel }                 # app file: always replace
        New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
        Copy-Item $_.FullName $dst -Force
        $n++
    }
    foreach ($f in "audio", "channel_downloads", "output") { New-Item -ItemType Directory -Force -Path (Join-Path $Dir $f) | Out-Null }
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue

    if ($local) { Write-Host "APP UPDATED: version $local -> $remote ($n files)" }
    else { Write-Host "APP INSTALLED: version $remote in $Dir ($n files)" }
    $notes = ($remoteTxt -split "`n" | Select-Object -Skip 1 | Where-Object { $_.Trim() }) -join "`n"
    if ($notes) { Write-Host $notes }
} catch {
    Write-Host "app update skipped: $($_.Exception.Message)"
}
exit 0
