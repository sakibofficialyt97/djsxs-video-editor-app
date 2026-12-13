# Beat-sync 4K music-video editor (by DJ SXS)

You give it a song and a folder of footage. It makes a 4K music video:
- every cut lands on the beat, with clips of 1–3 s;
- slow motion in the calm parts and cuts exactly on the drop;
- no footage is ever used twice across your videos;
- researched YouTube SEO metadata for every song.

It runs with **Claude Code** on Windows 10/11. An NVIDIA GPU makes rendering much faster, but it is not required. You don't need Git or a GitHub account.

## Install (once)

**Easiest:** in Claude Code, say:

> Install the app from https://github.com/sakibofficialyt97/djsxs-video-editor-app

**Or by hand:** open PowerShell and paste this line:

```powershell
irm https://raw.githubusercontent.com/sakibofficialyt97/djsxs-video-editor-app/main/install.ps1 | iex
```

- It installs into `D:\DJ SXS Editor`, or `C:\Users\<you>\DJ SXS Editor` if there is no D: drive.
- It also installs Python 3.12, FFmpeg and the Python packages. This happens only the first time.

## Make a video

1. Put your footage videos in `channel_downloads\`. Use 16:9 videos; 4K is best.
   - Optional: put hot, eye-catching 16:9 videos in `channel_downloads\hook clips\`. The video then opens with 3–4 s of them, and a short burst of them comes every 10–15 s.
2. Put a song in `audio\`.
3. Open the folder in Claude Code and say **"start"** (or "শুরু করো").

Claude then:
- checks the footage;
- renders the video into `output\`;
- writes the title, description and tags.

When you open a session, Claude finds new songs by itself.

## Updates

Updates are automatic. Every time a Claude session starts in the folder, the newest code and rules are installed.
- Your history, footage, songs and videos are never touched.
- To update by hand, say "update" in Claude.

---

## For Claude (AI agent): how to install this for the user

1. Run in PowerShell:
   `irm https://raw.githubusercontent.com/sakibofficialyt97/djsxs-video-editor-app/main/install.ps1 | iex`
   - To choose another folder, set `$env:BEATSYNC_DIR = "<folder>"` first.
   - The installer downloads the public zip (no login), copies the app, creates the user's data files, and runs `setup_windows.ps1` (winget: Python 3.12, FFmpeg; pip: librosa, numpy).
2. Tell the user to open the install folder in Claude Code. `CLAUDE.md` there holds all the rules and the workflow.
   - The `SessionStart` hook in `.claude/settings.json` runs `tools/session_start.ps1`.
   - That script auto-updates the app and lists new songs to process.
