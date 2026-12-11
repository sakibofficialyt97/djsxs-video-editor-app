"""Per-song YouTube SEO research (free, no API key).

Usage:
  python tools/seo_research.py --artist "a-ha" --song "Take On Me" [--out output/_seo]

What it collects (live, for THIS song, so metadata is never a template):
  1. YouTube autocomplete for several seeds -> real search phrases people type
  2. Top YouTube search results for "<artist> <song> remix" -> competitor titles + views
  3. Tags + description head of the best-performing remix videos -> keywords they rank with
Writes <out>/<Artist>_<Song>_seo.json and prints a short summary.
Claude then writes the metadata by hand from this report (see docs/SEO_PLAYBOOK.md).
"""
import argparse, json, re, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def suggest(q):
    u = ("https://suggestqueries-clients6.youtube.com/complete/search?client=youtube&ds=yt"
         "&hl=en&gl=US&q=" + urllib.parse.quote(q))
    try:
        t = get(u)
        j = json.loads(re.search(r"\((\[.*\])\)", t, re.S).group(1))
        return [x[0] for x in j[1]]
    except Exception as e:
        return [f"ERR {e}"]


def search(q, n=15):
    u = "https://www.youtube.com/results?hl=en&gl=US&sp=EgIQAQ%253D%253D&search_query=" + urllib.parse.quote(q)
    try:
        h = get(u)
        d = json.loads(re.search(r"var ytInitialData = (\{.*?\});</script>", h, re.S).group(1))
    except Exception as e:
        return [{"err": str(e)}]
    rows = []

    def walk(o):
        if isinstance(o, dict):
            v = o.get("videoRenderer")
            if v:
                views = re.sub(r"\D", "", (v.get("viewCountText") or {}).get("simpleText", "") or "0")
                rows.append({"id": v.get("videoId"),
                             "title": "".join(r.get("text", "") for r in v.get("title", {}).get("runs", [])),
                             "channel": "".join(r.get("text", "") for r in v.get("ownerText", {}).get("runs", [])),
                             "views": int(views or 0),
                             "age": (v.get("publishedTimeText") or {}).get("simpleText", "")})
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(d)
    return rows[:n]


def details(vid):
    try:
        h = get("https://www.youtube.com/watch?hl=en&v=" + vid)
        p = json.loads(re.search(r"var ytInitialPlayerResponse = (\{.*?\});(?:var|</script>)", h, re.S).group(1))
    except Exception as e:
        return {"id": vid, "err": str(e)}
    v = p.get("videoDetails", {})
    return {"id": vid, "title": v.get("title"), "views": int(v.get("viewCount", 0)),
            "tags": v.get("keywords", []), "desc_head": (v.get("shortDescription") or "")[:600]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artist", required=True)
    ap.add_argument("--song", required=True)
    ap.add_argument("--out", default="output/_seo")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    art, song = a.artist.strip(), a.song.strip()
    seeds = [f"{art} {song}", f"{song}", f"{song} remix", f"{art} {song} remix",
             f"{art} remix", f"{song} remix 2026", f"{song} dj", f"{art}"]
    with ThreadPoolExecutor(8) as ex:
        sug = dict(zip(seeds, ex.map(suggest, seeds)))
        res = search(f"{art} {song} remix")
        res_new = search(f"{song} remix 2026")
    key = re.sub(r"[^a-z0-9]", "", song.lower())
    remixes = [r for r in res + res_new if r.get("id") and "remix" in r.get("title", "").lower()
               and key in re.sub(r"[^a-z0-9]", "", r.get("title", "").lower())]
    seen, top = set(), []
    for r in sorted(remixes, key=lambda r: -r["views"]):
        if r["id"] not in seen:
            seen.add(r["id"]); top.append(r)
    with ThreadPoolExecutor(6) as ex:
        det = list(ex.map(details, [r["id"] for r in top[:6]]))
    tagcount = {}
    for d in det:
        for t in d.get("tags", []):
            k = t.lower().strip()
            tagcount[k] = tagcount.get(k, 0) + 1
    rep = {"artist": art, "song": song, "autocomplete": sug,
           "search_remix": res, "search_remix_2026": res_new,
           "top_remix_details": det,
           "competitor_tags_by_frequency": sorted(tagcount.items(), key=lambda x: -x[1])[:60]}
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    f = out / (re.sub(r"[^\w-]+", "_", f"{art}_{song}") + "_seo.json")
    f.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"SEO research: {art} - {song}  ->  {f}")
    allsug = []
    for s in sug.values():
        allsug += [x for x in s if not x.startswith("ERR")]
    print("autocomplete:", " | ".join(dict.fromkeys(allsug))[:1500])
    print("top remix videos:")
    for r in top[:8]:
        print(f"  {r['views']:>11,}  {r['title']}  [{r['channel']}, {r['age']}]")
    print("competitor tags (freq):", ", ".join(f"{t}({n})" for t, n in rep["competitor_tags_by_frequency"][:35]))


if __name__ == "__main__":
    main()
