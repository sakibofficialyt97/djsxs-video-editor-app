#!/usr/bin/env python3
"""Look at / repair tools/clip_history.json (the permanent memory of used footage).

  python tools/history_tool.py list        # every finished video: date, song, clips, style effects
  python tools/history_tool.py undo-last   # remove the LAST video's entry (backup written first)

Use undo-last only to re-render the same song after a fix (e.g. a subtitle found in QC),
and only if the old version of that video will NOT be uploaded.
"""
import json, os, sys, time, shutil

HF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clip_history.json")

def load():
    if not os.path.exists(HF): return []
    return json.load(open(HF, encoding="utf-8")).get("renders", [])

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    R = load()
    if cmd == "list":
        print(f"{len(R)} finished video(s) in {HF}")
        for i, r in enumerate(R):
            rng = r.get("ranges", r) if "ranges" in r else r
            n = sum(len(v) for v in rng.values() if isinstance(v, list))
            st = r.get("style") or {}
            print(f"{i:3d}  {r.get('date','(old format)'):16s}  {r.get('song','?')[:50]:50s}  clips {n:3d}  fx {st.get('fx','-')}")
    elif cmd == "undo-last":
        if not R: print("history is empty"); return
        bk = HF.replace(".json", time.strftime("_backup_%Y%m%d_%H%M%S.json"))
        shutil.copy2(HF, bk)
        last = R.pop()
        json.dump({"renders": R}, open(HF, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"removed: {last.get('song','?')} ({last.get('date','?')}) | backup: {bk} | {len(R)} left")
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
