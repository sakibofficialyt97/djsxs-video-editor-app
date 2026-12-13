#!/usr/bin/env python3
"""Contact sheets for reviewing the HOOK CLIPS folder (user rule 2026-12-13):
only HOT, INDOOR moments may be used as hook clips: in-room scenes, smoky/moody interiors,
dancing or posing inside. NEVER outdoor footage. Claude looks at the sheets and writes the
approved parts into tools/hook_ranges.json; the editor uses ONLY those parts.

  python tools/hook_review.py overview            # 16 frames per NOT-yet-reviewed hook video (one row each)
  python tools/hook_review.py overview --all      # every hook video
  python tools/hook_review.py shots N [N ...]     # one frame every --step s for video N (row numbers from overview)
  python tools/hook_review.py plan                # FULL frames of every hook clip in output/_work/plan.json
                                                  # (check before rendering: outdoor clip -> add it to "avoid")

Sheets go to output/_hookreview/. tools/hook_ranges.json format (key = file name without extension):
  "<name>": {"use": "all"}                      whole video is indoor + hot (edges skipped automatically)
  "<name>": {"use": "none"}                     never use (outdoor / not hot)
  "<name>": {"use": [[t0, t1], [t2, t3]]}       only these seconds
"""
import argparse, glob, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RANGES = os.path.join(HERE, "hook_ranges.json")
OUT = os.path.join(ROOT, "output", "_hookreview")
EXT = (".mp4", ".mov", ".mkv", ".webm", ".m4v")


def hook_dir(pool):
    for d in sorted(glob.glob(os.path.join(pool, "*"))):
        if os.path.isdir(d) and re.sub(r"[^a-z]", "", os.path.basename(d).lower()) in ("hookclip", "hookclips"):
            return d
    sys.exit("no 'hook clips' folder in " + pool)


def dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                       capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except ValueError: return 0.0


def frame(p, t, w, h):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", p, "-frames:v", "1",
                        "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if len(r.stdout) == w * h * 3: return Image.frombytes("RGB", (w, h), r.stdout)
    return Image.new("RGB", (w, h), (60, 0, 0))


def font(sz):
    try: return ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", sz)
    except OSError: return ImageFont.load_default()


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["overview", "shots", "plan"])
    ap.add_argument("ids", nargs="*", type=int)
    ap.add_argument("--pool", default=os.path.join(ROOT, "channel_downloads"))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--step", type=float, default=3.0)
    a = ap.parse_args()
    files = sorted(f for f in glob.glob(os.path.join(hook_dir(a.pool), "*")) if f.lower().endswith(EXT))
    rv = json.load(open(RANGES, encoding="utf-8")) if os.path.exists(RANGES) else {}
    os.makedirs(OUT, exist_ok=True)
    idx = {i: f for i, f in enumerate(files)}
    json.dump({i: os.path.basename(f) for i, f in idx.items()}, open(os.path.join(OUT, "index.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    F = font(16)
    if a.mode == "plan":
        pl = json.load(open(os.path.join(ROOT, "output", "_work", "plan.json"), encoding="utf-8"))["clips"]
        hk = [(n, c) for n, c in enumerate(pl) if c.get("hook")]
        w, h, per = 320, 180, 16
        jobs = [(n, k, os.path.join(a.pool, c["src"]), c["in"] + c["src_len"] * f)
                for n, c in hk for k, f in enumerate((0.1, 0.5, 0.9))]
        with ThreadPoolExecutor(12) as ex:
            got = {(n, k): im for n, k, im in ex.map(lambda j: (j[0], j[1], frame(j[2], j[3], w, h)), jobs)}
        for s0 in range(0, len(hk), per):
            rows = hk[s0:s0 + per]
            sheet = Image.new("RGB", (70 + 3 * w, len(rows) * (h + 4)), (0, 0, 0)); dr = ImageDraw.Draw(sheet)
            for r, (n, c) in enumerate(rows):
                dr.text((6, r * (h + 4) + 70), str(n), fill=(255, 255, 0), font=font(26))
                for k in range(3): sheet.paste(got[(n, k)], (70 + k * w, r * (h + 4)))
            fn = os.path.join(OUT, f"plan_{s0 // per:02d}.jpg"); sheet.save(fn, quality=82)
            print(fn, "clips", [n for n, _ in rows])
        for n, c in hk: print(n, c["hook"], f'{c["in"]:.1f}-{c["in"] + c["src_len"]:.1f}s', c["src"])
        return
    if a.mode == "overview":
        todo = [i for i in idx if a.all or os.path.splitext(os.path.basename(idx[i]))[0] not in rv]
        if not todo: print("every hook video is reviewed already"); return
        N, w, h, per = 16, 160, 90, 12
        jobs = []
        for i in todo:
            d = dur(idx[i])
            jobs += [(i, k, idx[i], d * (k + 0.5) / N) for k in range(N)]
        with ThreadPoolExecutor(12) as ex:
            imgs = list(ex.map(lambda j: (j[0], j[1], frame(j[2], j[3], w, h)), jobs))
        got = {(i, k): im for i, k, im in imgs}
        for s in range(0, len(todo), per):
            rows = todo[s:s + per]
            sheet = Image.new("RGB", (60 + N * w, len(rows) * (h + 4)), (0, 0, 0))
            dr = ImageDraw.Draw(sheet)
            for r, i in enumerate(rows):
                dr.text((6, r * (h + 4) + 30), str(i), fill=(255, 255, 0), font=font(24))
                for k in range(N): sheet.paste(got[(i, k)], (60 + k * w, r * (h + 4)))
            fn = os.path.join(OUT, f"overview_{s // per:02d}.jpg"); sheet.save(fn, quality=82)
            print(fn, "rows", rows)
        for i in todo: print(i, os.path.basename(idx[i]))
    else:
        w, h, cols = 192, 108, 8
        for i in a.ids:
            d = dur(idx[i]); ts = [t for t in [x * a.step for x in range(int(d / a.step) + 1)] if t < d - 0.5]
            with ThreadPoolExecutor(12) as ex:
                ims = list(ex.map(lambda t: frame(idx[i], t, w, h), ts))
            rows = (len(ts) + cols - 1) // cols
            sheet = Image.new("RGB", (cols * w, rows * (h + 18)), (0, 0, 0)); dr = ImageDraw.Draw(sheet)
            for n, (t, im) in enumerate(zip(ts, ims)):
                x, y = (n % cols) * w, (n // cols) * (h + 18)
                sheet.paste(im, (x, y + 18)); dr.text((x + 4, y + 1), f"{t:.0f}s", fill=(255, 255, 0), font=F)
            fn = os.path.join(OUT, f"shots_{i:02d}.jpg"); sheet.save(fn, quality=82)
            print(fn, f"{len(ts)} frames every {a.step}s |", os.path.basename(idx[i]))


if __name__ == "__main__":
    main()
