#!/usr/bin/env python3
"""Enrich all GitHub repos and Hugging Face models/datasets/spaces discovered in candidates and verified pages.

Uses:
- `gh api` for GitHub repos (authenticated 5000 req/hr, cached in work/http_cache/gh/)
- Hugging Face public REST API for models/datasets/spaces (cached in work/http_cache/hf/)
Also detects "empty / README-only / coming soon" GitHub repos and gated/empty HF repos.
"""
import concurrent.futures
import gzip
import hashlib
import json
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
CAND_DIR = WORK / "candidates"
VERIFY_PATH = WORK / "url_verification_summary.json"
GH_CACHE = WORK / "http_cache" / "gh"
HF_CACHE = WORK / "http_cache" / "hf"
OUT_GH = WORK / "github_enriched.json"
OUT_HF = WORK / "hf_enriched.json"

GH_REPO_RE = re.compile(r"^https?://github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+)")
HF_ITEM_RE = re.compile(r"^https?://huggingface\.co/(?:(spaces|datasets)/)?([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+)")

GH_IGNORE_OWNERS = {"login", "signup", "features", "pricing", "about", "site", "sponsors", "topics", "explore", "settings", "notifications", "issues", "pulls", "marketplace", "orgs", "users", "apps", "collections", "events", "readme", "security", "enterprise", "sponsors"}
HF_IGNORE_OWNERS = {"models", "datasets", "spaces", "docs", "blog", "papers", "posts", "login", "join", "pricing", "enterprise", "inference", "tasks", "organizations", "collections", "settings", "new", "api", "google", "openai"}


def gh_fetch(slug: str) -> dict:
    GH_CACHE.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(slug.lower().encode()).hexdigest()
    cp = GH_CACHE / f"{h}.json"
    if cp.exists():
        try:
            return json.loads(cp.read_text(encoding="utf-8"))
        except Exception:
            pass

    proc = subprocess.run(
        ["gh", "api", f"repos/{slug}"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout)[:200]
        res = {"slug": slug, "ok": False, "error": err}
        if "404" in err or "Not Found" in err:
            res["not_found"] = True
        cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return res

    try:
        d = json.loads(proc.stdout)
    except Exception as e:
        return {"slug": slug, "ok": False, "error": str(e)}

    # Also check top-level contents count to detect README-only "code coming soon" repos
    c_proc = subprocess.run(
        ["gh", "api", f"repos/{slug}/contents"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    files = []
    if c_proc.returncode == 0:
        try:
            items = json.loads(c_proc.stdout)
            if isinstance(items, list):
                files = [it.get("name", "") for it in items[:40]]
        except Exception:
            pass

    lic = d.get("license") or {}
    res = {
        "slug": slug,
        "full_name": d.get("full_name"),
        "ok": True,
        "html_url": d.get("html_url"),
        "description": (d.get("description") or "")[:400],
        "homepage": d.get("homepage") or "",
        "stars": d.get("stargazers_count"),
        "forks": d.get("forks_count"),
        "open_issues": d.get("open_issues_count"),
        "license_spdx": lic.get("spdx_id") or "",
        "license_name": lic.get("name") or "",
        "created_at": (d.get("created_at") or "")[:10],
        "pushed_at": (d.get("pushed_at") or "")[:10],
        "updated_at": (d.get("updated_at") or "")[:10],
        "archived": bool(d.get("archived")),
        "is_fork": bool(d.get("fork")),
        "size_kb": d.get("size", 0),
        "language": d.get("language") or "",
        "topics": (d.get("topics") or [])[:10],
        "top_level_files": files,
    }
    cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


def hf_fetch(spec: str) -> dict:
    """spec is '<kind>:<org>/<repo>' where kind in model|dataset|space."""
    HF_CACHE.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(spec.lower().encode()).hexdigest()
    cp = HF_CACHE / f"{h}.json"
    if cp.exists():
        try:
            return json.loads(cp.read_text(encoding="utf-8"))
        except Exception:
            pass

    kind, repo_id = spec.split(":", 1)
    api_path = {"model": "models", "dataset": "datasets", "space": "spaces"}[kind]
    url = f"https://huggingface.co/api/{api_path}/{repo_id}"
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": "ai-search-2026-encyclopedia/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            d = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        res = {"spec": spec, "ok": False, "status": e.code, "error": f"HTTP {e.code}"}
        cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return res
    except Exception as e:
        res = {"spec": spec, "ok": False, "status": 0, "error": str(e)[:150]}
        cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return res

    card = d.get("cardData") or {}
    siblings = d.get("siblings") or []
    weight_files = [s.get("rfilename", "") for s in siblings if any(
        s.get("rfilename", "").lower().endswith(ext)
        for ext in (".safetensors", ".gguf", ".bin", ".pt", ".pth", ".ckpt", ".onnx", ".parquet")
    )]
    res = {
        "spec": spec,
        "kind": kind,
        "id": d.get("id") or repo_id,
        "ok": True,
        "created_at": (d.get("createdAt") or "")[:10],
        "last_modified": (d.get("lastModified") or "")[:10],
        "license": card.get("license") or "",
        "license_name": card.get("license_name") or "",
        "license_link": card.get("license_link") or "",
        "pipeline_tag": d.get("pipeline_tag") or card.get("pipeline_tag") or "",
        "gated": d.get("gated", False),
        "private": bool(d.get("private", False)),
        "downloads": d.get("downloads"),
        "likes": d.get("likes"),
        "tags": (d.get("tags") or [])[:15],
        "file_count": len(siblings),
        "weight_file_count": len(weight_files),
        "sample_weights": weight_files[:8],
    }
    cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


def collect_targets():
    verified = json.loads(VERIFY_PATH.read_text(encoding="utf-8"))
    gh_slugs = set()
    hf_specs = set()

    def add_gh(u):
        m = GH_REPO_RE.match(u)
        if not m:
            return
        owner, repo = m.group(1), m.group(2).rstrip(".,;:)\"'").removesuffix(".git")
        if owner.lower() in GH_IGNORE_OWNERS or repo.lower() in ("issues", "pulls", "releases", "wiki", "actions", "blob", "tree"):
            return
        if len(repo) >= 2:
            gh_slugs.add(f"{owner}/{repo}")

    def add_hf(u):
        m = HF_ITEM_RE.match(u)
        if not m:
            return
        kind_raw, org, repo = m.group(1), m.group(2), m.group(3).rstrip(".,;:)\"'")
        if org.lower() in HF_IGNORE_OWNERS or len(repo) < 2:
            return
        # Skip collections/papers/etc.
        if org.lower() == "collections":
            return
        kind = {"spaces": "space", "datasets": "dataset"}.get(kind_raw, "model")
        hf_specs.add(f"{kind}:{org}/{repo}")

    for u, info in verified.items():
        add_gh(u)
        add_hf(u)
        for gu in info.get("github_urls") or []:
            add_gh(gu)
        for hu in info.get("hf_urls") or []:
            add_hf(hu)
        # Also URLs from resolved local youtube deep-dives
        for yu in info.get("yt_desc_urls") or []:
            add_gh(yu)
            add_hf(yu)
        if info.get("final_url"):
            add_gh(info["final_url"])
            add_hf(info["final_url"])

    # Case-insensitive dedup
    gh_dedup = {}
    for s in sorted(gh_slugs):
        gh_dedup.setdefault(s.lower(), s)
    hf_dedup = {}
    for s in sorted(hf_specs):
        hf_dedup.setdefault(s.lower(), s)
    return list(gh_dedup.values()), list(hf_dedup.values())


def main():
    gh_list, hf_list = collect_targets()
    print(f"Found {len(gh_list)} GitHub repos and {len(hf_list)} Hugging Face items to enrich.", flush=True)

    gh_res = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(gh_fetch, s): s for s in gh_list}
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            r = fut.result()
            gh_res[futs[fut].lower()] = r
            done += 1
            if done % 50 == 0 or done == len(gh_list):
                ok = sum(1 for v in gh_res.values() if v.get("ok"))
                print(f"[GH {done}/{len(gh_list)}] ok={ok}", flush=True)
    OUT_GH.write_text(json.dumps(gh_res, indent=1, ensure_ascii=False), encoding="utf-8")

    hf_res = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(hf_fetch, s): s for s in hf_list}
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            r = fut.result()
            hf_res[futs[fut].lower()] = r
            done += 1
            if done % 50 == 0 or done == len(hf_list):
                ok = sum(1 for v in hf_res.values() if v.get("ok"))
                print(f"[HF {done}/{len(hf_list)}] ok={ok}", flush=True)
    OUT_HF.write_text(json.dumps(hf_res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_GH} and {OUT_HF}")


if __name__ == "__main__":
    main()
