#!/usr/bin/env python3
"""Apply user-approved practical pruning rules to ai_search_2026_encyclopedia.csv.

All removed entries are appended to work/excluded.jsonl with exact reason and notes,
keeping full auditability. Also updates work/merge_report.json.
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
MASTER_CSV = ROOT / "ai_search_2026_encyclopedia.csv"
EXCLUDED_PATH = WORK / "excluded.jsonl"
MERGE_REPORT_PATH = WORK / "merge_report.json"
GH_PATH = WORK / "github_enriched.json"

PRUNE_CATEGORIES = {"robotics", "science_med", "data_eval", "infra_runtime"}

# Residual non-tools or hidden excluded categories inside 'other'
NON_TOOL_IDS = {
    "compensated-magnet-ledger": ("not_a_tool_or_service", "Physics computational ledger, not a consumer AI tool"),
    "navierstokesandeuler": ("not_a_tool_or_service", "Lean mathematical proof certificates, not an AI tool"),
    "molmoact2": ("practical_prune_category", "Robotics VLA model (outside practical consumer scope)"),
    "actionplan-code": ("practical_prune_category", "Motion synthesis academic repo (<500 stars, ECCV 2026)"),
    "handx": ("practical_prune_category", "Bimanual motion academic repo (<500 stars, CVPR 2026)"),
    "physiformer": ("practical_prune_category", "Physics simulation academic repo (<500 stars)"),
    "bigbang-v1": ("practical_prune_low_signal", "Minimal metadata / unclear consumer usability (<200 stars)"),
    "solaris-engine": ("practical_prune_category", "Minecraft data collection engine (research data tooling)"),
    "wildactor": ("practical_prune_academic", "ICML 2026 academic paper repository (<500 stars; 93 stars)"),
}

# Mismatched HTML-linked dependency repos or archived repos caught during audit
STRAY_OR_ARCHIVED_IDS = {
    "ml-intern": "Archived repository; GitHub README states it is no longer maintained",
    "blog": "Mismatched link to huggingface/blog repo instead of Waypoint tool",
    "adk-python": "Mismatched dependency repo (google/adk-python) linked from Gemini 4 Argon article",
    "unsloth": "Mismatched dependency repo (unslothai/unsloth) linked from GLM 5.2 mention",
    "tinker-cookbook": "Mismatched cookbook repo linked from Inkling Small mention",
    "seed-tts-eval": "Evaluation benchmark repo (2024, unmaintained) linked from Higgs TTS 3.1 mention",
    "kernelbench": "Evaluation benchmark repo (2024) linked from Claude Sabotage mention",
    "dinov3": "Mismatched base vision repo (DINOv3) linked from HeadAnything mention",
    "latentsync": "Older 2024 unmaintained repo (last pushed 2025-06) linked from EditYourself mention",
    "entitysam": "Older 2025 unmaintained repo (last pushed 2025-07) linked from Entity3R mention",
    "omnipart-github-io": "Older 2025 unmaintained low-traction repo (5 stars, last pushed 2025-10)",
    "pi3": "Mismatched base geometry repo (pi3) linked from Code2Worlds mention",
    "flux": "Older 2024 unmaintained repo (last pushed 2025-07) linked from FLUX 3.1 Video mention",
    "groundcua": "GUI grounding dataset/suite (<200 stars), not a ready consumer tool",
    "olmo-core": "LLM pretraining framework (infra/training library), not an end-user tool",
}

# Reclassify genuinely useful 'other' entries into exact controlled categories
RECLASSIFY_OTHER = {
    "personaplex": ("voice_tts", "open-source|realtime|voice|local|speech"),
    "picoclaw": ("agents", "agent|local|open-source|automation"),
    "minicpm-o": ("llm", "open-source|multimodal|local|llm"),
    "paperbanana": ("image_gen", "open-source|illustration|diagrams|local"),
    "see-through": ("image_gen", "open-source|anime|layers|editing"),
    "shaper": ("3d_world", "open-weights|3d|local|reconstruction"),
    "alayarenderer": ("3d_world", "open-source|3d|rendering|world-model"),
    "mamma": ("3d_world", "open-weights|motion-capture|3d|local"),
    "yume": ("video_gen", "open-source|video-gen|world-model|local"),
    "ncm": ("llm", "open-source|llm|modeling|local"),
    "pixeldit": ("image_gen", "open-weights|image-gen|diffusion|local"),
    "controllight": ("image_gen", "open-source|lighting|editing|local"),
    "megaflow": ("vision_ocr", "open-source|optical-flow|video|vision"),
    "omnishotcut": ("video_gen", "open-weights|video-editing|shot-detection"),
    "ml-lgtm": ("3d_world", "open-weights|3d|gaussian-splatting|4k"),
    "lagernvs": ("3d_world", "open-weights|3d|rendering|realtime"),
}

ACAD_RE = re.compile(
    r"\[(?:iclr|cvpr|iccv|eccv|neurips|siggraph|aaai|acl|emnlp|icml|tog|arxiv)"
    r"|\bofficial (?:code|repo|repository|implementation|pytorch)\b|\bpaper\b",
    re.I,
)


def extract_video_id(src_urls: str) -> str:
    first = (src_urls or "").split("|")[0]
    m = re.search(r"v=([A-Za-z0-9_\-]{11})", first)
    return m.group(1) if m else ""


def gh_pushed(row: dict[str, str], gh: dict) -> str:
    for u in (row["primary_url"], row["repo_or_weights_url"]):
        m = re.match(r"^https?://github\.com/([^/]+/[^/]+)", u)
        if m:
            info = gh.get(m.group(1).lower(), {})
            if info.get("pushed_at"):
                return info["pushed_at"]
    return ""


def main():
    gh = json.loads(GH_PATH.read_text(encoding="utf-8"))
    with MASTER_CSV.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    kept: list[dict[str, str]] = []
    newly_excluded: list[dict[str, str]] = []
    prune_counts = Counter()

    for r in rows:
        rid = r["id"]
        stars = int(r["github_stars"]) if r["github_stars"] else 0
        src_dates = [d for d in r["source_video_dates"].split("|") if d]
        first_vid_date = min(src_dates) if src_dates else "2026-01-01"
        vid_id = extract_video_id(r["source_video_urls"])

        drop_reason = None
        drop_notes = None

        if rid in STRAY_OR_ARCHIVED_IDS:
            drop_reason = "practical_prune_stale_or_mismatched"
            drop_notes = STRAY_OR_ARCHIVED_IDS[rid]
        elif rid in NON_TOOL_IDS:
            drop_reason, drop_notes = NON_TOOL_IDS[rid]
        elif r["category"] in PRUNE_CATEGORIES:
            drop_reason = "practical_prune_category"
            drop_notes = f"Category '{r['category']}' removed in practical individual-user pruning pass."
        elif r["entity_type"] == "dataset":
            drop_reason = "practical_prune_dataset"
            drop_notes = "Dataset entry removed; not a directly usable end-user tool."
        elif r["open_source"] == "false" and r["cost_details"].strip().lower().startswith("unknown"):
            drop_reason = "practical_prune_unknown_pricing"
            drop_notes = f"Closed/cloud service with unverifiable pricing ({r['cost_details']})."
        elif ACAD_RE.search(r["short_description"]) and stars < 500:
            drop_reason = "practical_prune_academic"
            drop_notes = f"Academic paper-code implementation with <500 GitHub stars ({stars} stars)."
        elif r["release_date"] != "unknown" and r["release_date"] < "2026-01-01":
            pa = gh_pushed(r, gh)
            # Keep actively updated / high-impact repos in 2026; prune stale or low-traction pre-2026 repos
            if pa and pa < "2026-01-01":
                drop_reason = "practical_prune_pre2026_stale"
                drop_notes = f"Created {r['release_date']} and not updated in 2026 (last push {pa})."
            elif r["release_date"] < "2025-12-01" and stars < 500:
                drop_reason = "practical_prune_pre2026_stale"
                drop_notes = f"Created {r['release_date']} (<Dec 2025) with modest traction ({stars} stars)."

        if drop_reason:
            prune_counts[drop_reason] += 1
            newly_excluded.append({
                "name": r["name"],
                "source_video_id": vid_id,
                "source_video_date": first_vid_date,
                "url": r["primary_url"],
                "reason": drop_reason,
                "notes": drop_notes,
            })
            continue

        # Reclassify genuinely useful 'other' entries
        if rid in RECLASSIFY_OTHER:
            new_cat, new_tags = RECLASSIFY_OTHER[rid]
            r["category"] = new_cat
            # Keep existing tags if they already look good and count is 2-6
            if r["category"] != "other" and "other" in r["tags"]:
                r["tags"] = new_tags

        kept.append(r)

    # Clear broken cross-references in version_history_notes if a peer ID was pruned
    kept_ids = {r["id"] for r in kept}
    for r in kept:
        m = re.search(r"under id:\s*([a-z0-9\-]+)", r["version_history_notes"])
        if m and m.group(1) not in kept_ids:
            ref_id = m.group(1)
            r["version_history_notes"] = re.sub(
                rf";?\s*(?:Latest local/open-weights release; newer closed/cloud release|Closed/cloud release; latest open/local release) tracked separately under id:\s*{re.escape(ref_id)}",
                f"; Related sibling {ref_id} pruned during practical consumer filtering",
                r["version_history_notes"],
            ).strip("; ")

    # Write pruned master CSV
    with MASTER_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(kept)

    # Append newly pruned items to work/excluded.jsonl (dedup against prior practical_prune runs)
    prior_excl = [
        json.loads(line)
        for line in EXCLUDED_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    prior_base = [e for e in prior_excl if not e.get("reason", "").startswith("practical_prune_")]
    combined_excl = prior_base + newly_excluded
    with EXCLUDED_PATH.open("w", encoding="utf-8") as ef:
        for e in combined_excl:
            ef.write(json.dumps(e, ensure_ascii=False) + "\n")

    # Update merge_report.json
    mr = json.loads(MERGE_REPORT_PATH.read_text(encoding="utf-8"))
    mr["pre_prune_unique_entries"] = len(rows)
    mr["final_unique_entries"] = len(kept)
    mr["practical_pruned_count"] = len(newly_excluded)
    mr["practical_pruned_by_reason"] = dict(prune_counts.most_common())
    mr["excluded_total"] = len(combined_excl)
    mr["excluded_by_reason"] = dict(Counter(e["reason"] for e in combined_excl).most_common())
    mr["category_counts"] = dict(Counter(r["category"] for r in kept).most_common())
    mr["pricing_counts"] = dict(Counter(r["pricing_model"] for r in kept).most_common())
    mr["open_source_counts"] = dict(Counter(r["open_source"] for r in kept).most_common())
    mr["dual_regime_splits"] = [
        d for d in mr["dual_regime_splits"]
        if d["open_id"] in kept_ids and d["closed_id"] in kept_ids
    ]
    MERGE_REPORT_PATH.write_text(json.dumps(mr, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== PRACTICAL PRUNING COMPLETE ===")
    print(f"Before:  {len(rows)} entries")
    print(f"Pruned:  {len(newly_excluded)} entries -> {dict(prune_counts.most_common())}")
    print(f"After:   {len(kept)} entries")
    print(f"Categories: {mr['category_counts']}")
    print(f"Remaining dual-regime splits: {[(d['open_id'], d['closed_id']) for d in mr['dual_regime_splits']]}")
    print(f"Remaining 'other': {[r['name'] for r in kept if r['category'] == 'other']}")


if __name__ == "__main__":
    main()
