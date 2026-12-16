#!/usr/bin/env python3
# AI beat-sync music video editor — portable (Windows/macOS/Linux).
# Requires: ffmpeg + ffprobe on PATH, pip install librosa numpy
import os, re, sys, json, glob, random, hashlib, argparse, subprocess, platform, math, time
import numpy as np

def ffprobe_dims(path):
    r = subprocess.run(["ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","stream=width,height","-show_entries","format=duration",
        "-of","json",path], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout); s = j["streams"][0]
        return int(s["width"]), int(s["height"]), float(j["format"]["duration"])
    except Exception:
        return None

def find_font():
    cands = [
        r"C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Supplementary/Arial Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for c in cands:
        if os.path.exists(c): return c
    return cands[0]

def esc_font(p):  # escape for ffmpeg drawtext fontfile
    return p.replace("\\","/").replace(":","\\:")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--song", required=True)
    ap.add_argument("--pool", required=True)
    ap.add_argument("--out",  default="output")
    ap.add_argument("--name", default="DJ SXS")
    ap.add_argument("--canvas", default="4k", choices=["4k","1080p"])
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--exclude", default="", help="comma-separated substrings; any source file whose name contains one is skipped")
    ap.add_argument("--hook-secs", dest="hook_secs", type=float, default=0.0,
                    help="open the video with this many seconds drawn ONLY from hook.txt sources (0=off)")
    ap.add_argument("--hook-clips", dest="hook_clips", action="store_true",
                    help="OFF by default (user rule 2026-12-16: no hook-clip system in the videos). Only with this flag "
                         "are hot hook clips from the 'hook clips' folder cut in between the dance footage")
    ap.add_argument("--hook-dir", dest="hook_dir", default="",
                    help="folder of HOOK CLIPS (hot/eye-catching videos). Default: a sub-folder of --pool named "
                         "'hook clips' / 'hook_clips' / 'Hook Clip'... When it has videos: the video OPENS with 3-4 s of "
                         "hook clips, then a burst of 1-3 hook clips lands every 10-15 s (replaces the hook.txt opener)")
    ap.add_argument("--cpu", action="store_true",
                    help="force CPU x264 encoding (default: NVIDIA GPU/NVENC when available)")
    ap.add_argument("--rotate", dest="rotate", action="store_true",
                    help="(now the default) each video uses a window of the source videos least used in the last 3 videos")
    ap.add_argument("--rotate-window", dest="rotate_window", type=int, default=0,
                    help="source videos per render (0=auto ~pool/3)")
    ap.add_argument("--no-rotate", dest="no_rotate", action="store_true",
                    help="use ALL source videos in every render (old behaviour)")
    ap.add_argument("--plan-only", dest="plan_only", action="store_true",
                    help="cut + pick clips and print the check, but render nothing and don't touch clip_history.json")
    a = ap.parse_args()

    W,H = (3840,2160) if a.canvas=="4k" else (1920,1080)
    CRF = "18" if a.canvas=="4k" else "16"
    CQ  = "19" if a.canvas=="4k" else "17"   # NVENC constant-quality target (~matches the CRF)
    # Use NVIDIA NVENC (GPU) by default when ffmpeg has it — many times faster than x264.
    def _has_nvenc():
        try:
            r=subprocess.run(["ffmpeg","-hide_banner","-encoders"],capture_output=True,text=True)
            return "h264_nvenc" in r.stdout
        except Exception:
            return False
    USE_GPU = (not a.cpu) and _has_nvenc()
    if USE_GPU:
        # p7 = highest-quality preset; spatial/temporal AQ keeps gradients clean (no banding).
        VENC = ["-c:v","h264_nvenc","-preset","p4","-tune","hq","-rc","vbr",
                "-cq",CQ,"-b:v","0","-spatial-aq","1","-temporal-aq","1","-aq-strength","8",
                "-profile:v","high","-pix_fmt","yuv420p","-r"]
        print("encoder: GPU (h264_nvenc, p4/hq, cq "+CQ+")")
    else:
        VENC = ["-c:v","libx264","-preset","medium","-crf",CRF,
                "-profile:v","high","-pix_fmt","yuv420p","-r"]
        print("encoder: CPU (libx264, crf "+CRF+")")
    # CPU fallback encoder — used per-clip if a GPU/NVENC encode fails (e.g. the
    # GPU is momentarily busy / out of NVENC sessions) so one hiccup can't nuke a render.
    VENC_CPU = ["-c:v","libx264","-preset","medium","-crf",CRF,
                "-profile:v","high","-pix_fmt","yuv420p","-r"]
    FPS = a.fps
    os.makedirs(a.out, exist_ok=True)
    work = os.path.join(a.out, "_work"); os.makedirs(work, exist_ok=True)
    for f in glob.glob(os.path.join(work,"*")):
        try: os.remove(f)
        except: pass

    h = int(hashlib.md5(os.path.basename(a.song).encode()).hexdigest(),16)
    random.seed(h)
    POS = [("(w-text_w)/2", f"h-th-{int(H*0.045)}"),
           (f"w-text_w-{int(W*0.03)}", f"h-th-{int(H*0.045)}"),
           (f"{int(W*0.03)}", f"h-th-{int(H*0.045)}")]
    NAMES = [a.name, a.name.replace(" ", "  ")]
    px,py = POS[(h//7)%3]; NAME = NAMES[(h//11)%len(NAMES)]
    FS = int(H/27)

    files = sorted(glob.glob(os.path.join(a.pool,"*.mp4")))
    # Permanent + CLI exclusions. exclude.txt sits next to this script: one
    # case-insensitive substring per line (# comments ok). Any source file whose
    # name contains a listed substring is dropped from the pool forever.
    pats=[p.strip().lower() for p in a.exclude.split(",") if p.strip()]
    exf=os.path.join(os.path.dirname(os.path.abspath(__file__)),"exclude.txt")
    if os.path.exists(exf):
        for line in open(exf,encoding="utf-8"):
            line=line.split("#",1)[0].strip()
            if line: pats.append(line.lower())
    if pats:
        kept=[f for f in files if not any(p in os.path.basename(f).lower() for p in pats)]
        print(f"excluded {len(files)-len(kept)} source(s) via {len(pats)} pattern(s); {len(kept)} remain")
        files=kept
    man=[]
    for f in files:
        d = ffprobe_dims(f)
        if d: man.append({"path":f,"w":d[0],"h":d[1],"dur":d[2],"rel":os.path.basename(f)})
    assert man, "no source .mp4 in pool"

    # HOOK CLIPS (user, 2026-12-13): a sub-folder of the pool with hot / eye-catching videos.
    # The video OPENS with 3-4 s of them (never more), then every 10-15 s a burst of 1-3 hook
    # clips is cut in between the normal footage. Same golden rules: every clip <=3 s, a used
    # moment is never used again (clip_history.json), lottery reuse only when the hook folder
    # has no fresh footage left. Only real 16:9 videos are used (no stretching).
    # 2026-12-16 (user): the hook-clip system is OFF. Videos are made the old way again: dance footage
    # only, with the hook.txt opener (--hook-secs). Hook clips come back only with --hook-clips.
    hdir = a.hook_dir if a.hook_clips else ""
    if a.hook_clips and not hdir:
        for d_ in sorted(glob.glob(os.path.join(a.pool, "*"))):
            if os.path.isdir(d_) and re.sub(r"[^a-z]", "", os.path.basename(d_).lower()) in ("hookclip", "hookclips"):
                hdir = d_; break
    hclips = []
    if hdir and os.path.isdir(hdir):
        hfiles = sorted(f for f in glob.glob(os.path.join(hdir, "*"))
                        if os.path.splitext(f)[1].lower() in (".mp4", ".mov", ".mkv", ".webm", ".m4v"))
        if pats: hfiles = [f for f in hfiles if not any(p in os.path.basename(f).lower() for p in pats)]
        for f in hfiles:
            d = ffprobe_dims(f)
            if not d: print(f"hook clips: SKIP (unreadable) {os.path.basename(f)}"); continue
            if not 1.70 <= d[0]/max(1, d[1]) <= 1.82:
                print(f"hook clips: SKIP (not 16:9, {d[0]}x{d[1]} would be stretched) {os.path.basename(f)}"); continue
            if d[2] < 6: print(f"hook clips: SKIP (shorter than 6 s) {os.path.basename(f)}"); continue
            hclips.append({"path": f, "w": d[0], "h": d[1], "dur": d[2], "hook": True,
                           "edge": min(4.0, 0.08*d[2]),
                           "rel": os.path.relpath(f, a.pool).replace(os.sep, "/")})
        # hook_ranges.json (user rule 2026-12-13): only HOT, INDOOR moments, never outdoor footage.
        # Each hook video must be reviewed first (tools/hook_review.py); unreviewed ones are skipped.
        _hr = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hook_ranges.json")
        try: HRANGES = json.load(open(_hr, encoding="utf-8"))
        except Exception: HRANGES = {}
        _keep, _unrev = [], []
        for c in hclips:
            r = HRANGES.get(os.path.splitext(os.path.basename(c["path"]))[0])
            if not isinstance(r, dict): _unrev.append(c); continue
            if r.get("use") == "none": continue
            c["hblock"] = [list(x) for x in r.get("avoid", [])]
            if isinstance(r.get("use"), list):          # only these seconds: block everything else
                cur = 0.0
                for t0, t1 in sorted(r["use"]):
                    if t0 > cur: c["hblock"].append([cur, t0])
                    cur = max(cur, t1)
                if cur < c["dur"]: c["hblock"].append([cur, c["dur"]])
            _keep.append(c)
        if _unrev:
            print(f"hook clips: SKIP {len(_unrev)} video(s) not reviewed yet (indoor/hot check) -> run: python tools/hook_review.py overview")
            for c in _unrev: print(f"   unreviewed: {os.path.basename(c['path'])}")
        hclips = _keep
        # SHOTS (user rule 2026-12-13): a hook clip is always ONE WHOLE SHOT of its hook video: it starts
        # on the shot's first frame and ends inside the same shot (never crosses a scene cut, never starts
        # mid-scene). Scene cuts are found once with ffmpeg and cached in tools/hook_scenes.json.
        _sf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hook_scenes.json")
        try: HSC = json.load(open(_sf, encoding="utf-8"))
        except Exception: HSC = {}
        def _scenes(c):
            # GPU only (user rule): NVDEC decode + scale_cuda; the CPU just compares tiny 256x144 frames
            r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-threads", "1", "-hwaccel", "cuda",
                                "-hwaccel_output_format", "cuda", "-i", c["path"], "-an", "-vf",
                                "scale_cuda=256:144,hwdownload,format=nv12,select='gt(scene,0.30)',showinfo",
                                "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            return sorted({round(float(x), 3) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)})
        todo = [c for c in hclips if abs(HSC.get(os.path.basename(c["path"]), {}).get("dur", -1) - c["dur"]) > 0.5]
        if todo:
            print(f"hook clips: finding scene cuts in {len(todo)} hook video(s) (once, cached) ...", flush=True)
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(2) as ex:
                for n_, (c, cuts) in enumerate(zip(todo, ex.map(_scenes, todo)), 1):
                    HSC[os.path.basename(c["path"])] = {"dur": c["dur"], "cuts": cuts}
                    json.dump(HSC, open(_sf, "w", encoding="utf-8"), ensure_ascii=False)   # saved after each video
                    if n_ % 10 == 0: print(f"   scene cuts: {n_}/{len(todo)}", flush=True)
        for c in hclips:
            b_ = [0.0] + HSC[os.path.basename(c["path"])]["cuts"] + [c["dur"]]
            c["shots"] = [(x, y) for x, y in zip(b_, b_[1:]) if y - x >= 0.8]
        if hclips: print(f"hook clips: {len(hclips)} video(s) in '{os.path.basename(hdir)}' (indoor/hot parts only) -> first hook after 2-4 s of dance, then one after every 2-5 s of dance")

    # HOOK pool: for the first --hook-secs seconds, pull clips only from sources
    # listed in hook.txt (women-forward / high-energy openers). Same matching as
    # exclude.txt. Falls back to the full pool if the list is empty/missing.
    hookpats=[]
    hf=os.path.join(os.path.dirname(os.path.abspath(__file__)),"hook.txt")
    if a.hook_secs>0 and os.path.exists(hf):
        for line in open(hf,encoding="utf-8"):
            line=line.split("#",1)[0].strip()
            if line: hookpats.append(line.lower())
    hookman=[m for m in man if any(p in os.path.basename(m["path"]).lower() for p in hookpats)] if hookpats else []
    HOOK_SECS = a.hook_secs if hookman else 0.0
    if hclips: hookman=[]; HOOK_SECS=0.0      # the hook-clips folder replaces the old hook.txt opener

    # FOOTAGE ROTATION: each render uses only a rotating WINDOW of the pool, so
    # back-to-back videos don't share source footage; the window advances every
    # render and the pool recycles after ~pool/window videos. State persists in
    # rotation.json next to this script. The HOOK opener is exempt (it always
    # draws from hook.txt). The body (everything after the hook) uses the window.
    # (user, 2026-12-11: "same kind of footage every time?") Rotation is now ON by default and
    # built from clip_history.json, NOT a state file: the sources used least in the last 3
    # videos are picked, so a --plan-only dry run and the real render get the SAME window,
    # and back-to-back videos show different source videos (different people/places/looks).
    bodyman = man
    if not a.no_rotate and len(man) > 8:
        _cf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clip_history.json")
        try: _hist = json.load(open(_cf, encoding="utf-8")).get("renders", [])
        except Exception: _hist = []
        _songs = []          # one entry per distinct recent song (Dark Horse twin counts once)
        for rr in reversed(_hist):
            nm = rr.get("song") if "ranges" in rr else None
            if nm and nm in [s for s, _ in _songs]: continue
            _songs.append((nm, rr.get("ranges", {}) if "ranges" in rr else rr))
            if len(_songs) == 3: break
        recent = {}
        for w, (_, rg) in zip((3.0, 2.0, 1.0), _songs):
            for bn, rs in rg.items():
                if isinstance(rs, list): recent[bn] = recent.get(bn, 0.0) + w * sum(x[1]-x[0] for x in rs)
        total = {}
        for rr in _hist:
            for bn, rs in (rr.get("ranges", {}) if "ranges" in rr else rr).items():
                if isinstance(rs, list): total[bn] = total.get(bn, 0.0) + sum(x[1]-x[0] for x in rs)
        tie = random.Random(os.path.basename(a.song))
        names = sorted((os.path.basename(m["path"]) for m in man),
                       key=lambda bn: (round(recent.get(bn, 0.0)), total.get(bn, 0.0) / max(1.0, next(
                           m["dur"] for m in man if os.path.basename(m["path"]) == bn)), tie.random()))
        RW = a.rotate_window if a.rotate_window > 0 else max(16, len(names)//3)   # NOT "W": W is the canvas width
        RW = max(8, min(RW, len(names)))
        winset = set(names[:RW])
        bodyman = [m for m in man if os.path.basename(m["path"]) in winset] or man
        print(f"rotation: {len(bodyman)} of {len(man)} source videos this render (least used in the last 3 videos)")

    import librosa
    wav = os.path.join(work,"song.wav")
    subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",a.song,
                    "-vn","-ac","1","-ar","22050",wav], check=True)
    y,sr = librosa.load(wav, sr=22050, mono=True)
    SDUR = float(librosa.get_duration(y=y, sr=sr))
    tempo,beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    beats = list(map(float, beats))
    rms = librosa.feature.rms(y=y, hop_length=512)[0]
    trms = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=512)
    rms = np.convolve(rms, np.ones(9)/9, mode="same")
    lo,hi = np.percentile(rms,5), np.percentile(rms,95)
    energy = np.clip((rms-lo)/(hi-lo+1e-9),0,1)
    def e_at(t):
        i = max(0,min(len(energy)-1,int(np.searchsorted(trms,t)))); return float(energy[i])
    # =====================================================================================
    # MUSIC MAP — the edit follows the song: beats, bar downbeats, accents (kick/snare hits),
    # energy sections (calm / mid / build / high) and drops.
    # =====================================================================================
    nb=len(beats)
    be=np.array([e_at(b) for b in beats]) if nb else np.zeros(0)
    onset=librosa.onset.onset_strength(y=y, sr=sr, hop_length=512)
    tons=librosa.frames_to_time(np.arange(len(onset)), sr=sr, hop_length=512)
    def o_at(t):
        i=int(np.searchsorted(tons,t)); i0=max(0,i-2); i1=min(len(onset),i+3)
        return float(onset[i0:i1].max()) if i1>i0 else 0.0
    acc=np.array([o_at(b) for b in beats]) if nb else np.zeros(0)
    if nb: acc=acc/(np.percentile(acc,95)+1e-9)                 # accent strength per beat (~0..1)
    phase=int(np.argmax([acc[p::4].sum() for p in range(4)])) if nb>=8 else 0
    down=set(range(phase,nb,4))                                  # bar downbeats
    sec_e=np.convolve(be,np.ones(8)/8,mode="same") if nb>=8 else be
    drop_idx=[]
    for i in range(4,nb):
        if np.mean(be[i:i+2])-np.mean(be[max(0,i-4):i])>0.28 and np.mean(be[i:i+2])>0.6:
            if not drop_idx or beats[i]-beats[drop_idx[-1]]>6: drop_idx.append(i)
    # thresholds follow THIS song's own dynamics (what a human editor feels), with absolute guards
    q25,q75=(np.percentile(sec_e,25),np.percentile(sec_e,75)) if nb else (0.3,0.6)
    CALM_T=min(q25+0.02,0.33); HIGH_T=max(min(q75,0.62),0.35)
    sec=["high" if e>=HIGH_T else "calm" if e<=CALM_T else "mid" for e in sec_e]
    for i in range(8,nb):                                        # a high section after a quiet run = drop too
        if sec[i]=="high" and all(s!="high" for s in sec[i-8:i]) and all(abs(i-d)>8 for d in drop_idx):
            drop_idx.append(i)
    drop_idx=sorted(drop_idx); drops=[beats[i] for i in drop_idx]
    for di in drop_idx:                                          # the run-up into each drop = build
        for j in range(max(0,di-16),di):
            if sec[j]!="high": sec[j]="build"
    def sec_at(t):
        i=int(np.searchsorted(beats,t+0.05))-1
        return sec[max(0,min(nb-1,i))] if nb else "mid"
    print(f"music: {60/float(np.median(np.diff(beats))) if nb>1 else 0:.0f} bpm | {nb} beats | {len(drops)} drop(s) | "
          + " ".join(f"{s}:{sum(1 for x in sec if x==s)}" for s in ("calm","mid","build","high")))

    clipf=os.path.join(os.path.dirname(os.path.abspath(__file__)),"clip_history.json")
    try: _ch=json.load(open(clipf,encoding="utf-8")).get("renders",[])
    except Exception: _ch=[]
    NR=len(_ch)   # index this render gets in the history

    # =====================================================================================
    # STYLE PROFILE — every video gets its OWN edit style (user, 2026-12-06: never a template).
    # 60 random profiles are drawn and the one MOST DIFFERENT from the last 3 videos wins.
    # Includes which beat effects this video uses at all: sometimes none (only cuts +
    # slow motion), sometimes speed ramps / zoom punches / drop flashes, in any mix.
    # =====================================================================================
    rng=random.Random(h ^ (NR*7919+1))
    CH=dict(
        hi=[[2],[4],[2,2,4],[4,2,2],[2,4],[4,4,2,2],[2,2,2,4]],   # beats per cut in high/drop parts
        mid=[[4],[6],[4,6],[6,4,4],[4,4,6]],
        calm=["max",[6],[8],[6,8]],                               # calm parts: long holds (still <=3s)
        build=["accel","steady","accel_late"],                    # how cuts speed up into a drop
        slow_rate=[0.5,0.6,0.75],                                 # slow-motion speed
        slow_calm=[0.35,0.6,0.85],                                # share of calm clips in slow motion
        slow_mid=[0.0,0.1,0.2],
        fx=([[],["ramp"]] if USE_GPU else          # GPU render (user rule): no zoom punch / drop flash
            [[],["ramp"],["zoom"],["flash"],["ramp","zoom"],["ramp","flash"],["zoom","flash"],["ramp","zoom","flash"]]),
        zoom_rate=[0.12,0.22,0.35],
        flash_max=[2,3,4],
        hook=[6,8,10],
        cut_on=["accent","downbeat"],                             # snap cuts to the hardest hit or the bar start
        text_pos=[0,1,2],
    )
    past=[r.get("style") for r in _ch[-3:] if isinstance(r,dict) and isinstance(r.get("style"),dict)]
    def _dist(p,q): return sum(1 for k in CH if json.dumps(p.get(k))!=json.dumps(q.get(k)))
    best=None
    for _ in range(60):
        p={k:rng.choice(v) for k,v in CH.items()}
        sc_=min([_dist(p,q) for q in past] or [len(CH)])+rng.random()*0.5
        if best is None or sc_>best[0]: best=(sc_,p)
    ST=best[1]; FX=set(ST["fx"])
    px,py=POS[ST["text_pos"]]
    if a.hook_secs>0 and hookman: HOOK_SECS=float(ST["hook"])
    if HOOK_SECS: print(f"hook: first {HOOK_SECS:.0f}s from {len(hookman)} hook source(s)")
    print("style: "+json.dumps(ST,ensure_ascii=False))

    # =====================================================================================
    # CUT PLAN — GOLDEN RULE (user, 2026-12-06; raised to 4 s on 2026-12-14): NO CLIP LONGER THAN 4 SECONDS. EVER.
    # Cuts land on beats chosen by the section the music is in; always cut ON a drop.
    # Boundaries are snapped to the 30fps frame grid so the edit never drifts off the beat.
    # =====================================================================================
    MAXC=4.0; MINC=0.9
    pat_i={"high":0,"mid":0,"calm":0}
    def want_beats(s, bi):
        if s=="build":
            nd=next((d for d in drop_idx if d>bi),None); left=(nd-bi) if nd is not None else 16
            if ST["build"]=="steady": return 4
            if ST["build"]=="accel": return 4 if left>8 else 2
            return 6 if left>12 else 4 if left>6 else 2
        if s=="calm" and ST["calm"]=="max": return 99
        pat={"high":ST["hi"],"mid":ST["mid"],"calm":ST["calm"]}[s]
        v=pat[pat_i[s]%len(pat)]; pat_i[s]+=1; return v
    cuts=[0.0]; k=0; ct=0.0
    HE=0.0                                   # no hook opener any more (user rule 2026-12-14): the video opens on dance
    while SDUR-ct>0.05:
        rem=SDUR-ct
        if rem<=MAXC: break
        if rem<MAXC+MINC: cuts.append(ct+rem/2); break
        while k<nb and beats[k]<=ct+0.05: k+=1
        nt=None
        for d in drops:
            if ct+MINC<=d<=ct+MAXC: nt=d; break
        if nt is None:
            okb=[i for i in range(k,nb) if MINC<=beats[i]-ct<=MAXC]
            if okb:
                bi=max(0,k-1); s=sec[bi]; w=bi+want_beats(s,bi)
                ok2=[i for i in okb if i<=w]
                if ok2:
                    tgt=max(ok2)
                    near=[i for i in ok2 if abs(i-tgt)<=1]
                    if s in ("high","mid","build"):
                        if ST["cut_on"]=="accent": tgt=max(near,key=lambda i:acc[i])
                        else:
                            dn=[i for i in near if i in down]
                            if dn: tgt=dn[-1]
                    nt=beats[tgt]
                else: nt=beats[min(okb)]
            else:                                  # no usable beat within 3s: split evenly
                nxt=next((beats[i] for i in range(k,nb) if beats[i]-ct>MAXC), SDUR)
                gap=nxt-ct; nt=ct+gap/math.ceil(gap/MAXC)
        nt=min(nt,ct+MAXC); cuts.append(nt); ct=nt
    TOTF=int(round(SDUR*FPS)); MAXF=int(MAXC*FPS)
    F=[0]
    for c_ in cuts[1:]:
        f=int(round(c_*FPS))
        if f>F[-1]: F.append(min(f,F[-1]+MAXF))
    while TOTF-F[-1]>MAXF: F.append(F[-1]+min(MAXF,(TOTF-F[-1])//2))
    F.append(TOTF)
    beat_set=[(i,b) for i,b in enumerate(beats)]
    def _seg(f0,f1):
        st=f0/FPS; nf=f1-f0; ln=nf/FPS
        return dict(st=st,nf=nf,ln=ln,sec=sec_at(st),
                    drop=any(abs(st-d)<1.5/FPS for d in drops),
                    predrop=any(abs(st+ln-d)<1.5/FPS for d in drops),
                    inner=[(bi,b-st) for bi,b in beat_set if st+0.25<b<st+ln-0.2],hook="")
    SEG=[_seg(F[i],F[i+1]) for i in range(len(F)-1)]
    assert all(s["nf"]<=MAXF and s["ln"]<=MAXC+1e-6 for s in SEG), f"golden rule broken: a clip is longer than {MAXC:.0f}s"
    # HOOK-CLIP slots (user rules 2026-12-13/14): the video OPENS ON DANCE (never a hook at 0 s); the first
    # hook clip comes after 2-4 s (1-2 dance clips). Then the WHOLE song alternates: 2-5 s of dance
    # footage, then ONE hot hook clip (<=4 s, on the beat),
    # then 2-5 s of dance again ... so viewers keep watching for the next hook (average view duration).
    # The dance gap follows the music: drop/high/build -> 2-3 s, mid -> 2-4 s, calm -> 3-5 s.
    # A hook clip lands ON a drop when a drop falls in the allowed gap. Hard limits are asserted below.
    for s in SEG: s["hook"]=""
    n_burst=0; GAPMIN=2.0; GAPMAX=5.0; FIRST=(2.0,4.0); HFIRST=0.0
    if hclips and SDUR > 20:
        hr=random.Random(h ^ (NR*104729+17))
        pe=0.0                                         # end of the previous hook clip (0 = song start)
        while True:
            L=len(SEG)-1                               # the very last clip is dance
            g0,g1=(FIRST if pe==0.0 else (GAPMIN,GAPMAX))
            cand=[j for j in range(1 if pe==0.0 else 0,L) if not SEG[j]["hook"] and g0-0.01 <= SEG[j]["st"]-pe <= g1+0.01]
            if not cand and pe+g1+MINC < SDUR-1.0:
                # no clip starts 2-5 s after the hook (4 s clips can jump over the window):
                # split the dance clip that spans it, on the beat nearest the middle of the window
                sp=next((j for j,x in enumerate(SEG) if x["st"] < pe+g0 and x["st"]+x["ln"] > pe+g1), None)
                if sp is not None:
                    x=SEG[sp]; a0=max(pe+g0, x["st"]+MINC); a1=min(pe+g1, x["st"]+x["ln"]-MINC)
                    if a1 > a0:
                        mid=pe+(g0+g1)/2; bb=[b for b in beats if a0<=b<=a1]
                        t=min(bb,key=lambda b:abs(b-mid)) if bb else (a0+a1)/2
                        f0=int(round(x["st"]*FPS)); f1=f0+x["nf"]; fm=int(round(t*FPS))
                        if f0 < fm < f1:
                            SEG[sp:sp+1]=[_seg(f0,fm),_seg(fm,f1)]; continue
            if not cand: break
            sc=SEG[cand[0]]["sec"]
            lo,hi=(2.0,3.5) if pe==0.0 else {"high":(2.0,3.0),"build":(2.0,3.0),"mid":(2.0,4.0)}.get(sc,(3.0,5.0))
            T=pe+hr.uniform(lo,hi)
            dj=[j for j in cand if SEG[j]["drop"]]
            j=dj[0] if dj else min(cand,key=lambda j:abs(SEG[j]["st"]-T))
            SEG[j]["hook"]="burst"; n_burst+=1
            pe=SEG[j]["st"]+SEG[j]["ln"]
        # hard check: first hook at 2-4 s (never at 0), then no dance stretch longer than 5 s
        hk=[]
        for s in SEG:                                  # hook stretches
            if s["hook"]:
                if hk and abs(hk[-1][1]-s["st"])<0.01: hk[-1]=(hk[-1][0],s["st"]+s["ln"])
                else: hk.append((s["st"],s["st"]+s["ln"]))
        gaps=[b0-a1 for (a0,a1),(b0,b1) in zip(hk,hk[1:])]
        assert all(g<=GAPMAX+0.05 for g in gaps) and SDUR-hk[-1][1]<=GAPMAX+3.05, \
            f"hook rule broken: a dance stretch is {max(gaps+[0]):.1f}s (max {GAPMAX}s)"
        HGAPS=(min(gaps),max(gaps)) if gaps else (0,0); HFIRST=hk[0][0]
        assert SEG[0]["hook"]=="" and FIRST[0]-0.05 <= HFIRST <= FIRST[1]+0.05, \
            f"hook rule broken: the first hook clip starts at {HFIRST:.2f}s (must be 2-4 s, after 1-2 dance clips)"

    # =====================================================================================
    # TREATMENT — slow motion where the music breathes; beat effects only if this video's
    # style uses them. Colour is never touched.
    #   speed (s1 until T1, then s2): s<1 = slow motion. Sources are 60fps -> smooth.
    # =====================================================================================
    flashes=0
    for s in SEG:
        s1=s2=1.0; T1=0.0
        if s["sec"]=="calm" and rng.random()<ST["slow_calm"]: s1=s2=ST["slow_rate"]
        elif s["sec"]=="mid" and rng.random()<ST["slow_mid"]: s1=s2=ST["slow_rate"]
        inner=s["inner"]
        if "ramp" in FX and s["predrop"] and inner:          # hang: normal, then slow into the drop
            T1=inner[-1][1]; s1=1.0; s2=0.45
        elif "ramp" in FX and s["drop"] and inner and rng.random()<0.6:   # impact: slow, snap to speed on the next beat
            T1=inner[0][1]; s1=0.45; s2=1.0
        if s["hook"]: s1=s2=1.0; T1=0.0        # hook clips play at real speed (often 24-30 fps sources)
        s["spd"]=(s1,round(T1,3),s2)
        s["src"]=round(T1*s1+(s["ln"]-T1)*s2,3)             # seconds of source footage this clip eats
        s["punch"]=[]
        if "zoom" in FX and not s["hook"] and s["sec"] in ("high","build") and inner and rng.random()<ST["zoom_rate"]:
            s["punch"]=[max(inner,key=lambda x:acc[x[0]])[1]]
        s["flash"]=False
        if "flash" in FX and s["drop"] and flashes<ST["flash_max"]: s["flash"]=True; flashes+=1
    n_slow=sum(1 for s in SEG if s["spd"][0]<1 and s["spd"][2]<1)
    n_ramp=sum(1 for s in SEG if s["spd"][1]>0)
    n_punch=sum(1 for s in SEG if s["punch"]); n_flash=sum(1 for s in SEG if s["flash"])

    order=bodyman[:]; random.shuffle(order); pool=order[:]
    horder=hookman[:]; random.shuffle(horder); hpool=horder[:]
    # ===== RULE (user, 2026-12-06): FOOTAGE USED ONCE IS NEVER USED AGAIN. =====
    # clip_history.json keeps the exact source time-range of every clip from EVERY past
    # render, forever (never trimmed). A new clip may not overlap any of them (+0.6s
    # padding), nor another clip of this render.
    used={}   # basename -> [(in, out, at_in_video_or_None, render_index)]
    for ri,rr in enumerate(_ch):
        rngs = rr.get("ranges",{}) if "ranges" in rr else rr
        for bn,rs in rngs.items():
            if not isinstance(rs,list): continue
            for x in rs:
                used.setdefault(bn,[]).append((float(x[0]),float(x[1]),float(x[2]) if len(x)>2 else None,ri))
    # blocked_ranges.json: parts of sources that must never be used (burned-in subtitles etc.)
    bf=os.path.join(os.path.dirname(os.path.abspath(__file__)),"blocked_ranges.json")
    try: _blk=json.load(open(bf,encoding="utf-8"))
    except Exception: _blk={}
    for key,rs in _blk.items():
        if key.startswith("_") or not isinstance(rs,list): continue
        for m in man+hclips:
            bn=os.path.basename(m["path"])
            if key.lower() in bn.lower():
                for r0,r1 in rs: used.setdefault(bn,[]).append((float(r0),float(r1),None,-1))
    for m in hclips:                                   # outdoor / not-hot parts of hook videos
        for r0,r1 in m.get("hblock",[]): used.setdefault(os.path.basename(m["path"]),[]).append((float(r0),float(r1),None,-1))
    PAD=0.6; EDGE=4.0
    def free_ip(c, ln):
        """random start time in c whose [s,s+ln] touches no used range, or None"""
        eg=c.get("edge",EDGE); lo,hi=eg, c["dur"]-eg-ln
        if hi<=lo: return None
        blocks=sorted((r[0]-PAD-ln, r[1]+PAD) for r in used.get(os.path.basename(c["path"]),[]))
        gaps=[]; cur=lo
        for b0,b1 in blocks:
            if b0>cur: gaps.append((cur,min(b0,hi)))
            cur=max(cur,b1)
            if cur>=hi: break
        if cur<hi: gaps.append((cur,hi))
        gaps=[(g0,g1) for g0,g1 in gaps if g1-g0>0.01]
        if not gaps: return None
        x=random.uniform(0,sum(g1-g0 for g0,g1 in gaps))
        for g0,g1 in gaps:
            if x<=g1-g0: return g0+x
            x-=g1-g0
        return gaps[-1][0]
    def shot_ip(c, src, tol, lottery=False):
        """start of a WHOLE SHOT of hook video c that is src..src+tol s long: the clip runs from the shot's
        first frame and ends inside the same shot. Fresh shots only (lottery=True: shots used in older videos,
        never in this one, never blocked, never the same cut, least used first)."""
        eg=c.get("edge",EDGE); rs=used.get(os.path.basename(c["path"]),[]); out=[]
        for x,y in c.get("shots",[]):
            st0=x+0.04
            if st0<eg or y>c["dur"]-eg or not (src+0.06 <= y-x <= src+0.06+tol): continue
            hits=[r for r in rs if st0-PAD<r[1] and r[0]<y+PAD]
            if not lottery:
                if hits: continue
                out.append((1.0,st0))
            else:
                if any(r[3]==NR or r[3]==-1 for r in hits) or any(abs(st0-r[0])<0.5 for r in hits): continue
                out.append((1.0/(1+len(hits))**2,st0))
        if not out: return None
        return random.choices([o[1] for o in out],[o[0] for o in out])[0]
    # LOTTERY REUSE (user, 2026-12-06): only when NO unused footage is left anywhere.
    # Draw a random moment from the whole pool like a lottery ticket; footage used fewer
    # times has a much bigger chance. A drawn moment is rejected if it: was already used
    # in THIS video; is the identical cut (same start second) as before; would sit within
    # 30s of the place in the video where it sat before; or (if anything else is possible)
    # was used in the last 3 videos.
    SAMEPLACE=30.0
    def lottery_ip(st, ln, avoid, src_pool=None):
        cands=[]
        for strict in (True, False):
            for c in (src_pool or man):
                if c is avoid: continue
                eg=c.get("edge",EDGE); lo,hi=eg,c["dur"]-eg-ln
                if hi<=lo: continue
                rs=used.get(os.path.basename(c["path"]),[])
                for _ in range(6):
                    s0=random.uniform(lo,hi); e0=s0+ln
                    hits=[r for r in rs if s0<r[1]+PAD and r[0]-PAD<e0]
                    if any(r[3]==NR or r[3]==-1 for r in hits): continue   # this video / blocked
                    if any(abs(s0-r[0])<0.5 for r in hits): continue
                    if any(r[2] is not None and abs(r[2]-st)<SAMEPLACE for r in hits): continue
                    if strict and any(r[3]>=NR-3 for r in hits): continue
                    cands.append((1.0/(1+len(hits))**2, c, s0))
            if cands: break
        if not cands: return None, None
        x=random.uniform(0,sum(w for w,_,_ in cands))
        for w,c,s0 in cands:
            if x<=w: return c,s0
            x-=w
        return cands[-1][1], cands[-1][2]
    this_render={}
    last=None; assigned=[]; reused=0
    tries=2*(len(order)+len(horder))+4
    # hook clips: least-used source first (whole history), then cycle, so every video starts
    # on different hook videos and back-to-back bursts come from different videos.
    _husage={}
    for rr in _ch:
        for bn,rs in (rr.get("ranges",{}) if "ranges" in rr else rr).items():
            if isinstance(rs,list): _husage[bn]=_husage.get(bn,0.0)+sum(x[1]-x[0] for x in rs)
    _ht=random.Random(h ^ 0x51f15e)
    hq=sorted(hclips,key=lambda c:(round(_husage.get(os.path.basename(c["path"]),0.0)/max(1.0,c["dur"]),2),_ht.random()))
    last_h=None; h_reused=0
    for s in SEG:
        st,need=s["st"],s["src"]+0.15
        if s["hook"]:
            cand=None; ip=None
            for tol in (0.45, 0.9, 1.6):       # a shot just as long as this beat slot (whole scene, tiny tail loss)
                for _ in range(len(hq)):
                    c=hq.pop(0); hq.append(c)
                    if c is last_h and len(hq)>1: continue
                    p=shot_ip(c,s["src"],tol)
                    if p is not None: cand,ip=c,p; break
                if cand is not None: break
            if cand is None:                 # no fresh whole shot left -> lottery among older shots (hook folder only)
                for tol in (0.45, 0.9, 1.6):
                    for c in sorted(hclips,key=lambda c:random.random()):
                        if c is last_h: continue
                        p=shot_ip(c,s["src"],tol,lottery=True)
                        if p is not None: cand,ip=c,p; break
                    if cand is not None: break
                reused+=1; h_reused+=1
                if cand is None:
                    sys.exit(f"STOP at {st:.1f}s: hook clips folder has no whole shot of {s['src']:.2f}s left. Add more hook videos.")
            last_h=cand; ip=round(ip,3)
            bn=os.path.basename(cand["path"])
            used.setdefault(bn,[]).append((ip,ip+need,st,NR))
            this_render.setdefault(bn,[]).append((ip,round(ip+need,3),round(st,2)))
            assigned.append((s,cand,ip))
            continue
        use_hook = (st < HOOK_SECS and hookman)
        cand=None; ip=None
        for t in range(tries):
            if use_hook and t < 2*len(horder):
                if not hpool: hpool=horder[:]; random.shuffle(hpool)
                c=hpool.pop()
            else:
                if not pool: pool=order[:]; random.shuffle(pool)
                c=pool.pop()
            if c is last and len(order)>1: continue
            p=free_ip(c,need)
            if p is not None: cand,ip=c,p; break
        if cand is None and len(bodyman) < len(man):   # rotation window dry -> fresh from whole pool
            for c in random.sample(man, len(man)):
                if c is last: continue
                p=free_ip(c,need)
                if p is not None: cand,ip=c,p; break
        if cand is None:                   # fresh footage is exhausted EVERYWHERE -> lottery reuse
            cand,ip=lottery_ip(st,need,last); reused+=1
            if cand is None:
                sys.exit(f"STOP at {st:.1f}s: pool too small even for lottery reuse. Add new source videos.")
        last=cand; ip=round(ip,3)
        bn=os.path.basename(cand["path"])
        used.setdefault(bn,[]).append((ip,ip+need,st,NR))
        this_render.setdefault(bn,[]).append((ip,round(ip+need,3),round(st,2)))
        assigned.append((s,cand,ip))
    mx=max(s["ln"] for s,_,_ in assigned)
    print(f"clips: {len(assigned)} | longest {mx:.2f}s (max {MAXC:.2f}) | sources: {len(this_render)} | {len(assigned)-reused} fresh, {reused} lottery-reused")
    print(f"edit: {n_slow} slow-motion | {n_ramp} speed-ramps | {n_punch} zoom-punches | {n_flash} drop-flashes")
    def _left(ms):
        dur={os.path.basename(m["path"]):m["dur"] for m in ms}
        return sum(max(0.0,m["dur"]-2*m.get("edge",EDGE)) for m in ms)-sum(max(0.0,min(r[1],dur[bn])-max(r[0],0.0))+2*PAD
                   for bn,rs in used.items() if bn in dur for r in rs)
    free_s=_left(man)
    print(f"unused footage left in pool after this video: ~{max(0,free_s)/60:.0f} min (~{int(max(0,free_s)/(SDUR*1.5))} more videos of this length)")
    if hclips:
        hs=[s for s,_,_ in assigned if s["hook"]]; hsec=sum(s["src"]+0.15 for s in hs)
        hsrc=len({os.path.basename(c["path"]) for s,c,_ in assigned if s["hook"]})
        hleft=_left(hclips)
        print(f"hook clips: video opens on dance, first hook at {HFIRST:.2f}s ({sum(1 for s,_,_ in assigned if s['st']<HFIRST-0.01)} dance clip(s) first) + {n_burst} hook clips, one after every 2-5 s of dance (gaps {HGAPS[0]:.1f}-{HGAPS[1]:.1f}s) | {hsec:.0f}s of hook footage from {hsrc} hook video(s) | "
              f"{h_reused} lottery | hook footage left ~{max(0,hleft)/60:.1f} min (~{int(max(0,hleft)/max(1.0,hsec))} more videos)")
    json.dump({"style":ST,"clips":[{"t":round(s["st"],3),"len":round(s["ln"],3),"frames":s["nf"],"sec":s["sec"],
               "speed":s["spd"],"punch":s["punch"],"flash":s["flash"],"src":c["rel"],"in":ip,"src_len":s["src"],
               "hook":s["hook"]}
               for s,c,ip in assigned]},
              open(os.path.join(work,"plan.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=0)
    if a.plan_only:
        print("plan-only: nothing rendered, history not changed (plan in _work/plan.json)"); return
    def _save_history():
        _ch.append({"song":os.path.basename(a.song),"date":time.strftime("%Y-%m-%d %H:%M"),"style":ST,"ranges":this_render})
        json.dump({"renders":_ch}, open(clipf,"w",encoding="utf-8"), ensure_ascii=False)

    font=esc_font(find_font())
    draw=(f"drawtext=fontfile='{font}':text='{NAME}':fontcolor=white@0.85:fontsize={FS}:"
          f"x={px}:y={py}:shadowcolor=black@0.45:shadowx=3:shadowy=3")
    # unsharp runs BEFORE the upscale (at source res ~1080p) — same look, ~2x cheaper
    # than sharpening at 4K, which was the real render bottleneck.
    # Per-clip filter chain. Order: remove bottom text -> speed (slow-mo / ramp) -> 30fps ->
    # mild sharpen -> 4K (with zoom punch if any) -> [drop flash] -> DJ SXS. NO colour change.
    # GPU-ONLY render (user rule 2026-12-13): NVDEC decode -> crop (hw crop) -> speed -> 30 fps ->
    # scale_cuda 4K lanczos -> overlay_cuda channel text (PNG drawn once) -> NVENC. No sharpen / zoom / flash.
    # overlay_cuda pads the frame to a 32-row multiple (2160 -> 2176); the final mux crops those empty
    # bottom rows with the h264_metadata bitstream filter (no re-encode).
    textpng=os.path.join(work,"text.png")
    if USE_GPU:
        subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-f","lavfi","-i",
                        f"color=c=black@0.0:s={W}x{H},format=rgba","-vf",draw,"-frames:v","1",textpng],check=True)
    def clip_fc(s):
        f=[] if s["hook"] else ["crop=floor(iw*0.88/2)*2:floor(ih*0.88/2)*2:floor(iw*0.06/2)*2:0"]
        s1,T1,s2=s["spd"]
        if T1>0:
            a_=T1*s1; f.append(f"setpts='(if(lt(T,{a_:.4f}),T/{s1},{T1}+(T-{a_:.4f})/{s2}))/TB'")
        elif s1!=1.0: f.append(f"setpts=PTS/{s1}")
        f+= [f"fps={FPS}", f"scale_cuda={W}:{H}:interp_algo=4:format=yuv420p"]
        return "[0:v]"+",".join(f)+"[v];[1:v]format=yuva420p,hwupload_cuda[t];[v][t]overlay_cuda=0:0:shortest=1[o]"
    def clip_vf(s):
        # HOOK clips (user, 2026-12-13): clean footage with no text -> used AS IS:
        # no bottom crop, no sharpen, no zoom; only real speed, 30 fps and the 4K scale.
        if s["hook"]:
            f=[f"fps={FPS}",f"scale={W}:{H}:flags=lanczos","setsar=1,format=yuv420p"]
            if s["flash"]: f.append("fade=t=in:st=0:d=0.1:c=white")
            f+=[draw,"tpad=stop_mode=clone:stop=15"]
            return ",".join(f)
        f=["crop=floor(iw*0.88/2)*2:floor(ih*0.88/2)*2:floor(iw*0.06/2)*2:0"]
        s1,T1,s2=s["spd"]
        if T1>0:
            a_=T1*s1; f.append(f"setpts='(if(lt(T,{a_:.4f}),T/{s1},{T1}+(T-{a_:.4f})/{s2}))/TB'")
        elif s1!=1.0: f.append(f"setpts=PTS/{s1}")
        f.append(f"fps={FPS}")
        f.append("unsharp=3:3:0.4:3:3:0.0")
        if s["punch"]:
            z="1+"+"+".join(f"0.06*gte(t,{tb:.3f})*exp(-(t-{tb:.3f})/0.15)" for tb in s["punch"])
            f.append(f"scale=w='trunc({W}*({z})/2)*2':h='trunc({H}*({z})/2)*2':eval=frame:flags=lanczos")
            f.append(f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2")
        else:
            f.append(f"scale={W}:{H}:flags=lanczos")
        f.append("setsar=1,format=yuv420p")
        if s["flash"]: f.append("fade=t=in:st=0:d=0.1:c=white")
        f.append(draw)
        f.append("tpad=stop_mode=clone:stop=15")   # safety: never a frame short
        return ",".join(f)
    listf=os.path.join(work,"list.txt"); lst=open(listf,"w",encoding="utf-8")
    import time as _time
    gpu_fallbacks=[0]
    def _ok(p):
        try: return os.path.exists(p) and os.path.getsize(p) > 2000
        except Exception: return False
    for i,(sg,cand,ip) in enumerate(assigned):
        ln=sg["ln"]
        out=os.path.join(work,f"s_{i:03d}.mp4")
        def _enc(venc,dst):
            if USE_GPU and venc is VENC:
                return subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-hwaccel","cuda",
                    "-hwaccel_output_format","cuda","-ss",f"{ip}","-t",f"{sg['src']+0.15:.3f}","-i",cand["path"],
                    "-loop","1","-i",textpng,"-filter_complex",clip_fc(sg),"-map","[o]","-an",
                    "-frames:v",str(sg["nf"])]+[x for k_,x in enumerate(venc) if x!="-pix_fmt" and venc[k_-1]!="-pix_fmt"]
                    +[str(FPS),dst],capture_output=True,text=True)   # CUDA frames are already yuv420p
            return subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-ss",f"{ip}",
                "-t",f"{sg['src']+0.15:.3f}","-i",cand["path"],"-an","-vf",clip_vf(sg),
                "-frames:v",str(sg["nf"])]+venc+[str(FPS),dst],
                capture_output=True,text=True)
        got=out
        r=_enc(VENC,out)
        # A shared GPU (e.g. another NVENC pipeline running) can starve NVENC sessions and
        # yield a 0-byte clip. Retry GPU briefly, then fall back to CPU (separate file to
        # dodge Windows file locks) so one busy GPU can't kill the whole render.
        if not _ok(out) and USE_GPU:            # GPU only (user rule): retry on the GPU, never fall back to CPU
            for _ in range(4):
                _time.sleep(1.5); r=_enc(VENC,out)
                if _ok(out): break
        if not _ok(got): print("ERR",i,"ip=%.2f ln=%.2f dur=%.1f"%(ip,ln,cand["dur"]),os.path.basename(cand["path"])[:40],"||",(r.stderr or "").strip().replace("\n"," ")[-160:]); continue
        lst.write(f"file '{os.path.abspath(got).replace(os.sep,'/')}'\n")
        if i%15==0: print("rendered",i,"/",len(assigned))
    lst.close()
    if gpu_fallbacks[0]: print(f"note: {gpu_fallbacks[0]} clip(s) used CPU (GPU busy/shared)")
    # A missing clip would shift every later cut off the beat -> never mux a partial video.
    n_ok=sum(1 for _ in open(listf,encoding="utf-8"))
    if n_ok!=len(assigned):
        sys.exit(f"STOP: {len(assigned)-n_ok} of {len(assigned)} clips failed to render (see ERR lines). "
                 "Nothing muxed, clip history NOT changed - just run the same command again.")

    silent=os.path.join(work,"vid.mp4")
    subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-f","concat","-safe","0",
                    "-i",listf,"-c","copy",silent],check=True)
    vlen=float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
        "-of","default=nk=1:nw=1",silent],capture_output=True,text=True).stdout.strip())
    base=os.path.splitext(os.path.basename(a.song))[0]
    tag=re.sub(r"[^A-Za-z0-9]","",a.name) or "edit"      # "DJ SXS" -> DJSXS
    final=os.path.join(a.out, f"{base}_{tag}_{a.canvas}.mp4")
    ch_=int(subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=height",
        "-of","csv=p=0",silent],capture_output=True,text=True).stdout.strip() or H)
    bsf=["-bsf:v",f"h264_metadata=crop_bottom={ch_-H}"] if ch_>H else []
    subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",silent,"-i",a.song,
        "-map","0:v:0","-map","1:a:0","-t",f"{vlen}"]+bsf+[
        "-af",f"afade=t=out:st={max(0,vlen-2.5):.2f}:d=2.5",
        "-c:v","copy","-c:a","aac","-b:a","256k",final],check=True)   # no -shortest: it cut the last 3 frames (2026-12-15); -t vlen already ends both streams
    _save_history()   # only a finished video burns its footage
    print("DONE:", final, "| clips:", len(assigned), f"| {W}x{H} {FPS}fps")

if __name__=="__main__":
    main()
