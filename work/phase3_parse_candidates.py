#!/usr/bin/env python3
"""Parse all 51 weekly roundup descriptions + chapters into structured candidate JSON files.

Outputs work/candidates/<video_id>.json with:
- video metadata (id, date, url, title)
- sponsor_urls / sponsor_names
- chapters (with start_time seconds)
- content_items: matched (label, url, chapter_start_seconds, is_sponsor_like)
- extra_urls: any non-footer, non-sponsor URLs in description
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
VIDEOS_DIR = WORK / "videos"
CAND_DIR = WORK / "candidates"
MANIFEST_PATH = WORK / "video_manifest.json"

FOOTER_DOMAINS = (
    "aisearch.substack.com",
    "ai-search.io",
    "ko-fi.com/aisearch",
    "amzn.to",
    "www.dell.com",
    "nvda.ws",
    "patreon.com/aisearch",
    "discord.gg",
    "discord.com",
    "youtube.com/@theaisearch",
    "twitter.com/aisearch",
    "x.com/aisearch",
    "instagram.com",
    "tiktok.com",
)

URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")
CHAPTER_LINE_RE = re.compile(r"^(\d{1,2}:)?\d{1,2}:\d{2}\s+(.+)$")


def norm_url(u: str) -> str:
    return u.rstrip(".,;:!?)\"'")


def is_footer_line(line: str) -> bool:
    low = line.strip().lower()
    return any(
        low.startswith(p)
        for p in (
            "newsletter:",
            "find ai tools",
            "support:",
            "here's my equipment",
            "lenovo thinkbook:",
            "dell precision",
            "gpu:",
            "mic:",
            "audio interface:",
            "camera:",
            "lighting:",
            "monitor:",
            "check out my newsletter",
            "follow me",
            "business inquiries",
            "join my discord",
            "music by",
        )
    )


def is_footer_url(u: str) -> bool:
    low = u.lower()
    return any(d in low for d in FOOTER_DOMAINS)


def parse_timestamp(ts: str) -> int:
    parts = [int(p) for p in ts.split(":")]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return parts[0] * 60 + parts[1]


def parse_video(video: dict) -> dict:
    vid = video["id"]
    meta = json.loads((VIDEOS_DIR / vid / "metadata.json").read_text(encoding="utf-8"))
    desc = (VIDEOS_DIR / vid / "description.txt").read_text(encoding="utf-8")
    chapters = meta.get("chapters") or []

    # Fallback: parse chapters from description if yt-dlp didn't extract
    parsed_chapters = []
    for c in chapters:
        parsed_chapters.append({
            "start_time": int(round(c.get("start_time", 0))),
            "title": (c.get("title") or "").strip(),
        })

    sponsors = []
    content_links = []
    in_footer = False

    lines = desc.splitlines()
    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        if is_footer_line(line):
            # Equipment block marks footer start
            if line.lower().startswith(("newsletter:", "find ai tools", "here's my equipment", "support:")):
                in_footer = True
            continue
        if in_footer:
            continue
        if CHAPTER_LINE_RE.match(line):
            if not chapters:
                m = re.match(r"^((?:\d{1,2}:)?\d{1,2}:\d{2})\s+(.+)$", line)
                if m:
                    parsed_chapters.append({"start_time": parse_timestamp(m.group(1)), "title": m.group(2).strip()})
            continue

        urls = [norm_url(u) for u in URL_RE.findall(line)]
        if not urls:
            continue

        low = line.lower()
        is_sponsor = any(k in low for k in (
            "thanks to our sponsor",
            "sponsored by",
            "sponsor:",
            "special thanks to",
            "get an additional",
            "use code ",
            "discount code",
            "promo code",
            "free trial with my link",
            "try it today",
            "try it free",
        ))
        # Also detect affiliate/tracking sponsor lines right after a sponsor sentence
        if not is_sponsor and i > 0:
            prev = lines[i - 1].strip().lower()
            if ("thanks to our sponsor" in prev or "sponsored by" in prev) and len(urls) == 1 and len(line.replace(urls[0], "").strip()) < 40:
                is_sponsor = True

        # Extract label (text before first URL or cleaned text without URLs)
        label = URL_RE.sub("", line).strip(" :-–—|,•*")
        for u in urls:
            if is_footer_url(u):
                continue
            if is_sponsor:
                sponsors.append({"label": label, "url": u, "line": line})
            else:
                content_links.append({"label": label, "url": u, "line": line})

    # Also keep YouTube self-references noted separately (sometimes AI Search links a prior deep-dive review)
    return {
        "video_id": vid,
        "upload_date": video["upload_date"],
        "title": video["title"],
        "url": video["url"],
        "duration_seconds": video["duration_seconds"],
        "chapters": parsed_chapters,
        "sponsors": sponsors,
        "content_links": content_links,
    }


def main():
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    included = [v for v in manifest["videos"] if v["classification"] == "included_weekly_roundup"]

    total_links = 0
    total_sponsors = 0
    total_chapters = 0
    summary = []
    for v in included:
        data = parse_video(v)
        (CAND_DIR / f"{v['id']}.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        nl = len(data["content_links"])
        ns = len(data["sponsors"])
        nc = len(data["chapters"])
        total_links += nl
        total_sponsors += ns
        total_chapters += nc
        summary.append((v["upload_date"], v["id"], nc, nl, ns))

    print(f"Parsed {len(included)} weekly roundups:")
    print(f"  Total chapters:      {total_chapters}")
    print(f"  Total content links: {total_links}")
    print(f"  Total sponsor links: {total_sponsors}")
    # Flag any video with unusually few links
    low_videos = [s for s in summary if s[3] < 8]
    if low_videos:
        print("  Videos with <8 content links:", low_videos)


if __name__ == "__main__":
    main()
