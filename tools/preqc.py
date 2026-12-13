#!/usr/bin/env python3
"""PRE-RENDER QC: check every planned clip in its SOURCE before the final 4K export.

Run after a --plan-only dry run (the plan is deterministic, so the render uses the same clips):

  python tools/editor.py --song "audio/X.mp4" --pool channel_downloads --out output --hook-secs 8 --plan-only
  python tools/preqc.py --plan output/_work/plan.json --pool channel_downloads --auto-block

What it does
  * samples each clip's source range 4x per second, after the same crop the editor uses
    (bottom 12 % and 6 % each side removed), so it sees exactly what would end up on screen;
  * BLACK / WHITE-OUT check (automatic): a frame is black if >=97 % of pixels are darker than
    the blackdetect threshold (pix_th 0.08), white if >=97 % are brighter than 235.
    Any clip with >=0.5 s black or white is a FAIL.
    With --auto-block the bad part (+-0.3 s) is added to tools/blocked_ranges.json;
  * writes compact subtitle sheets output/_preqc/strips_NN.jpg (40 clips each): per clip the bottom
    35 % of its start/middle/end frame, clip number on the left (red = auto-failed).
    LOOK at these (usually 4 images) for burned-in subtitles/lyrics/text.
    Text found -> add [src_in, src_out] to blocked_ranges.json by hand.
    --full-sheets also writes big 6-frames-per-clip sheets (only when really needed: slow to review).
  * writes output/_preqc/report.json. Exit code 0 = no automatic failure, 2 = failures found.

After any block is added: run --plan-only again, then preqc again, until it is clean.
Only then render. The plan-only dry run never changes clip_history.json,
so no undo-last is needed in this loop.
"""
import argparse, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np

W, H, FPS, COLS, ROWS = 384, 216, 4, 6, 20
FONT = "C\\:/Windows/Fonts/arialbd.ttf"
HERE = os.path.dirname(os.path.abspath(__file__))

def grab(path, t0, dur):
    # GPU only (user rule): NVDEC decode + scale_cuda; the CPU only gets tiny 384x216 frames
    vf = (f"crop=floor(iw*0.88/2)*2:floor(ih*0.88/2)*2:floor(iw*0.06/2)*2:0,"
          f"fps={FPS},scale_cuda={W}:{H}:interp_algo=2,hwdownload,format=nv12")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-hwaccel", "cuda", "-hwaccel_output_format", "cuda",
           "-ss", f"{t0:.3f}", "-t", f"{dur:.3f}", "-i", path, "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (W * H * 3)
    return np.frombuffer(raw[: n * W * H * 3], np.uint8).reshape(n, H, W, 3)

def runs(flags, step):
    """[(start_idx, end_idx)] of consecutive True values lasting >= 0.5 s"""
    out, s = [], None
    for i, f in enumerate(list(flags) + [False]):
        if f and s is None: s = i
        if not f and s is not None:
            if (i - s) * step >= 0.5: out.append((s, i))
            s = None
    return out

def check(job):
    i, c, path = job
    t0, dur = c["in"], c["src_len"] + 0.15
    fr = grab(path, t0, dur)
    res = {"clip": i, "t": c["t"], "src": c["src"], "in": t0, "out": round(t0 + dur, 3), "problems": []}
    if len(fr) == 0:
        res["problems"].append({"type": "unreadable", "from": t0, "to": t0 + dur}); return res, fr
    y = fr[..., 0] * 0.299 + fr[..., 1] * 0.587 + fr[..., 2] * 0.114
    black = (y < 0.08 * 255).mean(axis=(1, 2)) >= 0.97
    white = (y > 235).mean(axis=(1, 2)) >= 0.97
    step = 1.0 / FPS
    for kind, fl in (("black", black), ("white", white)):
        for a, b in runs(fl, step):
            res["problems"].append({"type": kind, "from": round(t0 + a * step, 2), "to": round(t0 + b * step, 2)})
    return res, fr

def sheet(rows, out):
    lab = 56
    img = np.zeros((len(rows) * H, lab + COLS * W, 3), np.uint8)
    for r, (res, fr) in enumerate(rows):
        if res["problems"]: img[r * H:(r + 1) * H, :lab] = (150, 0, 0)
        if len(fr):
            idx = np.linspace(0, len(fr) - 1, min(COLS, len(fr))).round().astype(int)
            for k, j in enumerate(idx):
                img[r * H:(r + 1) * H, lab + k * W: lab + (k + 1) * W] = fr[j]
    draw = ",".join(f"drawtext=fontfile='{FONT}':text='{res['clip']}':x=6:y={r * H + 40}:fontsize=22:fontcolor=yellow"
                    for r, (res, _) in enumerate(rows))
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{img.shape[1]}x{img.shape[0]}", "-i", "-", "-vf", draw, "-q:v", "3", out]
    p = subprocess.run(cmd, input=img.tobytes(), capture_output=True)
    if p.returncode:  # drawtext unavailable -> sheet without numbers (rows are in clip order)
        subprocess.run(cmd[:-5] + ["-q:v", "3", out], input=img.tobytes(), check=True)

def strips(done, out_dir, per=40, sw=384, sh=76):
    """compact subtitle sheets: per clip the bottom 35 % of 3 frames (start/mid/end), numbered rows"""
    lab = 56
    for k in range(0, len(done), per):
        rows = done[k:k + per]
        img = np.zeros((len(rows) * sh, lab + 3 * sw, 3), np.uint8)
        for r, (res, fr) in enumerate(rows):
            if res["problems"]: img[r * sh:(r + 1) * sh, :lab] = (150, 0, 0)
            if not len(fr): continue
            for j, idx in enumerate(np.linspace(0, len(fr) - 1, 3).round().astype(int)):
                band = fr[idx][int(H * 0.65):]                       # bottom 35 % of the visible frame
                yy = np.linspace(0, band.shape[0] - 1, sh).astype(int)
                xx = np.linspace(0, band.shape[1] - 1, sw).astype(int)
                img[r * sh:(r + 1) * sh, lab + j * sw: lab + (j + 1) * sw] = band[yy][:, xx]
        draw = ",".join(f"drawtext=fontfile='{FONT}':text='{res['clip']}':x=6:y={r * sh + 18}:fontsize=20:fontcolor=yellow"
                        for r, (res, _) in enumerate(rows))
        out = os.path.join(out_dir, f"strips_{k // per:02d}.jpg")
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{img.shape[1]}x{img.shape[0]}", "-i", "-", "-vf", draw, "-q:v", "3", out]
        if subprocess.run(cmd, input=img.tobytes(), capture_output=True).returncode:
            subprocess.run(cmd[:-5] + ["-q:v", "3", out], input=img.tobytes(), check=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default="output/_work/plan.json")
    ap.add_argument("--pool", default="channel_downloads")
    ap.add_argument("--sheets", default="output/_preqc")
    ap.add_argument("--auto-block", action="store_true", help="add black/white parts to blocked_ranges.json")
    ap.add_argument("--full-sheets", action="store_true", help="also write big 6-frames-per-clip sheets (slow to review)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # source names contain characters like ｜
    clips = json.load(open(a.plan, encoding="utf-8"))["clips"]
    os.makedirs(a.sheets, exist_ok=True)
    for f in os.listdir(a.sheets):
        if f.startswith(("sheet_", "strips_")): os.remove(os.path.join(a.sheets, f))
    jobs = [(i, c, os.path.join(a.pool, c["src"])) for i, c in enumerate(clips)]
    with ThreadPoolExecutor(4) as ex:
        done = list(ex.map(check, jobs))
    strips(done, a.sheets)
    if a.full_sheets:
        for k in range(0, len(done), ROWS):
            sheet(done[k:k + ROWS], os.path.join(a.sheets, f"sheet_{k // ROWS:02d}.jpg"))
    bad = [r for r, _ in done if r["problems"]]
    json.dump({"clips": len(done), "failures": bad}, open(os.path.join(a.sheets, "report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"pre-QC: {len(done)} clips checked | {len(bad)} with black/white/unreadable parts | "
          f"subtitle sheets: {a.sheets}/strips_00..{(len(done) - 1) // 40:02d}.jpg (look at these for text)")
    for r in bad:
        for p in r["problems"]:
            print(f"  FAIL clip {r['clip']} at {r['t']}s: {p['type']} {p['from']}-{p['to']}s in {r['src']}")
    if bad and a.auto_block:
        bf = os.path.join(HERE, "blocked_ranges.json")
        d = json.load(open(bf, encoding="utf-8"))
        for r in bad:
            key = os.path.basename(r["src"]).rsplit(".", 1)[0]   # hook clips sit in a sub-folder
            for p in r["problems"]:
                d.setdefault(key, []).append([round(max(0, p["from"] - 0.3), 2), round(p["to"] + 0.3, 2)])
        json.dump(d, open(bf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"auto-blocked {sum(len(r['problems']) for r in bad)} range(s) in {bf}: run --plan-only and preqc again")
    sys.exit(2 if bad else 0)

if __name__ == "__main__":
    main()
