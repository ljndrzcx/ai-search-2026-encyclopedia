#!/usr/bin/env python3
"""Build work/video_manifest.json classifying all 2026 @theAIsearch uploads."""
import datetime
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
VIDEOS_DIR = WORK / "videos"
PLAYLIST_ID = "PLkCVZ6KlTpA9-47SpzZXMY1Je0CPi5Mg2"


def classify_excluded(title: str, chapters: list) -> str:
    t = title.lower()
    if "tutorial" in t:
        return "Single-tool tutorial"
    if "review" in t or " vs " in t:
        return "Single-model/comparison review"
    if "google io" in t or "google strikes back" in t:
        return "Single-company event recap (Google I/O), not weekly roundup"
    if "how does ai actually work" in t or "explained" in t:
        return "Educational explainer video"
    if any(k in t for k in ("breakthrough", "medicine", "drug", "code of life", "hallucination", "emotions", "memory problem", "matrix", "acceleration", "reverse engineering", "recursive self improvement", "plato")):
        return "Single-topic research deep-dive"
    if any(k in t for k in ("local ai", "open-source", "open source", "free ai", "best ai", "nanobanana", "kling", "seedance", "gpt", "claude", "gemini", "deepseek", "openclaw", "elevenlabs")):
        return "Single-tool/model showcase or deep-dive"
    return "Non-roundup video"


def main():
    v_flat = json.loads((WORK / "channel_videos_flat.json").read_text(encoding="utf-8"))["entries"][:115]
    p_entries = json.loads((WORK / "playlist_news_flat.json").read_text(encoding="utf-8"))["entries"]
    p_ids = {e["id"] for e in p_entries if e and e.get("id")}

    videos = []
    for e in v_flat:
        vid = e["id"]
        meta = json.loads((VIDEOS_DIR / vid / "metadata.json").read_text(encoding="utf-8"))
        ud = meta["upload_date"]
        if ud < "20260101" or ud > "20261231":
            continue
        iso_date = f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}"
        dow = datetime.date.fromisoformat(iso_date).strftime("%A")
        title = meta.get("title") or ""
        in_playlist = vid in p_ids
        chapters = meta.get("chapters") or []
        desc = meta.get("description") or ""
        url_count = len(re.findall(r"https?://\S+", desc))

        is_roundup = ("AI NEWS" in title.upper()) or (vid == "ZKfd9S9lOtc")
        if is_roundup:
            classification = "included_weekly_roundup"
            if vid == "ZKfd9S9lOtc":
                reason = "Weekly Sunday multi-topic AI news roundup (atypical title without 'AI NEWS' suffix; present in AI News & Research playlist)"
            elif not in_playlist:
                reason = "Weekly Sunday multi-topic AI news roundup (titled with 'AI NEWS'; omitted from playlist but found on channel uploads)"
            else:
                reason = "Weekly Sunday multi-topic AI news roundup"
        else:
            classification = "excluded_non_roundup"
            reason = classify_excluded(title, chapters)

        videos.append({
            "id": vid,
            "title": title,
            "upload_date": iso_date,
            "day_of_week": dow,
            "duration_seconds": meta.get("duration"),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "in_ai_news_playlist": in_playlist,
            "chapter_count": len(chapters),
            "description_url_count": url_count,
            "classification": classification,
            "reason": reason,
        })

    # Sort chronologically (oldest first)
    videos.sort(key=lambda x: (x["upload_date"], x["id"]))
    included = [v for v in videos if v["classification"] == "included_weekly_roundup"]
    excluded = [v for v in videos if v["classification"] == "excluded_non_roundup"]

    manifest = {
        "channel": "AI Search",
        "channel_url": "https://www.youtube.com/@theAIsearch",
        "playlist_cross_checked": f"https://www.youtube.com/playlist?list={PLAYLIST_ID}",
        "generated_at": datetime.date.today().isoformat(),
        "date_window": {"start": "2026-01-01", "end": "2026-12-31"},
        "counts": {
            "total_2026_uploads": len(videos),
            "included_weekly_roundup": len(included),
            "excluded_non_roundup": len(excluded),
        },
        "videos": videos,
    }
    out = WORK / "video_manifest.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out}: total={len(videos)}, included={len(included)}, excluded={len(excluded)}")


if __name__ == "__main__":
    main()
