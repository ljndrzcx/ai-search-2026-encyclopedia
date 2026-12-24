#!/usr/bin/env python3
"""Build compact, enriched dossiers per weekly roundup video in work/dossiers/<video_id>.json.

Filters out GitHub/HF navigation & academic template boilerplate, matches each content link
to its nearest chapter timestamp, and attaches GH/HF API metadata.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
CAND_DIR = WORK / "candidates"
DOSSIER_DIR = WORK / "dossiers"
VERIFY_PATH = WORK / "url_verification_summary.json"
GH_PATH = WORK / "github_enriched.json"
HF_PATH = WORK / "hf_enriched.json"

GH_BOILERPLATE = {
    "solutions/industry", "resources/events", "solutions/executive-insights",
    "resources/articles", "open-source/sponsors", "nerfies/nerfies.github.io",
    "eliahuhorwitz/academic-project-page-template", "zli12321/lhtb",
    "newrelic/newrelic-browser-agent", "pacocoursey/next-themes",
    "nielsrogge/harbor-hf-jobs", "openai/math", "solutions/use-case",
    "features/copilot", "features/actions", "features/codespaces",
    "features/issues", "features/packages", "features/security",
    "enterprise/startups", "enterprise/premium-support",
}
GH_GENERIC_DEPS = {
    "vllm-project/vllm", "sgl-project/sglang", "huggingface/diffusers",
    "huggingface/transformers", "dao-ailab/flash-attention",
    "pytorch/pytorch", "google/jax", "nvidia/megatron-lm",
    "comfyanonymous/comfyui", "gradio-app/gradio",
}
HF_BOILERPLATE = {
    "dataset:huggingface/documentation-images",
    "model:front/assets",
    "dataset:huggingface/badges",
}

GH_RE = re.compile(r"^https?://github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+)")
HF_RE = re.compile(r"^https?://huggingface\.co/(?:(spaces|datasets)/)?([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+)")


def gh_slug(u: str) -> str | None:
    m = GH_RE.match(u)
    if not m:
        return None
    slug = f"{m.group(1)}/{m.group(2).rstrip('.,;:)\"\'').removesuffix('.git')}"
    return slug


def hf_spec(u: str) -> str | None:
    m = HF_RE.match(u)
    if not m:
        return None
    kind = {"spaces": "space", "datasets": "dataset"}.get(m.group(1), "model")
    repo = m.group(3).rstrip(".,;:)\"'")
    return f"{kind}:{m.group(2)}/{repo}"


def tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}", (s or "").lower()) if t not in {"the", "and", "for", "with", "from", "new", "model", "project", "page", "github", "http", "https", "www", "com", "org", "blog", "index", "review", "news", "intro", "demo", "code", "free", "open", "source"}}


def is_readme_only(gh_info: dict) -> bool:
    if not gh_info or not gh_info.get("ok"):
        return False
    files = [f.lower() for f in (gh_info.get("top_level_files") or [])]
    if not files:
        return gh_info.get("size_kb", 0) < 5
    non_doc = [f for f in files if not (
        f.startswith(("readme", "license", "notice", "citation", ".git", "assets", "asset", "fig", "figs", "figure", "images", "img", "media", "static", "docs", "doc", "index.html", "paper", "teaser"))
    )]
    return len(non_doc) == 0


def match_chapter(label: str, url: str, page_title: str, chapters: list[dict], used_indices: set[int]) -> dict | None:
    cand_toks = tokens(label) | tokens(url) | tokens(page_title)
    if not cand_toks or not chapters:
        return None
    best = None
    best_score = 0.0
    for idx, ch in enumerate(chapters):
        ct = (ch.get("title") or "").lower()
        if ct in ("ai news intro", "intro", "outro"):
            continue
        ch_toks = tokens(ct)
        if not ch_toks:
            continue
        overlap = len(cand_toks & ch_toks)
        if overlap == 0:
            # Substring check for short names like "Jev", "HY4", "LTX"
            cl = ct.replace(" ", "").replace("-", "")
            ul = (label + " " + url).lower().replace(" ", "").replace("-", "")
            if len(cl) >= 3 and cl in ul:
                overlap = 1.5
        if overlap > 0:
            score = overlap / (len(ch_toks) ** 0.5)
            if idx not in used_indices:
                score += 0.2
            if score > best_score:
                best_score = score
                best = (idx, ch)
    if best and best_score >= 0.65:
        used_indices.add(best[0])
        return best[1]
    return None


def main():
    DOSSIER_DIR.mkdir(parents=True, exist_ok=True)
    verified = json.loads(VERIFY_PATH.read_text(encoding="utf-8"))
    gh_db = json.loads(GH_PATH.read_text(encoding="utf-8"))
    hf_db = json.loads(HF_PATH.read_text(encoding="utf-8"))

    stats = {
        "videos": 0,
        "total_items": 0,
        "direct_or_linked_gh_with_code": 0,
        "direct_or_linked_gh_readme_only": 0,
        "direct_or_linked_hf_with_weights": 0,
        "no_gh_or_hf": 0,
        "dead_404": 0,
        "yt_internal": 0,
        "waf_blocked": 0,
    }

    for f in sorted(CAND_DIR.glob("*.json")):
        cand = json.loads(f.read_text(encoding="utf-8"))
        vid = cand["video_id"]
        chapters = cand["chapters"]
        used_ch = set()
        items = []

        for idx, cl in enumerate(cand["content_links"]):
            u = cl["url"]
            info = verified.get(u, {})
            status = info.get("status")
            title = info.get("title") or info.get("yt_title") or ""
            label = cl.get("label") or ""

            # Resolve chapter timestamp
            ch = match_chapter(label, u, title, chapters, used_ch)
            # Positional fallback if no match found
            ts = ch["start_time"] if ch else 0
            ch_title = ch["title"] if ch else ""

            # Collect non-boilerplate GH repos
            direct_gh = gh_slug(u) or (gh_slug(info.get("final_url", "")) if info.get("final_url") else None)
            cand_gh_slugs = []
            if direct_gh and direct_gh.lower() not in GH_BOILERPLATE:
                cand_gh_slugs.append(direct_gh)
            for gu in (info.get("github_urls") or []) + (info.get("yt_desc_urls") or []):
                gs = gh_slug(gu)
                if not gs or gs.lower() in GH_BOILERPLATE:
                    continue
                if gs.lower() in GH_GENERIC_DEPS and not (gs.split("/")[1].lower() in (label + " " + u + " " + title).lower()):
                    continue
                if gs.lower() not in {x.lower() for x in cand_gh_slugs}:
                    cand_gh_slugs.append(gs)

            gh_hits = []
            for gs in cand_gh_slugs:
                ginfo = gh_db.get(gs.lower())
                if ginfo and ginfo.get("ok"):
                    gh_hits.append({
                        "slug": ginfo["full_name"],
                        "url": ginfo["html_url"],
                        "stars": ginfo.get("stars"),
                        "license": ginfo.get("license_spdx") or ginfo.get("license_name") or "",
                        "created_at": ginfo.get("created_at"),
                        "pushed_at": ginfo.get("pushed_at"),
                        "description": ginfo.get("description") or "",
                        "readme_only": is_readme_only(ginfo),
                        "top_files_count": len(ginfo.get("top_level_files") or []),
                        "is_direct": (direct_gh and gs.lower() == direct_gh.lower()),
                    })

            # Collect non-boilerplate HF items
            direct_hf = hf_spec(u) or (hf_spec(info.get("final_url", "")) if info.get("final_url") else None)
            cand_hf_specs = []
            if direct_hf and direct_hf.lower() not in HF_BOILERPLATE:
                cand_hf_specs.append(direct_hf)
            for hu in (info.get("hf_urls") or []) + (info.get("yt_desc_urls") or []):
                hs = hf_spec(hu)
                if not hs or hs.lower() in HF_BOILERPLATE:
                    continue
                if hs.lower() not in {x.lower() for x in cand_hf_specs}:
                    cand_hf_specs.append(hs)

            hf_hits = []
            for hs in cand_hf_specs:
                hinfo = hf_db.get(hs.lower())
                if hinfo and hinfo.get("ok"):
                    hf_hits.append({
                        "spec": hinfo["spec"],
                        "kind": hinfo["kind"],
                        "id": hinfo["id"],
                        "url": f"https://huggingface.co/{ {'space':'spaces/','dataset':'datasets/'}.get(hinfo['kind'],'') }{hinfo['id']}",
                        "license": hinfo.get("license") or "",
                        "created_at": hinfo.get("created_at"),
                        "pipeline_tag": hinfo.get("pipeline_tag") or "",
                        "gated": hinfo.get("gated", False),
                        "weight_file_count": hinfo.get("weight_file_count", 0),
                        "file_count": hinfo.get("file_count", 0),
                        "downloads": hinfo.get("downloads"),
                        "likes": hinfo.get("likes"),
                        "is_direct": (direct_hf and hs.lower() == direct_hf.lower()),
                    })

            has_code = any(not g["readme_only"] for g in gh_hits)
            has_readme_only = bool(gh_hits) and not has_code
            has_weights = any(h["weight_file_count"] > 0 or h["kind"] == "space" for h in hf_hits)

            stats["total_items"] += 1
            if status == "youtube_local":
                stats["yt_internal"] += 1
            elif status in (404, 410):
                stats["dead_404"] += 1
            elif status in (400, 403, 567) and not info.get("ok"):
                stats["waf_blocked"] += 1
            if has_code:
                stats["direct_or_linked_gh_with_code"] += 1
            elif has_readme_only:
                stats["direct_or_linked_gh_readme_only"] += 1
            if has_weights:
                stats["direct_or_linked_hf_with_weights"] += 1
            if not has_code and not has_weights and not has_readme_only:
                stats["no_gh_or_hf"] += 1

            items.append({
                "idx": idx,
                "label": label,
                "chapter_title": ch_title,
                "chapter_ts": ts,
                "url": u,
                "final_url": info.get("final_url", u),
                "status": status,
                "ok": bool(info.get("ok")),
                "page_title": title,
                "meta_description": info.get("meta_description") or "",
                "published_date": info.get("published_date") or "",
                "arxiv_ids": info.get("arxiv_ids") or [],
                "coming_soon_signal": bool(info.get("coming_soon_signal")),
                "waitlist_signal": bool(info.get("waitlist_signal")),
                "contact_sales_signal": bool(info.get("contact_sales_signal")),
                "has_pricing_link": bool(info.get("has_pricing_link")),
                "yt_title": info.get("yt_title") or "",
                "yt_desc_urls": info.get("yt_desc_urls") or [],
                "gh_hits": gh_hits[:4],
                "hf_hits": hf_hits[:4],
                "snippet": (info.get("text_snippet") or "")[:500],
            })

        unmatched_ch = [
            c for idx, c in enumerate(chapters)
            if idx not in used_ch and (c.get("title") or "").lower() not in ("ai news intro", "intro", "outro")
        ]
        dossier = {
            "video_id": vid,
            "upload_date": cand["upload_date"],
            "title": cand["title"],
            "url": cand["url"],
            "sponsors": cand["sponsors"],
            "items": items,
            "unmatched_chapters": unmatched_ch,
        }
        (DOSSIER_DIR / f"{vid}.json").write_text(
            json.dumps(dossier, indent=1, ensure_ascii=False), encoding="utf-8"
        )
        stats["videos"] += 1

    print("DOSSIER STATS:", json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
