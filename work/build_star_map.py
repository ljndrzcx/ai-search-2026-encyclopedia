#!/usr/bin/env python3
"""Build self-contained interactive 2D Canvas Star Map (star_map.html) from ai_search_2026_encyclopedia.csv.

Outputs:
  - <repo>/star_map.html
  - Optionally copies to --artifact-out <path>
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "ai_search_2026_encyclopedia.csv"
DEFAULT_OUT = ROOT / "star_map.html"

WORLD_W = 3600
WORLD_H = 2300

CONSTELLATIONS = [
    {"id": "llm",          "name": "Modelos de Lenguaje",  "color": "#38bdf8", "glow": "rgba(56,189,248,0.14)",  "cx": 1520, "cy": 1130, "rx": 350, "ry": 260, "rot": -0.18},
    {"id": "agents",       "name": "Agentes IA",           "color": "#818cf8", "glow": "rgba(129,140,248,0.14)", "cx": 2180, "cy": 1180, "rx": 280, "ry": 230, "rot": 0.22},
    {"id": "image_gen",    "name": "Generación de Imagen", "color": "#fb7185", "glow": "rgba(251,113,133,0.13)", "cx": 930,  "cy": 610,  "rx": 340, "ry": 235, "rot": -0.30},
    {"id": "video_gen",    "name": "Generación de Video",  "color": "#e879f9", "glow": "rgba(232,121,249,0.13)", "cx": 1760, "cy": 470,  "rx": 345, "ry": 225, "rot": 0.14},
    {"id": "3d_world",     "name": "3D y Mundos",          "color": "#2dd4bf", "glow": "rgba(45,212,191,0.13)",  "cx": 2620, "cy": 620,  "rx": 360, "ry": 245, "rot": 0.28},
    {"id": "coding",       "name": "Programación",         "color": "#4ade80", "glow": "rgba(74,222,128,0.12)",  "cx": 2890, "cy": 1340, "rx": 265, "ry": 220, "rot": -0.25},
    {"id": "voice_tts",    "name": "Voz y TTS",            "color": "#fbbf24", "glow": "rgba(251,191,36,0.13)",  "cx": 960,  "cy": 1650, "rx": 285, "ry": 220, "rot": 0.18},
    {"id": "audio_music",  "name": "Audio y Música",       "color": "#f97316", "glow": "rgba(249,115,22,0.12)",  "cx": 1690, "cy": 1820, "rx": 265, "ry": 195, "rot": -0.10},
    {"id": "vision_ocr",   "name": "Visión y OCR",         "color": "#60a5fa", "glow": "rgba(96,165,250,0.12)",  "cx": 2380, "cy": 1770, "rx": 210, "ry": 165, "rot": 0.15},
    {"id": "productivity", "name": "Productividad",        "color": "#fde68a", "glow": "rgba(253,230,138,0.11)", "cx": 520,  "cy": 1160, "rx": 175, "ry": 145, "rot": -0.20},
    {"id": "search_rag",   "name": "Búsqueda y RAG",       "color": "#22d3ee", "glow": "rgba(34,211,238,0.12)",  "cx": 460,  "cy": 460,  "rx": 150, "ry": 125, "rot": 0.35},
    {"id": "security",     "name": "Seguridad",            "color": "#f87171", "glow": "rgba(248,113,113,0.12)", "cx": 3080, "cy": 1840, "rx": 145, "ry": 120, "rot": -0.20},
]
CONST_BY_ID = {c["id"]: c for c in CONSTELLATIONS}

# Curated importance boosts for major closed/API/HF-only flagships without GitHub stars
FLAGSHIP_TIER_1 = {
    "gpt-6-3-astra": 96,
    "claude-fable-5-2": 95,
    "claude-opus-5-5": 92,
    "gemini-4-carbon": 94,
    "gemini-4-helium": 88,
    "grok-4-7": 89,
    "qwen-4-max-cloud": 90,
    "qwen-4-open": 91,
    "deepseek-v4-1-flash": 95,
    "minimax-m4-cloud": 88,
    "kimi-k3-1-pro": 89,
    "glm-5-4": 88,
    "nano-banana-3": 90,
    "kling-4-5": 92,
    "seedance-2-6": 93,
    "pixverse-v7": 86,
    "gpt-image-2-6": 89,
    "lyria-4": 86,
    "elevenlabs-v4": 88,
    "genie-4": 87,
    "openclaw": 88,
    "deepseek-harness": 97,
}
FLAGSHIP_TIER_2 = {
    "gemini-4-hydrogen": 78,
    "gemini-omni-1-2-flash": 80,
    "gemini-live-api": 76,
    "gemini-transcribe-1": 72,
    "gemini-decision-2": 70,
    "gpt-6-2-sol": 78,
    "gpt-5-3-codex": 81,
    "gpt-6-cyber": 77,
    "chatgpt-memory-dreaming": 73,
    "openai-skydive": 74,
    "claude-duet": 76,
    "claude-creative-connectors": 69,
    "meta-muse-image-video-2": 79,
    "meta-muse-voice": 73,
    "google-stitch": 75,
    "google-ai-studio": 79,
    "deepseek-chat-app": 78,
    "mimo-v2-5-pro": 75,
    "mimo-v2-omni": 74,
    "mistral-medium-3-5": 76,
    "stable-audio-3": 74,
    "ideogram-v4": 76,
    "krea-3": 74,
    "reve-2": 72,
    "lfm3": 74,
    "amazon-ergo": 75,
    "minimax-music-3": 78,
    "ltx-2": 84,
    "ace-step-1-5": 84,
    "qwen3-coder-next": 80,
    "qwen-image": 80,
    "fish-audio-live-3": 73,
    "fish-audio-realtime1-mini": 71,
    "step-5-preview": 72,
    "ling-3-2-flash": 68,
    "viggle-jst2": 70,
    "acemusic-v1": 70,
    "tiny-aya": 68,
    "anima-v3": 68,
    "deeptutor": 88,
    "personaplex": 83,
    "picoclaw": 86,
}

# Explicit cross-constellation ecosystem bridge pairs (id_a, id_b, kind, label)
ECOSYSTEM_BRIDGES = [
    ("qwen-4-open", "qwen-4-max-cloud", "dual_regime", "Qwen 4 · Open ↔ Cloud"),
    ("gpt-6-3-astra", "gpt-image-2-6", "ecosystem", "OpenAI"),
    ("gpt-6-3-astra", "gpt-5-3-codex", "ecosystem", "OpenAI"),
    ("gpt-6-3-astra", "gpt-6-cyber", "ecosystem", "OpenAI"),
    ("gpt-6-3-astra", "chatgpt-memory-dreaming", "ecosystem", "OpenAI"),
    ("claude-fable-5-2", "claude-opus-5-5", "ecosystem", "Anthropic"),
    ("claude-fable-5-2", "claude-duet", "ecosystem", "Anthropic"),
    ("claude-opus-5-5", "claude-creative-connectors", "ecosystem", "Anthropic"),
    ("gemini-4-carbon", "nano-banana-3", "ecosystem", "Google"),
    ("gemini-4-carbon", "lyria-4", "ecosystem", "Google"),
    ("gemini-4-carbon", "genie-4", "ecosystem", "Google"),
    ("gemini-4-carbon", "gemini-omni-1-2-flash", "ecosystem", "Google"),
    ("gemini-4-carbon", "gemini-live-api", "ecosystem", "Google"),
    ("gemini-4-carbon", "google-stitch", "ecosystem", "Google"),
    ("deepseek-v4-1-flash", "deepseek-harness", "ecosystem", "DeepSeek"),
    ("deepseek-v4-1-flash", "deepseek-chat-app", "ecosystem", "DeepSeek"),
    ("qwen-4-open", "qwen3-coder-next", "ecosystem", "Qwen"),
    ("qwen-4-open", "qwen-image", "ecosystem", "Qwen"),
    ("minimax-m4-cloud", "minimax-music-3", "ecosystem", "MiniMax"),
    ("seedance-2-6", "meta-muse-image-video-2", "peer", "Video Flagships"),
]


def parse_stars(raw: str) -> int:
    try:
        return int(raw) if raw else 0
    except ValueError:
        return 0


def parse_timeline_month(rdate: str, src_dates: list[str]) -> float:
    """Return continuous month position in [0.0, 12.0] for 2026 scrubber (0=Jan 1, 12=Dec 31)."""
    d = rdate if (rdate and rdate != "unknown") else (min(src_dates) if src_dates else "2026-06-15")
    if d < "2026-01-01":
        return 0.0
    m = re.match(r"^(\d{4})-(\d{2})(?:-(\d{2}))?", d)
    if not m:
        return 6.0
    yr, mo = int(m.group(1)), int(m.group(2))
    dy = int(m.group(3)) if m.group(3) else 15
    if yr > 2026:
        return 12.0
    return round(max(0.0, min(12.0, (mo - 1) + (dy - 1) / 30.5)), 3)


def compute_importance(row: dict[str, str]) -> float:
    rid = row["id"]
    stars = parse_stars(row["github_stars"])
    src_dates = [d for d in row["source_video_dates"].split("|") if d]
    appearances = len(src_dates)
    notes = row["version_history_notes"]

    if rid in FLAGSHIP_TIER_1:
        base = float(FLAGSHIP_TIER_1[rid])
    elif rid in FLAGSHIP_TIER_2:
        base = float(FLAGSHIP_TIER_2[rid])
    elif stars > 0:
        # Smooth log10 scaling: 100->27, 1k->41, 10k->55, 100k->69, 300k->76
        base = min(84.0, 13.0 + math.log10(stars + 1) * 14.0)
    else:
        # HF-only or small consumer SaaS without GitHub stars
        if row["open_source"] == "false":
            base = 44.0
        elif "huggingface.co" in row["primary_url"] or "huggingface.co" in row["repo_or_weights_url"]:
            base = 42.0
        else:
            base = 38.0

    # Bonuses
    app_bonus = min(14.0, max(0, appearances - 1) * 5.0)
    hist_bonus = 4.5 if ("Supersedes" in notes or "id:" in notes) else 0.0
    t_month = parse_timeline_month(row["release_date"], src_dates)
    recency_bonus = (t_month / 12.0) * 3.0

    # For curated tier-1/2 keep their curated rank prominent while reflecting extra appearances slightly
    if rid in FLAGSHIP_TIER_1:
        score = max(base, min(99.0, base + app_bonus * 0.25))
    elif rid in FLAGSHIP_TIER_2:
        score = max(base, min(88.0, base + app_bonus * 0.35 + hist_bonus * 0.4))
    else:
        score = min(93.0, base + app_bonus + hist_bonus + recency_bonus)
    return round(score, 1)


def prim_mst(points: list[tuple[float, float]]) -> list[tuple[int, int]]:
    n = len(points)
    if n <= 1:
        return []
    in_tree = [False] * n
    in_tree[0] = True
    edges = []
    for _ in range(n - 1):
        best_u, best_v, best_d = -1, -1, float("inf")
        for u in range(n):
            if not in_tree[u]:
                continue
            ux, uy = points[u]
            for v in range(n):
                if in_tree[v]:
                    continue
                vx, vy = points[v]
                d = (ux - vx) ** 2 + (uy - vy) ** 2
                if d < best_d:
                    best_d = d
                    best_u, best_v = u, v
        if best_v == -1:
            break
        in_tree[best_v] = True
        edges.append((best_u, best_v))
    return edges


def layout_constellation(const: dict, items: list[dict], rng: random.Random) -> list[tuple[int, int]]:
    """Organic celestial placement: brightest star near core, golden-angle spiral + collision relaxation."""
    items.sort(key=lambda s: -s["score"])
    n = len(items)
    cx, cy = const["cx"], const["cy"]
    rx, ry = const["rx"], const["ry"]
    rot = const["rot"]
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    golden = 2.399963229728653

    # Map score to visual radius (used for spacing & rendering)
    for s in items:
        t = max(0.0, min(1.0, (s["score"] - 22.0) / 76.0))
        s["r"] = round(2.8 + (t ** 1.55) * 12.2, 2)

    pts: list[list[float]] = []
    for i, s in enumerate(items):
        if i == 0:
            # Brightest anchor star sits slightly off-center for organic mythic feel
            pts.append([cx + rng.uniform(-16, 16), cy + rng.uniform(-14, 14)])
            continue
        frac = math.sqrt((i + 0.5) / max(1, n))
        # Add organic waviness so constellations aren't rigid ovals
        ang = i * golden + rng.uniform(-0.32, 0.32)
        radial_jit = rng.uniform(0.76, 1.12)
        lx = math.cos(ang) * rx * frac * radial_jit
        ly = math.sin(ang) * ry * frac * radial_jit
        px = cx + lx * cos_r - ly * sin_r
        py = cy + lx * sin_r + ly * cos_r
        pts.append([px, py])

    # Collision relaxation so no two stars overlap (keep bright stars apart generously)
    for _ in range(55):
        moved = False
        for i in range(n):
            for j in range(i + 1, n):
                dx = pts[j][0] - pts[i][0]
                dy = pts[j][1] - pts[i][1]
                dist = math.hypot(dx, dy) or 0.01
                min_d = (items[i]["r"] + items[j]["r"]) * 2.15 + 16.0
                if dist < min_d:
                    push = (min_d - dist) * 0.45
                    nx, ny = dx / dist, dy / dist
                    wi = 0.25 if i == 0 else 0.5
                    wj = 0.75 if i == 0 else 0.5
                    pts[i][0] -= nx * push * wi
                    pts[i][1] -= ny * push * wi
                    pts[j][0] += nx * push * wj
                    pts[j][1] += ny * push * wj
                    moved = True
        # Gentle pull back toward constellation ellipse bounds
        for i in range(1, n):
            dx = pts[i][0] - cx
            dy = pts[i][1] - cy
            ux = dx * cos_r + dy * sin_r
            uy = -dx * sin_r + dy * cos_r
            norm = math.hypot(ux / (rx * 1.18), uy / (ry * 1.18))
            if norm > 1.0:
                ux /= norm
                uy /= norm
                pts[i][0] = cx + ux * cos_r - uy * sin_r
                pts[i][1] = cy + ux * sin_r + uy * cos_r
        if not moved:
            break

    # Assign final rounded coordinates
    for i, s in enumerate(items):
        s["x"] = round(pts[i][0], 1)
        s["y"] = round(pts[i][1], 1)

    # Compute MST constellation lines + 1-2 short closing chords for classic star-chart geometry
    tuple_pts = [(s["x"], s["y"]) for s in items]
    edges = prim_mst(tuple_pts)
    edge_set = {tuple(sorted(e)) for e in edges}

    # Add up to 2–3 aesthetic closing chords among top bright stars if they aren't too long
    if n >= 6:
        top_k = min(n, 10)
        candidates = []
        for i in range(top_k):
            for j in range(i + 1, top_k):
                if (i, j) in edge_set:
                    continue
                d = math.hypot(tuple_pts[i][0] - tuple_pts[j][0], tuple_pts[i][1] - tuple_pts[j][1])
                candidates.append((d, i, j))
        candidates.sort()
        max_chords = 3 if n >= 25 else (2 if n >= 12 else 1)
        for d, i, j in candidates[:max_chords]:
            if d < max(rx, ry) * 0.95:
                edges.append((i, j))
                edge_set.add((i, j))

    # Map local indices -> global star IDs
    return [(items[u]["id"], items[v]["id"]) for u, v in edges]


def build_data():
    rng = random.Random(20261224)
    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    by_cat: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        src_dates = [d for d in row["source_video_dates"].split("|") if d]
        src_urls = [u for u in row["source_video_urls"].split("|") if u]
        score = compute_importance(row)
        # Dual-regime cross-ref parsing
        m_ref = re.search(r"under id:\s*([a-z0-9\-]+)", row["version_history_notes"])
        sibling_id = m_ref.group(1) if m_ref else ""

        star = {
            "id": row["id"],
            "name": row["name"],
            "entity_type": row["entity_type"],
            "category": row["category"],
            "tags": [t for t in row["tags"].split("|") if t],
            "short_description": row["short_description"],
            "primary_url": row["primary_url"],
            "repo_or_weights_url": row["repo_or_weights_url"],
            "pricing_model": row["pricing_model"],
            "cost_details": row["cost_details"],
            "open_source": row["open_source"],
            "license": row["license"],
            "deployment": [d for d in row["deployment"].split("|") if d],
            "hardware_requirements": row["hardware_requirements"],
            "release_date": row["release_date"],
            "github_stars": parse_stars(row["github_stars"]) if row["github_stars"] != "" else None,
            "version_history_notes": row["version_history_notes"],
            "source_videos": [{"date": d, "url": u} for d, u in zip(src_dates, src_urls)],
            "last_verified": row["last_verified"],
            "score": score,
            "appearances": len(src_dates),
            "timeline_month": parse_timeline_month(row["release_date"], src_dates),
            "sibling_id": sibling_id,
            "is_flagship": (row["id"] in FLAGSHIP_TIER_1) or (score >= 76.0),
        }
        by_cat[row["category"]].append(star)

    all_stars: list[dict] = []
    constellation_meta: list[dict] = []
    mst_edges: list[dict] = []

    for c in CONSTELLATIONS:
        items = by_cat.get(c["id"], [])
        if not items:
            continue
        edges = layout_constellation(c, items, rng)
        avg_x = round(sum(s["x"] for s in items) / len(items), 1)
        avg_y = round(sum(s["y"] for s in items) / len(items), 1)
        min_y = min(s["y"] - s["r"] * 2.2 for s in items)
        all_stars.extend(items)
        for u_id, v_id in edges:
            mst_edges.append({"a": u_id, "b": v_id, "cat": c["id"], "color": c["color"]})
        constellation_meta.append({
            "id": c["id"],
            "name": c["name"],
            "color": c["color"],
            "glow": c["glow"],
            "cx": avg_x,
            "cy": avg_y,
            "rx": c["rx"],
            "ry": c["ry"],
            "label_y": round(min_y - 76, 1),
            "count": len(items),
            "anchor_id": items[0]["id"],
            "anchor_name": items[0]["name"],
        })

    # Verify cross-constellation / ecosystem bridges exist
    id_set = {s["id"] for s in all_stars}
    bridges = []
    seen_b = set()
    for a, b, kind, label in ECOSYSTEM_BRIDGES:
        if a in id_set and b in id_set:
            key = tuple(sorted((a, b)))
            if key not in seen_b:
                seen_b.add(key)
                bridges.append({"a": a, "b": b, "kind": kind, "label": label})

    return {
        "world": {"w": WORLD_W, "h": WORLD_H},
        "generated_at": "2026-12-24",
        "total_stars": len(all_stars),
        "constellations": constellation_meta,
        "stars": all_stars,
        "edges": mst_edges,
        "bridges": bridges,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%23050a1b'/%3E%3Ccircle cx='16' cy='16' r='5' fill='%23e0faff'/%3E%3Cpath d='M16 4v24M4 16h24' stroke='%2338bdf8' stroke-width='2' stroke-linecap='round' opacity='.85'/%3E%3C/svg%3E" />
<title>Atlas Estelar — Enciclopedia AI Search 2026</title>
<style>
  *, *::before, *::after { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
    background: #030611;
    color: #e2e8f0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, Helvetica, Arial, sans-serif;
    font-size: 13px;
    -webkit-font-smoothing: antialiased;
    user-select: none;
  }
  canvas#sky {
    position: fixed; inset: 0; width: 100%; height: 100%;
    display: block; cursor: grab; touch-action: none;
  }
  canvas#sky.dragging { cursor: grabbing; }
  canvas#sky.pointer { cursor: pointer; }

  .glass {
    background: rgba(8, 13, 28, 0.78);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(148, 163, 184, 0.18);
    box-shadow: 0 10px 36px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.05);
  }

  /* Top HUD */
  .hud-top {
    position: fixed; top: 14px; left: 14px; right: 14px;
    display: flex; align-items: flex-start; justify-content: space-between;
    gap: 10px; pointer-events: none; z-index: 20;
    flex-wrap: wrap;
    transition: right 0.34s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .hud-top > * { pointer-events: auto; }
  @media (min-width: 781px) {
    body.drawer-open .hud-top,
    body.drawer-open .hud-bottom {
      right: 403px;
    }
  }

  .brand-pill {
    display: flex; align-items: center; gap: 10px;
    padding: 9px 14px; border-radius: 14px;
  }
  .brand-dot {
    width: 10px; height: 10px; border-radius: 999px;
    background: radial-gradient(circle, #fff 0%, #38bdf8 55%, transparent 100%);
    box-shadow: 0 0 14px #38bdf8;
    flex-shrink: 0;
  }
  .brand-title { font-weight: 700; font-size: 13px; letter-spacing: 0.02em; color: #f8fafc; line-height: 1.1; }
  .brand-sub { font-size: 11px; color: #94a3b8; margin-top: 2px; font-variant-numeric: tabular-nums; }

  /* Search */
  .search-wrap {
    position: relative; flex: 1; max-width: 340px; min-width: 180px;
  }
  .search-box {
    display: flex; align-items: center; gap: 8px;
    padding: 8px 12px; border-radius: 14px;
  }
  .search-box input {
    flex: 1; background: transparent; border: none; outline: none;
    color: #f8fafc; font-size: 12.5px; min-width: 0;
  }
  .search-box input::placeholder { color: #64748b; }
  .search-kbd {
    font-size: 10.5px; color: #94a3b8; border: 1px solid rgba(148,163,184,0.28);
    padding: 1px 6px; border-radius: 5px; font-family: ui-monospace, SFMono-Regular, monospace;
  }
  .search-results {
    position: absolute; top: calc(100% + 6px); left: 0; right: 0;
    border-radius: 12px; overflow: hidden; max-height: 310px; overflow-y: auto;
    display: none; z-index: 40;
  }
  .search-results.open { display: block; }
  .search-item {
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 8px 12px; cursor: pointer;
    border-bottom: 1px solid rgba(148,163,184,0.08);
    transition: background 0.12s;
  }
  .search-item:last-child { border-bottom: none; }
  .search-item:hover, .search-item.active { background: rgba(56,189,248,0.14); }
  .search-item-main { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .s-dot { width: 8px; height: 8px; border-radius: 999px; flex-shrink: 0; }
  .s-name { color: #f1f5f9; font-weight: 600; font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .s-cat { color: #94a3b8; font-size: 11px; white-space: nowrap; }

  /* Quick filter bar */
  .filters-pill {
    display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
    padding: 6px 8px; border-radius: 14px;
  }
  .f-select, .f-btn {
    background: rgba(15, 23, 42, 0.72); color: #cbd5e1;
    border: 1px solid rgba(148,163,184,0.2);
    border-radius: 9px; padding: 5px 9px; font-size: 11.5px;
    cursor: pointer; transition: all 0.16s ease; outline: none;
    white-space: nowrap;
  }
  .f-select:hover, .f-btn:hover { border-color: rgba(148,163,184,0.45); color: #f8fafc; }
  .f-btn.active {
    background: rgba(56,189,248,0.18); border-color: rgba(56,189,248,0.65); color: #e0f2fe;
    box-shadow: 0 0 12px rgba(56,189,248,0.18);
  }
  .f-btn.active-gold {
    background: rgba(251,191,36,0.18); border-color: rgba(251,191,36,0.65); color: #fef3c7;
  }
  .f-btn.active-violet {
    background: rgba(196,181,253,0.18); border-color: rgba(196,181,253,0.65); color: #ede9fe;
  }

  .filter-toggle-mobile { display: none; }

  /* Bottom HUD */
  .hud-bottom {
    position: fixed; bottom: 14px; left: 14px; right: 14px;
    display: flex; align-items: flex-end; justify-content: space-between;
    gap: 10px; pointer-events: none; z-index: 20; flex-wrap: wrap;
    transition: right 0.34s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .hud-bottom > * { pointer-events: auto; }

  .legend-pill {
    display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
    padding: 8px 12px; border-radius: 12px; font-size: 11px; color: #cbd5e1;
  }
  .leg-item { display: flex; align-items: center; gap: 5px; white-space: nowrap; }
  .leg-dot { width: 8px; height: 8px; border-radius: 999px; }

  /* Timeline Scrubber */
  .timeline-pill {
    display: flex; align-items: center; gap: 10px;
    padding: 8px 14px; border-radius: 14px;
    min-width: 280px; max-width: 460px; flex: 1;
  }
  .play-btn {
    width: 28px; height: 28px; border-radius: 999px;
    background: rgba(56,189,248,0.18); border: 1px solid rgba(56,189,248,0.55);
    color: #e0f2fe; display: grid; place-items: center; cursor: pointer;
    font-size: 11px; flex-shrink: 0; transition: all 0.15s;
  }
  .play-btn:hover { background: rgba(56,189,248,0.32); transform: scale(1.06); }
  .tl-inner { flex: 1; display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .tl-labels { display: flex; justify-content: space-between; font-size: 10.5px; color: #94a3b8; }
  .tl-cur { color: #e2e8f0; font-weight: 600; font-variant-numeric: tabular-nums; }
  input[type="range"]#timeline {
    width: 100%; accent-color: #38bdf8; cursor: pointer; height: 4px; margin: 2px 0;
  }
  .speed-btn {
    background: rgba(15,23,42,0.75); border: 1px solid rgba(148,163,184,0.22);
    color: #cbd5e1; border-radius: 7px; font-size: 10.5px; padding: 3px 6px;
    cursor: pointer; font-variant-numeric: tabular-nums;
  }

  /* Zoom Controls */
  .zoom-pill {
    display: flex; align-items: center; gap: 4px;
    padding: 5px; border-radius: 12px;
  }
  .z-btn {
    width: 28px; height: 28px; border-radius: 8px;
    background: transparent; border: 1px solid transparent;
    color: #cbd5e1; font-size: 15px; cursor: pointer; display: grid; place-items: center;
    transition: all 0.12s;
  }
  .z-btn:hover { background: rgba(148,163,184,0.16); color: #f8fafc; }

  /* Tooltip */
  #tooltip {
    position: fixed; pointer-events: none; z-index: 30;
    padding: 9px 12px; border-radius: 11px; max-width: 270px;
    opacity: 0; transform: translate(-50%, calc(-100% - 14px));
    transition: opacity 0.12s ease;
  }
  #tooltip.show { opacity: 1; }
  .tt-title { font-weight: 700; font-size: 13px; color: #f8fafc; }
  .tt-meta { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; font-size: 11px; color: #cbd5e1; align-items: center; }
  .tt-badge {
    padding: 1px 6px; border-radius: 999px; font-size: 10.5px; font-weight: 600;
    border: 1px solid rgba(148,163,184,0.25);
  }
  .tt-desc { margin-top: 5px; font-size: 11px; color: #94a3b8; line-height: 1.35; }

  /* Slide-over Detail Drawer */
  #drawer {
    position: fixed; top: 14px; right: 14px; bottom: 14px; width: 375px; max-width: calc(100vw - 28px);
    border-radius: 18px; z-index: 50;
    display: flex; flex-direction: column; overflow: hidden;
    transform: translateX(calc(100% + 28px));
    transition: transform 0.34s cubic-bezier(0.22, 1, 0.36, 1);
    user-select: text;
  }
  #drawer.open { transform: translateX(0); }
  .dr-head {
    padding: 16px 18px 12px;
    border-bottom: 1px solid rgba(148,163,184,0.14);
    display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
  }
  .dr-kicker {
    display: inline-flex; align-items: center; gap: 6px; font-size: 11px; font-weight: 600;
    text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 4px;
  }
  .dr-name { font-size: 19px; font-weight: 700; color: #f8fafc; line-height: 1.2; margin: 0; }
  .dr-id { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 11px; color: #64748b; margin-top: 3px; }
  .dr-close {
    width: 30px; height: 30px; border-radius: 9px;
    background: rgba(148,163,184,0.12); border: 1px solid rgba(148,163,184,0.2);
    color: #cbd5e1; cursor: pointer; font-size: 16px; display: grid; place-items: center; flex-shrink: 0;
  }
  .dr-close:hover { background: rgba(148,163,184,0.24); color: #fff; }
  .dr-body {
    padding: 14px 18px 20px; overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 14px;
  }
  .dr-desc { font-size: 13px; color: #cbd5e1; line-height: 1.52; margin: 0; }
  .dr-badges { display: flex; flex-wrap: wrap; gap: 6px; }
  .dr-badge {
    font-size: 11px; padding: 3px 9px; border-radius: 999px; font-weight: 600;
    border: 1px solid rgba(148,163,184,0.22); background: rgba(15,23,42,0.75); color: #e2e8f0;
  }
  .dr-meter {
    background: rgba(15,23,42,0.65); border: 1px solid rgba(148,163,184,0.14);
    border-radius: 12px; padding: 10px 12px;
  }
  .dr-meter-top { display: flex; justify-content: space-between; font-size: 11.5px; color: #94a3b8; margin-bottom: 6px; }
  .dr-meter-top strong { color: #f8fafc; font-variant-numeric: tabular-nums; }
  .dr-bar-bg { height: 6px; border-radius: 999px; background: rgba(148,163,184,0.16); overflow: hidden; }
  .dr-bar-fill { height: 100%; border-radius: 999px; transition: width 0.35s ease; }

  .dr-grid {
    display: grid; grid-template-columns: 1fr 1fr; gap: 8px;
  }
  .dr-kv {
    background: rgba(15,23,42,0.55); border: 1px solid rgba(148,163,184,0.12);
    border-radius: 10px; padding: 8px 10px;
  }
  .dr-kv.full { grid-column: 1 / -1; }
  .dr-k { font-size: 10.5px; color: #64748b; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 3px; }
  .dr-v { font-size: 12px; color: #e2e8f0; word-break: break-word; line-height: 1.38; }

  .dr-actions { display: flex; flex-wrap: wrap; gap: 8px; }
  .dr-link {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 8px 12px; border-radius: 10px; font-size: 12px; font-weight: 600;
    text-decoration: none; cursor: pointer; transition: all 0.15s;
    border: 1px solid rgba(56,189,248,0.4); background: rgba(56,189,248,0.14); color: #e0f2fe;
  }
  .dr-link:hover { background: rgba(56,189,248,0.28); transform: translateY(-1px); }
  .dr-link.secondary {
    border-color: rgba(148,163,184,0.28); background: rgba(30,41,59,0.7); color: #e2e8f0;
  }
  .dr-link.secondary:hover { background: rgba(51,65,85,0.85); }
  .dr-link.sibling {
    border-color: rgba(251,191,36,0.5); background: rgba(251,191,36,0.14); color: #fef3c7; width: 100%; justify-content: center;
  }
  .dr-link.sibling:hover { background: rgba(251,191,36,0.25); }

  .dr-section-title {
    font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: #94a3b8;
    margin: 2px 0 6px; font-weight: 600;
  }
  .dr-videos { display: flex; flex-wrap: wrap; gap: 6px; }
  .dr-vid-btn {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 5px 9px; border-radius: 8px; font-size: 11.5px; text-decoration: none;
    background: rgba(244,63,94,0.13); border: 1px solid rgba(244,63,94,0.38); color: #ffe4e6;
    transition: all 0.14s;
  }
  .dr-vid-btn:hover { background: rgba(244,63,94,0.28); }
  .dr-tags { display: flex; flex-wrap: wrap; gap: 5px; }
  .dr-tag {
    font-size: 11px; padding: 2px 7px; border-radius: 6px;
    background: rgba(148,163,184,0.1); color: #94a3b8;
    font-family: ui-monospace, SFMono-Regular, monospace;
  }
  .dr-notes {
    font-size: 11.5px; color: #cbd5e1; line-height: 1.45;
    background: rgba(251,191,36,0.06); border: 1px solid rgba(251,191,36,0.2);
    border-radius: 10px; padding: 8px 10px;
  }

  /* Responsive mobile */
  @media (max-width: 780px) {
    .filter-toggle-mobile { display: inline-flex; }
    .filters-pill { display: none; width: 100%; }
    .filters-pill.open { display: flex; }
    .search-wrap { max-width: none; order: 2; flex-basis: 100%; }
    .hud-bottom { bottom: 10px; left: 10px; right: 10px; gap: 6px; }
    .legend-pill { display: none; }
    .timeline-pill { min-width: 0; flex-basis: 100%; order: 1; }
    .zoom-pill { order: 2; margin-left: auto; }
    #drawer {
      top: auto; left: 8px; right: 8px; bottom: 8px; width: auto; max-width: none;
      max-height: 74vh; transform: translateY(calc(100% + 24px));
    }
    #drawer.open { transform: translateY(0); }
    .search-kbd { display: none; }
  }
</style>
</head>
<body>

<canvas id="sky" aria-label="Mapa estelar interactivo de AI Search 2026"></canvas>

<!-- Top HUD -->
<div class="hud-top">
  <div class="brand-pill glass">
    <span class="brand-dot"></span>
    <div>
      <div class="brand-title">Atlas Estelar · AI Search 2026</div>
      <div class="brand-sub" id="statsText">389 estrellas · 12 constelaciones</div>
    </div>
    <button class="f-btn filter-toggle-mobile" id="mobileFilterToggle" title="Filtros">Filtros</button>
  </div>

  <div class="search-wrap">
    <div class="search-box glass">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      <input id="searchInput" type="text" placeholder="Buscar estrella, lab o tag..." autocomplete="off" />
      <span class="search-kbd">/</span>
    </div>
    <div class="search-results glass" id="searchResults"></div>
  </div>

  <div class="filters-pill glass" id="filtersBar">
    <select id="constSelect" class="f-select" title="Constelación">
      <option value="all">Todas las constelaciones</option>
    </select>
    <button class="f-btn active" data-regime="all">Todo</button>
    <button class="f-btn" data-regime="true">Open Source</button>
    <button class="f-btn" data-regime="open_weights">Open Weights</button>
    <button class="f-btn" data-regime="false">Cerrado/Cloud</button>
    <button class="f-btn" id="btnFree">Gratis</button>
    <button class="f-btn" id="btnLocal">Local</button>
  </div>
</div>

<!-- Bottom HUD -->
<div class="hud-bottom">
  <div class="legend-pill glass">
    <span class="leg-item"><span class="leg-dot" style="background:#67e8f9;box-shadow:0 0 8px #67e8f9"></span>Open Source OSI</span>
    <span class="leg-item"><span class="leg-dot" style="background:#c4b5fd;box-shadow:0 0 8px #c4b5fd"></span>Open Weights</span>
    <span class="leg-item"><span class="leg-dot" style="background:#fcd34d;box-shadow:0 0 8px #fcd34d"></span>Cerrado / Cloud</span>
    <span class="leg-item" style="color:#94a3b8">Tamaño = importancia</span>
  </div>

  <div class="timeline-pill glass">
    <button class="play-btn" id="playBtn" title="Reproducir lanzamientos 2026 (Espacio)">▶</button>
    <div class="tl-inner">
      <div class="tl-labels">
        <span>Ene 2026</span>
        <span class="tl-cur" id="tlCur">Todo 2026</span>
        <span>Dic 2026</span>
      </div>
      <input id="timeline" type="range" min="0" max="12" step="0.05" value="12" />
    </div>
    <button class="speed-btn" id="speedBtn" title="Velocidad">1×</button>
  </div>

  <div class="zoom-pill glass">
    <button class="z-btn" id="zoomIn" title="Acercar">+</button>
    <button class="z-btn" id="zoomOut" title="Alejar">−</button>
    <button class="z-btn" id="zoomReset" title="Encuadrar galaxia (R)">⟲</button>
  </div>
</div>

<!-- Hover Tooltip -->
<div id="tooltip" class="glass">
  <div class="tt-title" id="ttTitle"></div>
  <div class="tt-meta" id="ttMeta"></div>
  <div class="tt-desc" id="ttDesc"></div>
</div>

<!-- Detail Drawer -->
<aside id="drawer" class="glass" aria-label="Detalle de la estrella">
  <div class="dr-head">
    <div style="min-width:0">
      <div class="dr-kicker" id="drKicker"></div>
      <h2 class="dr-name" id="drName"></h2>
      <div class="dr-id" id="drId"></div>
    </div>
    <button class="dr-close" id="drClose" aria-label="Cerrar">×</button>
  </div>
  <div class="dr-body" id="drBody"></div>
</aside>

<script id="star-data" type="application/json">__STAR_DATA_JSON__</script>
<script>
(() => {
  const DATA = JSON.parse(document.getElementById('star-data').textContent);
  const WORLD = DATA.world;
  const CONSTS = DATA.constellations;
  const STARS = DATA.stars;
  const EDGES = DATA.edges;
  const BRIDGES = DATA.bridges;

  const constMap = new Map(CONSTS.map(c => [c.id, c]));
  const starMap = new Map(STARS.map(s => [s.id, s]));

  // Populate constellation select
  const constSelect = document.getElementById('constSelect');
  CONSTS.forEach(c => {
    const opt = document.createElement('option');
    opt.value = c.id;
    opt.textContent = `${c.name} (${c.count})`;
    constSelect.appendChild(opt);
  });

  // Spectral palette by regime (open_source)
  const REGIME_STYLE = {
    'true':         { core: '#ecfeff', mid: '#67e8f9', glow: 'rgba(103, 232, 249, ', label: 'Open Source' },
    'open_weights': { core: '#f5f3ff', mid: '#c4b5fd', glow: 'rgba(196, 181, 253, ', label: 'Open Weights' },
    'false':        { core: '#fffbeb', mid: '#fcd34d', glow: 'rgba(252, 211, 77, ',  label: 'Cerrado / Cloud' },
  };
  const PRICING_LABEL = {
    'free_oss': 'Gratis (OSS)',
    'free': 'Gratis',
    'freemium': 'Freemium',
    'paid_consumer': 'Pago consumidor',
    'usage_based_api': 'API por uso',
  };
  const ENTITY_LABEL = {
    'model': 'Modelo', 'repo': 'Repositorio', 'saas': 'SaaS', 'app': 'App',
    'api': 'API', 'framework': 'Framework', 'dataset': 'Dataset', 'extension': 'Extensión', 'cli': 'CLI',
  };
  const MONTHS_ES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];

  const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // State
  const state = {
    regime: 'all',
    constFilter: 'all',
    freeOnly: false,
    localOnly: false,
    timelineMonth: 12.0,
    playing: false,
    speed: 1,
    hoveredStar: null,
    hoveredConst: null,
    selectedStar: null,
    traceConstId: null,
    traceProgress: 0,
    flares: [], // {x, y, color, bornAt, maxR}
    comets: [],
  };

  // Precompute adjacency for selected star pulse waves
  const adjEdges = new Map();
  EDGES.forEach(e => {
    if (!adjEdges.has(e.a)) adjEdges.set(e.a, []);
    if (!adjEdges.has(e.b)) adjEdges.set(e.b, []);
    adjEdges.get(e.a).push({ other: e.b, color: e.color, type: 'mst' });
    adjEdges.get(e.b).push({ other: e.a, color: e.color, type: 'mst' });
  });
  BRIDGES.forEach(b => {
    const col = b.kind === 'dual_regime' ? '#fbbf24' : 'rgba(226,232,240,0.85)';
    if (!adjEdges.has(b.a)) adjEdges.set(b.a, []);
    if (!adjEdges.has(b.b)) adjEdges.set(b.b, []);
    adjEdges.get(b.a).push({ other: b.b, color: col, type: 'bridge', kind: b.kind });
    adjEdges.get(b.b).push({ other: b.a, color: col, type: 'bridge', kind: b.kind });
  });

  // Twinkle seeds
  STARS.forEach((s, i) => {
    s.twPhase = (i * 1.6180339 * Math.PI * 2) % (Math.PI * 2);
    s.twSpeed = 0.65 + (i % 13) * 0.14;
    s.prevVisible = true;
  });

  // Multi-layer parallax background starfield (deterministic PRNG)
  function mulberry32(a) {
    return () => {
      let t = a += 0x6D2B79F5;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const rand = mulberry32(2026);
  const bgLayers = [
    { depth: 0.08, stars: [] },
    { depth: 0.20, stars: [] },
    { depth: 0.36, stars: [] },
  ];
  const bgPalette = ['#e2e8f0', '#bae6fd', '#fde68a', '#ddd6fe', '#fecdd3', '#f8fafc'];
  bgLayers.forEach((layer, li) => {
    const cnt = li === 0 ? 520 : (li === 1 ? 360 : 180);
    for (let i = 0; i < cnt; i++) {
      layer.stars.push({
        x: rand(),
        y: rand(),
        r: (li === 0 ? 0.55 : li === 1 ? 0.85 : 1.25) + rand() * 0.9,
        a: 0.22 + rand() * (li === 2 ? 0.55 : 0.42),
        c: bgPalette[Math.floor(rand() * bgPalette.length)],
        ph: rand() * Math.PI * 2,
        sp: 0.4 + rand() * 1.2,
      });
    }
  });

  // Canvas setup
  const canvas = document.getElementById('sky');
  const ctx = canvas.getContext('2d');
  let vw = window.innerWidth;
  let vh = window.innerHeight;
  let dpr = Math.min(window.devicePixelRatio || 1, 2);

  // Camera
  const cam = {
    x: WORLD.w / 2,
    y: WORLD.h / 2,
    scale: 0.5,
    target: null, // { sx, sy, sScale, tx, ty, tScale, start, dur }
  };

  function fitScale() {
    const padX = vw < 700 ? 0.96 : 0.91;
    const padY = vw < 700 ? 0.78 : 0.84;
    return Math.min((vw * padX) / (WORLD.w * 0.90), (vh * padY) / (WORLD.h * 0.90));
  }

  function resize() {
    vw = window.innerWidth;
    vh = window.innerHeight;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, Math.ceil(vw * dpr));
    canvas.height = Math.max(1, Math.ceil(vh * dpr));
    canvas.style.width = vw + 'px';
    canvas.style.height = vh + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resize();
  cam.scale = Math.max(0.24, Math.min(1.6, fitScale()));
  window.addEventListener('resize', resize);

  function worldToScreen(wx, wy) {
    return {
      x: (wx - cam.x) * cam.scale + vw / 2,
      y: (wy - cam.y) * cam.scale + vh / 2,
    };
  }
  function screenToWorld(sx, sy) {
    return {
      x: (sx - vw / 2) / cam.scale + cam.x,
      y: (sy - vh / 2) / cam.scale + cam.y,
    };
  }

  function flyTo(tx, ty, tScale, dur = 820) {
    if (reducedMotion) {
      cam.x = tx; cam.y = ty; cam.scale = tScale; cam.target = null;
      return;
    }
    cam.target = {
      sx: cam.x, sy: cam.y, sScale: cam.scale,
      tx, ty, tScale: Math.max(0.22, Math.min(3.4, tScale)),
      start: performance.now(), dur,
    };
  }
  function resetView() {
    flyTo(WORLD.w / 2, WORLD.h / 2, fitScale(), 700);
  }

  // Filtering helpers
  function matchesFilter(s) {
    if (state.constFilter !== 'all' && s.category !== state.constFilter) return false;
    if (state.regime !== 'all' && s.open_source !== state.regime) return false;
    if (state.freeOnly && !['free_oss', 'free', 'freemium'].includes(s.pricing_model)) return false;
    if (state.localOnly && !s.deployment.includes('local') && !s.deployment.includes('self_hosted')) return false;
    return true;
  }
  function isTimeVisible(s) {
    return state.timelineMonth >= 11.99 || s.timeline_month <= state.timelineMonth;
  }

  function updateStatsText() {
    let vis = 0;
    STARS.forEach(s => { if (matchesFilter(s) && isTimeVisible(s)) vis++; });
    const el = document.getElementById('statsText');
    if (vis === STARS.length) {
      el.textContent = `${STARS.length} estrellas · ${CONSTS.length} constelaciones`;
    } else {
      el.textContent = `${vis} de ${STARS.length} visibles · ${CONSTS.length} constelaciones`;
    }
  }
  updateStatsText();

  // Shooting stars / comets
  let nextCometAt = performance.now() + 2600;
  function spawnComet(now) {
    if (reducedMotion) return;
    const angle = (0.35 + Math.random() * 0.45) * (Math.random() < 0.5 ? 1 : -1);
    const dirX = Math.cos(angle);
    const dirY = Math.abs(Math.sin(angle)) * 0.75 + 0.25;
    const startX = Math.random() * vw;
    const startY = Math.random() * vh * 0.45;
    state.comets.push({
      x: startX, y: startY,
      vx: dirX * (380 + Math.random() * 260),
      vy: dirY * (320 + Math.random() * 220),
      len: 90 + Math.random() * 110,
      born: now,
      life: 650 + Math.random() * 550,
    });
    nextCometAt = now + 4800 + Math.random() * 6800;
  }

  // Format helpers
  function fmtStars(n) {
    if (n === null || n === undefined) return '—';
    if (n >= 1000) return (n / 1000).toFixed(n >= 10000 ? 0 : 1) + 'k★';
    return n + '★';
  }
  function fmtYtLabel(url, date) {
    const m = url.match(/[?&]t=(\d+)/);
    if (!m) return date;
    const sec = parseInt(m[1], 10);
    const mm = Math.floor(sec / 60);
    const ss = String(sec % 60).padStart(2, '0');
    return `${date} · ${mm}:${ss}`;
  }
  function escHtml(s) {
    return String(s || '').replace(/[&<>"']/g, ch => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[ch]));
  }

  // Tooltip & Drawer
  const tooltip = document.getElementById('tooltip');
  const drawer = document.getElementById('drawer');

  function updateTooltip(s, sx, sy) {
    if (!s) {
      tooltip.classList.remove('show');
      return;
    }
    const c = constMap.get(s.category);
    const rs = REGIME_STYLE[s.open_source] || REGIME_STYLE['false'];
    document.getElementById('ttTitle').textContent = s.name;
    document.getElementById('ttMeta').innerHTML = `
      <span class="tt-badge" style="color:${rs.mid};border-color:${rs.mid}55">${rs.label}</span>
      <span>${escHtml(c ? c.name : s.category)}</span>
      ${s.github_stars ? `<span>${fmtStars(s.github_stars)}</span>` : ''}
      <span>Idx ${Math.round(s.score)}</span>
    `;
    document.getElementById('ttDesc').textContent = s.short_description;
    const clampedX = Math.max(150, Math.min(vw - 150, sx));
    const clampedY = sy < 130 ? sy + 145 : sy;
    tooltip.style.left = clampedX + 'px';
    tooltip.style.top = clampedY + 'px';
    tooltip.classList.add('show');
  }

  function selectStar(s, shouldFly = true) {
    state.selectedStar = s;
    if (!s) {
      drawer.classList.remove('open');
      document.body.classList.remove('drawer-open');
      return;
    }
    const c = constMap.get(s.category);
    const rs = REGIME_STYLE[s.open_source] || REGIME_STYLE['false'];
    state.traceConstId = s.category;
    state.traceProgress = 0;

    if (shouldFly) {
      const targetScale = Math.max(cam.scale, vw < 780 ? 1.15 : 1.25);
      // Offset camera slightly right on desktop so star isn't hidden under the slide-over drawer
      const offsetX = vw >= 780 ? 140 / targetScale : 0;
      const offsetY = vw < 780 ? 140 / targetScale : 0;
      flyTo(s.x + offsetX, s.y + offsetY, targetScale, 780);
    }
    // Spawn subtle selection pulse flare
    state.flares.push({ x: s.x, y: s.y, color: rs.mid, bornAt: performance.now(), maxR: s.r * 5.2 + 26 });

    // Populate Drawer
    const kicker = document.getElementById('drKicker');
    kicker.style.color = c ? c.color : '#38bdf8';
    kicker.innerHTML = `<span class="s-dot" style="background:${c ? c.color : '#38bdf8'};box-shadow:0 0 8px ${c ? c.color : '#38bdf8'}"></span>${escHtml(c ? c.name : s.category)}`;
    document.getElementById('drName').textContent = s.name;
    document.getElementById('drId').textContent = `id: ${s.id}`;

    const sibling = s.sibling_id ? starMap.get(s.sibling_id) : null;
    const rankPct = Math.max(4, Math.min(100, s.score));

    const linksHtml = [];
    if (s.primary_url) {
      linksHtml.push(`<a class="dr-link" href="${escHtml(s.primary_url)}" target="_blank" rel="noopener noreferrer">Sitio / Fuente oficial ↗</a>`);
    }
    if (s.repo_or_weights_url) {
      const isHf = s.repo_or_weights_url.includes('huggingface.co');
      linksHtml.push(`<a class="dr-link secondary" href="${escHtml(s.repo_or_weights_url)}" target="_blank" rel="noopener noreferrer">${isHf ? 'Pesos Hugging Face' : 'Repositorio'} ↗</a>`);
    }
    if (sibling) {
      const sibLabel = sibling.open_source === 'false' ? 'Ver versión cerrada / cloud' : 'Ver versión open-weights / local';
      linksHtml.push(`<button class="dr-link sibling" id="jumpSiblingBtn">⇄ ${sibLabel}: ${escHtml(sibling.name)}</button>`);
    }

    const videosHtml = (s.source_videos || []).map(v =>
      `<a class="dr-vid-btn" href="${escHtml(v.url)}" target="_blank" rel="noopener noreferrer">▶ ${escHtml(fmtYtLabel(v.url, v.date))}</a>`
    ).join('');

    const tagsHtml = (s.tags || []).map(t => `<span class="dr-tag">#${escHtml(t)}</span>`).join('');

    document.getElementById('drBody').innerHTML = `
      <div class="dr-badges">
        <span class="dr-badge" style="color:${rs.mid};border-color:${rs.mid}66">${rs.label}</span>
        <span class="dr-badge">${escHtml(PRICING_LABEL[s.pricing_model] || s.pricing_model)}</span>
        <span class="dr-badge">${escHtml(ENTITY_LABEL[s.entity_type] || s.entity_type)}</span>
      </div>
      <p class="dr-desc">${escHtml(s.short_description)}</p>
      <div class="dr-meter">
        <div class="dr-meter-top">
          <span>Índice de importancia</span>
          <strong>${s.score.toFixed(1)} / 100${s.github_stars ? ` · ${s.github_stars.toLocaleString('es')} ★` : ''}</strong>
        </div>
        <div class="dr-bar-bg">
          <div class="dr-bar-fill" style="width:${rankPct}%;background:linear-gradient(90deg, ${c ? c.color : '#38bdf8'}, ${rs.mid})"></div>
        </div>
      </div>
      <div class="dr-actions">${linksHtml.join('')}</div>
      <div class="dr-grid">
        <div class="dr-kv"><div class="dr-k">Lanzamiento</div><div class="dr-v">${escHtml(s.release_date)}</div></div>
        <div class="dr-kv"><div class="dr-k">Licencia</div><div class="dr-v">${escHtml(s.license)}</div></div>
        <div class="dr-kv"><div class="dr-k">Despliegue</div><div class="dr-v">${escHtml(s.deployment.join(', '))}</div></div>
        <div class="dr-kv"><div class="dr-k">Hardware</div><div class="dr-v">${escHtml(s.hardware_requirements)}</div></div>
        <div class="dr-kv full"><div class="dr-k">Costos / Planes</div><div class="dr-v">${escHtml(s.cost_details)}</div></div>
      </div>
      ${s.version_history_notes ? `<div><div class="dr-section-title">Historial y notas</div><div class="dr-notes">${escHtml(s.version_history_notes)}</div></div>` : ''}
      ${videosHtml ? `<div><div class="dr-section-title">Menciones en AI Search (${s.source_videos.length})</div><div class="dr-videos">${videosHtml}</div></div>` : ''}
      ${tagsHtml ? `<div><div class="dr-section-title">Etiquetas</div><div class="dr-tags">${tagsHtml}</div></div>` : ''}
      <div style="font-size:10.5px;color:#64748b;margin-top:2px;">Verificado el ${escHtml(s.last_verified)}</div>
    `;
    const jumpBtn = document.getElementById('jumpSiblingBtn');
    if (jumpBtn && sibling) {
      jumpBtn.addEventListener('click', () => selectStar(sibling, true));
    }
    drawer.classList.add('open');
    document.body.classList.add('drawer-open');
  }

  document.getElementById('drClose').addEventListener('click', () => selectStar(null, false));

  // Search autocomplete
  const searchInput = document.getElementById('searchInput');
  const searchResults = document.getElementById('searchResults');
  let searchMatches = [];
  let searchActiveIdx = 0;

  function renderSearch(q) {
    const query = q.trim().toLowerCase();
    if (!query) {
      searchResults.classList.remove('open');
      searchMatches = [];
      return;
    }
    searchMatches = STARS.filter(s => {
      const c = constMap.get(s.category);
      const hay = `${s.name} ${s.id} ${c ? c.name : ''} ${s.tags.join(' ')} ${s.short_description}`.toLowerCase();
      return hay.includes(query);
    }).sort((a, b) => {
      const aStarts = a.name.toLowerCase().startsWith(query) ? 1 : 0;
      const bStarts = b.name.toLowerCase().startsWith(query) ? 1 : 0;
      if (aStarts !== bStarts) return bStarts - aStarts;
      return b.score - a.score;
    }).slice(0, 9);
    searchActiveIdx = 0;
    if (!searchMatches.length) {
      searchResults.innerHTML = `<div class="search-item" style="color:#94a3b8;cursor:default;">Sin coincidencias</div>`;
    } else {
      searchResults.innerHTML = searchMatches.map((s, i) => {
        const rs = REGIME_STYLE[s.open_source] || REGIME_STYLE['false'];
        const c = constMap.get(s.category);
        return `<div class="search-item ${i === 0 ? 'active' : ''}" data-id="${escHtml(s.id)}">
          <div class="search-item-main">
            <span class="s-dot" style="background:${rs.mid};box-shadow:0 0 6px ${rs.mid}"></span>
            <span class="s-name">${escHtml(s.name)}</span>
          </div>
          <span class="s-cat">${escHtml(c ? c.name : '')}</span>
        </div>`;
      }).join('');
      searchResults.querySelectorAll('.search-item[data-id]').forEach(el => {
        el.addEventListener('click', () => {
          const st = starMap.get(el.dataset.id);
          if (st) {
            if (state.timelineMonth < st.timeline_month) {
              state.timelineMonth = Math.min(12, st.timeline_month + 0.05);
              timelineEl.value = state.timelineMonth;
              updateTimelineLabel();
            }
            selectStar(st, true);
          }
          searchResults.classList.remove('open');
          searchInput.blur();
        });
      });
    }
    searchResults.classList.add('open');
  }
  searchInput.addEventListener('input', e => renderSearch(e.target.value));
  searchInput.addEventListener('focus', e => { if (e.target.value.trim()) renderSearch(e.target.value); });
  searchInput.addEventListener('keydown', e => {
    if (!searchMatches.length) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      searchActiveIdx = (searchActiveIdx + 1) % searchMatches.length;
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      searchActiveIdx = (searchActiveIdx - 1 + searchMatches.length) % searchMatches.length;
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const st = searchMatches[searchActiveIdx];
      if (st) selectStar(st, true);
      searchResults.classList.remove('open');
      searchInput.blur();
      return;
    } else {
      return;
    }
    searchResults.querySelectorAll('.search-item').forEach((el, i) => el.classList.toggle('active', i === searchActiveIdx));
  });
  document.addEventListener('click', e => {
    if (!e.target.closest('.search-wrap')) searchResults.classList.remove('open');
  });

  // Filters
  constSelect.addEventListener('change', e => {
    state.constFilter = e.target.value;
    updateStatsText();
    if (state.constFilter !== 'all') {
      const c = constMap.get(state.constFilter);
      if (c) {
        state.traceConstId = c.id;
        state.traceProgress = 0;
        const z = Math.min(1.5, Math.min(vw * 0.72 / (c.rx * 2.3), vh * 0.72 / (c.ry * 2.3)));
        flyTo(c.cx, c.cy, Math.max(0.62, z), 780);
      }
    } else {
      resetView();
    }
  });

  document.querySelectorAll('[data-regime]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.regime = btn.dataset.regime;
      document.querySelectorAll('[data-regime]').forEach(b => {
        b.classList.remove('active', 'active-gold', 'active-violet');
      });
      if (state.regime === 'false') btn.classList.add('active-gold');
      else if (state.regime === 'open_weights') btn.classList.add('active-violet');
      else btn.classList.add('active');
      updateStatsText();
    });
  });

  document.getElementById('btnFree').addEventListener('click', e => {
    state.freeOnly = !state.freeOnly;
    e.currentTarget.classList.toggle('active', state.freeOnly);
    updateStatsText();
  });
  document.getElementById('btnLocal').addEventListener('click', e => {
    state.localOnly = !state.localOnly;
    e.currentTarget.classList.toggle('active', state.localOnly);
    updateStatsText();
  });
  document.getElementById('mobileFilterToggle').addEventListener('click', () => {
    document.getElementById('filtersBar').classList.toggle('open');
  });

  // Timeline
  const timelineEl = document.getElementById('timeline');
  const tlCurEl = document.getElementById('tlCur');
  const playBtn = document.getElementById('playBtn');
  const speedBtn = document.getElementById('speedBtn');

  function updateTimelineLabel() {
    if (state.timelineMonth >= 11.95) {
      tlCurEl.textContent = 'Todo 2026';
    } else {
      const mIdx = Math.min(11, Math.floor(state.timelineMonth));
      const day = Math.min(31, Math.max(1, Math.floor((state.timelineMonth - mIdx) * 30) + 1));
      tlCurEl.textContent = `${day} ${MONTHS_ES[mIdx]} 2026`;
    }
  }
  timelineEl.addEventListener('input', e => {
    state.timelineMonth = parseFloat(e.target.value);
    state.playing = false;
    playBtn.textContent = '▶';
    updateTimelineLabel();
    updateStatsText();
  });
  playBtn.addEventListener('click', () => {
    if (!state.playing) {
      if (state.timelineMonth >= 11.95) {
        state.timelineMonth = 0.0;
        STARS.forEach(s => { s.prevVisible = s.timeline_month <= 0.0; });
      }
      state.playing = true;
      playBtn.textContent = '⏸';
    } else {
      state.playing = false;
      playBtn.textContent = '▶';
    }
  });
  speedBtn.addEventListener('click', () => {
    state.speed = state.speed === 1 ? 2 : (state.speed === 2 ? 0.5 : 1);
    speedBtn.textContent = `${state.speed}×`;
  });

  // Zoom controls
  document.getElementById('zoomIn').addEventListener('click', () => flyTo(cam.x, cam.y, cam.scale * 1.38, 280));
  document.getElementById('zoomOut').addEventListener('click', () => flyTo(cam.x, cam.y, cam.scale / 1.38, 280));
  document.getElementById('zoomReset').addEventListener('click', resetView);

  // Keyboard shortcuts
  window.addEventListener('keydown', e => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') {
      if (e.key === 'Escape') { e.target.blur(); searchResults.classList.remove('open'); }
      return;
    }
    if (e.key === '/') { e.preventDefault(); searchInput.focus(); }
    else if (e.key === 'Escape') { selectStar(null, false); }
    else if (e.key === 'r' || e.key === 'R' || e.key === '0') { resetView(); }
    else if (e.key === ' ') { e.preventDefault(); playBtn.click(); }
  });

  // Pointer & Wheel Pan/Zoom + Hit Testing
  let isDragging = false;
  let dragMoved = false;
  let lastPx = 0, lastPy = 0;
  let activePointers = new Map();
  let lastPinchDist = null;

  function hitTestStar(sx, sy) {
    let best = null;
    let bestScore = Infinity;
    for (let i = 0; i < STARS.length; i++) {
      const s = STARS[i];
      if (!isTimeVisible(s)) continue;
      const p = worldToScreen(s.x, s.y);
      const visR = Math.max(8, s.r * Math.min(1.5, Math.max(0.75, cam.scale * 1.15)) + 4);
      const d = Math.hypot(sx - p.x, sy - p.y);
      if (d <= visR && d < bestScore) {
        bestScore = d;
        best = s;
      }
    }
    return best;
  }

  function hitTestConstLabel(sx, sy) {
    const w = screenToWorld(sx, sy);
    for (const c of CONSTS) {
      const dist = Math.hypot(w.x - c.cx, w.y - c.label_y);
      if (dist < 110 / Math.max(0.45, cam.scale * 1.1)) return c;
    }
    return null;
  }

  canvas.addEventListener('pointerdown', e => {
    canvas.setPointerCapture(e.pointerId);
    activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (activePointers.size === 1) {
      isDragging = true;
      dragMoved = false;
      lastPx = e.clientX;
      lastPy = e.clientY;
      cam.target = null;
      canvas.classList.add('dragging');
    } else if (activePointers.size === 2) {
      const pts = Array.from(activePointers.values());
      lastPinchDist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
    }
  });

  canvas.addEventListener('pointermove', e => {
    if (activePointers.has(e.pointerId)) {
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    }
    if (activePointers.size === 2) {
      const pts = Array.from(activePointers.values());
      const dist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
      if (lastPinchDist) {
        const factor = dist / lastPinchDist;
        cam.scale = Math.max(0.20, Math.min(3.6, cam.scale * factor));
      }
      lastPinchDist = dist;
      dragMoved = true;
      return;
    }
    if (isDragging) {
      const dx = e.clientX - lastPx;
      const dy = e.clientY - lastPy;
      if (Math.abs(dx) + Math.abs(dy) > 3) dragMoved = true;
      cam.x -= dx / cam.scale;
      cam.y -= dy / cam.scale;
      lastPx = e.clientX;
      lastPy = e.clientY;
      updateTooltip(null);
      return;
    }
    const hit = hitTestStar(e.clientX, e.clientY);
    if (hit !== state.hoveredStar) {
      state.hoveredStar = hit;
      if (hit) {
        state.hoveredConst = hit.category;
        if (state.traceConstId !== hit.category) {
          state.traceConstId = hit.category;
          state.traceProgress = 0;
        }
      } else {
        const cHit = hitTestConstLabel(e.clientX, e.clientY);
        state.hoveredConst = cHit ? cHit.id : null;
        if (cHit && state.traceConstId !== cHit.id) {
          state.traceConstId = cHit.id;
          state.traceProgress = 0;
        }
      }
    }
    canvas.classList.toggle('pointer', Boolean(state.hoveredStar || state.hoveredConst));
    if (state.hoveredStar) {
      const sp = worldToScreen(state.hoveredStar.x, state.hoveredStar.y);
      updateTooltip(state.hoveredStar, sp.x, sp.y);
    } else {
      updateTooltip(null);
    }
  });

  function endPointer(e) {
    activePointers.delete(e.pointerId);
    if (activePointers.size < 2) lastPinchDist = null;
    if (activePointers.size === 0) {
      isDragging = false;
      canvas.classList.remove('dragging');
      if (!dragMoved && e.type === 'pointerup') {
        const hit = hitTestStar(e.clientX, e.clientY);
        if (hit) {
          selectStar(hit, true);
        } else {
          const cHit = hitTestConstLabel(e.clientX, e.clientY);
          if (cHit) {
            const z = Math.min(1.5, Math.min(vw * 0.72 / (cHit.rx * 2.3), vh * 0.72 / (cHit.ry * 2.3)));
            flyTo(cHit.cx, cHit.cy, Math.max(0.62, z), 760);
            state.traceConstId = cHit.id;
            state.traceProgress = 0;
          } else if (state.selectedStar) {
            selectStar(null, false);
          }
        }
      }
    }
  }
  canvas.addEventListener('pointerup', endPointer);
  canvas.addEventListener('pointercancel', endPointer);
  canvas.addEventListener('pointerleave', () => {
    state.hoveredStar = null;
    state.hoveredConst = null;
    updateTooltip(null);
  });

  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    cam.target = null;
    const before = screenToWorld(e.clientX, e.clientY);
    const factor = Math.exp(-e.deltaY * 0.00145);
    cam.scale = Math.max(0.20, Math.min(3.6, cam.scale * factor));
    const after = screenToWorld(e.clientX, e.clientY);
    cam.x += before.x - after.x;
    cam.y += before.y - after.y;
  }, { passive: false });

  // Easing
  function easeInOutCubic(t) {
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  }

  // Main render loop
  let lastTs = performance.now();
  function render(now) {
    const dt = Math.min(0.05, (now - lastTs) / 1000);
    lastTs = now;
    const tSec = now / 1000;

    // Camera fly-to animation
    if (cam.target) {
      const p = Math.min(1, (now - cam.target.start) / cam.target.dur);
      const e = easeInOutCubic(p);
      cam.x = cam.target.sx + (cam.target.tx - cam.target.sx) * e;
      cam.y = cam.target.sy + (cam.target.ty - cam.target.sy) * e;
      cam.scale = cam.target.sScale * Math.pow(cam.target.tScale / cam.target.sScale, e);
      if (p >= 1) cam.target = null;
    }

    // Timeline playback
    if (state.playing) {
      state.timelineMonth += dt * 1.15 * state.speed;
      if (state.timelineMonth >= 12.0) {
        state.timelineMonth = 12.0;
        state.playing = false;
        playBtn.textContent = '▶';
      }
      timelineEl.value = state.timelineMonth;
      updateTimelineLabel();
      updateStatsText();
    }

    // Detect newly ignited stars for birth-flare bursts
    STARS.forEach(s => {
      const vis = isTimeVisible(s);
      if (vis && !s.prevVisible && !reducedMotion) {
        const rs = REGIME_STYLE[s.open_source] || REGIME_STYLE['false'];
        state.flares.push({ x: s.x, y: s.y, color: rs.mid, bornAt: now, maxR: s.r * 5.0 + 20 });
      }
      s.prevVisible = vis;
    });

    // Advance constellation line trace sweep
    if (state.traceConstId && state.traceProgress < 1) {
      state.traceProgress = Math.min(1, state.traceProgress + dt * (reducedMotion ? 10 : 1.75));
    }

    // Comets
    if (!reducedMotion && now >= nextCometAt) spawnComet(now);

    // 0. Guard against live viewport/DPR changes (e.g., dragging window between monitors or zoom)
    const curDpr = Math.min(window.devicePixelRatio || 1, 2);
    if (window.innerWidth !== vw || window.innerHeight !== vh || curDpr !== dpr) {
      resize();
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    ctx.clearRect(-2, -2, vw + 4, vh + 4);

    // 1. Deep cosmic background gradient
    const bgGrad = ctx.createRadialGradient(vw * 0.48, vh * 0.42, 40, vw * 0.5, vh * 0.5, Math.max(vw, vh) * 0.85);
    bgGrad.addColorStop(0, '#0a1228');
    bgGrad.addColorStop(0.55, '#050918');
    bgGrad.addColorStop(1, '#02040b');
    ctx.fillStyle = bgGrad;
    ctx.fillRect(-1, -1, vw + 2, vh + 2);

    // Subtle diagonal Milky Way cosmic band with slight parallax
    ctx.save();
    const mwShiftX = -(cam.x - WORLD.w / 2) * 0.04;
    const mwShiftY = -(cam.y - WORLD.h / 2) * 0.04;
    ctx.translate(vw * 0.5 + mwShiftX, vh * 0.5 + mwShiftY);
    ctx.rotate(-0.34);
    const mwGrad = ctx.createLinearGradient(0, -vh * 0.45, 0, vh * 0.45);
    mwGrad.addColorStop(0, 'rgba(56,189,248,0)');
    mwGrad.addColorStop(0.38, 'rgba(79,70,229,0.055)');
    mwGrad.addColorStop(0.50, 'rgba(148,163,255,0.075)');
    mwGrad.addColorStop(0.62, 'rgba(56,189,248,0.045)');
    mwGrad.addColorStop(1, 'rgba(56,189,248,0)');
    ctx.fillStyle = mwGrad;
    ctx.fillRect(-vw * 1.1, -vh * 0.45, vw * 2.2, vh * 0.9);
    ctx.restore();

    // 2. Multi-layer parallax background dust starfield
    bgLayers.forEach(layer => {
      const ox = (-(cam.x - WORLD.w / 2) * layer.depth) % vw;
      const oy = (-(cam.y - WORLD.h / 2) * layer.depth) % vh;
      for (let i = 0; i < layer.stars.length; i++) {
        const bs = layer.stars[i];
        let x = (bs.x * vw + ox) % vw;
        let y = (bs.y * vh + oy) % vh;
        if (x < 0) x += vw;
        if (y < 0) y += vh;
        const tw = reducedMotion ? 1 : (0.78 + 0.22 * Math.sin(tSec * bs.sp + bs.ph));
        ctx.globalAlpha = bs.a * tw;
        ctx.fillStyle = bs.c;
        ctx.beginPath();
        ctx.arc(x, y, bs.r, 0, Math.PI * 2);
        ctx.fill();
      }
    });
    ctx.globalAlpha = 1;

    // 3. Subtle celestial observatory graticule around galactic core
    const centerS = worldToScreen(WORLD.w / 2, WORLD.h / 2);
    ctx.save();
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.048)';
    ctx.lineWidth = 1;
    [480, 960, 1460].forEach(rad => {
      ctx.beginPath();
      ctx.arc(centerS.x, centerS.y, rad * cam.scale, 0, Math.PI * 2);
      ctx.stroke();
    });
    ctx.restore();

    // 4. Constellation volumetric nebulae
    const focusConst = state.hoveredConst || (state.selectedStar ? state.selectedStar.category : (state.constFilter !== 'all' ? state.constFilter : null));
    CONSTS.forEach(c => {
      const cp = worldToScreen(c.cx, c.cy);
      const rad = Math.max(c.rx, c.ry) * 1.48 * cam.scale;
      if (cp.x + rad < 0 || cp.x - rad > vw || cp.y + rad < 0 || cp.y - rad > vh) return;
      const isFocus = focusConst === c.id;
      const dim = focusConst && !isFocus ? 0.42 : 1.0;
      const grad = ctx.createRadialGradient(cp.x, cp.y, rad * 0.06, cp.x, cp.y, rad);
      grad.addColorStop(0, c.color + (isFocus ? '30' : '1d'));
      grad.addColorStop(0.5, c.color + (isFocus ? '14' : '0c'));
      grad.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.globalAlpha = dim;
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(cp.x, cp.y, rad, 0, Math.PI * 2);
      ctx.fill();
    });
    ctx.globalAlpha = 1;

    // 5. Cross-constellation bridges (dual-regime + major ecosystems)
    const selId = state.selectedStar ? state.selectedStar.id : null;
    BRIDGES.forEach(b => {
      const sa = starMap.get(b.a);
      const sb = starMap.get(b.b);
      if (!sa || !sb || !isTimeVisible(sa) || !isTimeVisible(sb)) return;
      const pa = worldToScreen(sa.x, sa.y);
      const pb = worldToScreen(sb.x, sb.y);
      const isDual = b.kind === 'dual_regime';
      const touchesSel = selId && (b.a === selId || b.b === selId);
      const mx = (pa.x + pb.x) / 2;
      const my = (pa.y + pb.y) / 2 - (isDual ? 55 * cam.scale : 24 * cam.scale);

      ctx.save();
      ctx.setLineDash(isDual ? [6, 5] : [3, 6]);
      if (isDual) {
        ctx.strokeStyle = touchesSel ? 'rgba(251,191,36,0.9)' : 'rgba(251,191,36,0.38)';
        ctx.lineWidth = touchesSel ? 2.1 : 1.35;
      } else {
        ctx.strokeStyle = touchesSel ? 'rgba(186,230,253,0.68)' : 'rgba(148,163,184,0.12)';
        ctx.lineWidth = touchesSel ? 1.5 : 0.85;
      }
      ctx.beginPath();
      ctx.moveTo(pa.x, pa.y);
      ctx.quadraticCurveTo(mx, my, pb.x, pb.y);
      ctx.stroke();

      // Animated pulsing signal wave traveling along active bridge
      if (!reducedMotion && (isDual || touchesSel)) {
        const u = ((tSec * (isDual ? 0.35 : 0.6)) % 1);
        const qx = (1 - u) * (1 - u) * pa.x + 2 * (1 - u) * u * mx + u * u * pb.x;
        const qy = (1 - u) * (1 - u) * pa.y + 2 * (1 - u) * u * my + u * u * pb.y;
        ctx.setLineDash([]);
        ctx.fillStyle = isDual ? '#fde68a' : '#bae6fd';
        ctx.shadowColor = isDual ? '#fbbf24' : '#38bdf8';
        ctx.shadowBlur = 10;
        ctx.beginPath();
        ctx.arc(qx, qy, isDual ? 3.0 : 2.3, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    });

    // 6. Constellation MST skeleton lines (with animated trace sweep on hover/select)
    EDGES.forEach(e => {
      const sa = starMap.get(e.a);
      const sb = starMap.get(e.b);
      if (!sa || !sb || !isTimeVisible(sa) || !isTimeVisible(sb)) return;
      const pa = worldToScreen(sa.x, sa.y);
      const pb = worldToScreen(sb.x, sb.y);
      const isActiveConst = focusConst === e.cat;
      const touchesSel = selId && (e.a === selId || e.b === selId);
      const filterDim = !(matchesFilter(sa) && matchesFilter(sb));

      let alpha = 0.22;
      if (filterDim) alpha = 0.06;
      else if (touchesSel) alpha = 0.92;
      else if (isActiveConst) alpha = 0.56;
      else if (focusConst) alpha = 0.08;

      ctx.save();
      ctx.strokeStyle = e.color;
      ctx.globalAlpha = alpha;
      ctx.lineWidth = touchesSel ? 1.85 : (isActiveConst ? 1.25 : 0.85);
      ctx.beginPath();
      if (isActiveConst && state.traceConstId === e.cat && state.traceProgress < 1) {
        const tx = pa.x + (pb.x - pa.x) * state.traceProgress;
        const ty = pa.y + (pb.y - pa.y) * state.traceProgress;
        ctx.moveTo(pa.x, pa.y);
        ctx.lineTo(tx, ty);
      } else {
        ctx.moveTo(pa.x, pa.y);
        ctx.lineTo(pb.x, pb.y);
      }
      ctx.stroke();

      // Pulse ripple on edges connected to selected star
      if (!reducedMotion && touchesSel) {
        const from = e.a === selId ? pa : pb;
        const to = e.a === selId ? pb : pa;
        const u = (tSec * 0.95) % 1;
        const wx = from.x + (to.x - from.x) * u;
        const wy = from.y + (to.y - from.y) * u;
        ctx.globalAlpha = 1 - u * 0.6;
        ctx.fillStyle = '#fff';
        ctx.shadowColor = e.color;
        ctx.shadowBlur = 10;
        ctx.beginPath();
        ctx.arc(wx, wy, 2.3, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    });

    // 7. Birth-flare & selection pulse rings
    state.flares = state.flares.filter(fl => {
      const age = (now - fl.bornAt) / 760;
      if (age >= 1) return false;
      const fp = worldToScreen(fl.x, fl.y);
      const rad = fl.maxR * (0.25 + 0.75 * easeInOutCubic(age)) * Math.max(0.6, cam.scale);
      ctx.save();
      ctx.strokeStyle = fl.color;
      ctx.globalAlpha = (1 - age) * 0.85;
      ctx.lineWidth = 2.0 * (1 - age) + 0.5;
      ctx.beginPath();
      ctx.arc(fp.x, fp.y, rad, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
      return true;
    });

    // 8. Draw Stars (crisp spectral glow + diffraction spikes + queue labels for collision-free placement)
    const sizeScale = Math.min(1.42, Math.max(0.58, Math.pow(cam.scale / 0.52, 0.42)));
    const labelCandidates = [];
    for (let i = 0; i < STARS.length; i++) {
      const s = STARS[i];
      if (!isTimeVisible(s)) continue;
      const sp = worldToScreen(s.x, s.y);
      const r = s.r * sizeScale * 0.88;
      if (sp.x + r * 5 < 0 || sp.x - r * 5 > vw || sp.y + r * 5 < 0 || sp.y - r * 5 > vh) continue;

      const rs = REGIME_STYLE[s.open_source] || REGIME_STYLE['false'];
      const match = matchesFilter(s);
      const isHov = state.hoveredStar && state.hoveredStar.id === s.id;
      const isSel = state.selectedStar && state.selectedStar.id === s.id;
      const isConstHov = focusConst === s.category;
      const tw = reducedMotion ? 1 : (0.88 + 0.12 * Math.sin(tSec * s.twSpeed + s.twPhase));

      let alpha = 1.0;
      if (!match) alpha = 0.12;
      else if (focusConst && !isConstHov && !isSel) alpha = 0.40;

      ctx.save();
      ctx.globalAlpha = alpha * tw;

      // Crisp outer bloom halo
      const haloR = r * (isHov || isSel ? 3.8 : (s.score >= 76 ? 2.9 : 2.2));
      const halo = ctx.createRadialGradient(sp.x, sp.y, r * 0.12, sp.x, sp.y, haloR);
      halo.addColorStop(0, rs.glow + (isHov || isSel ? '0.90)' : '0.62)'));
      halo.addColorStop(0.38, rs.glow + (isHov || isSel ? '0.32)' : '0.15)'));
      halo.addColorStop(1, rs.glow + '0)');
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(sp.x, sp.y, haloR, 0, Math.PI * 2);
      ctx.fill();

      // Subtle diffraction spikes for major/flagship stars
      if ((s.score >= 76 || isHov || isSel) && match) {
        const spkLen = r * (isHov || isSel ? 3.6 : 2.7);
        ctx.strokeStyle = rs.core;
        ctx.globalAlpha = alpha * (isHov || isSel ? 0.65 : 0.36) * tw;
        ctx.lineWidth = isHov || isSel ? 1.2 : 0.85;
        ctx.beginPath();
        ctx.moveTo(sp.x - spkLen, sp.y); ctx.lineTo(sp.x + spkLen, sp.y);
        ctx.moveTo(sp.x, sp.y - spkLen); ctx.lineTo(sp.x, sp.y + spkLen);
        ctx.stroke();
        ctx.globalAlpha = alpha * tw;
      }

      // Crisp bright star core
      const coreGrad = ctx.createRadialGradient(sp.x, sp.y, 0, sp.x, sp.y, r);
      coreGrad.addColorStop(0, '#ffffff');
      coreGrad.addColorStop(0.50, rs.core);
      coreGrad.addColorStop(1, rs.mid);
      ctx.fillStyle = coreGrad;
      ctx.beginPath();
      ctx.arc(sp.x, sp.y, r, 0, Math.PI * 2);
      ctx.fill();

      // Rotating selection reticle
      if (isSel) {
        ctx.globalAlpha = 0.92;
        ctx.strokeStyle = rs.mid;
        ctx.lineWidth = 1.6;
        ctx.setLineDash([5, 5]);
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, r + 9, tSec * 0.9, tSec * 0.9 + Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      ctx.restore();

      const wantsLabel = isSel || isHov ||
        (match && (
          (s.score >= 86) ||
          (cam.scale >= 0.62 && s.score >= 70) ||
          (cam.scale >= 0.95 && s.score >= 54) ||
          (cam.scale >= 1.38 && s.score >= 40) ||
          (cam.scale >= 1.85) ||
          (isConstHov && s.score >= 58)
        ));
      if (wantsLabel) {
        labelCandidates.push({ s, sp, r, isSel, isHov, isConstHov });
      }
    }

    // 9. Constellation Titles (reserved first in label collision list + dynamic filtered counts)
    const placedBoxes = [];
    const overlapsAny = (box) => {
      for (let i = 0; i < placedBoxes.length; i++) {
        const b = placedBoxes[i];
        if (!(box.x2 < b.x1 || box.x1 > b.x2 || box.y2 < b.y1 || box.y1 > b.y2)) return true;
      }
      return false;
    };
    const anyFilterActive = state.regime !== 'all' || state.constFilter !== 'all' || state.freeOnly || state.localOnly || state.timelineMonth < 11.95;

    const visByCat = new Map();
    if (anyFilterActive) {
      STARS.forEach(s => {
        if (matchesFilter(s) && isTimeVisible(s)) {
          visByCat.set(s.category, (visByCat.get(s.category) || 0) + 1);
        }
      });
    }

    CONSTS.forEach(c => {
      const lp = worldToScreen(c.cx, c.label_y);
      if (lp.x < -160 || lp.x > vw + 160 || lp.y < -80 || lp.y > vh + 80) return;
      const isFocus = focusConst === c.id;
      const visCnt = anyFilterActive ? (visByCat.get(c.id) || 0) : c.count;
      const dim = anyFilterActive && visCnt === 0 ? 0.22 : (focusConst && !isFocus ? 0.34 : 0.94);
      const tFontPx = Math.min(13.5, Math.max(11, 11.5 * Math.pow(cam.scale / 0.52, 0.22)));
      const title = c.name.toUpperCase();
      const subText = anyFilterActive ? `${visCnt}/${c.count} estrellas` : `${c.count} estrellas`;

      ctx.save();
      ctx.globalAlpha = dim;
      ctx.font = `700 ${tFontPx}px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;
      const tw = Math.max(ctx.measureText(title).width, 76);
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = 'rgba(2,6,18,0.92)';
      ctx.fillText(title, lp.x + 1, lp.y + 1);
      ctx.fillStyle = isFocus ? '#ffffff' : c.color;
      ctx.fillText(title, lp.x, lp.y);
      ctx.font = `500 10.5px ui-monospace, SFMono-Regular, monospace`;
      ctx.fillStyle = '#94a3b8';
      ctx.fillText(subText, lp.x, lp.y + 15);
      ctx.restore();

      placedBoxes.push({ x1: lp.x - tw / 2 - 6, y1: lp.y - 10, x2: lp.x + tw / 2 + 6, y2: lp.y + 24 });
    });

    // 9b. Collision-free smart star labels (highest priority first)
    labelCandidates.sort((a, b) => {
      if (a.isSel !== b.isSel) return b.isSel ? 1 : -1;
      if (a.isHov !== b.isHov) return b.isHov ? 1 : -1;
      return b.s.score - a.s.score;
    });
    labelCandidates.forEach(item => {
      const { s, sp, r, isSel, isHov, isConstHov } = item;
      const fs = Math.min(13, Math.max(10.5, 9.5 + (s.score - 50) * 0.052));
      ctx.font = `${isSel || isHov || s.score >= 84 ? 600 : 500} ${fs}px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;
      const lw = ctx.measureText(s.name).width;
      const lh = fs + 4;
      const pad = 4;
      const positions = [
        { x: sp.x, y: sp.y + r + 5, align: 'center', base: 'top', bx: sp.x - lw / 2, by: sp.y + r + 5 },
        { x: sp.x, y: sp.y - r - 6, align: 'center', base: 'bottom', bx: sp.x - lw / 2, by: sp.y - r - 6 - lh },
        { x: sp.x + r + 7, y: sp.y, align: 'left', base: 'middle', bx: sp.x + r + 7, by: sp.y - lh / 2 },
        { x: sp.x - r - 7, y: sp.y, align: 'right', base: 'middle', bx: sp.x - r - 7 - lw, by: sp.y - lh / 2 },
      ];
      let chosen = null;
      for (const pos of positions) {
        const box = { x1: pos.bx - pad, y1: pos.by - 2, x2: pos.bx + lw + pad, y2: pos.by + lh + 2 };
        if (box.x1 < 6 || box.x2 > vw - 6 || box.y1 < 54 || box.y2 > vh - 58) continue;
        if (!overlapsAny(box)) {
          chosen = { pos, box };
          break;
        }
      }
      if (!chosen && (isSel || isHov)) {
        const pos = positions[0];
        chosen = { pos, box: { x1: pos.bx - pad, y1: pos.by - 2, x2: pos.bx + lw + pad, y2: pos.by + lh + 2 } };
      }
      if (!chosen) return;
      placedBoxes.push(chosen.box);
      ctx.save();
      ctx.textAlign = chosen.pos.align;
      ctx.textBaseline = chosen.pos.base;
      ctx.globalAlpha = isSel || isHov ? 1 : (focusConst && !isConstHov ? 0.35 : 0.90);
      ctx.fillStyle = 'rgba(2,6,18,0.90)';
      ctx.fillText(s.name, chosen.pos.x + 1, chosen.pos.y + 1);
      ctx.fillStyle = isSel || isHov ? '#ffffff' : (s.score >= 84 ? '#f8fafc' : '#cbd5e1');
      ctx.fillText(s.name, chosen.pos.x, chosen.pos.y);
      ctx.restore();
    });

    // 10. Occasional Shooting Stars / Comets
    state.comets = state.comets.filter(cm => {
      const age = (now - cm.born) / cm.life;
      if (age >= 1) return false;
      const cx = cm.x + cm.vx * ((now - cm.born) / 1000);
      const cy = cm.y + cm.vy * ((now - cm.born) / 1000);
      const mag = Math.hypot(cm.vx, cm.vy);
      const tx = cx - (cm.vx / mag) * cm.len;
      const ty = cy - (cm.vy / mag) * cm.len;
      const fade = Math.sin(age * Math.PI);
      const g = ctx.createLinearGradient(cx, cy, tx, ty);
      g.addColorStop(0, `rgba(255,255,255,${fade * 0.95})`);
      g.addColorStop(0.25, `rgba(186,230,253,${fade * 0.55})`);
      g.addColorStop(1, 'rgba(56,189,248,0)');
      ctx.save();
      ctx.strokeStyle = g;
      ctx.lineWidth = 1.8;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(tx, ty);
      ctx.stroke();
      ctx.restore();
      return true;
    });

    requestAnimationFrame(render);
  }
  requestAnimationFrame(render);
})();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="Build interactive self-contained Star Map HTML.")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Output HTML path.")
    args = parser.parse_args()

    data = build_data()
    # Escape closing script tags safely
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__STAR_DATA_JSON__", data_json)
    out_path = Path(args.out)
    out_path.write_text(html, encoding="utf-8")
    print(f"Wrote {out_path} ({len(html):,} bytes): {data['total_stars']} stars, {len(data['constellations'])} constellations, {len(data['edges'])} MST edges, {len(data['bridges'])} bridges")


if __name__ == "__main__":
    main()
