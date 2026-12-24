#!/usr/bin/env python3
"""Retry HF API lookups that returned HTTP 429 with gentle rate limiting (2 workers, 0.35s gap)."""
import hashlib
import json
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
HF_CACHE = WORK / "http_cache" / "hf"
OUT_HF = WORK / "hf_enriched.json"

SKIP_SUBSTR = ("documentation-images", "front/assets", "datasets/huggingface/badges", "buckets/", "collections/", "/models", "/datasets")


def hf_fetch(spec: str) -> dict:
    h = hashlib.sha256(spec.lower().encode()).hexdigest()
    cp = HF_CACHE / f"{h}.json"
    kind, repo_id = spec.split(":", 1)
    api_path = {"model": "models", "dataset": "datasets", "space": "spaces"}[kind]
    url = f"https://huggingface.co/api/{api_path}/{repo_id}"
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": "ai-search-2026-encyclopedia/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                d = json.loads(resp.read().decode("utf-8", errors="replace"))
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
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(8 * (attempt + 1))
                continue
            res = {"spec": spec, "ok": False, "status": e.code, "error": f"HTTP {e.code}"}
            cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
            return res
        except Exception as e:
            res = {"spec": spec, "ok": False, "status": 0, "error": str(e)[:150]}
            cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
            return res


def main():
    hf = json.loads(OUT_HF.read_text(encoding="utf-8"))
    # Only retry 429 entries that aren't obvious boilerplate
    targets = [
        v["spec"] for v in hf.values()
        if not v.get("ok") and v.get("status") == 429 and not any(s in v["spec"].lower() for s in SKIP_SUBSTR)
    ]
    print(f"Retrying {len(targets)} HF 429 items gently...", flush=True)
    ok = 0
    for i, spec in enumerate(targets, 1):
        r = hf_fetch(spec)
        hf[spec.lower()] = r
        if r.get("ok"):
            ok += 1
        if i % 25 == 0 or i == len(targets):
            print(f"[{i}/{len(targets)}] recovered={ok}", flush=True)
        if not r.get("ok") and r.get("status") == 429:
            print("Still rate-limited by HF; stopping early to respect limits.", flush=True)
            break
        time.sleep(0.45)
    OUT_HF.write_text(json.dumps(hf, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Updated {OUT_HF}: total_ok={sum(1 for v in hf.values() if v.get('ok'))}")


if __name__ == "__main__":
    main()
