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

## 3. Checklist before handing the metadata to the user
- [ ] research JSON exists in `output/_seo/`
- [ ] every modifier in the title is true for the video
- [ ] tags ≤ 500 chars, no unrelated artists
- [ ] ≤ 15 hashtags (we use 3–6)
- [ ] facts (year, album, featured artists) are correct
