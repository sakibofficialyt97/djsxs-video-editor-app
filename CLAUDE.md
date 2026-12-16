# Beat-sync 4K music-video editor — brief for AI agents

The working code is `tools/editor.py`.
Talk to the user in Bengali (they write Bengali/Banglish), unless the user writes in another language.

**Channel name** (the on-video text and the brand in metadata) = `channel_name` in `user_config.json`.
- No such file: use "DJ SXS".
- The file exists but the name is empty: ask the user once and save it there.
- Below, `<Channel>` means this name.

## Master rules (never break)
1. No clip longer than **4 seconds**, ever (about 1–4 s, on the beat). The user raised it from 3 s to 4 s on 2026-12-14.
2. Footage used in any earlier video is **never reused**.
   - `tools/clip_history.json` is the permanent memory.
   - Never delete, trim or hand-edit it.
3. Only when no unused footage is left, use **lottery reuse**:
   - random, least-used first;
   - never twice in one video, and never the identical cut;
   - never near the same place in the video;
   - not from the last 3 videos if avoidable.
4. The edit **follows the music**: cuts, slow motion and effects land on the beat.
   - calm → long holds and slow-mo;
   - build → faster cuts;
   - drop → cut exactly on it.
5. **Every video looks different**: the per-video style profile must differ from recent videos. Never hard-code one template.
   - Footage varies too: source rotation is on by default. Each video uses the ~25 source videos least used in the last 3 videos.
   - Never pass `--no-rotate`.
6. **No colour grading ever.** Allowed effects only:
   - bottom-12 % crop (dance footage only; hook clips are used as is);
   - speed (slow-mo, ramp);
   - 4K scale;
   - the `<Channel>` text.
   - (Zoom punch, drop flash and mild sharpen exist only in `--cpu` mode. The GPU render does not use them, by the user's choice.)
8. **GPU only, never the CPU** (user rule 2026-12-13). All video work runs on the NVIDIA GPU:
   - the render uses NVDEC decode, `scale_cuda`, `overlay_cuda` for the text, and NVENC; there is no CPU fallback;
   - scene cuts, preqc and hook_review frames also use GPU decode;
   - never start many CPU ffmpeg jobs; never pass `--cpu` unless the user asks.
7. **Hook clips: OFF since 2026-12-16 (user rule).** Videos are made the old way: dance footage only, with the `hook.txt` opener (`--hook-secs 8`). Never pass `--hook-clips` and skip `hook_review.py` unless the user turns the system back on. The rest of rule 7 applies only then.
   - (When on) the folder `channel_downloads/hook clips` holds hot, eye-catching videos; `--hook-clips` makes the editor use it.
   - The video **opens on dance footage, never on a hook clip at 0 s** (user rule 2026-12-14). The first hook clip comes after 2–4 s, after 1–2 dance clips.
   - Then the WHOLE song alternates: **2–5 s of dance footage, then ONE hot hook clip, then 2–5 s of dance again**, so viewers watch to the end for the next hook (average view duration). The gap follows the music (drop/build 2–3 s, mid 2–4 s, calm 3–5 s), and a hook lands on a drop when one is in range. The editor stops if any dance stretch is longer than 5 s.
   - **Every hook clip is ONE WHOLE SHOT** of its hook video (like CapCut auto-cut): it starts on the shot's first frame and ends inside the same shot, never mid-scene and never across a scene cut. Scene cuts are detected once and cached in `tools/hook_scenes.json`. The editor picks a shot as long as the beat slot.
   - Hook clips are used **as is**: no bottom crop, no zoom, no sharpen (they are clean, no text); only real speed, 30 fps and the 4K scale. A hook video with burned-in text → `"use": "none"` or `avoid` in `hook_ranges.json`.
   - Hook clips play at real speed. Rules 1–3 apply to them too: never reused (history), with lottery reuse only inside the hook folder.
   - Least-used hook videos come first, and the same hook video is never used twice in a row.
   - Only 16:9 hook videos are used. Others are skipped with a message (no stretching). If they get skipped, tell the user.
   - When the hook folder has videos, the old `hook.txt` opener is not used.
   - **Only HOT, INDOOR moments** (user rule 2026-12-13): in-room scenes, smoky or moody interiors, dancing, posing, couples inside. **Never outdoor footage** (streets, cars, pools, beach, garden, sky).
     - `tools/hook_ranges.json` says which parts of each hook video may be used: `"use": "all" | "none" | [[t0,t1]]` plus `"avoid": [[t0,t1]]`. Never delete it.
     - The editor SKIPS hook videos not in that file. New hook videos: run `python tools/hook_review.py overview`, look at `output/_hookreview/overview_*.jpg` (16 frames per video), and write each video's entry (outdoor frames → `avoid`; frame k sits at duration×(k+0.5)/16).
     - After every dry run: `python tools/hook_review.py plan` and look at `output/_hookreview/plan_*.jpg` (full frames of each planned hook clip). Outdoor, blurry or not-hot clip → add its range to `avoid`, dry run again.

## Folders
- `audio/`: songs (mp3/mp4/wav...)
- `channel_downloads/`: footage (16:9 video files)
- `channel_downloads/hook clips/`: hook videos (rule 7)
- `output/`: finished videos and metadata

## When the user adds a new song ("নতুন ভিডিও দিয়েছি", "start", "শুরু করো", or the session-start note lists new songs)
1. **Find and probe the song** in `audio/`: duration, bitrate, `volumedetect`.
   - WhatsApp files carry the song title in the video frame: grab one frame to read it.
   - Copy the file to `audio/<Artist> - <Song>.mp4` so the output gets a proper name.
2. **Dry run:** `python tools/editor.py --song "audio/<file>" --pool channel_downloads --out output --hook-secs 8 --plan-only`
3. **QC BEFORE rendering.** Check first, then render ONCE.
   - Run `python tools/preqc.py --plan output/_work/plan.json --pool channel_downloads --auto-block`.
     - It checks every planned clip in its source (about 1 min).
     - Black or white spots are blocked automatically.
   - Look at `output/_preqc/strips_00..03.jpg` (bottom strips, 40 clips each) for burned-in subtitles or text.
     - Text found → add `[src_in, src_out]` to `tools/blocked_ranges.json`.
   - After any block: dry run and preqc again. Only re-check the clips that changed.
   - No `undo-last` is needed, because the dry run never writes history.
   - Keep it fast: don't review the big `--full-sheets` frame by frame.
4. **Render ONCE**, in the background: the same command with `--name "<Channel>" --canvas 4k` and without `--plan-only`.
   - Keep the render log OUTSIDE `output/_work`, because the editor clears that folder.
   - If the old output file is open in a player, the final mux fails. Render with another `--out` folder.
   - If it prints `STOP: N clips failed`, read the ERR lines and fix the cause before running again.
5. **SEO metadata**, researched per song. NEVER a fill-in template; follow `docs/SEO_PLAYBOOK.md`.
   - Run `python tools/seo_research.py --artist "<Artist>" --song "<Song>"`. It is free, takes about 20 s, and can run during the render.
   - Then `python tools/recent_keywords.py --artist "<Artist>" --song "<Song>"`: title keywords only if this month's videos with them get good views (user rule 2026-12-16). Its top 1-2 keywords (true for this video) go word for word into all 3 titles.
   - From that report, write `output/METADATA_<Artist>_<Song>_<Channel>.txt` by hand:
     - 3 different titles (A recommended, B search-phrase first, C hook);
     - a song-specific description with the true BPM and the original year and album;
     - tags of at most 500 characters, built from this song's autocomplete phrases;
     - 3–6 hashtags.
   - Always policy-safe:
     - no lyrics;
     - no "Official" or VEVO;
     - no unrelated artists in the tags;
     - only modifiers that are true for this video.
6. **Final check** (automatic, seconds only): ffprobe shows 3840x2160, 30 fps, frame count = round(song duration × 30), and audio present.
7. **Report in Bengali:** file, clip count, longest clip, effects, fresh vs reused, footage left (no hook-clip line while hook clips are off).
   - If the user has already uploaded a video, never re-render it or undo its history entry.

Never download songs or source videos yourself; the user provides them.

## Installed copies (the folder has `VERSION.txt`)
- At every session start, `tools/session_start.ps1` runs. It:
  - updates the app from the public GitHub repo (code and rules only);
  - checks Python and FFmpeg;
  - lists songs in `audio/` that have no video yet.
- Act on its note:
  - Setup missing → run `powershell -ExecutionPolicy Bypass -File setup_windows.ps1`.
  - New songs listed → start the new-song workflow above for each, one at a time.
- **"update"**, "আপডেট দাও" or "update this repo" → run `powershell -ExecutionPolicy Bypass -File tools/update_app.ps1` and report what changed.
- Updates replace only app files. These are the user's own and are never overwritten:
  - `tools/clip_history.json`, `blocked_ranges.json`, `hook_ranges.json`, `exclude.txt`, `hook.txt`;
  - `user_config.json`;
  - `audio/`, `channel_downloads/`, `output/`.
