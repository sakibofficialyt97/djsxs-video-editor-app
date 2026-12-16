# YouTube SEO Playbook (titles, descriptions, tags)

`<Channel>` below = `channel_name` in `user_config.json` (no file: "DJ SXS").

Research date: 2026-12-10. Sources: live YouTube search + autocomplete + tags of the
best-performing single-song remix videos (DJ XAN, Diogo Costa, Moreno J, SmokeHau5, Burak Balkan,
Rob Sound, HouseMusicHD, Bladetakerz). Re-run the research for EVERY new song:

```
python tools/seo_research.py --artist "<Artist>" --song "<Song>"
```


Metadata must be 100 % policy-safe: no fake "Official", no VEVO/label branding, no unrelated
artists or songs in tags, no keyword lists in the description, at most 15 hashtags.

## 1. What the winners do (findings)

| Finding | Evidence |
|---|---|
| Title starts with **`Artist - Song (X Remix)`**, exact spelling of the original | every top result (Moreno J 10.3M, Burak Balkan 4M, Diogo Costa 3.2M, AIZZO 3.4M) |
| Featured artists stay in the title when people search them | "Pitbull - Give Me Everything ft. Ne-Yo, Afrojack, Nayer (... Remix)" 9.6M / 1.9M |
| New 2026 channels add a **pipe + 1–2 descriptors + year** after the remix tag | "SNAP! – RHYTHM IS A DANCER 💃 \| DJ XAN Remix 2026 \| Best 90s Eurodance Hits" (131k in 12 days) |
| Max 1 emoji in title; never ALL CAPS whole title | DJ XAN, Smokehau5 |
| Description line 1 = the title again (keyword in first 150 chars = shown in search) | Diogo Costa, HouseMusicHD, Smokehau5 |
| 2–4 natural sentences: original year + genre + "remix" + mood words | Smokehau5, DJ XAN, Diogo Costa |
| A **Track info block** (Track / Remix / Genre) | DJ XAN, Smokehau5 |
| Fan-made disclaimer | Smokehau5 |
| 3–8 hashtags at the end (first 3 appear above the title) | Diogo Costa 7, Rob Sound 7 |
| Tags = the song's own phrase variants + spelling variants + remixer + year + genre | Diogo Costa ("a-ah, aha, a ha, ah-ha …"), Burak Balkan, DJ XAN |

What people actually type (autocomplete) after "<song> remix": **tiktok, club, dj, dance,
techno, house, slowed, sped up, bass boosted, 2026**, plus spelling variants of the artist.
Only use the words that are TRUE for our video (it is not slowed, not sped up, not techno unless it is).

## 2. Rules for every new video (NOT a template — fill from that song's research)

**Title** (≤ 70 chars ideal, ≤ 100 max)
1. `Artist - Song (<Channel> Remix)` first, exact original spelling, `ft.` artists if people search them.
2. Then `|` + the 1–2 strongest TRUE modifiers from autocomplete for THIS song (club / dance /
   festival / 80s / 90s / eurodance / tiktok …) + `2026`.
3. Give 3 options: (A) recommended safe-SEO, (B) search-phrase-first (e.g. "Take On Me Remix 2026 …"),
   (C) emotional / nostalgia hook. Each different, not the same words shuffled.

**Description**
1. Line 1: the title + 🎧/🔥.
2. 2–4 sentences written for THIS song: original year/album, what the remix feels like (real BPM,
   real energy), who it is for. Primary keyword once in first 150 chars, 2–3 secondary keywords
   naturally. No comma-separated keyword lists (spam policy).
3. Track block: Track · Original artist(s) · Remix · Genre · BPM · Year of original.
4. One song-specific comment question (engagement).
5. Subscribe line, disclaimer.
6. 3–6 hashtags, most important first.

**Tags** (≤ 500 characters total)
Order: exact phrase variants of the song + "remix" → spelling variants (a-ha/aha/a ha) →
artist (+ featured artists) → song + 2026 → true genre words → <Channel> brand (2–3 tags max).
Never: other artists/songs not in the video, "official", "vevo", competitor channel names.

**Category**: Music. **Language**: English.

**Competitor-title scan + no repeated descriptions** (user rule 2026-12-15)
1. Before writing titles, run ~10 free `search()` queries (from `tools/seo_research.py`) for this song's
   remixes and for its genre/era ("<song> remix 2026", "<artist> remix", "oldies remix 2026" …).
2. Model each title on a structure that is winning there (song-first, `ARTIST - SONG | X Remix 2026 |
   Best <genre> Remix`, `<song> but …` meme hook, era/nostalgia hook), with NEW wording, and list
   those winning titles at the top of the metadata file.
3. Every description gets its own layout, opening line, sections and question: never the previous
   video's skeleton with new words filled in.

**Keywords only if they get views NOW** (user rule 2026-12-16)
1. Run `python tools/recent_keywords.py --artist "<Artist>" --song "<Song>"` (free, ~1 min).
   It searches every autocomplete phrase and genre/era modifier with the filter "uploaded this month".
2. Use the winning keyword phrase WORD FOR WORD in the title (e.g. `| Club Mix 2026`, `| 80s Hit Remix 2026`),
   never reworded, split up or merged ("4K Club Mix", "80s Club Dance Mix" are wrong; user rule 2026-12-16).
   Put a keyword in the title only if recent videos with it get good views (median of this month's
   uploads in the thousands or more, or a clear winner). Drop the ones whose recent videos sit near zero.
3. Copy the FORMAT and LENGTH of the top recent competitor titles it prints (most winners are
   45-70 characters: `Artist – Song | Genre Remix 2026`, `Artist – Song (X Remix 2026)`,
   `Artist – Song | 2026 Remix | Genre`), with new wording, and only modifiers true for this video.
4. Measured 2026-12-16 (this month's median views): dance remix 142K, house remix 2026 141K,
   club mix 2026 100K, 90s remix 86K, 80s hit remix 73K, edm remix 2026 65K, deep house remix 2026 54K,
   progressive house remix 2026 47K, festival remix 43K, remix 2026 40K, oldies remix 32K.
   Weak: eurodance (19K), melodic progressive house (13K), nu disco (10K), night drive mix (15K),
   classic remix (6K). Re-measure each time; these change.
5. **Top 1-2 keywords in EVERY title** (user rule 2026-12-16): the tool prints "TOP KEYWORDS" ranked by this
   month's median views. Take the best 1-2 that are true for this video (era/genre ones only if true) and
   put them word for word in ALL 3 titles (A, B, C). Measured on 2026-12-16: `4K` ~274K, `Club Mix 2026` /
   `Club Remix 2026` / `Dance Remix` ~136K. Re-measure every song; the top changes.
6. Never "DJ Vegas" (removed channel) or another real remixer's name unless that remix really is theirs.

## 3. Checklist before handing the metadata to the user
- [ ] research JSON exists in `output/_seo/`
- [ ] every modifier in the title is true for the video
- [ ] tags ≤ 500 chars, no unrelated artists
- [ ] ≤ 15 hashtags (we use 3–6)
- [ ] facts (year, album, featured artists) are correct
