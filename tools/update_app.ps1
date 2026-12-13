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
    # The app zip is small (~100 KB), so download it every time and read VERSION.txt inside it.
    # (raw.githubusercontent.com caches files for ~5 min and would report an old version.)
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("beatsync_app_" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    $zip = Join-Path $tmp "app.zip"
    Invoke-WebRequest -UseBasicParsing -TimeoutSec 120 "https://github.com/$Repo/archive/refs/heads/main.zip" -OutFile $zip
    Expand-Archive -Path $zip -DestinationPath (Join-Path $tmp "x") -Force
    $src = (Get-ChildItem (Join-Path $tmp "x") -Directory | Select-Object -First 1).FullName
    $remoteTxt = [IO.File]::ReadAllText((Join-Path $src "VERSION.txt"))
    $remote = ($remoteTxt -split "`n")[0].Trim()
    # GitHub's download servers can serve a copy a few minutes old: only ever move FORWARD
    # (versions are yyyy.MM.dd-HHmmss, so ordinal string order = time order).
    if ((-not $Force) -and $local -and [string]::CompareOrdinal($remote, $local) -le 0) {
        Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
        Say "app is up to date (version $local)"; exit 0
    }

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
    foreach ($f in "audio", "channel_downloads", "channel_downloads\hook clips", "output") { New-Item -ItemType Directory -Force -Path (Join-Path $Dir $f) | Out-Null }
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue

    if ($local) { Write-Host "APP UPDATED: version $local -> $remote ($n files)" }
    else { Write-Host "APP INSTALLED: version $remote in $Dir ($n files)" }
    $notes = ($remoteTxt -split "`n" | Select-Object -Skip 1 | Where-Object { $_.Trim() }) -join "`n"
    if ($notes) { Write-Host $notes }
} catch {
    Write-Host "app update skipped: $($_.Exception.Message)"
}
exit 0
