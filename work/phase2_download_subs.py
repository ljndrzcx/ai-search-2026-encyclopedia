#!/usr/bin/env python3
"""Download English subtitles for included weekly roundup videos and clean to transcript.txt."""
import concurrent.futures
import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
VIDEOS_DIR = WORK / "videos"
MANIFEST_PATH = WORK / "video_manifest.json"


TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->")
TAG_RE = re.compile(r"<[^>]+>")


def parse_vtt_to_text(vtt_path: Path) -> str:
    """Convert YouTube VTT (including rolling auto-captions) to clean timestamped-free deduplicated plain text."""
    lines_raw = vtt_path.read_text(encoding="utf-8", errors="replace").splitlines()
    blocks = []
    cur_text = []
    for line in lines_raw:
        s = line.strip()
        if not s or s.startswith("WEBVTT") or s.startswith("Kind:") or s.startswith("Language:") or s.startswith("NOTE"):
            if cur_text:
                blocks.append(cur_text)
                cur_text = []
            continue
        if TIME_RE.match(s) or s.isdigit():
            continue
        clean = TAG_RE.sub("", s)
        clean = html.unescape(clean).strip()
        if clean:
            cur_text.append(clean)
    if cur_text:
        blocks.append(cur_text)

    # Deduplicate overlapping rolling caption lines
    out = []
    for b in blocks:
        for line in b:
            if not out:
                out.append(line)
            elif line == out[-1]:
                continue
            elif out[-1].endswith(line):
                continue
            elif line.startswith(out[-1]):
                out[-1] = line
            else:
                out.append(line)

    # Join into paragraphs roughly every ~10 lines or sentence breaks for readability
    text = " ".join(out)
    # Collapse repeated spaces
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fetch_sub(video):
    vid = video["id"]
    vdir = VIDEOS_DIR / vid
    vdir.mkdir(parents=True, exist_ok=True)
    transcript_path = vdir / "transcript.txt"
    if transcript_path.exists() and transcript_path.stat().st_size > 200:
        return (vid, "cached", transcript_path.stat().st_size)

    # Remove stale partial files
    for old in vdir.glob("sub*.vtt"):
        old.unlink()

    url = f"https://www.youtube.com/watch?v={vid}"
    out_tmpl = str(vdir / "sub.%(ext)s")
    # Try manual en first, then auto-sub en
    for flags in [
        ["--write-sub", "--sub-lang", "en,en-orig,en-US,en-GB", "--sub-format", "vtt"],
        ["--write-auto-sub", "--sub-lang", "en-orig,en", "--sub-format", "vtt"],
    ]:
        for attempt in range(3):
            proc = subprocess.run(
                [
                    "yt-dlp",
                    "--skip-download",
                    "--no-warnings",
                    *flags,
                    "-o",
                    out_tmpl,
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=90,
            )
            vtts = sorted(vdir.glob("sub*.vtt"))
            if vtts:
                # Prefer non-auto manual en, then en-orig, then en
                chosen = vtts[0]
                for p in vtts:
                    if ".en." in p.name or ".en-orig." in p.name:
                        chosen = p
                        break
                text = parse_vtt_to_text(chosen)
                if len(text) > 100:
                    transcript_path.write_text(text, encoding="utf-8")
                    return (vid, f"ok:{chosen.name}", len(text))
            if "429" in proc.stderr or "Too Many Requests" in proc.stderr:
                time.sleep(5 * (attempt + 1))
                continue
            break

    return (vid, "no_subs", 0)


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    included = [v for v in manifest["videos"] if v["classification"] == "included_weekly_roundup"]
    print(f"Downloading subtitles for {len(included)} included weekly roundups...", flush=True)
    done = 0
    missing = []
    # Conservative concurrency (3) to avoid YouTube 429 rate-limits on timedtext
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(fetch_sub, v): v for v in included}
        for fut in concurrent.futures.as_completed(futs):
            vid, status, size = fut.result()
            done += 1
            if status == "no_subs":
                missing.append(vid)
            print(f"[{done}/{len(included)}] {vid} -> {status} ({size} bytes)", flush=True)
    if missing:
        print(f"WARNING: {len(missing)} videos missing subtitles: {missing}")
        sys.exit(1)
    print("ALL SUBTITLES DOWNLOADED OK")


if __name__ == "__main__":
    main()
