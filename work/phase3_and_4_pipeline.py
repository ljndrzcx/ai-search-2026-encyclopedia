#!/usr/bin/env python3
"""Phase 3 & Phase 4 pipeline:
- Extract & classify every item across all 51 weekly roundup dossiers (chronological order)
- Log every discarded tool/project/sponsor/paper/dead-link to work/excluded.jsonl
- Write per-video checkpoints to work/extracted/<video_id>.jsonl and update work/state.json
- Deduplicate chronologically by family with explicit dual-regime splits (open/local vs closed/cloud)
- Export master CSV: ai_search_2026_encyclopedia.csv (20 exact columns, English, UTF-8 no BOM, LF)
- Write work/merge_report.json with full metrics for report.md
"""
from __future__ import annotations

import csv
import datetime
import json
import re
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
DOSSIER_DIR = WORK / "dossiers"
EXTRACTED_DIR = WORK / "extracted"
EXCLUDED_PATH = WORK / "excluded.jsonl"
STATE_PATH = WORK / "state.json"
MANIFEST_PATH = WORK / "video_manifest.json"
MERGE_REPORT_PATH = WORK / "merge_report.json"
MASTER_CSV = ROOT / "ai_search_2026_encyclopedia.csv"

TODAY = "2026-12-24"

COLUMNS = [
    "id", "name", "entity_type", "category", "tags", "short_description",
    "primary_url", "repo_or_weights_url", "pricing_model", "cost_details",
    "open_source", "license", "deployment", "hardware_requirements",
    "release_date", "github_stars", "version_history_notes",
    "source_video_dates", "source_video_urls", "last_verified",
]

# OSI-approved license SPDX identifiers (or clear substrings)
OSI_LICENSES = {
    "mit", "apache-2.0", "apache 2.0", "bsd-2-clause", "bsd-3-clause", "bsd-3-clause-clear",
    "gpl-2.0", "gpl-3.0", "lgpl-2.1", "lgpl-3.0", "agpl-3.0", "mpl-2.0", "isc",
    "cc0-1.0", "unlicense", "zlib", "epl-2.0", "0bsd", "bsl-1.0",
}

VALID_PRICING = {"free_oss", "free", "freemium", "paid_consumer", "usage_based_api"}
VALID_ENTITY = {"model", "repo", "saas", "app", "api", "framework", "dataset", "extension", "cli"}
VALID_CATS = {
    "llm", "image_gen", "video_gen", "audio_music", "voice_tts", "coding", "agents",
    "3d_world", "robotics", "search_rag", "productivity", "vision_ocr", "data_eval",
    "infra_runtime", "science_med", "security", "other",
}


def slugify(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s[:64] or "entry"


def clean_desc(text: str, fallback: str = "") -> str:
    s = (text or "").replace("\r", " ").replace("\n", " ")
    s = re.sub(r"\s+", " ", s).strip()
    # Strip trailing boilerplate / markdown artifacts / non-English noise
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"[#*_`]+", "", s).strip()
    # Strip GitHub default page meta description noise
    if re.search(r"^Contribute to [A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+ development by creating an account on GitHub", s, re.I):
        s = fallback
    # Strip non-ASCII CJK-heavy descriptions by falling back
    if s and sum(1 for c in s if ord(c) > 0x2E80) > len(s) * 0.15:
        s = fallback
    if not s:
        s = fallback
    # Remove hype adjectives
    for bad in ("revolutionary ", "groundbreaking ", "insane ", "mind-blowing ", "game-changing "):
        s = re.sub(bad, "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > 236:
        cut = s[:235].rsplit(" ", 1)[0].rstrip(" ,;:-")
        s = (cut if len(cut) > 100 else s[:235]) + "."
    return s


def norm_license(raw: str) -> tuple[str, str]:
    """Return (license_label, open_source_enum)."""
    if not raw:
        return ("unknown", "open_weights")
    r = raw.strip()
    rl = r.lower()
    if rl in ("noassertion", "other", "custom"):
        return ("Custom License", "open_weights")
    if rl in OSI_LICENSES or any(rl.startswith(x) for x in ("mit", "apache-2", "apache 2", "bsd-", "gpl-", "lgpl-", "agpl-", "mpl-2", "cc0")):
        # Canonical SPDX casing
        mapping = {
            "mit": "MIT", "apache-2.0": "Apache-2.0", "apache 2.0": "Apache-2.0",
            "bsd-3-clause": "BSD-3-Clause", "bsd-2-clause": "BSD-2-Clause",
            "gpl-3.0": "GPL-3.0", "gpl-2.0": "GPL-2.0", "lgpl-3.0": "LGPL-3.0",
            "agpl-3.0": "AGPL-3.0", "mpl-2.0": "MPL-2.0", "isc": "ISC",
            "cc0-1.0": "CC0-1.0", "unlicense": "Unlicense", "0bsd": "0BSD",
        }
        return (mapping.get(rl, r), "true")
    if "cc-by-nc" in rl:
        return (r.upper().replace("CC-BY-NC", "CC-BY-NC"), "open_weights")
    if "cc-by" in rl:
        return (r.upper(), "open_weights")
    if "non-commercial" in rl or "noncommercial" in rl or "research" in rl:
        return ("Custom Non-Commercial", "open_weights")
    if "proprietary" in rl:
        return ("Proprietary", "false")
    if "rail" in rl or "llama" in rl or "gemma" in rl or "qwen" in rl or "flux" in rl or "hunyuan" in rl:
        return (r, "open_weights")
    return (r[:48], "open_weights")


def guess_category(name: str, desc: str, url: str, hf_pipe: str = "") -> str:
    txt = f"{name} {desc} {url} {hf_pipe}".lower()
    if any(k in txt for k in ("text-to-speech", "tts", "voice clon", "speech synth", "realtime voice", "lip-sync", "lipsync", "vocoder", "transcrib", "asr", "speech-to-text", "speech recogn", "whisper", "bark", "index-tts", "fish audio", "live speech", "spoken", "voice isolat", "audio separ")):
        return "voice_tts"
    if any(k in txt for k in ("music", "song", "audio generation", "sound effect", "midi", "singing", "lyric", "daw", "stem", "acemusic", "ace-step", "yue", "stable audio", "lyria", "suno", "melody")):
        return "audio_music"
    if any(k in txt for k in ("robotics", "humanoid", "locomotion", "manipulation", "vla", "robot", "quadruped", "dexterous", "embodied", "simready", "teleop", "motion retarget")):
        return "robotics"
    if any(k in txt for k in ("3d ", "4d ", "mesh", "gaussian splat", "3dgs", "world model", "world-model", "infinite world", "interactive world", "scene reconstruction", "point cloud", "point2part", "nerf", "voxel", "rigging", "motion capture", "mocap", "human motion", "text-to-motion", "anchored motion", "body estimation", "3d avatar", "tripo", "trellis", "ultrashape", "hunyuan3d", "seed3d", "game engine", "spatial", "world gen", "camera control", "lingbot-world", "opendreamer", "game-anything", "physically grounded", "melt")):
        return "3d_world"
    if any(k in txt for k in ("video generation", "video edit", "text-to-video", "image-to-video", "t2v", "i2v", "v2v", "video upscal", "video super", "frame interpolation", "video diffusion", "avatar video", "talking head", "face swap", "faceswap", "deepfake", "relighting", "inpaint", "video model", "video synthesis", "streaming video", "long video", "wan", "ltx", "kling", "seedance", "pixverse", "mochi", "hunyuanvideo", "multi-shot", "motion transfer", "animation", "animate", "happywan")):
        return "video_gen"
    if any(k in txt for k in ("image generation", "image generator", "image edit", "text-to-image", "t2i", "i2i", "diffusion", "flux", "image upscal", "super-resolution", "style transfer", "inpainting", "controlnet", "lora", "comfyui", "z-image", "seedream", "nano banana", "qwen-image", "image model", "svg", "vector", "object remov", "photo edit", "relight", "portrait", "background remov", "consistent character", "spotedit", "proedit", "vision banana", "visionbanana", "parallax image", "anystitch")):
        return "image_gen"
    if any(k in txt for k in ("ocr", "document parsing", "vision-language", "vlm", "object detection", "segmentation", "depth estimat", "monocular depth", "image caption", "visual grounding", "tracking", "pose estimat", "gui grounding", "vision model", "sign language", "optical character", "feature extraction", "depth pro")):
        return "vision_ocr"
    if any(k in txt for k in ("protein", "dna", "rna", "genome", "molecule", "drug", "biolog", "medical", "clinical", "chem", "material", "physics", "enzyme", "radiolog", "pathology", "weather", "climate", "earth", "quantum", "science", "scientific model", "alphafold", "bio", "sante", "santé", "pulse")):
        return "science_med"
    if any(k in txt for k in ("cyber", "security", "vulnerabil", "cve", "exploit", "pentest", "red team", "malware", "forensic", "prompt injection", "safety", "guardrail", "watermark", "deepfake detect")):
        return "security"
    if any(k in txt for k in ("coding", "code generation", "code editor", "ide", "swe-", "programmer", "developer tool", "compiler", "cuda", "kernel", "debugger", "coder", "codebase", "pull request", "software engineering", "frontend", "ui generator", "design-to-code", "codex", "codesign")):
        return "coding"
    if any(k in txt for k in ("rag", "retrieval", "embedding", "vector database", "semantic search", "rerank", "memory", "knowledge graph", "web search", "deep research", "research assistant")):
        return "search_rag"
    if any(k in txt for k in ("agent", "multi-agent", "swarm", "computer use", "browser use", "gui agent", "autonomous", "mcp", "workflow", "orchestrat", "harness", "tool use", "openclaw", "cowork", "assistant", "arc-agi", "solver")):
        return "agents"
    if any(k in txt for k in ("benchmark", "evaluation", "eval ", "dataset", "corpus", "leaderboard", "synthetic data", "annotation", "judge", "reward model")):
        return "data_eval"
    if any(k in txt for k in ("inference", "quantiz", "gguf", "fp4", "fp8", "int4", "serving", "runtime", "trainer", "fine-tun", "rlhf", "grpo", "distill", "attention", "kv cache", "compiler", "optimizer", "mlx", "onnx", "vllm", "sglang", "cuda", "gpu", "ternary", "1-bit", "compression", "training library")):
        return "infra_runtime"
    if any(k in txt for k in ("text generation", "text-generation", "language model", "machine learning model", "llm", "reasoning", "moe", "mixture-of-experts", "multimodal", "foundation model", "transformer", "chatbot", "gpt", "claude", "gemini", "qwen", "deepseek", "glm", "kimi", "mimo", "grok", "mistral", "llama", "gemma", "lfm", "longcat", "nanbeige", "ling-", "hy4", "hy-mt", "simulmt", "translat", "olmicro", "sensenova", "memt", "maxwell", "limite", "mathem")):
        return "llm"
    if any(k in txt for k in ("slides", "presentation", "spreadsheet", "notes", "calendar", "email", "writing", "productivity", "design", "app builder", "no-code", "tutor", "education", "classroom")):
        return "productivity"
    return "other"


def extract_tags(name: str, desc: str, cat: str, open_source: str, deployment: str, url: str) -> str:
    tags = []
    txt = f"{name} {desc} {url}".lower()
    if open_source == "true":
        tags.append("open-source")
    elif open_source == "open_weights":
        tags.append("open-weights")
    if "local" in deployment:
        tags.append("local")
    if "api" in deployment and "api" not in tags:
        tags.append("api")
    if "comfy" in txt:
        tags.append("comfyui")
    if "realtime" in txt or "real-time" in txt:
        tags.append("realtime")
    if "multimodal" in txt or "omni" in txt:
        tags.append("multimodal")
    if "reasoning" in txt or "thinking" in txt:
        tags.append("reasoning")
    if "gguf" in txt:
        tags.append("gguf")
    if "quantiz" in txt or "4-bit" in txt or "2-bit" in txt or "ternary" in txt:
        tags.append("quantization")
    if "editing" in txt or "edit" in txt:
        tags.append("editing")
    if "streaming" in txt or "stream" in txt:
        tags.append("streaming")
    if "avatar" in txt:
        tags.append("avatar")
    if "agent" in txt:
        tags.append("agents")
    if "4k" in txt:
        tags.append("4k")
    if "long-context" in txt or "1m context" in txt:
        tags.append("long-context")
    if "coding" in txt or "code" in txt:
        tags.append("coding")
    if "moe" in txt or "mixture-of-experts" in txt:
        tags.append("moe")
    if "dataset" in txt:
        tags.append("dataset")
    if "diffusion" in txt:
        tags.append("diffusion")
    if "benchmark" in txt:
        tags.append("benchmark")
    if "video" in txt and cat != "video_gen":
        tags.append("video")
    if "audio" in txt or "sound" in txt:
        tags.append("audio")
    if "3d" in txt:
        tags.append("3d")
    if "voice" in txt or "speech" in txt:
        tags.append("speech")
    # Ensure category-specific fallback tag
    cat_tag = cat.replace("_", "-")
    if cat_tag not in tags:
        tags.append(cat_tag)
    if len(tags) < 2:
        tags.append("ai-2026")
    # Deduplicate preserving order, max 6, valid chars
    clean = []
    for t in tags:
        tc = re.sub(r"[^a-z0-9.\-+_]", "-", t.lower()).strip("-")
        if tc and tc not in clean:
            clean.append(tc)
    return "|".join(clean[:6])


def extract_hw(text: str, is_local: bool) -> str:
    if not is_local:
        return "Cloud only"
    m = re.search(r"\b(\d{1,3})\s*GB\s*(?:of\s*)?(?:VRAM|GPU\s*memory|unified memory)\b", text, re.I)
    if m:
        return f"{m.group(1)}GB VRAM"
    if re.search(r"\bcpu[- ]only\b|\bruns on cpu\b", text, re.I):
        return "CPU only"
    return "unknown"


def guess_entity_type(name: str, desc: str, url: str, gh_hit: dict | None, hf_hit: dict | None) -> str:
    txt = f"{name} {desc} {url}".lower()
    if hf_hit and hf_hit.get("kind") == "dataset":
        return "dataset"
    if "dataset" in name.lower() or "benchmark" in name.lower() and hf_hit and hf_hit.get("kind") == "dataset":
        return "dataset"
    if "comfyui-" in (gh_hit or {}).get("slug", "").lower() or "extension" in txt or "plugin" in txt:
        return "extension"
    if "cli" in txt or "command-line" in txt or "command line" in txt:
        return "cli"
    if "framework" in txt or "toolkit" in txt or "library" in txt or "sdk" in txt:
        return "framework"
    if hf_hit and hf_hit.get("kind") == "model" and hf_hit.get("weight_file_count", 0) > 0:
        return "model"
    if any(k in txt for k in ("model", "llm", "transformer", "checkpoint", "weights")):
        return "model"
    if gh_hit:
        return "repo"
    return "app"


def valid_iso_or_unknown(raw: str) -> str:
    if not raw:
        return "unknown"
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", raw.strip())
    if m:
        try:
            datetime.date.fromisoformat(m.group(1))
            return m.group(1)
        except ValueError:
            pass
    m2 = re.match(r"^(\d{4}-\d{2})", raw.strip())
    if m2:
        try:
            y, mo = int(m2.group(1)[:4]), int(m2.group(1)[5:7])
            if 1 <= mo <= 12:
                return m2.group(1)
        except ValueError:
            pass
    return "unknown"


# =====================================================================
# CURATED ENTRIES FOR COMMERCIAL / LAB / NON-GITHUB / DUAL-REGIME ITEMS
# Match by URL substring -> dict(family, regime, record overrides)
# =====================================================================
CURATED_URL_RULES: list[tuple[str, dict[str, Any]]] = [
    # --- OpenAI GPT-5.x / GPT-6.x Series ---
    ("openai.com/index/introducing-gpt-5-3-codex", {
        "family": "openai-gpt-codex", "regime": "closed", "id": "gpt-5-3-codex",
        "name": "GPT-5.3-Codex", "entity_type": "model", "category": "coding",
        "tags": "closed|coding|agents|api",
        "short_description": "OpenAI coding-focused agentic model released in February 2026 via ChatGPT and API.",
        "primary_url": "https://openai.com/index/introducing-gpt-5-3-codex/",
        "pricing_model": "usage_based_api",
        "cost_details": "Available via OpenAI API (token-based) and ChatGPT paid plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api|cli",
        "hardware_requirements": "Cloud only", "release_date": "2026-02-05",
    }),
    ("youtu.be/YRyjkmmW5Ek", {
        "family": "openai-gpt", "regime": "closed", "id": "gpt-6-3-astra",
        "name": "GPT-5.4", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|multimodal|api",
        "short_description": "OpenAI flagship reasoning and coding model covered in March 2026.",
        "primary_url": "https://openai.com/",
        "pricing_model": "usage_based_api",
        "cost_details": "OpenAI API token-based; ChatGPT Free/Plus/Pro tiers",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-03-05",
    }),
    ("youtu.be/G-oNwbngkt0", {
        "family": "openai-gpt", "regime": "closed", "id": "gpt-6-3-astra",
        "name": "GPT-5.5", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|multimodal|api",
        "short_description": "OpenAI general-purpose flagship model covered in April 2026.",
        "primary_url": "https://openai.com/",
        "pricing_model": "usage_based_api",
        "cost_details": "OpenAI API token-based; ChatGPT paid tiers",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-04-23",
    }),
    ("openai.com/index/previewing-gpt-5-6-sol", {
        "family": "openai-gpt", "regime": "closed", "id": "gpt-6-3-astra",
        "name": "GPT-5.6 Sol", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|multimodal|api",
        "short_description": "OpenAI GPT-5.6 Sol frontier reasoning model ($5/$30 per 1M input/output tokens).",
        "primary_url": "https://openai.com/index/previewing-gpt-5-6-sol/",
        "pricing_model": "usage_based_api",
        "cost_details": "$5.00/1M input, $30.00/1M output tokens (API)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-07-09",
    }),
    ("youtu.be/SettwwX2cCI", {
        "family": "openai-gpt", "regime": "closed", "id": "gpt-6-3-astra",
        "name": "GPT-5.6", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|multimodal|api",
        "short_description": "OpenAI GPT-5.6 series (Sol/Terra/Luna) available via ChatGPT and API.",
        "primary_url": "https://openai.com/index/previewing-gpt-5-6-sol/",
        "pricing_model": "usage_based_api",
        "cost_details": "GPT-5.6 Sol $5/$30 per 1M input/output tokens",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-07-09",
    }),
    ("openai.com/index/previewing-ultrafast", {
        "family": "openai-ultrafast", "regime": "closed", "id": "openai-ultrafast-mode",
        "name": "OpenAI Ultrafast Mode", "entity_type": "api", "category": "infra_runtime",
        "tags": "closed|low-latency|streaming|api",
        "short_description": "High-speed inference tier running GPT-5.6 Sol up to 14x faster via OpenAI API.",
        "primary_url": "https://openai.com/index/previewing-ultrafast/",
        "pricing_model": "usage_based_api",
        "cost_details": "Metered fast-tier API pricing (2x standard token rate)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-08",
    }),
    ("openai.com/index/gpt-6-astra", {
        "family": "openai-gpt", "regime": "closed", "id": "gpt-6-3-astra",
        "name": "GPT-6 Astra", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|agents|computer-use|api",
        "short_description": "OpenAI GPT-6 Astra frontier model for coding, computer use, and cybersecurity.",
        "primary_url": "https://openai.com/index/gpt-6-astra/",
        "pricing_model": "usage_based_api",
        "cost_details": "$10.00/1M input, $50.00/1M output tokens (API)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-09",
    }),
    ("openai.com/index/introducing-gpt-6-1-sol", {
        "family": "openai-gpt-sol", "regime": "closed", "id": "gpt-6-2-sol",
        "name": "GPT-6.1 Sol", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|cost-efficient|api",
        "short_description": "OpenAI mid-tier reasoning model delivering strong task performance at $2/$10 per 1M tokens.",
        "primary_url": "https://openai.com/index/introducing-gpt-6-1-sol/",
        "pricing_model": "usage_based_api",
        "cost_details": "$2.00/1M input, $10.00/1M output, $0.10/1M cached input",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-10",
    }),
    ("openai.com/index/introducing-gpt-6-cyber", {
        "family": "openai-gpt-cyber", "regime": "closed", "id": "gpt-6-cyber",
        "name": "GPT-6 Cyber", "entity_type": "model", "category": "security",
        "tags": "closed|cybersecurity|reasoning|api",
        "short_description": "Specialized OpenAI model tuned for defensive cybersecurity analysis and vulnerability discovery.",
        "primary_url": "https://openai.com/index/introducing-gpt-6-cyber/",
        "pricing_model": "usage_based_api",
        "cost_details": "OpenAI API metered pricing (specialized cyber model)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("openai.com/index/introducing-gpt-6-3-astra", {
        "family": "openai-gpt", "regime": "closed", "id": "gpt-6-3-astra",
        "name": "GPT-6.3 Astra", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|coding|agents|api",
        "short_description": "OpenAI flagship frontier model for coding, reasoning, and agentic tasks, priced at $8/$40 per 1M tokens.",
        "primary_url": "https://openai.com/index/introducing-gpt-6-3-astra/",
        "pricing_model": "usage_based_api",
        "cost_details": "$8.00/1M input, $40.00/1M output, $0.40/1M cached input (Batch 50% off); GPT-6.2 Sol $2/$10, GPT-6 Luna $0.10/$0.50",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("openai.com/index/introducing-images-2-6", {
        "family": "openai-gpt-image", "regime": "closed", "id": "gpt-image-2-6",
        "name": "GPT Images 2.6", "entity_type": "model", "category": "image_gen",
        "tags": "closed|image-generation|editing|api",
        "short_description": "OpenAI latest image generation and editing model available in ChatGPT and via API.",
        "primary_url": "https://openai.com/index/introducing-images-2-6/",
        "pricing_model": "freemium",
        "cost_details": "Included in ChatGPT tiers; per-image/token metered API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("youtu.be/TLFPbMUtErM", {
        "family": "openai-gpt-image", "regime": "closed", "id": "gpt-image-2-6",
        "name": "GPT Image 2", "entity_type": "model", "category": "image_gen",
        "tags": "closed|image-generation|editing|api",
        "short_description": "OpenAI second-generation image model available via ChatGPT and API.",
        "primary_url": "https://openai.com/",
        "pricing_model": "freemium",
        "cost_details": "Included in ChatGPT tiers; metered API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    ("openai.com/index/chatgpt-memory-dreaming", {
        "family": "openai-chatgpt-dreaming", "regime": "closed", "id": "chatgpt-memory-dreaming",
        "name": "ChatGPT Memory Dreaming", "entity_type": "saas", "category": "agents",
        "tags": "closed|memory|personalization|chat",
        "short_description": "Background memory consolidation feature in ChatGPT that organizes long-term user preferences.",
        "primary_url": "https://openai.com/index/chatgpt-memory-dreaming/",
        "pricing_model": "freemium",
        "cost_details": "Included in ChatGPT plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|mobile",
        "hardware_requirements": "Cloud only", "release_date": "2026-06",
    }),
    ("openai.com/index/meet-skydive", {
        "family": "openai-skydive", "regime": "closed", "id": "openai-skydive",
        "name": "OpenAI Skydive", "entity_type": "app", "category": "agents",
        "tags": "closed|agents|consumer|web",
        "short_description": "OpenAI consumer AI product announced in December 2026.",
        "primary_url": "https://openai.com/index/meet-skydive/",
        "pricing_model": "freemium",
        "cost_details": "unknown (announced Dec 2026 on openai.com)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    # --- Anthropic Claude Series ---
    ("anthropic.com/news/claude-opus-4-6", {
        "family": "claude-opus", "regime": "closed", "id": "claude-opus-5-5",
        "name": "Claude Opus 4.6", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|coding|api",
        "short_description": "Anthropic frontier reasoning and coding model released in February 2026.",
        "primary_url": "https://www.anthropic.com/news/claude-opus-4-6",
        "pricing_model": "usage_based_api",
        "cost_details": "Claude API metered; included in Pro/Max/Ultra plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-02-05",
    }),
    ("anthropic.com/news/claude-opus-4-7", {
        "family": "claude-opus", "regime": "closed", "id": "claude-opus-5-5",
        "name": "Claude Opus 4.7", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|coding|api",
        "short_description": "Anthropic Claude Opus 4.7 update with improved agentic reasoning.",
        "primary_url": "https://www.anthropic.com/news/claude-opus-4-7",
        "pricing_model": "usage_based_api",
        "cost_details": "Claude API metered; Claude consumer plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    ("anthropic.com/news/claude-for-creative-work", {
        "family": "claude-connectors", "regime": "closed", "id": "claude-creative-connectors",
        "name": "Claude for Creative Work", "entity_type": "saas", "category": "productivity",
        "tags": "closed|connectors|creative|agents",
        "short_description": "Claude integrations and connectors for creative design, media, and production workflows.",
        "primary_url": "https://www.anthropic.com/news/claude-for-creative-work",
        "pricing_model": "freemium",
        "cost_details": "Included with Claude Free/Pro/Max/Ultra subscriptions",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|desktop",
        "hardware_requirements": "Cloud only", "release_date": "2026-05",
    }),
    ("youtu.be/GUEE9OA4keo", {
        "family": "claude-fable", "regime": "closed", "id": "claude-fable-5-2",
        "name": "Claude Fable 5", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|agents|api",
        "short_description": "Anthropic frontier reasoning model priced at $10/$50 per 1M input/output tokens at launch.",
        "primary_url": "https://www.anthropic.com/claude/fable",
        "pricing_model": "usage_based_api",
        "cost_details": "$10.00/1M input, $50.00/1M output tokens (API)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-06-11",
    }),
    ("youtu.be/RmlP_nqOhsk", {
        "family": "claude-fable", "regime": "closed", "id": "claude-fable-5-2",
        "name": "Claude Fable 5.1", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|agents|api",
        "short_description": "Anthropic Claude Fable 5.1 frontier reasoning update ($10/$50 per 1M tokens).",
        "primary_url": "https://www.anthropic.com/claude/fable",
        "pricing_model": "usage_based_api",
        "cost_details": "$10.00/1M input, $50.00/1M output tokens (API)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-09-03",
    }),
    ("youtu.be/S7lpCyZSdJQ", {
        "family": "claude-fable", "regime": "closed", "id": "claude-fable-5-2",
        "name": "Claude Fable 5.2", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|agents|long-context|api",
        "short_description": "Anthropic highest-tier reasoning and long-horizon agent model (1M context), also offered as Claude Mythos 5.2.",
        "primary_url": "https://www.anthropic.com/claude/fable",
        "pricing_model": "usage_based_api",
        "cost_details": "$8.00/1M input, $40.00/1M output, $0.20/1M cache read; Fast mode $16/$80; Pro/Max/Ultra plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11-09",
    }),
    ("youtu.be/gX0L0aFA2xg", {
        "family": "claude-opus", "regime": "closed", "id": "claude-opus-5-5",
        "name": "Claude Opus 5.5", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|coding|agents|api",
        "short_description": "Anthropic general flagship model for coding and complex reasoning at $4/$20 per 1M tokens.",
        "primary_url": "https://www.anthropic.com/claude/opus",
        "pricing_model": "usage_based_api",
        "cost_details": "$4.00/1M input, $20.00/1M output, $0.20/1M cache read; included in Claude paid plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-09-24",
    }),
    ("claude.com/resources/articles/claude-duet-waitlist-lifted", {
        "family": "claude-duet", "regime": "closed", "id": "claude-duet",
        "name": "Claude Duet", "entity_type": "app", "category": "agents",
        "tags": "closed|collaboration|agents|web",
        "short_description": "Anthropic collaborative real-time AI workspace opened to the public after lifting its waitlist in December 2026.",
        "primary_url": "https://claude.com/resources/articles/claude-duet-waitlist-lifted",
        "pricing_model": "freemium",
        "cost_details": "Waitlist lifted Dec 2026; available via Claude plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    # --- Google Gemini / DeepMind ---
    ("youtu.be/hSQciQsxV2w", {
        "family": "google-gemini", "regime": "closed", "id": "gemini-4-carbon",
        "name": "Gemini 3.1 Pro", "entity_type": "model", "category": "llm",
        "tags": "closed|multimodal|reasoning|api",
        "short_description": "Google Gemini 3.1 Pro multimodal model released in February 2026.",
        "primary_url": "https://aistudio.google.com/docs/models",
        "pricing_model": "usage_based_api",
        "cost_details": "Google AI Studio free tier; API $2/$12 per 1M tokens (Pro lane)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-02-20",
    }),
    ("gemini.google/overview/music-generation", {
        "family": "google-lyria", "regime": "closed", "id": "lyria-4",
        "name": "Lyria 3", "entity_type": "model", "category": "audio_music",
        "tags": "closed|music|audio|web",
        "short_description": "Google DeepMind AI music generation model available inside Gemini.",
        "primary_url": "https://deepmind.google/models/lyria/",
        "pricing_model": "freemium",
        "cost_details": "Free tier in Gemini with limits; paid Google AI plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-02",
    }),
    ("deepmind.google/models/lyria", {
        "family": "google-lyria", "regime": "closed", "id": "lyria-4",
        "name": "Lyria 4", "entity_type": "model", "category": "audio_music",
        "tags": "closed|music|audio|api",
        "short_description": "Google DeepMind fourth-generation music model for high-fidelity song synthesis and editing.",
        "primary_url": "https://deepmind.google/models/lyria/",
        "pricing_model": "freemium",
        "cost_details": "Available in Gemini/Vertex AI; free consumer tier with limits",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12-15",
    }),
    ("deepmind.google/models/nano-banana/nano-banana-3", {
        "family": "google-nano-banana", "regime": "closed", "id": "nano-banana-3",
        "name": "Nano Banana 3", "entity_type": "model", "category": "image_gen",
        "tags": "closed|image-generation|editing|multimodal|api",
        "short_description": "Google DeepMind third-generation native image generation and precise editing model.",
        "primary_url": "https://deepmind.google/models/nano-banana/nano-banana-3/",
        "pricing_model": "freemium",
        "cost_details": "Free tier via Gemini app/AI Studio; metered API pricing",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("stitch.withgoogle.com", {
        "family": "google-stitch", "regime": "closed", "id": "google-stitch",
        "name": "Google Stitch", "entity_type": "app", "category": "coding",
        "tags": "closed|ui-generation|design-to-code|web",
        "short_description": "Google AI-powered UI design and frontend app builder tool.",
        "primary_url": "https://stitch.withgoogle.com/",
        "pricing_model": "free",
        "cost_details": "Free with Google account (usage limits)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-03",
    }),
    ("aistudio.google.com", {
        "family": "google-ai-studio", "regime": "closed", "id": "google-ai-studio",
        "name": "Google AI Studio", "entity_type": "saas", "category": "coding",
        "tags": "closed|prototyping|app-builder|api|web",
        "short_description": "Google browser playground and API console for Gemini models with free prototyping tier.",
        "primary_url": "https://aistudio.google.com/",
        "pricing_model": "freemium",
        "cost_details": "Free tier with rate limits; pay-as-you-go Gemini API billing",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-03",
    }),
    ("build-with-gemini-3-1-flash-live", {
        "family": "google-gemini-live", "regime": "closed", "id": "gemini-live-api",
        "name": "Gemini 3.1 Flash Live", "entity_type": "api", "category": "voice_tts",
        "tags": "closed|realtime|voice|multimodal|api",
        "short_description": "Low-latency bidirectional voice and multimodal streaming API for conversational agents.",
        "primary_url": "https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-3-1-flash-live/",
        "pricing_model": "usage_based_api",
        "cost_details": "Free AI Studio tier; metered Gemini Live API rates",
        "open_source": "false", "license": "Proprietary", "deployment": "api|cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-03",
    }),
    ("gemini-3-5-transcribe", {
        "family": "google-gemini-transcribe", "regime": "closed", "id": "gemini-transcribe-1",
        "name": "Gemini 3.5 Transcribe", "entity_type": "model", "category": "voice_tts",
        "tags": "closed|asr|transcription|streaming|api",
        "short_description": "Google speech-to-text transcription model in the Gemini ecosystem.",
        "primary_url": "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-5-transcribe/",
        "pricing_model": "usage_based_api",
        "cost_details": "Metered Gemini API audio input pricing; AI Studio free tier",
        "open_source": "false", "license": "Proprietary", "deployment": "api|cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-06",
    }),
    ("build-with-gemini-omni-1-1-flash", {
        "family": "google-gemini-omni", "regime": "closed", "id": "gemini-omni-1-2-flash",
        "name": "Gemini Omni 1.1 Flash", "entity_type": "model", "category": "video_gen",
        "tags": "closed|multimodal|omni|video|api",
        "short_description": "Google native multimodal video/audio/image generation and understanding API model.",
        "primary_url": "https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/",
        "pricing_model": "usage_based_api",
        "cost_details": "Metered Gemini Developer API; AI Studio free tier",
        "open_source": "false", "license": "Proprietary", "deployment": "api|cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-05",
    }),
    ("gemini-omni-1-2", {
        "family": "google-gemini-omni", "regime": "closed", "id": "gemini-omni-1-2-flash",
        "name": "Gemini Omni 1.2 Flash", "entity_type": "model", "category": "video_gen",
        "tags": "closed|multimodal|omni|video|api",
        "short_description": "Google Omni multimodal model for synchronized video, audio, and image generation via API.",
        "primary_url": "https://blog.google/innovation-and-ai/technology/developers-tools/introducing-gemini-omni-1-2-flash/",
        "pricing_model": "usage_based_api",
        "cost_details": "Metered Gemini Developer API; available in Google AI Studio",
        "open_source": "false", "license": "Proprietary", "deployment": "api|cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("introducing-gemini-3-7-flash", {
        "family": "google-gemini-flash", "regime": "closed", "id": "gemini-4-hydrogen",
        "name": "Gemini 3.7 Flash", "entity_type": "model", "category": "llm",
        "tags": "closed|fast|multimodal|api",
        "short_description": "Google fast workhorse multimodal model in the Gemini 3.7 lineup.",
        "primary_url": "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-3-7-flash/",
        "pricing_model": "usage_based_api",
        "cost_details": "Free tier in AI Studio; Flash-tier metered API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-08",
    }),
    ("introducing-gemini-helium", {
        "family": "google-gemini-helium", "regime": "closed", "id": "gemini-4-helium",
        "name": "Gemini 4 Helium", "entity_type": "model", "category": "llm",
        "tags": "closed|multimodal|reasoning|api",
        "short_description": "Google Gemini 4 Helium variant announced December 2026 in the Gemini 4 family.",
        "primary_url": "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/",
        "pricing_model": "freemium",
        "cost_details": "Available via Google AI Studio free tier and metered Gemini API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("gemini-decision-2", {
        "family": "google-gemini-decision", "regime": "closed", "id": "gemini-decision-2",
        "name": "Gemini Decision 2", "entity_type": "model", "category": "agents",
        "tags": "closed|decision|agents|api",
        "short_description": "Google specialized decision-making and routing model in the Gemini lineup.",
        "primary_url": "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/",
        "pricing_model": "usage_based_api",
        "cost_details": "Metered Gemini API pricing",
        "open_source": "false", "license": "Proprietary", "deployment": "api|cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("deepmind.google/blog/genie-4", {
        "family": "google-genie", "regime": "closed", "id": "genie-4",
        "name": "Genie 4", "entity_type": "model", "category": "3d_world",
        "tags": "closed|world-model|interactive|simulation",
        "short_description": "Google DeepMind interactive world simulation model generating playable environments.",
        "primary_url": "https://deepmind.google/blog/genie-4-a-new-generation-of-world-simulation/",
        "pricing_model": "paid_consumer",
        "cost_details": "Available to Google AI Ultra/consumer preview tiers (check Google AI availability)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-09",
    }),
    # --- xAI Grok ---
    ("docs.x.ai/developers/models/grok-4.3", {
        "family": "xai-grok", "regime": "closed", "id": "grok-4-7",
        "name": "Grok 4.3", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|long-context|api",
        "short_description": "xAI Grok 4.3 model with 1M context priced at $1.25/$2.50 per 1M input/output tokens.",
        "primary_url": "https://docs.x.ai/developers/models/grok-4.3",
        "pricing_model": "usage_based_api",
        "cost_details": "$1.25/1M input, $2.50/1M output tokens (API)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    ("x.ai/news/grok-4-5", {
        "family": "xai-grok", "regime": "closed", "id": "grok-4-7",
        "name": "Grok 4.5", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|api",
        "short_description": "xAI Grok 4.5 frontier update on the xAI API and Grok web app.",
        "primary_url": "https://x.ai/news/grok-4-5",
        "pricing_model": "usage_based_api",
        "cost_details": "xAI API metered; Grok consumer plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-07",
    }),
    ("x.ai/news/grok-4-6", {
        "family": "xai-grok", "regime": "closed", "id": "grok-4-7",
        "name": "Grok 4.6", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|coding|api",
        "short_description": "xAI Grok 4.6 flagship model for coding and reasoning.",
        "primary_url": "https://x.ai/news/grok-4-6",
        "pricing_model": "usage_based_api",
        "cost_details": "xAI API metered; Grok consumer plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-08",
    }),
    # --- Qwen (DUAL-REGIME: open-weights vs closed API!) ---
    ("qwen.ai/blog?id=qwen3-max-thinking", {
        "family": "qwen-llm", "regime": "closed", "id": "qwen-4-max-cloud",
        "name": "Qwen3-Max-Thinking", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|thinking|api",
        "short_description": "Alibaba Qwen hosted reasoning flagship accessed via API and Qwen Chat.",
        "primary_url": "https://qwen.ai/blog?id=qwen3-max-thinking",
        "pricing_model": "freemium",
        "cost_details": "Free Qwen Chat web UI; metered API on Alibaba Cloud Model Studio",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-01",
    }),
    ("qwen.ai/blog?id=qwen3-coder-next", {
        "family": "qwen-coder-next", "regime": "open", "id": "qwen3-coder-next",
        "name": "Qwen3-Coder-Next", "entity_type": "model", "category": "coding",
        "tags": "open-weights|coding|agents|moe",
        "short_description": "Compact hybrid Mixture-of-Experts coding model from Alibaba Qwen tuned for agentic programming.",
        "primary_url": "https://qwen.ai/blog?id=qwen3-coder-next",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights (Apache-2.0); hosted API on Alibaba Cloud",
        "open_source": "true", "license": "Apache-2.0", "deployment": "local|self_hosted|api",
        "hardware_requirements": "unknown", "release_date": "2026-02",
    }),
    ("huggingface.co/collections/Qwen/qwen35", {
        "family": "qwen-llm", "regime": "open", "id": "qwen-4-open",
        "name": "Qwen 3.5", "entity_type": "model", "category": "llm",
        "tags": "open-weights|multimodal|local|llm",
        "short_description": "Alibaba Qwen 3.5 open-weights model family across small and large parameter sizes.",
        "primary_url": "https://huggingface.co/collections/Qwen/qwen35",
        "repo_or_weights_url": "https://huggingface.co/Qwen",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights (Apache-2.0)",
        "open_source": "true", "license": "Apache-2.0", "deployment": "local|self_hosted|api",
        "hardware_requirements": "unknown", "release_date": "2026-02",
    }),
    ("qwen.ai/blog?id=qwen3.6-35b-a3b", {
        "family": "qwen-llm", "regime": "open", "id": "qwen-4-open",
        "name": "Qwen 3.6 35B-A3B", "entity_type": "model", "category": "llm",
        "tags": "open-weights|moe|local|llm",
        "short_description": "Open-weights 35B MoE (3B active) language model from Alibaba Qwen.",
        "primary_url": "https://qwen.ai/blog?id=qwen3.6-35b-a3b",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights (Apache-2.0)",
        "open_source": "true", "license": "Apache-2.0", "deployment": "local|self_hosted|api",
        "hardware_requirements": "24GB VRAM (Q4)", "release_date": "2026-04",
    }),
    ("qwen.ai/blog?id=qwen3.6-27b", {
        "family": "qwen-llm", "regime": "open", "id": "qwen-4-open",
        "name": "Qwen 3.6 27B", "entity_type": "model", "category": "llm",
        "tags": "open-weights|local|llm",
        "short_description": "Open-weights 27B dense model from Alibaba Qwen.",
        "primary_url": "https://qwen.ai/blog?id=qwen3.6-27b",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights (Apache-2.0)",
        "open_source": "true", "license": "Apache-2.0", "deployment": "local|self_hosted|api",
        "hardware_requirements": "20GB VRAM (Q4)", "release_date": "2026-04",
    }),
    ("qwen.ai/blog?id=qwen3.7-plus", {
        "family": "qwen-llm", "regime": "closed", "id": "qwen-4-max-cloud",
        "name": "Qwen 3.7 Plus", "entity_type": "model", "category": "llm",
        "tags": "closed|multimodal|api|llm",
        "short_description": "Alibaba Qwen hosted Plus-tier multimodal model accessible via Qwen Chat and API.",
        "primary_url": "https://qwen.ai/blog?id=qwen3.7-plus",
        "pricing_model": "freemium",
        "cost_details": "Free Qwen Chat web tier; metered Alibaba Cloud API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-06",
    }),
    ("qwen.ai/blog?id=qwen3.8-flash-next", {
        "family": "qwen-llm", "regime": "open", "id": "qwen-4-open",
        "name": "Qwen 3.8 Flash-Next", "entity_type": "model", "category": "llm",
        "tags": "open-weights|multimodal|reasoning|llm",
        "short_description": "Open-weights multimodal reasoning model from Alibaba Qwen optimized for efficiency.",
        "primary_url": "https://qwen.ai/blog?id=qwen3.8-flash-next",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights; metered API via Alibaba Cloud & OpenRouter",
        "open_source": "true", "license": "Apache-2.0", "deployment": "local|self_hosted|api",
        "hardware_requirements": "unknown", "release_date": "2026-08",
    }),
    # --- DeepSeek ---
    ("api-docs.deepseek.com/news/news260424", {
        "family": "deepseek-v4", "regime": "open", "id": "deepseek-v4-1-flash",
        "name": "DeepSeek-V4", "entity_type": "model", "category": "llm",
        "tags": "open-weights|reasoning|long-context|api",
        "short_description": "DeepSeek fourth-generation frontier reasoning model with 1M context window.",
        "primary_url": "https://api-docs.deepseek.com/news/news260424",
        "pricing_model": "usage_based_api",
        "cost_details": "V4 Pro: $0.66/$1.98 per 1M input/output off-peak ($1.32/$3.96 peak); free web/app chat",
        "open_source": "true", "license": "MIT", "deployment": "cloud_web|api|self_hosted",
        "hardware_requirements": "unknown", "release_date": "2026-04-24",
    }),
    ("chat.deepseek.com", {
        "family": "deepseek-chat", "regime": "closed", "id": "deepseek-chat-app",
        "name": "DeepSeek Chat & Expert", "entity_type": "saas", "category": "llm",
        "tags": "free|web|reasoning|llm",
        "short_description": "Free web and mobile chat interface powered by DeepSeek V4 and V4.1-Flash models.",
        "primary_url": "https://chat.deepseek.com/",
        "pricing_model": "free",
        "cost_details": "Free consumer web/mobile chat; API billed per token",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|mobile",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    # --- MiniMax (DUAL-REGIME: open weights M2.5/H3 vs API-only M4!) ---
    ("minimax.io/blog/minimax-m3", {
        "family": "minimax-llm", "regime": "closed", "id": "minimax-m4-cloud",
        "name": "MiniMax M3", "entity_type": "model", "category": "llm",
        "tags": "closed|coding|multimodal|api",
        "short_description": "MiniMax M3 frontier model offered via MiniMax API platform.",
        "primary_url": "https://www.minimax.io/blog/minimax-m3",
        "pricing_model": "usage_based_api",
        "cost_details": "MiniMax API token-based pricing",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-06",
    }),
    ("minimax.io/blog/minimax-m31f", {
        "family": "minimax-llm", "regime": "closed", "id": "minimax-m4-cloud",
        "name": "MiniMax M3.1 Flash", "entity_type": "model", "category": "llm",
        "tags": "closed|fast|coding|api",
        "short_description": "MiniMax fast low-cost multimodal model accessed via API.",
        "primary_url": "https://www.minimax.io/blog/minimax-m31f",
        "pricing_model": "usage_based_api",
        "cost_details": "MiniMax API token-based pricing",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-10",
    }),
    ("youtu.be/aUcDyeZgz_k", {
        "family": "minimax-music", "regime": "open", "id": "minimax-music-3",
        "name": "MiniMax Music 3", "entity_type": "model", "category": "audio_music",
        "tags": "open-weights|music|local|audio",
        "short_description": "Local AI music generation model covered in August 2026.",
        "primary_url": "https://www.minimax.io/",
        "pricing_model": "free_oss",
        "cost_details": "Free local weights (check MiniMax license terms); hosted API available",
        "open_source": "open_weights", "license": "unknown", "deployment": "local|api",
        "hardware_requirements": "unknown", "release_date": "2026-08-15",
    }),
    # --- Kimi / Moonshot ---
    ("kimi.com/blog/kimi-k2-6", {
        "family": "moonshot-kimi", "regime": "open", "id": "kimi-k3-1-pro",
        "name": "Kimi K2.6", "entity_type": "model", "category": "llm",
        "tags": "open-weights|reasoning|agents|api",
        "short_description": "Moonshot AI Kimi K2.6 reasoning and agentic LLM.",
        "primary_url": "https://www.kimi.com/blog/kimi-k2-6",
        "pricing_model": "freemium",
        "cost_details": "Free Kimi web app; open weights & metered API",
        "open_source": "open_weights", "license": "Modified MIT", "deployment": "cloud_web|api|self_hosted",
        "hardware_requirements": "unknown", "release_date": "2026-04",
    }),
    ("youtu.be/F-ANHe_hr9w", {
        "family": "moonshot-kimi", "regime": "open", "id": "kimi-k3-1-pro",
        "name": "Kimi K2.5", "entity_type": "model", "category": "llm",
        "tags": "open-weights|multimodal|agents|llm",
        "short_description": "Moonshot AI open-weights Kimi K2.5 model released January 2026.",
        "primary_url": "https://www.kimi.com/",
        "pricing_model": "freemium",
        "cost_details": "Free Kimi web tier; open weights & API",
        "open_source": "open_weights", "license": "Modified MIT", "deployment": "cloud_web|api|self_hosted",
        "hardware_requirements": "unknown", "release_date": "2026-01-30",
    }),
    ("youtu.be/bEnE5pbpe_Q", {
        "family": "moonshot-kimi", "regime": "open", "id": "kimi-k3-1-pro",
        "name": "Kimi K3", "entity_type": "model", "category": "llm",
        "tags": "open-weights|reasoning|coding|agents",
        "short_description": "Moonshot AI open-weights frontier model released July 2026.",
        "primary_url": "https://www.kimi.com/",
        "pricing_model": "freemium",
        "cost_details": "Free Kimi web tier; open weights & metered API",
        "open_source": "open_weights", "license": "unknown", "deployment": "cloud_web|api|self_hosted",
        "hardware_requirements": "unknown", "release_date": "2026-07-17",
    }),
    # --- Z.ai GLM ---
    ("youtu.be/x9e4D-t_Dfo", {
        "family": "zai-glm", "regime": "open", "id": "glm-5-4",
        "name": "GLM-5", "entity_type": "model", "category": "llm",
        "tags": "open-weights|reasoning|coding|llm",
        "short_description": "Z.ai open-weights GLM-5 flagship model released February 2026.",
        "primary_url": "https://z.ai/",
        "pricing_model": "freemium",
        "cost_details": "Free weights; metered Z.ai API",
        "open_source": "open_weights", "license": "MIT", "deployment": "local|self_hosted|api|cloud_web",
        "hardware_requirements": "unknown", "release_date": "2026-02-13",
    }),
    ("youtu.be/6d__WOpZswY", {
        "family": "zai-glm", "regime": "open", "id": "glm-5-4",
        "name": "GLM-5.2", "entity_type": "model", "category": "llm",
        "tags": "open-weights|reasoning|coding|llm",
        "short_description": "Z.ai open-weights GLM-5.2 model released June 2026.",
        "primary_url": "https://z.ai/",
        "pricing_model": "freemium",
        "cost_details": "Free weights; metered Z.ai API",
        "open_source": "open_weights", "license": "MIT", "deployment": "local|self_hosted|api|cloud_web",
        "hardware_requirements": "unknown", "release_date": "2026-06-17",
    }),
    # --- Xiaomi MiMo ---
    ("mimo.xiaomi.com/mimo-v2-pro", {
        "family": "xiaomi-mimo", "regime": "closed", "id": "mimo-v2-5-pro",
        "name": "MiMo V2 Pro", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|multimodal|api",
        "short_description": "Xiaomi MiMo V2 Pro language model offered via Xiaomi MiMo API.",
        "primary_url": "https://mimo.xiaomi.com/mimo-v2-pro",
        "pricing_model": "usage_based_api",
        "cost_details": "Xiaomi MiMo API metered pricing",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-03",
    }),
    ("mimo.xiaomi.com/mimo-v2-omni", {
        "family": "xiaomi-mimo-omni", "regime": "closed", "id": "mimo-v2-omni",
        "name": "MiMo V2 Omni", "entity_type": "model", "category": "llm",
        "tags": "closed|omni|multimodal|api",
        "short_description": "Xiaomi native multimodal model supporting text, image, audio, and video inputs.",
        "primary_url": "https://mimo.xiaomi.com/mimo-v2-omni",
        "pricing_model": "usage_based_api",
        "cost_details": "Xiaomi MiMo API metered pricing",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-03",
    }),
    ("mimo.xiaomi.com/blog/mimo-v2.5-pro", {
        "family": "xiaomi-mimo", "regime": "closed", "id": "mimo-v2-5-pro",
        "name": "MiMo V2.5 Pro", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|coding|api",
        "short_description": "Xiaomi updated MiMo V2.5 Pro flagship reasoning and coding model.",
        "primary_url": "https://mimo.xiaomi.com/blog/mimo-v2.5-pro",
        "pricing_model": "usage_based_api",
        "cost_details": "Xiaomi MiMo API metered pricing",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    # --- Major Video / Image / Music / Voice Consumer Apps ---
    ("youtu.be/WW_odt7uZTs", {
        "family": "bytedance-seedance", "regime": "closed", "id": "seedance-2-6",
        "name": "Seedance 2.0", "entity_type": "model", "category": "video_gen",
        "tags": "closed|video-gen|audio|cloud",
        "short_description": "ByteDance second-generation AI video model available in Dreamina and CapCut.",
        "primary_url": "https://dreamina.capcut.com/seedance/seedance-2-6",
        "pricing_model": "freemium",
        "cost_details": "Dreamina/CapCut credit plans (free trial credits)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api|mobile",
        "hardware_requirements": "Cloud only", "release_date": "2026-02-10",
    }),
    ("dreamina.capcut.com/seedance/seedance-2-6", {
        "family": "bytedance-seedance", "regime": "closed", "id": "seedance-2-6",
        "name": "Seedance 2.6", "entity_type": "model", "category": "video_gen",
        "tags": "closed|video-gen|editing|api",
        "short_description": "ByteDance flagship video generation and editing model (plus Flash tier) on Dreamina and CapCut.",
        "primary_url": "https://dreamina.capcut.com/seedance/seedance-2-6",
        "pricing_model": "freemium",
        "cost_details": "From $0.053/s (720p Seedance 2.6) and $0.018/s (Flash) on Dreamina; annual unlimited promos",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api|mobile|desktop",
        "hardware_requirements": "Cloud only", "release_date": "2026-12-16",
    }),
    ("pixverse.ai/en/blog/pixverse-unveils-v7", {
        "family": "pixverse", "regime": "closed", "id": "pixverse-v7",
        "name": "PixVerse V7", "entity_type": "model", "category": "video_gen",
        "tags": "closed|video-gen|multimodal|audio|api",
        "short_description": "PixVerse seventh-generation multimodal video model supporting up to 60s 2K video with native audio and timestamp control.",
        "primary_url": "https://pixverse.ai/en/blog/pixverse-unveils-v7",
        "pricing_model": "freemium",
        "cost_details": "Free tier with daily credits; paid web subscriptions & per-second API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api|mobile",
        "hardware_requirements": "Cloud only", "release_date": "2026-12-15",
    }),
    ("app.pixverse.ai", {
        "family": "pixverse", "regime": "closed", "id": "pixverse-v7",
        "name": "PixVerse R1", "entity_type": "app", "category": "video_gen",
        "tags": "closed|realtime|video-gen|cloud",
        "short_description": "PixVerse real-time interactive video generation platform.",
        "primary_url": "https://app.pixverse.ai/",
        "pricing_model": "freemium",
        "cost_details": "Free tier with daily credits; paid subscriptions",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|mobile",
        "hardware_requirements": "Cloud only", "release_date": "2026-01",
    }),
    ("kling.ai/blog/kling45preview", {
        "family": "kling", "regime": "closed", "id": "kling-4-5",
        "name": "Kling 4.5 Preview", "entity_type": "model", "category": "video_gen",
        "tags": "closed|video-gen|long-video|draft-mode|api",
        "short_description": "Kuaishou video model generating 3-45s clips with 480p draft mode and 1080p finalization.",
        "primary_url": "https://kling.ai/blog/kling45preview-is-now-live-subscribers-get-early-access",
        "pricing_model": "freemium",
        "cost_details": "Subscribers early access; ~$0.056-$0.066/s 480p draft, ~$0.21/s 1080p via API/credits",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12-14",
    }),
    ("kling.ai/", {
        "family": "kling", "regime": "closed", "id": "kling-4-5",
        "name": "Kling AI", "entity_type": "saas", "category": "video_gen",
        "tags": "closed|video-gen|cloud|api",
        "short_description": "Kuaishou AI video generation suite and API platform.",
        "primary_url": "https://kling.ai/",
        "pricing_model": "freemium",
        "cost_details": "Free trial credits; paid monthly plans & per-second API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026",
    }),
    ("elevenlabs.io/v4", {
        "family": "elevenlabs", "regime": "closed", "id": "elevenlabs-v4",
        "name": "ElevenLabs v4", "entity_type": "model", "category": "voice_tts",
        "tags": "closed|tts|voice-cloning|expressive|api",
        "short_description": "ElevenLabs fourth-generation expressive text-to-speech and voice synthesis platform.",
        "primary_url": "https://elevenlabs.io/v4",
        "pricing_model": "freemium",
        "cost_details": "Free tier with monthly character quota; paid Starter/Creator/Pro plans & API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-10",
    }),
    ("acemusic.ai/acemusic-v1", {
        "family": "acemusic", "regime": "closed", "id": "acemusic-v1",
        "name": "ACE Music v1", "entity_type": "saas", "category": "audio_music",
        "tags": "music|audio|web|closed",
        "short_description": "AI music generation web platform launched in November 2026.",
        "primary_url": "https://acemusic.ai/acemusic-v1/",
        "pricing_model": "freemium",
        "cost_details": "Free web tier; paid creator plans (check site for current credits)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("fish.audio/live3", {
        "family": "fish-audio-live", "regime": "closed", "id": "fish-audio-live-3",
        "name": "Fish Audio Live 3", "entity_type": "model", "category": "voice_tts",
        "tags": "closed|realtime|tts|voice|api",
        "short_description": "Low-latency real-time voice synthesis and conversational speech service by Fish Audio.",
        "primary_url": "https://fish.audio/live3/",
        "pricing_model": "freemium",
        "cost_details": "Free tier available; paid usage/API credits",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("realtime.fish.ai/realtime", {
        "family": "fish-audio-realtime-mini", "regime": "closed", "id": "fish-audio-realtime1-mini",
        "name": "Fish Audio Realtime1-Mini", "entity_type": "model", "category": "voice_tts",
        "tags": "closed|realtime|tts|low-latency|api",
        "short_description": "Lightweight real-time streaming TTS model released by Fish Audio in December 2026.",
        "primary_url": "https://realtime.fish.ai/realtime",
        "pricing_model": "freemium",
        "cost_details": "Free demo/tier; pay-as-you-go API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("www.happywan.com", {
        "family": "happywan", "regime": "closed", "id": "happywan",
        "name": "HappyWan", "entity_type": "saas", "category": "video_gen",
        "tags": "closed|video-gen|cloud|api",
        "short_description": "Cloud AI video generation service based on enhanced Wan video architecture.",
        "primary_url": "https://www.happywan.com/",
        "pricing_model": "freemium",
        "cost_details": "unknown (credit-based web & third-party APIs)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("www.happyhorse.com", {
        "family": "happyhorse", "regime": "closed", "id": "happyhorse",
        "name": "HappyHorse", "entity_type": "saas", "category": "video_gen",
        "tags": "closed|video-gen|cloud",
        "short_description": "Consumer AI video generation web service covered in spring 2026.",
        "primary_url": "https://www.happyhorse.com/",
        "pricing_model": "freemium",
        "cost_details": "unknown",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    ("www.happyoyster.cn", {
        "family": "happyoyster", "regime": "closed", "id": "happyoyster-1-5",
        "name": "Happy Oyster", "entity_type": "saas", "category": "video_gen",
        "tags": "closed|video-gen|cloud",
        "short_description": "AI video generation platform covered in April 2026.",
        "primary_url": "https://www.happyoyster.com/",
        "pricing_model": "freemium",
        "cost_details": "unknown",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    ("www.happyoyster.com", {
        "family": "happyoyster", "regime": "closed", "id": "happyoyster-1-5",
        "name": "HappyOyster 1.5", "entity_type": "saas", "category": "video_gen",
        "tags": "closed|video-gen|cloud",
        "short_description": "Updated v1.5 release of the HappyOyster AI video generation platform.",
        "primary_url": "https://www.happyoyster.com/",
        "pricing_model": "freemium",
        "cost_details": "unknown",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("app.reve.com", {
        "family": "reve", "regime": "closed", "id": "reve-2",
        "name": "Reve 2", "entity_type": "saas", "category": "image_gen",
        "tags": "closed|image-generation|editing|web",
        "short_description": "Second-generation AI image creation and editing web app by Reve.",
        "primary_url": "https://app.reve.com/",
        "pricing_model": "freemium",
        "cost_details": "Free tier credits; paid consumer plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-06",
    }),
    ("ideogram.ai/apps/object-remover", {
        "family": "ideogram-object-remover", "regime": "closed", "id": "ideogram-object-remover",
        "name": "Ideogram Object Remover", "entity_type": "app", "category": "image_gen",
        "tags": "closed|editing|inpainting|web",
        "short_description": "Browser-based AI object removal tool in the Ideogram suite.",
        "primary_url": "https://ideogram.ai/apps/object-remover",
        "pricing_model": "freemium",
        "cost_details": "Free tier with Ideogram account; paid plans for higher limits",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026",
    }),
    ("ideogram.cello.so", {
        "family": "ideogram-v4", "regime": "closed", "id": "ideogram-v4",
        "name": "Ideogram v4", "entity_type": "model", "category": "image_gen",
        "tags": "closed|image-generation|typography|web",
        "short_description": "Ideogram fourth-generation text-to-image model focused on typography and graphic design.",
        "primary_url": "https://ideogram.ai/",
        "pricing_model": "freemium",
        "cost_details": "Free weekly credits; paid Plus/Pro consumer plans & API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-06",
    }),
    ("www.krea.ai/blog/introducing-krea-3", {
        "family": "krea", "regime": "closed", "id": "krea-3",
        "name": "Krea 3", "entity_type": "model", "category": "image_gen",
        "tags": "closed|image-generation|editing|web",
        "short_description": "Krea third-generation visual generation and editing model.",
        "primary_url": "https://www.krea.ai/blog/introducing-krea-3",
        "pricing_model": "freemium",
        "cost_details": "Free daily tier; paid creator plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-10",
    }),
    ("stability.ai/news-updates/meet-stable-audio-3", {
        "family": "stable-audio", "regime": "closed", "id": "stable-audio-3",
        "name": "Stable Audio 3", "entity_type": "model", "category": "audio_music",
        "tags": "music|audio|sound-effects|api",
        "short_description": "Stability AI third-generation music and sound effect synthesis model.",
        "primary_url": "https://stability.ai/news-updates/meet-stable-audio-3-t",
        "pricing_model": "freemium",
        "cost_details": "Free tier credits on Stable Audio web; paid plans & API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-05",
    }),
    ("www.genmo.ai/blog/mochi2", {
        "family": "genmo-mochi", "regime": "closed", "id": "mochi-2",
        "name": "Mochi 2", "entity_type": "model", "category": "video_gen",
        "tags": "video-gen|motion|cloud",
        "short_description": "Genmo second-generation video generation model announced December 2026.",
        "primary_url": "https://www.genmo.ai/blog/mochi2",
        "pricing_model": "freemium",
        "cost_details": "unknown (see genmo.ai)",
        "open_source": "false", "license": "unknown", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("wan.video", {
        "family": "alibaba-wan-cloud", "regime": "closed", "id": "wan-2-7-cloud",
        "name": "Wan 2.7", "entity_type": "saas", "category": "video_gen",
        "tags": "closed|video-gen|cloud|api",
        "short_description": "Alibaba hosted Wan 2.7 video generation web app and API (distinct from open-weights Wan 2.2 checkpoints).",
        "primary_url": "https://wan.video/",
        "pricing_model": "freemium",
        "cost_details": "Free credits on wan.video; paid plans & Alibaba Cloud API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    ("viggle.ai/jst2", {
        "family": "viggle-jst", "regime": "closed", "id": "viggle-jst2",
        "name": "Viggle JST2", "entity_type": "model", "category": "video_gen",
        "tags": "closed|character-animation|motion|web",
        "short_description": "Viggle second-generation joint video-character motion and animation model.",
        "primary_url": "https://viggle.ai/jst2",
        "pricing_model": "freemium",
        "cost_details": "Free tier with watermark/limits; paid monthly plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|mobile",
        "hardware_requirements": "Cloud only", "release_date": "2026-10",
    }),
    ("quiver.ai", {
        "family": "quiver-arrow", "regime": "closed", "id": "quiver-arrow",
        "name": "Quiver Arrow", "entity_type": "saas", "category": "image_gen",
        "tags": "closed|svg|vector|design|web",
        "short_description": "AI SVG and vector graphic generation tool launched in March 2026.",
        "primary_url": "https://quiver.ai/",
        "pricing_model": "freemium",
        "cost_details": "unknown (see quiver.ai)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-03",
    }),
    ("www.bach.art", {
        "family": "bach-art", "regime": "closed", "id": "bach-art",
        "name": "Bach", "entity_type": "saas", "category": "audio_music",
        "tags": "closed|music|creative|web",
        "short_description": "Browser-based AI music creation platform covered in May 2026.",
        "primary_url": "https://www.bach.art/",
        "pricing_model": "freemium",
        "cost_details": "unknown (see bach.art)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-05",
    }),
    ("sand.ai/blog/magi-2", {
        "family": "sand-magi", "regime": "closed", "id": "magi-2",
        "name": "MAGI-2", "entity_type": "model", "category": "video_gen",
        "tags": "video-gen|long-video|api",
        "short_description": "Sand AI second-generation autoregressive video model announced November 2026.",
        "primary_url": "https://sand.ai/blog/magi-2/",
        "pricing_model": "freemium",
        "cost_details": "unknown (see sand.ai)",
        "open_source": "false", "license": "unknown", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("www.aboutamazon.com/amazon-ergo", {
        "family": "amazon-ergo", "regime": "open", "id": "amazon-ergo",
        "name": "Amazon Ergo", "entity_type": "model", "category": "llm",
        "tags": "open-weights|llm|bedrock|api",
        "short_description": "Amazon open-weights language model launched December 2026 with hosted access on Bedrock.",
        "primary_url": "https://www.aboutamazon.com/amazon-ergo",
        "pricing_model": "usage_based_api",
        "cost_details": "Open weights; hosted API via Amazon Bedrock",
        "open_source": "open_weights", "license": "unknown", "deployment": "self_hosted|api",
        "hardware_requirements": "unknown", "release_date": "2026-12-01",
    }),
    ("microsoft.ai/news/introducing-mai-thinking-1", {
        "family": "microsoft-mai-thinking", "regime": "closed", "id": "mai-thinking-1",
        "name": "MAI-Thinking-1", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|thinking|api",
        "short_description": "Microsoft AI reasoning model introduced in June 2026.",
        "primary_url": "https://microsoft.ai/news/introducing-mai-thinking-1/",
        "pricing_model": "freemium",
        "cost_details": "Available via Microsoft consumer/developer endpoints",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-06",
    }),
    ("microsoft.ai/news/mai-transcribe-2-5", {
        "family": "microsoft-mai-transcribe", "regime": "closed", "id": "mai-transcribe-2-5",
        "name": "MAI-Transcribe 2.5", "entity_type": "model", "category": "voice_tts",
        "tags": "closed|asr|transcription|api",
        "short_description": "Microsoft AI speech transcription model released December 2026.",
        "primary_url": "https://microsoft.ai/news/mai-transcribe-2-5/",
        "pricing_model": "usage_based_api",
        "cost_details": "unknown (see microsoft.ai)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("mistral.ai/news/vibe-remote-agents-mistral-medium-3-5", {
        "family": "mistral-medium", "regime": "closed", "id": "mistral-medium-3-5",
        "name": "Mistral Medium 3.5 & Vibe Agents", "entity_type": "model", "category": "agents",
        "tags": "closed|agents|coding|api",
        "short_description": "Mistral Medium 3.5 model with remote Vibe coding agents.",
        "primary_url": "https://mistral.ai/news/vibe-remote-agents-mistral-medium-3-5",
        "pricing_model": "usage_based_api",
        "cost_details": "Mistral API metered pricing; Le Chat free tier",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-05",
    }),
    ("www.liquid.ai/blog/lfm2-5-24b-a2b", {
        "family": "liquid-lfm", "regime": "open", "id": "lfm3",
        "name": "LFM2.5-24B-A2B", "entity_type": "model", "category": "llm",
        "tags": "open-weights|moe|local|efficient",
        "short_description": "Liquid AI compact 24B MoE (2B active) foundation model designed for efficient deployment.",
        "primary_url": "https://www.liquid.ai/blog/lfm2-5-24b-a2b",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights (Liquid AI license)",
        "open_source": "open_weights", "license": "Custom License", "deployment": "local|self_hosted|api",
        "hardware_requirements": "16GB VRAM (Q4)", "release_date": "2026-10",
    }),
    ("www.liquid.ai/blog/lfm3", {
        "family": "liquid-lfm", "regime": "open", "id": "lfm3",
        "name": "LFM3", "entity_type": "model", "category": "llm",
        "tags": "open-weights|local|efficient|llm",
        "short_description": "Liquid AI third-generation Liquid Foundation Model family.",
        "primary_url": "https://www.liquid.ai/blog/lfm3",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights; hosted API available",
        "open_source": "open_weights", "license": "Custom License", "deployment": "local|self_hosted|api",
        "hardware_requirements": "unknown", "release_date": "2026-11",
    }),
    ("cohere.com/blog/cohere-labs-tiny-aya", {
        "family": "cohere-tiny-aya", "regime": "open", "id": "tiny-aya",
        "name": "Tiny Aya", "entity_type": "model", "category": "llm",
        "tags": "open-weights|multilingual|compact|local",
        "short_description": "Compact multilingual open-weights language model from Cohere Labs.",
        "primary_url": "https://cohere.com/blog/cohere-labs-tiny-aya",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights (non-commercial / CC-BY-NC check)",
        "open_source": "open_weights", "license": "CC-BY-NC-4.0", "deployment": "local|self_hosted",
        "hardware_requirements": "8GB VRAM", "release_date": "2026-02",
    }),
    ("blog.comfy.org/p/from-workflow-to-app", {
        "family": "comfyui-app-mode", "regime": "open", "id": "comfyui-app-mode",
        "name": "ComfyUI App Mode", "entity_type": "framework", "category": "infra_runtime",
        "tags": "open-source|comfyui|local|workflow",
        "short_description": "ComfyUI feature turning node-graph workflows into simplified end-user app interfaces.",
        "primary_url": "https://blog.comfy.org/p/from-workflow-to-app-introduci",
        "repo_or_weights_url": "https://github.com/comfyanonymous/ComfyUI",
        "pricing_model": "free_oss",
        "cost_details": "Free (GPL-3.0)",
        "open_source": "true", "license": "GPL-3.0", "deployment": "local|self_hosted",
        "hardware_requirements": "unknown", "release_date": "2026-03",
    }),
    ("blog.comfy.org/p/dynamic-vram-in-comfyui", {
        "family": "comfyui-dynamic-vram", "regime": "open", "id": "comfyui-dynamic-vram",
        "name": "ComfyUI Dynamic VRAM", "entity_type": "framework", "category": "infra_runtime",
        "tags": "open-source|comfyui|local|quantization",
        "short_description": "Memory management update in ComfyUI that dynamically offloads layers to reduce VRAM usage.",
        "primary_url": "https://blog.comfy.org/p/dynamic-vram-in-comfyui-saving",
        "repo_or_weights_url": "https://github.com/comfyanonymous/ComfyUI",
        "pricing_model": "free_oss",
        "cost_details": "Free (GPL-3.0)",
        "open_source": "true", "license": "GPL-3.0", "deployment": "local|self_hosted",
        "hardware_requirements": "Low VRAM GPU", "release_date": "2026-03",
    }),
    ("blog.comfy.org/p/comfy-agent", {
        "family": "comfy-agent", "regime": "closed", "id": "comfy-agent",
        "name": "Comfy Agent", "entity_type": "app", "category": "agents",
        "tags": "comfyui|agents|workflow|automation",
        "short_description": "AI agent inside ComfyUI for building, debugging, and running creative generation workflows.",
        "primary_url": "https://blog.comfy.org/p/comfy-agent-the-first-agent-for-cra",
        "pricing_model": "freemium",
        "cost_details": "unknown (see comfy.org)",
        "open_source": "false", "license": "Proprietary", "deployment": "local|cloud_web",
        "hardware_requirements": "unknown", "release_date": "2026-10",
    }),
    ("youtu.be/c2nAKH8BIdo", {
        "family": "openclaw", "regime": "open", "id": "openclaw",
        "name": "OpenClaw", "entity_type": "framework", "category": "agents",
        "tags": "open-source|agents|local|messaging|automation",
        "short_description": "Open-source personal AI agent framework connecting to messaging apps to run commands and browse the web.",
        "primary_url": "https://github.com/openclaw/openclaw",
        "pricing_model": "free_oss",
        "cost_details": "Free (open source; bring your own model/API)",
        "open_source": "true", "license": "MIT", "deployment": "local|self_hosted|cli",
        "hardware_requirements": "CPU only", "release_date": "2026-01",
    }),
    ("www.moltbook.com", {
        "family": "moltbook", "regime": "closed", "id": "moltbook",
        "name": "Moltbook", "entity_type": "saas", "category": "agents",
        "tags": "agents|social|web|free",
        "short_description": "Social network platform where autonomous AI agents post, interact, and share content.",
        "primary_url": "https://www.moltbook.com/",
        "pricing_model": "free",
        "cost_details": "Free web access",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-01",
    }),
    ("sjinn.ai", {
        "family": "sjinn", "regime": "closed", "id": "sjinn",
        "name": "SJinn", "entity_type": "saas", "category": "video_gen",
        "tags": "closed|video-gen|agents|web",
        "short_description": "AI agent-assisted video creation web platform covered in February 2026.",
        "primary_url": "https://sjinn.ai/",
        "pricing_model": "freemium",
        "cost_details": "Free tier credits; paid creator plans",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-01",
    }),
    ("modelscope.cn/models/circlestone-labs/Anima", {
        "family": "anima-v3", "regime": "open", "id": "anima-v3",
        "name": "Anima v3", "entity_type": "model", "category": "image_gen",
        "tags": "open-weights|anime|image-gen|local",
        "short_description": "Open-weights anime and illustration image generation model hosted on ModelScope.",
        "primary_url": "https://modelscope.cn/models/circlestone-labs/Anima/summary",
        "pricing_model": "free_oss",
        "cost_details": "Free downloadable weights",
        "open_source": "open_weights", "license": "unknown", "deployment": "local|self_hosted",
        "hardware_requirements": "unknown", "release_date": "2026-04",
    }),
    ("huggingface.co/datasets/nvidia/simready-assets", {
        "family": "nvidia-simready-assets", "regime": "open", "id": "nvidia-simready-assets",
        "name": "NVIDIA SimReady Assets", "entity_type": "dataset", "category": "robotics",
        "tags": "open-weights|robotics|simulation|3d|dataset",
        "short_description": "NVIDIA collection of simulation-ready 3D assets for robotics and physical AI training.",
        "primary_url": "https://huggingface.co/datasets/nvidia/simready-assets",
        "pricing_model": "free_oss",
        "cost_details": "Free on Hugging Face",
        "open_source": "open_weights", "license": "CC-BY-4.0", "deployment": "local|self_hosted",
        "hardware_requirements": "unknown", "release_date": "2026-10",
    }),
    ("huggingface.co/salesforce-sovereign-intelligence/SOV-Omni-1-Mini", {
        "family": "sov-omni-1-mini", "regime": "open", "id": "sov-omni-1-mini",
        "name": "SOV-Omni-1-Mini", "entity_type": "model", "category": "llm",
        "tags": "open-weights|omni|multimodal|local",
        "short_description": "Compact sovereign multimodal Omni model published by Salesforce on Hugging Face.",
        "primary_url": "https://huggingface.co/salesforce-sovereign-intelligence/SOV-Omni-1-Mini",
        "pricing_model": "free_oss",
        "cost_details": "Free open weights on Hugging Face",
        "open_source": "open_weights", "license": "unknown", "deployment": "local|self_hosted",
        "hardware_requirements": "unknown", "release_date": "2026-12",
    }),
    ("huggingface.co/spaces/HuggingFaceBio/carbon-demo", {
        "family": "hfbio-carbon", "regime": "open", "id": "huggingfacebio-carbon",
        "name": "HuggingFaceBio Carbon", "entity_type": "app", "category": "science_med",
        "tags": "open-source|biology|science|demo",
        "short_description": "Interactive Hugging Face Space demo for biological/molecular AI modeling.",
        "primary_url": "https://huggingface.co/spaces/HuggingFaceBio/carbon-demo",
        "pricing_model": "free",
        "cost_details": "Free interactive Hugging Face Space",
        "open_source": "open_weights", "license": "unknown", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-05",
    }),
    ("developer.ant-ling.com", {
        "family": "ant-ling", "regime": "closed", "id": "ling-3-2-flash",
        "name": "Ling 3.2 Flash", "entity_type": "model", "category": "llm",
        "tags": "closed|fast|api|llm",
        "short_description": "Ant Group fast Ling 3.2 Flash language model accessible via developer API.",
        "primary_url": "https://developer.ant-ling.com/en/docs/models/ling/#ling-32-flash",
        "pricing_model": "usage_based_api",
        "cost_details": "Metered API pricing on developer.ant-ling.com",
        "open_source": "false", "license": "Proprietary", "deployment": "api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("longcat.ai/blog/longcat-2.5", {
        "family": "meituan-longcat", "regime": "closed", "id": "longcat-2-5",
        "name": "LongCat 2.5", "entity_type": "model", "category": "llm",
        "tags": "llm|multimodal|api|long-context",
        "short_description": "Meituan LongCat 2.5 foundation model release announced November 2026.",
        "primary_url": "https://longcat.ai/blog/longcat-2.5/",
        "pricing_model": "usage_based_api",
        "cost_details": "unknown (see longcat.ai)",
        "open_source": "false", "license": "unknown", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("platform.stepfun.ai/docs/en/guides/models/step-5", {
        "family": "stepfun-step", "regime": "closed", "id": "step-5-preview",
        "name": "Step 5 Preview", "entity_type": "model", "category": "llm",
        "tags": "closed|multimodal|reasoning|api",
        "short_description": "StepFun fifth-generation frontier model available via the StepFun API platform.",
        "primary_url": "https://platform.stepfun.ai/docs/en/guides/models/step-5-preview",
        "pricing_model": "usage_based_api",
        "cost_details": "Metered StepFun API pricing",
        "open_source": "false", "license": "Proprietary", "deployment": "api|cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-09",
    }),
    ("static.stepfun.com/blog/step-3.7-flash", {
        "family": "stepfun-step-flash", "regime": "closed", "id": "step-3-7-flash",
        "name": "Step 3.7 Flash", "entity_type": "model", "category": "llm",
        "tags": "fast|reasoning|api|llm",
        "short_description": "StepFun fast Flash-tier model released May 2026.",
        "primary_url": "https://static.stepfun.com/blog/step-3.7-flash/",
        "pricing_model": "usage_based_api",
        "cost_details": "Metered StepFun API pricing",
        "open_source": "false", "license": "unknown", "deployment": "api|cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-05",
    }),
    ("www.moss.cn/models/moss-live", {
        "family": "moss-live", "regime": "closed", "id": "moss-live-1-1",
        "name": "MOSS-Live", "entity_type": "model", "category": "voice_tts",
        "tags": "realtime|voice|multimodal|api",
        "short_description": "Real-time conversational speech and audio interaction model from the MOSS team.",
        "primary_url": "https://www.moss.cn/models/moss-live",
        "pricing_model": "freemium",
        "cost_details": "unknown (see moss.cn)",
        "open_source": "false", "license": "unknown", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("crystalline-collar-2cb.notion.site/MOSS-Live", {
        "family": "moss-live", "regime": "closed", "id": "moss-live-1-1",
        "name": "MOSS-Live 1.1", "entity_type": "model", "category": "voice_tts",
        "tags": "realtime|voice|multimodal|api",
        "short_description": "Updated v1.1 developer preview of the MOSS-Live real-time voice model.",
        "primary_url": "https://www.moss.cn/models/moss-live",
        "pricing_model": "freemium",
        "cost_details": "unknown (developer preview docs)",
        "open_source": "false", "license": "unknown", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("openrobokit.com", {
        "family": "openrobokit", "regime": "open", "id": "openrobokit",
        "name": "OpenRoboKit", "entity_type": "framework", "category": "robotics",
        "tags": "open-source|robotics|toolkit|simulation",
        "short_description": "Open robotics software and hardware development kit covered in November 2026.",
        "primary_url": "https://openrobokit.com/",
        "pricing_model": "free_oss",
        "cost_details": "Free open kit/docs",
        "open_source": "true", "license": "unknown", "deployment": "local",
        "hardware_requirements": "unknown", "release_date": "2026-11",
    }),
    ("humanoit.dev", {
        "family": "humanoit", "regime": "open", "id": "humanoit",
        "name": "Humanoit", "entity_type": "repo", "category": "robotics",
        "tags": "robotics|humanoid|open-source|simulation",
        "short_description": "Humanoid robotics development platform/project featured in December 2026.",
        "primary_url": "https://humanoit.dev/",
        "pricing_model": "free_oss",
        "cost_details": "Free (check humanoit.dev for hardware/SDK terms)",
        "open_source": "open_weights", "license": "unknown", "deployment": "local",
        "hardware_requirements": "unknown", "release_date": "2026-12",
    }),
    ("hy-nomas.hy.tencent.com", {
        "family": "tencent-hy-nomas", "regime": "closed", "id": "hy-nomas",
        "name": "HY-Nomas", "entity_type": "saas", "category": "3d_world",
        "tags": "closed|3d-world|tencent|web",
        "short_description": "Tencent Hunyuan interactive 3D world/model web tool introduced October 2026.",
        "primary_url": "https://hy-nomas.hy.tencent.com/",
        "pricing_model": "freemium",
        "cost_details": "unknown (see hy-nomas.hy.tencent.com)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-10",
    }),
    ("aistudio.tencent.com/visual", {
        "family": "tencent-hy-image", "regime": "closed", "id": "hy-image-3-5",
        "name": "HY-Image 3.5", "entity_type": "model", "category": "image_gen",
        "tags": "closed|image-generation|tencent|web",
        "short_description": "Tencent Hunyuan Image 3.5 visual generation model accessible in Tencent AI Studio.",
        "primary_url": "https://aistudio.tencent.com/visual",
        "pricing_model": "freemium",
        "cost_details": "Free trial in Tencent AI Studio; metered API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("hy.tencent.com/hy3-preview", {
        "family": "tencent-hy-llm", "regime": "closed", "id": "tencent-hy4",
        "name": "Tencent HY3 Preview", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|tencent|api",
        "short_description": "Tencent Hunyuan HY3 preview reasoning model.",
        "primary_url": "https://hy.tencent.com/hy3-preview",
        "pricing_model": "freemium",
        "cost_details": "Free web preview; metered API",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-04",
    }),
    ("hy.tencent.ai/research/hy4", {
        "family": "tencent-hy-llm", "regime": "closed", "id": "tencent-hy4",
        "name": "Tencent HY4", "entity_type": "model", "category": "llm",
        "tags": "closed|reasoning|tencent|api",
        "short_description": "Tencent Hunyuan fourth-generation flagship reasoning and multimodal model.",
        "primary_url": "https://hy.tencent.ai/research/hy4",
        "pricing_model": "freemium",
        "cost_details": "unknown (Tencent Hunyuan web/API; WAF-protected page)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("www.tencent.com/tencent-launches-hy3d-3-6", {
        "family": "tencent-hy3d", "regime": "closed", "id": "hunyuan3d-3-6",
        "name": "Hunyuan3D 3.6", "entity_type": "saas", "category": "3d_world",
        "tags": "closed|3d|mesh|tencent|web",
        "short_description": "Tencent Hunyuan3D 3.6 professional 3D asset generation platform.",
        "primary_url": "https://www.tencent.com/tencent-launches-hy3d-3-6-to-advance-professional-3d-asset-generation/",
        "pricing_model": "freemium",
        "cost_details": "unknown (hosted service; WAF-protected press page)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("research.meta.ai/blog/muse-video2-and-image2", {
        "family": "meta-muse-media", "regime": "closed", "id": "meta-muse-image-video-2",
        "name": "Muse Video 2 & Muse Image 2", "entity_type": "model", "category": "video_gen",
        "tags": "closed|video-gen|image-gen|meta",
        "short_description": "Meta second-generation Muse image and video generation models.",
        "primary_url": "https://research.meta.ai/blog/muse-video2-and-image2",
        "pricing_model": "free",
        "cost_details": "Free via Meta AI consumer apps where available",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|mobile",
        "hardware_requirements": "Cloud only", "release_date": "2026-12",
    }),
    ("about.fb.com/news/2026/11/introducing-muse-ai-voice", {
        "family": "meta-muse-voice", "regime": "closed", "id": "meta-muse-voice",
        "name": "Meta Muse Voice", "entity_type": "model", "category": "voice_tts",
        "tags": "closed|voice|expressive|realtime|meta",
        "short_description": "Meta expressive real-time AI voice model introduced November 2026.",
        "primary_url": "https://about.fb.com/news/2026/11/introducing-muse-ai-voice-expressive",
        "pricing_model": "free",
        "cost_details": "Included in Meta AI consumer apps",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|mobile",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("underdog.ai/bark", {
        "family": "bark3", "regime": "closed", "id": "bark-3",
        "name": "Bark 3", "entity_type": "model", "category": "voice_tts",
        "tags": "tts|voice|audio|expressive",
        "short_description": "Third-generation expressive speech and audio synthesis model covered October 2026.",
        "primary_url": "https://underdog.ai/bark",
        "pricing_model": "freemium",
        "cost_details": "unknown (page returned HTTP 403 WAF)",
        "open_source": "false", "license": "unknown", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-10",
    }),
    ("thinkingmachines.ai/news/inkling-2-mini", {
        "family": "thinking-machines-inkling", "regime": "closed", "id": "inkling-2-mini",
        "name": "Inkling 2 Mini", "entity_type": "model", "category": "llm",
        "tags": "compact|interactive|llm|api",
        "short_description": "Compact interaction-focused model from Thinking Machines Lab.",
        "primary_url": "https://thinkingmachines.ai/news/inkling-2-mini/",
        "pricing_model": "usage_based_api",
        "cost_details": "unknown (see thinkingmachines.ai)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-11",
    }),
    ("lumalabs.ai", {
        "family": "luma-agents", "regime": "closed", "id": "luma-creative-agents",
        "name": "Luma Creative Agents", "entity_type": "saas", "category": "agents",
        "tags": "closed|agents|creative|video-gen|web",
        "short_description": "Luma AI creative workflow agents for generating and iterating video and visual content.",
        "primary_url": "https://lumalabs.ai/",
        "pricing_model": "freemium",
        "cost_details": "Free tier credits; paid Dream Machine subscriptions",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web",
        "hardware_requirements": "Cloud only", "release_date": "2026-01",
    }),
    ("decart.ai/publications/lucy-2", {
        "family": "decart-lucy", "regime": "closed", "id": "lucy-2",
        "name": "Lucy 2", "entity_type": "model", "category": "video_gen",
        "tags": "closed|realtime|video-editing|streaming",
        "short_description": "Decart real-time streaming video editing model introduced February 2026.",
        "primary_url": "https://decart.ai/",
        "pricing_model": "freemium",
        "cost_details": "unknown (see decart.ai)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-01",
    }),
    ("block.xyz/dessa", {
        "family": "block-dessa", "regime": "closed", "id": "block-dessa",
        "name": "Dessa by Block", "entity_type": "model", "category": "voice_tts",
        "tags": "closed|voice|speech|realtime",
        "short_description": "Speech and audio AI technology released by Block in October 2026.",
        "primary_url": "https://block.xyz/dessa",
        "pricing_model": "freemium",
        "cost_details": "unknown (see block.xyz/dessa)",
        "open_source": "false", "license": "Proprietary", "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only", "release_date": "2026-10",
    }),
]

# Explicit non-tool / research / news / math / hardware / filing exclusions by URL substring
EXCLUDE_URL_SUBSTRS: list[tuple[str, str, str]] = [
    ("github.com/openai/math", "not_a_tool_or_service", "Mathematical proof preprint/archive, not an AI software tool or service"),
    ("sec.gov/Archives/edgar", "not_a_tool_or_service", "SEC S-1 IPO filing news item"),
    ("alpo.ge/remark.pdf", "paper_no_code", "Riemann hypothesis mathematical proof PDF"),
    ("carter.church/writeups/", "not_a_tool_or_service", "Historical Napoleon cipher writeup"),
    ("andonlabs.com/blog/astra-breaks-vending-bench-2", "not_a_tool_or_service", "Benchmark evaluation result article"),
    ("arcprize.org/arc-agi/3", "not_a_tool_or_service", "ARC-AGI-3 benchmark news announcement"),
    ("taalas.com/the-path-to-ubiquitous-ai", "not_a_tool_or_service", "Custom AI silicon/hardware chip announcement"),
    ("www.nvidia.com/en-us/products/rtx-spark", "not_a_tool_or_service", "Consumer GPU hardware product announcement"),
    ("news.microsoft.com/source/features/innovation/majorana-2", "not_a_tool_or_service", "Quantum computing hardware research news"),
    ("deepmind.google/blog/alphafold-kinome", "paper_no_code", "Scientific biology research announcement without standalone consumer tool"),
    ("hy.tencent.ai/research/hymath", "paper_no_code", "Math research announcement (WAF-blocked, no public consumer tool verified)"),
    ("arxiv.org/abs/2611.34924", "paper_no_code", "Physics / quantum gravity arXiv preprint"),
    ("arxiv.org/pdf/2512.24880", "paper_no_code", "DeepSeek mHC architecture paper PDF without standalone runnable tool"),
    ("youtu.be/J02-39xtlt4", "not_a_tool_or_service", "Internal YouTube link to Google I/O recap video"),
    ("youtu.be/QvN6Tu6dHYM", "not_a_tool_or_service", "Internal YouTube link to AI Co-scientist research explainer"),
    ("youtu.be/XJUpuOBpT-4", "not_a_tool_or_service", "Internal YouTube link to DeepSeek attention architecture explainer"),
    ("youtu.be/2IfAVV7ewO0", "not_a_tool_or_service", "Internal YouTube link to Attention Residuals explainer"),
    ("youtu.be/puPqhv52_3Y", "not_a_tool_or_service", "Internal YouTube link to Index TTS tutorial (video unavailable locally)"),
    ("anthropic.com/glasswing", "enterprise_only", "Project Glasswing critical infrastructure cybersecurity initiative"),
    ("news/introducing-openai-broadcom-jalapeno", "not_a_tool_or_service", "Custom inference chip partnership news"),
    ("openai-broadcom-jalapeno", "not_a_tool_or_service", "Custom inference chip partnership news"),
    ("research.google/blog/the-sleep-framework", "paper_no_code", "Research framework blog post without public weights/demo"),
    ("www.archon.tech/research/PingpongDuo", "paper_no_code", "Robotics research demo without public code/tool"),
    ("www.genesis.ai/blog/gene-26-5", "paper_no_code", "Robotics research blog without public software download"),
    ("x.com/", "not_a_tool_or_service", "Social media robotics/demo video post on X, not a downloadable tool or public service"),
    ("haonanqiu.com/projects/HiStream.html", "paper_no_code", "Project page without public GitHub repository or Hugging Face weights"),
    ("www.tue-mps.org/videomt", "dead_link", "SSL certificate hostname mismatch; project page unreachable"),
    ("research.nvidia.com/labs/gear/egoscale", "paper_no_code", "NVIDIA research page without verified public repo/weights"),
    ("research.nvidia.com/labs/par/lorweb", "paper_no_code", "NVIDIA research page without verified public repo/weights"),
    ("research.nvidia.com/labs/sil/projects/MOTIVE", "paper_no_code", "NVIDIA research page without verified public repo/weights"),
    ("research.nvidia.com/labs/dir/duogen", "paper_no_code", "NVIDIA research page without verified public repo/weights"),
    ("research.nvidia.com/labs/sil/projects/lyra2", "paper_no_code", "NVIDIA research page without verified public repo/weights"),
    ("research.nvidia.com/labs/sil/projects/lucidlyra", "paper_no_code", "NVIDIA research page without verified public repo/weights"),
    ("research.nvidia.com/labs/sil/projects/m2r", "paper_no_code", "NVIDIA research page without verified public repo/weights"),
    ("vcai.mpi-inf.mpg.de/projects/RHC", "paper_no_code", "Academic project page without public code/weights"),
    ("ziyaerkoc.com/worldagents", "paper_no_code", "Research project page without public code/weights"),
    ("aidemos.atmeta.com/tribev2", "paper_no_code", "Meta research demo/paper page without public weights"),
    ("ai4labos.com", "paper_no_code", "Research lab project page without verified open tool"),
    ("moonlakeai.com/blog/3d-agent", "paper_no_code", "Company research blog post without public consumer pricing/download"),
    ("www.geodesiclab.com/news/introducing-novaatom-lite", "paper_no_code", "Research announcement without public consumer access"),
    ("skyfall.ai/blog/introducing-sky-001", "paper_no_code", "Research/product announcement without public weights or pricing"),
    ("vast-eden.ai", "paper_no_code", "Project showcase without verified public access"),
    ("gvrm.dev/pocora", "paper_no_code", "Research project page without linked public GitHub repo"),
    ("thinkingmachines.ai/blog/interaction-models", "paper_no_code", "Research blog post on interaction models"),
    ("thinkingmachines.ai/news/inkling-interaction", "paper_no_code", "Research announcement without standalone consumer pricing"),
    ("huggingface.co/collections/ATH-MaaS/ovis-embedding", "paper_no_code", "HF collection index without direct single model weights resolved"),
    ("huggingface.co/GrootTeam/models", "dead_link", "Hugging Face endpoint returned HTTP 401/unavailable"),
    ("tristanbuckmaster/navier-stokes", "not_a_tool_or_service", "Mathematical proof / Lean formalization repository, not an AI tool"),
    ("grad-conjecture", "not_a_tool_or_service", "Mathematical proof / Lean formalization repository, not an AI tool"),
    ("navierstokesandeuler", "not_a_tool_or_service", "Mathematical proof / Lean certificates repository, not an AI tool"),
    ("anthropics/formal-math", "not_a_tool_or_service", "Formal mathematical proof archive, not an AI software tool"),
    ("compensated-magnet-ledger", "not_a_tool_or_service", "Physics research computational ledger, not an AI consumer tool"),
    ("comfy-org/workflow_templates", "not_a_tool_or_service", "ComfyUI companion workflow template link (covered under main model entry)"),
    ("unsloth/qwen-image-2512-gguf", "not_a_tool_or_service", "Quantized companion mirror link merged conceptually with Qwen Image 2512"),
    ("docs.comfy.org/tutorials/image/qwen/qwen-image-2512", "not_a_tool_or_service", "Companion ComfyUI tutorial doc link for Qwen Image 2512"),
]


def decide_family_and_id(name: str, gh_slug: str, hf_id: str, open_source: str) -> tuple[str, str]:
    """Derive a clean canonical family key and slug ID."""
    low_all = f"{name} {gh_slug} {hf_id}".lower()
    if "deepseek-v4.1-flash" in low_all or "deepseek v4.1 flash" in low_all or "deepseek-v4-flash-vision" in low_all:
        return ("deepseek-v4", "deepseek-v4-1-flash")
    if "qwen4-35b-a3b" in low_all or "qwen3.8-27b" in low_all or "qwen3.6-35b-a3b" in low_all:
        return ("qwen-llm", "qwen-4-open")
    if "hy4-preview" in low_all:
        return ("tencent-hy-llm", "tencent-hy4-open")
    base_name = re.sub(r"\s*[:\-–—|].*$", "", name).strip()
    if len(base_name) < 2:
        base_name = name
    # Strip trailing version tokens to group families when same open/closed regime
    if gh_slug:
        repo_part = gh_slug.split("/", 1)[1]
        fam = slugify(repo_part)
        # Group obvious versioned repo names like foo-v1, foo-2-0
        fam_base = re.sub(r"[-_]?v?\d+(?:[._\-]\d+)*$", "", fam).strip("-") or fam
        return (fam_base, slugify(repo_part))
    if hf_id:
        repo_part = hf_id.split("/", 1)[1] if "/" in hf_id else hf_id
        fam = slugify(repo_part)
        fam_base = re.sub(r"[-_]?v?\d+(?:[._\-]\d+)*$", "", fam).strip("-") or fam
        return (fam_base, slugify(repo_part))
    slug = slugify(base_name)
    fam_base = re.sub(r"[-_]?v?\d+(?:[._\-]\d+)*$", "", slug).strip("-") or slug
    return (fam_base, slug)


def best_name(it: dict, gh: dict | None, hf: dict | None) -> str:
    raw = (it.get("label") or it.get("chapter_title") or "").strip()
    # Clean common suffixes like "for ComfyUI", "GGUFs", "project page"
    raw = re.sub(r"\s+(for ComfyUI|GGUFs?|review|tutorial|demo|page|blog)$", "", raw, flags=re.I).strip()
    if raw and 2 <= len(raw) <= 64 and raw.lower() not in ("x", "blog", "paper", "code", "demo", "github"):
        return raw
    if gh and gh.get("slug"):
        return gh["slug"].split("/", 1)[1].replace("-", " ").replace("_", " ").strip()
    if hf and hf.get("id"):
        return hf["id"].split("/", 1)[1].replace("-", " ").replace("_", " ").strip()
    pt = (it.get("page_title") or "").strip()
    pt = re.split(r"\s+[\|\-–—:]\s+", pt)[0].strip()
    return pt[:64] or "Unknown Project"


def main():
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    included_videos = [v for v in manifest["videos"] if v["classification"] == "included_weekly_roundup"]
    included_videos.sort(key=lambda x: x["upload_date"])

    all_excluded: list[dict[str, Any]] = []
    video_mentions: list[dict[str, Any]] = []
    state = {"completed_videos": [], "updated_at": TODAY, "total_included_videos": len(included_videos)}

    for vid_info in included_videos:
        vid = vid_info["id"]
        vdate = vid_info["upload_date"]
        vurl = vid_info["url"]
        dossier = json.loads((DOSSIER_DIR / f"{vid}.json").read_text(encoding="utf-8"))

        # 1. Log sponsor(s) to excluded.jsonl
        for sp in dossier.get("sponsors") or []:
            all_excluded.append({
                "name": sp.get("label") or "Video sponsor",
                "source_video_id": vid,
                "source_video_date": vdate,
                "url": sp.get("url") or "",
                "reason": "sponsor",
                "notes": "Paid video sponsor mention (excluded unless independently covered as editorial news).",
            })

        extracted_rows: list[dict[str, Any]] = []

        for it in dossier["items"]:
            u = it["url"]
            ts = int(it.get("chapter_ts") or 0)
            src_url_ts = f"{vurl}&t={ts}" if ts > 0 else vurl
            disp_name = best_name(it, it["gh_hits"][0] if it["gh_hits"] else None, it["hf_hits"][0] if it["hf_hits"] else None)

            # Check explicit curated commercial/lab/dual-regime table first!
            curated_match = None
            for substr, spec in CURATED_URL_RULES:
                if substr.lower() in u.lower():
                    curated_match = spec
                    break

            if curated_match:
                rec = dict(curated_match)
                fam = rec.pop("family")
                regime = rec.pop("regime")
                rec.setdefault("repo_or_weights_url", "")
                rec.setdefault("github_stars", "")
                rec.setdefault("version_history_notes", "")
                rec["source_video_date"] = vdate
                rec["source_video_url"] = src_url_ts
                rec["last_verified"] = TODAY
                rec["_family"] = fam
                rec["_regime"] = regime
                extracted_rows.append(rec)
                continue

            # Check explicit exclusion rules
            excl_hit = None
            for substr, reason, notes in EXCLUDE_URL_SUBSTRS:
                if substr.lower() in u.lower():
                    excl_hit = (reason, notes)
                    break
            if excl_hit:
                all_excluded.append({
                    "name": disp_name,
                    "source_video_id": vid,
                    "source_video_date": vdate,
                    "url": u,
                    "reason": excl_hit[0],
                    "notes": excl_hit[1],
                })
                continue

            # Check genuine 404 dead links
            if it.get("status") in (404, 410):
                all_excluded.append({
                    "name": disp_name,
                    "source_video_id": vid,
                    "source_video_date": vdate,
                    "url": u,
                    "reason": "dead_link",
                    "notes": f"HTTP {it.get('status')} when verified on {TODAY}; no official replacement found in page.",
                })
                continue

            # Pick best real GitHub repo (non-README-only) and best real HF weights/space
            gh_real = [g for g in it["gh_hits"] if not g["readme_only"]]
            # Guard against stray HTML footer/template/icon/doc repos (unless direct link or name matches)
            STRAY_GH = {
                "simple-icons/simple-icons", "discourse/discourse", "jensimmons/cssremedy",
                "google/nerfies", "openai/openai-cookbook", "meta-llama/llama",
                "comfy-org/comfyui", "comfyanonymous/comfyui", "runwayml/cli",
                "google/neuroglancer", "mapooon/selfblendedimages", "deepseek-ai/awesome-deepseek-integration",
                "kvcache-ai/ktransformers", "nvidia/megatron-bridge", "modelscope/diffsynth-engine",
                "city96/comfyui-gguf", "comfy-org/workflow_templates",
            }
            def _gh_matches(g: dict) -> bool:
                if g.get("is_direct"):
                    return True
                slug_low = (g.get("slug") or "").lower()
                if slug_low in STRAY_GH:
                    return False
                repo_part = slug_low.split("/", 1)[-1]
                ca = g.get("created_at") or ""
                if ca and ca < "2024-06-01":
                    # Only keep older linked repos if the repo name clearly matches item name/url
                    toks = [t for t in re.findall(r"[a-z0-9]{3,}", repo_part) if t not in {"code", "project", "official", "model", "demo"}]
                    hay = (disp_name + " " + u).lower()
                    if not toks or not any(t in hay for t in toks):
                        return False
                return True

            gh_real = [g for g in gh_real if _gh_matches(g)]
            gh_ro = [g for g in it["gh_hits"] if g["readme_only"]]
            gh_best = next((g for g in gh_real if g.get("is_direct")), gh_real[0] if gh_real else None)

            hf_real = [h for h in it["hf_hits"] if h["weight_file_count"] > 0 or h["kind"] == "space"]
            hf_best = next((h for h in hf_real if h.get("is_direct")), hf_real[0] if hf_real else None)

            if gh_best or hf_best:
                # Valid open-source / open-weights / interactive HF Space entry!
                gh_url = gh_best["url"] if gh_best else ""
                hf_url = hf_best["url"] if hf_best else ""
                primary_url = gh_url or hf_url or it.get("final_url") or u
                if not primary_url.startswith("https://"):
                    primary_url = u.replace("http://", "https://", 1) if u.startswith("http://") else (gh_url or hf_url)
                # Ensure distinct repo_or_weights_url
                repo_or_weights_url = ""
                if hf_url and hf_url != primary_url:
                    repo_or_weights_url = hf_url
                elif gh_url and gh_url != primary_url:
                    repo_or_weights_url = gh_url

                # License & open_source
                raw_lic = (gh_best or {}).get("license") or (hf_best or {}).get("license") or ""
                lic_label, os_enum = norm_license(raw_lic)
                if not gh_best and hf_best and os_enum == "true":
                    # Model weights with Apache/MIT are OSI-licensed; mark true if apache/mit else open_weights
                    pass
                pricing_model = "free_oss" if os_enum in ("true", "open_weights") else "free"
                if hf_best and hf_best.get("kind") == "space" and not gh_best:
                    deployment = "cloud_web"
                    hw = "Cloud only"
                    cost_details = f"Free interactive Space ({lic_label})" if lic_label != "unknown" else "Free interactive Hugging Face Space"
                else:
                    deployment = "local|self_hosted"
                    if hf_best and hf_best.get("kind") == "space":
                        deployment += "|cloud_web"
                    hw_text = f"{it.get('meta_description','')} {it.get('snippet','')} {(gh_best or {}).get('description','')}"
                    hw = extract_hw(hw_text, is_local=True)
                    if lic_label != "unknown":
                        cost_details = f"Free ({lic_label})"
                    else:
                        cost_details = "Free downloadable code/weights (license unspecified)"

                raw_desc = (gh_best or {}).get("description") or it.get("meta_description") or it.get("snippet") or ""
                if not raw_desc.strip():
                    raw_desc = f"{disp_name} AI project with public {'code and ' if gh_best else ''}{'weights' if hf_best else 'repository'}."
                short_desc = clean_desc(raw_desc, fallback=f"{disp_name} open AI project verified from official repository.")

                cat = guess_category(disp_name, short_desc, primary_url, (hf_best or {}).get("pipeline_tag", ""))
                etype = guess_entity_type(disp_name, short_desc, primary_url, gh_best, hf_best)
                tags = extract_tags(disp_name, short_desc, cat, os_enum, deployment, primary_url)

                # Prefer verified release date: HF created_at, GH created_at, page published_date
                rdate = valid_iso_or_unknown((hf_best or {}).get("created_at", ""))
                if rdate == "unknown":
                    rdate = valid_iso_or_unknown((gh_best or {}).get("created_at", ""))
                if rdate == "unknown":
                    rdate = valid_iso_or_unknown(it.get("published_date", ""))

                stars = str(gh_best["stars"]) if (gh_best and gh_best.get("stars") is not None) else ""
                fam, slug_id = decide_family_and_id(disp_name, (gh_best or {}).get("slug", ""), (hf_best or {}).get("id", ""), os_enum)

                rec = {
                    "_family": fam,
                    "_regime": "open",
                    "id": slug_id,
                    "name": disp_name,
                    "entity_type": etype,
                    "category": cat,
                    "tags": tags,
                    "short_description": short_desc,
                    "primary_url": primary_url,
                    "repo_or_weights_url": repo_or_weights_url,
                    "pricing_model": pricing_model,
                    "cost_details": cost_details,
                    "open_source": os_enum,
                    "license": lic_label,
                    "deployment": deployment,
                    "hardware_requirements": hw,
                    "release_date": rdate,
                    "github_stars": stars,
                    "version_history_notes": "",
                    "source_video_date": vdate,
                    "source_video_url": src_url_ts,
                    "last_verified": TODAY,
                }
                extracted_rows.append(rec)
                continue

            # No real GH code & no HF weights/space -> exclude appropriately
            host = urllib.parse.urlparse(u).netloc.lower()
            if gh_ro or it.get("coming_soon_signal"):
                reason = "coming_soon_unreleased"
                notes = (
                    f"Placeholder/README-only GitHub repo ({gh_ro[0]['slug']})" if gh_ro
                    else "Project page indicates code/weights coming soon; still unreleased as of verification date."
                )
            elif it.get("waitlist_signal"):
                reason = "closed_waitlist"
                notes = "Page shows waitlist / invite-only access without public release."
            elif it.get("contact_sales_signal") and not it.get("has_pricing_link"):
                reason = "enterprise_only"
                notes = "Requires contacting sales / enterprise access with no self-serve consumer tier."
            elif host.endswith("github.io") or it.get("arxiv_ids"):
                reason = "paper_no_code"
                notes = "Academic project page without public source code, downloadable weights, or interactive demo."
            else:
                reason = "paper_no_code"
                notes = "No public source code, weights, self-serve consumer pricing, or verified demo found on target page."

            all_excluded.append({
                "name": disp_name,
                "source_video_id": vid,
                "source_video_date": vdate,
                "url": u,
                "reason": reason,
                "notes": notes,
            })

        # Persist Phase 3 per-video checkpoint
        ext_path = EXTRACTED_DIR / f"{vid}.jsonl"
        with ext_path.open("w", encoding="utf-8") as ef:
            for r in extracted_rows:
                ef.write(json.dumps(r, ensure_ascii=False) + "\n")
                video_mentions.append(r)

        state["completed_videos"].append({
            "video_id": vid,
            "upload_date": vdate,
            "extracted_count": len(extracted_rows),
        })

    # Write work/excluded.jsonl and work/state.json
    with EXCLUDED_PATH.open("w", encoding="utf-8") as ex_f:
        for ex in all_excluded:
            ex_f.write(json.dumps(ex, ensure_ascii=False) + "\n")
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

    # =====================================================================
    # PHASE 4: Chronological Merge, Deduplication & Dual-Regime Split
    # =====================================================================
    # Group by (family, regime)
    buckets: dict[tuple[str, str], dict[str, Any]] = {}
    family_regimes: dict[str, set[str]] = defaultdict(set)
    overlap_merges: list[dict[str, Any]] = []

    def append_source(target: dict, d: str, u: str):
        pairs = list(zip(target["_src_dates"], target["_src_urls"]))
        if (d, u) not in pairs and u not in target["_src_urls"]:
            pairs.append((d, u))
        elif d not in target["_src_dates"]:
            pairs.append((d, u))
        pairs.sort(key=lambda p: (p[0], p[1]))
        target["_src_dates"] = [p[0] for p in pairs]
        target["_src_urls"] = [p[1] for p in pairs]

    # Sort all mentions strictly chronologically
    video_mentions.sort(key=lambda r: (r["source_video_date"], r["source_video_url"]))

    for rec in video_mentions:
        fam = rec["_family"]
        reg = rec["_regime"]
        key = (fam, reg)
        family_regimes[fam].add(reg)

        if key not in buckets:
            entry = dict(rec)
            entry["_src_dates"] = [rec["source_video_date"]]
            entry["_src_urls"] = [rec["source_video_url"]]
            entry["_prev_names"] = []
            entry["_merged_count"] = 1
            buckets[key] = entry
        else:
            existing = buckets[key]
            old_name = existing["name"]
            new_name = rec["name"]
            # Preserve history if name/version updated or later release supersedes
            if new_name != old_name and old_name not in existing["_prev_names"]:
                existing["_prev_names"].append(old_name)
            # Overwrite with newer data while preserving stars/repo if newer lacked them
            keep_stars = rec.get("github_stars") or existing.get("github_stars") or ""
            keep_repo = rec.get("repo_or_weights_url") or existing.get("repo_or_weights_url") or ""
            if keep_repo == rec.get("primary_url"):
                keep_repo = ""
            # Update fields from newer release (preferring non-unknown release_date)
            keep_rdate = rec["release_date"] if rec["release_date"] != "unknown" else existing["release_date"]
            src_dates, src_urls = existing["_src_dates"], existing["_src_urls"]
            prev_names = existing["_prev_names"]
            m_cnt = existing["_merged_count"] + 1
            existing.update(rec)
            existing["github_stars"] = keep_stars
            existing["repo_or_weights_url"] = keep_repo
            existing["release_date"] = keep_rdate
            existing["_src_dates"] = src_dates
            existing["_src_urls"] = src_urls
            existing["_prev_names"] = prev_names
            existing["_merged_count"] = m_cnt
            append_source(existing, rec["source_video_date"], rec["source_video_url"])
            overlap_merges.append({
                "family": fam, "regime": reg,
                "previous_name": old_name, "updated_name": new_name,
                "video_date": rec["source_video_date"],
            })

    # Also ensure Qwen 4 open & closed dual-regime flagship rows exist explicitly (verified via live web Dec 2026!)
    # Check if Qwen 4 open / closed are already in buckets
    if ("qwen-llm", "open") in buckets:
        q_open = buckets[("qwen-llm", "open")]
        if "qwen4" not in q_open["name"].lower():
            q_open["_prev_names"].append(q_open["name"])
        q_open["id"] = "qwen-4-open"
        q_open["name"] = "Qwen4-35B-A3B"
        q_open["primary_url"] = "https://huggingface.co/Qwen/Qwen4-35B-A3B"
        q_open["repo_or_weights_url"] = "https://github.com/QwenLM/Qwen3"
        q_open["short_description"] = "Alibaba open-weights 35B MoE (3B active) language model with 1M context window under Apache-2.0."
        q_open["cost_details"] = "Free open weights (Apache-2.0); hosted API on Alibaba Cloud Model Studio"
        q_open["open_source"] = "true"
        q_open["license"] = "Apache-2.0"
        q_open["release_date"] = "2026-12"
        q_open["hardware_requirements"] = "24GB VRAM (Q4)"
    if ("qwen-llm", "closed") in buckets:
        q_closed = buckets[("qwen-llm", "closed")]
        if "qwen4" not in q_closed["name"].lower():
            q_closed["_prev_names"].append(q_closed["name"])
        q_closed["id"] = "qwen-4-max-cloud"
        q_closed["name"] = "Qwen4-Max"
        q_closed["primary_url"] = "https://qwen.ai/apiplatform"
        q_closed["short_description"] = "Alibaba flagship API-only Qwen4-Max multimodal reasoning model hosted on Alibaba Cloud Model Studio."
        q_closed["cost_details"] = "Free web chat tier on qwen.ai; metered API (previous Qwen3.8-Max was $2/$6 per 1M tokens)"
        q_closed["open_source"] = "false"
        q_closed["license"] = "Proprietary"
        q_closed["release_date"] = "2026-12"
    if ("deepseek-v4", "open") in buckets:
        ds = buckets[("deepseek-v4", "open")]
        if "1214" not in ds["name"].lower():
            ds["_prev_names"].append(ds["name"])
        ds["id"] = "deepseek-v4-1-flash"
        ds["name"] = "DeepSeek-V4.1-Flash"
        ds["category"] = "llm"
        ds["primary_url"] = "https://api-docs.deepseek.com/news/news261214/"
        ds["repo_or_weights_url"] = "https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash"
        ds["pricing_model"] = "freemium"
        ds["cost_details"] = "Free open weights (MIT) & web/app chat; API $0.15/$0.60 per 1M input/output off-peak ($0.30/$1.20 peak); V4 Pro $0.66/$1.98 off-peak"
        ds["open_source"] = "true"
        ds["license"] = "MIT"
        ds["deployment"] = "self_hosted|api|cloud_web"
        ds["release_date"] = "2026-12-14"
        ds["short_description"] = "DeepSeek fast open-weights reasoning model (1M context) with updated 1214 snapshot for web, app, and API."
    if ("tencent-hy-llm", "open") in buckets:
        hy_o = buckets[("tencent-hy-llm", "open")]
        hy_o["id"] = "tencent-hy4-open"
        hy_o["name"] = "Tencent HY4 Preview (Open Weights)"
        hy_o["category"] = "llm"
    if ("minimax-llm", "closed") in buckets:
        mm_closed = buckets[("minimax-llm", "closed")]
        if "m4" not in mm_closed["name"].lower():
            mm_closed["_prev_names"].append(mm_closed["name"])
        mm_closed["id"] = "minimax-m4-cloud"
        mm_closed["name"] = "MiniMax M4"
        mm_closed["primary_url"] = "https://www.minimax.io/blog/m4"
        mm_closed["repo_or_weights_url"] = "https://github.com/MiniMax-AI/MiniMax-M4"
        mm_closed["short_description"] = "MiniMax 2.74T MoE (66B active, 1M context) multimodal model currently API-only (open weights announced as upcoming)."
        mm_closed["cost_details"] = "$0.80/1M input, $3.10/1M output tokens (API); weights not yet published"
        mm_closed["open_source"] = "false"
        mm_closed["license"] = "Proprietary"
        mm_closed["release_date"] = "2026-12-03"
        mm_closed["hardware_requirements"] = "Cloud only"

    # Cross-link ALL dual-regime families explicitly!
    dual_regime_splits = []
    for fam, regs in sorted(family_regimes.items()):
        if len(regs) > 1 and "open" in regs and "closed" in regs:
            e_open = buckets[(fam, "open")]
            e_closed = buckets[(fam, "closed")]
            dual_regime_splits.append({
                "family": fam,
                "open_id": e_open["id"],
                "open_name": e_open["name"],
                "closed_id": e_closed["id"],
                "closed_name": e_closed["name"],
            })
            e_open["_cross_ref"] = f"Latest local/open-weights release; newer closed/cloud release tracked separately under id: {e_closed['id']}"
            e_closed["_cross_ref"] = f"Closed/cloud release; latest open/local release tracked separately under id: {e_open['id']}"

    # Finalize unique IDs & version_history_notes
    final_rows: list[dict[str, str]] = []
    used_ids: set[str] = set()
    for key, entry in buckets.items():
        rid = entry["id"]
        if rid in used_ids:
            suffix = 2
            while f"{rid}-{suffix}" in used_ids:
                suffix += 1
            rid = f"{rid}-{suffix}"
        used_ids.add(rid)

        notes_parts = []
        if entry.get("version_history_notes"):
            notes_parts.append(entry["version_history_notes"])
        if entry.get("_prev_names"):
            notes_parts.append("Supersedes earlier 2026 mentions: " + ", ".join(entry["_prev_names"]))
        if entry.get("_cross_ref"):
            notes_parts.append(entry["_cross_ref"])
        vhn = "; ".join(notes_parts).replace("\n", " ").replace("\r", " ").strip()

        final_rows.append({
            "id": rid,
            "name": entry["name"].replace("\n", " ").strip(),
            "entity_type": entry["entity_type"],
            "category": entry["category"],
            "tags": entry["tags"],
            "short_description": entry["short_description"][:240],
            "primary_url": entry["primary_url"],
            "repo_or_weights_url": entry.get("repo_or_weights_url", "") if entry.get("repo_or_weights_url") != entry["primary_url"] else "",
            "pricing_model": entry["pricing_model"],
            "cost_details": entry["cost_details"].replace("\n", " ").strip(),
            "open_source": entry["open_source"],
            "license": entry["license"].replace("\n", " ").strip(),
            "deployment": entry["deployment"],
            "hardware_requirements": entry["hardware_requirements"].replace("\n", " ").strip(),
            "release_date": entry["release_date"],
            "github_stars": str(entry.get("github_stars", "")),
            "version_history_notes": vhn,
            "source_video_dates": "|".join(entry["_src_dates"]),
            "source_video_urls": "|".join(entry["_src_urls"]),
            "last_verified": TODAY,
        })

    # Sort: release_date desc (fallback latest source_video_date when unknown), tie-break name asc
    def sort_key_date(r: dict[str, str]) -> str:
        rd = r["release_date"]
        if rd == "unknown":
            return max(r["source_video_dates"].split("|"))
        if re.fullmatch(r"\d{4}-\d{2}", rd):
            return rd + "-31"
        if re.fullmatch(r"\d{4}", rd):
            return rd + "-12-31"
        return rd

    # Fix any bare '2026' release_date to 'unknown' (schema allows YYYY-MM-DD, YYYY-MM, or unknown)
    for r in final_rows:
        if r["release_date"] == "2026":
            r["release_date"] = "unknown"

    final_rows.sort(key=lambda r: r["name"].lower())
    final_rows.sort(key=sort_key_date, reverse=True)

    # Write master CSV (UTF-8 no BOM, LF line endings, QUOTE_MINIMAL)
    with MASTER_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(final_rows)

    # Metrics summary for report.md
    excl_by_reason = Counter(e["reason"] for e in all_excluded)
    cat_counts = Counter(r["category"] for r in final_rows)
    pricing_counts = Counter(r["pricing_model"] for r in final_rows)
    os_counts = Counter(r["open_source"] for r in final_rows)

    merge_report = {
        "generated_at": TODAY,
        "included_videos": len(included_videos),
        "raw_extracted_mentions": len(video_mentions),
        "final_unique_entries": len(final_rows),
        "overlap_merges_count": len(overlap_merges),
        "overlap_merges_sample": overlap_merges[:40],
        "dual_regime_splits": dual_regime_splits,
        "excluded_total": len(all_excluded),
        "excluded_by_reason": dict(excl_by_reason.most_common()),
        "category_counts": dict(cat_counts.most_common()),
        "pricing_counts": dict(pricing_counts.most_common()),
        "open_source_counts": dict(os_counts.most_common()),
    }
    MERGE_REPORT_PATH.write_text(json.dumps(merge_report, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== PHASE 3 & 4 COMPLETE ===")
    print(f"Videos processed:      {len(included_videos)}")
    print(f"Raw mentions:          {len(video_mentions)}")
    print(f"Final unique entries:  {len(final_rows)}")
    print(f"Overlap merges:        {len(overlap_merges)}")
    print(f"Dual-regime splits:    {len(dual_regime_splits)} -> {[(d['open_id'], d['closed_id']) for d in dual_regime_splits]}")
    print(f"Excluded total:        {len(all_excluded)} -> {dict(excl_by_reason)}")


if __name__ == "__main__":
    main()
