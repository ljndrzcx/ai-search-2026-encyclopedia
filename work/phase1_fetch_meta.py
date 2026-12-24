#!/usr/bin/env python3
"""Fetch metadata.json and description.txt for all 2026 @theAIsearch videos."""
import concurrent.futures
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
VIDEOS_DIR = WORK / "videos"


def fetch_one(entry):
    vid = entry["id"]
    vdir = VIDEOS_DIR / vid
    vdir.mkdir(parents=True, exist_ok=True)
    meta_path = vdir / "metadata.json"
    desc_path = vdir / "description.txt"
    if meta_path.exists() and meta_path.stat().st_size > 100:
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if not desc_path.exists():
                desc_path.write_text(meta.get("description") or "", encoding="utf-8")
            return (vid, "cached", meta.get("upload_date"), meta.get("title"))
        except Exception:
            pass

    url = f"https://www.youtube.com/watch?v={vid}"
    for attempt in range(3):
        proc = subprocess.run(
            ["yt-dlp", "--skip-download", "--no-warnings", "--dump-json", url],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            meta = json.loads(proc.stdout)
            # Strip huge format lists to keep disk tidy
            for k in ("formats", "thumbnails", "automatic_captions", "subtitles", "requested_formats"):
                if k in meta and k in ("formats", "thumbnails", "requested_formats"):
                    meta.pop(k, None)
                elif k in meta and isinstance(meta[k], dict):
                    # Keep only list of lang codes
                    meta[k + "_langs"] = sorted(meta[k].keys())
                    meta.pop(k, None)
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
            desc_path.write_text(meta.get("description") or "", encoding="utf-8")
            return (vid, "fetched", meta.get("upload_date"), meta.get("title"))
        time.sleep(2 * (attempt + 1))
    return (vid, f"error:{proc.stderr[:200]}", None, entry.get("title"))


def main():
    v = json.loads((WORK / "channel_videos_flat.json").read_text(encoding="utf-8"))["entries"]
    # Grab 0..114 (index 114 is 2025-12-28 as sanity check boundary)
    targets = v[:115]
    # Also ensure any playlist entry we haven't seen? All 2026 playlist entries are in channel uploads.
    done = 0
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_one, e): e for e in targets}
        for fut in concurrent.futures.as_completed(futs):
            vid, status, udate, title = fut.result()
            done += 1
            if status.startswith("error"):
                errors.append((vid, status, title))
            if done % 15 == 0 or done == len(targets):
                print(f"[{done}/{len(targets)}] {vid} {status} {udate} | {str(title)[:60]}", flush=True)
    if errors:
        print("ERRORS:", len(errors))
        for e in errors:
            print(" ", e)
        sys.exit(1)
    print("ALL DONE OK")


if __name__ == "__main__":
    main()
