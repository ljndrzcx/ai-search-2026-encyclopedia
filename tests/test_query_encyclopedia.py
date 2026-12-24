"""Automated tests for query_encyclopedia.py and ai_search_2026_encyclopedia.csv."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "query_encyclopedia.py"
MASTER_CSV = ROOT / "ai_search_2026_encyclopedia.csv"

sys.path.insert(0, str(ROOT))
import query_encyclopedia as qe  # noqa: E402


SAMPLE_ROWS = [
    {
        "id": "alpha-video-open",
        "name": "AlphaVideo 2.0",
        "entity_type": "model",
        "category": "video_gen",
        "tags": "open-weights|video-editing|comfyui|local",
        "short_description": "Open-weights video generation and editing model runnable locally with ComfyUI support.",
        "primary_url": "https://example.org/alphavideo",
        "repo_or_weights_url": "https://github.com/example/alphavideo",
        "pricing_model": "free_oss",
        "cost_details": "Free (Apache-2.0)",
        "open_source": "true",
        "license": "Apache-2.0",
        "deployment": "local|self_hosted",
        "hardware_requirements": "16GB VRAM (Q4)",
        "release_date": "2026-08-10",
        "github_stars": "4200",
        "version_history_notes": "Supersedes AlphaVideo 1.0; newer closed release tracked separately under id: alpha-video-cloud",
        "source_video_dates": "2026-08-16",
        "source_video_urls": "https://www.youtube.com/watch?v=62HSUsS0ypo&t=120",
        "last_verified": "2026-12-24",
    },
    {
        "id": "alpha-video-cloud",
        "name": "AlphaVideo 3.0 Cloud",
        "entity_type": "saas",
        "category": "video_gen",
        "tags": "closed|cloud|video-editing",
        "short_description": "Hosted video generation service with extended duration and audio sync.",
        "primary_url": "https://example.com/alphavideo-cloud",
        "repo_or_weights_url": "",
        "pricing_model": "paid_consumer",
        "cost_details": "Starter $15/mo; Pro $40/mo",
        "open_source": "false",
        "license": "Proprietary",
        "deployment": "cloud_web|api",
        "hardware_requirements": "Cloud only",
        "release_date": "2026-11-05",
        "github_stars": "",
        "version_history_notes": "Cloud-only successor; latest open release tracked separately under id: alpha-video-open",
        "source_video_dates": "2026-11-08",
        "source_video_urls": "https://www.youtube.com/watch?v=9RIK3A24ZxA&t=300",
        "last_verified": "2026-12-24",
    },
    {
        "id": "beta-llm-weights",
        "name": "BetaLLM 14B",
        "entity_type": "model",
        "category": "llm",
        "tags": "open-weights|reasoning|coding",
        "short_description": "Compact reasoning language model with downloadable weights and API endpoint.",
        "primary_url": "https://example.org/betallm",
        "repo_or_weights_url": "https://huggingface.co/example/BetaLLM-14B",
        "pricing_model": "freemium",
        "cost_details": "Weights free (custom license); hosted API free tier + $0.30/1M tokens",
        "open_source": "open_weights",
        "license": "Custom Non-Commercial",
        "deployment": "local|api",
        "hardware_requirements": "10GB VRAM (Q4)",
        "release_date": "2026-04-15",
        "github_stars": "850",
        "version_history_notes": "Initial 2026 release.",
        "source_video_dates": "2026-04-19",
        "source_video_urls": "https://www.youtube.com/watch?v=G8fqduzB5lc&t=90",
        "last_verified": "2026-12-24",
    },
    {
        "id": "gamma-tts-api",
        "name": "GammaVoice API",
        "entity_type": "api",
        "category": "voice_tts",
        "tags": "tts|realtime|voice-cloning",
        "short_description": "Low-latency streaming text-to-speech API for consumer applications.",
        "primary_url": "https://example.com/gammavoice",
        "repo_or_weights_url": "",
        "pricing_model": "usage_based_api",
        "cost_details": "$0.015 per 1k characters",
        "open_source": "false",
        "license": "Proprietary",
        "deployment": "api",
        "hardware_requirements": "Cloud only",
        "release_date": "2026-06",
        "github_stars": "",
        "version_history_notes": "",
        "source_video_dates": "2026-06-14",
        "source_video_urls": "https://www.youtube.com/watch?v=SxiRANj0xLs&t=500",
        "last_verified": "2026-12-24",
    },
    {
        "id": "delta-rag-cli",
        "name": "DeltaRAG",
        "entity_type": "cli",
        "category": "search_rag",
        "tags": "rag|local|cli|coding",
        "short_description": "Free open-source local document indexing and retrieval command-line tool.",
        "primary_url": "https://github.com/example/deltarag",
        "repo_or_weights_url": "",
        "pricing_model": "free_oss",
        "cost_details": "Free (MIT)",
        "open_source": "true",
        "license": "MIT",
        "deployment": "local|cli",
        "hardware_requirements": "CPU only",
        "release_date": "unknown",
        "github_stars": "120",
        "version_history_notes": "",
        "source_video_dates": "2026-02-08",
        "source_video_urls": "https://www.youtube.com/watch?v=-D7o3E0eBf4&t=400",
        "last_verified": "2026-12-24",
    },
    {
        "id": "epsilon-music-free",
        "name": "EpsilonMusic",
        "entity_type": "app",
        "category": "audio_music",
        "tags": "music|free|web",
        "short_description": "Free browser-based music generation studio for individual creators.",
        "primary_url": "https://example.com/epsilonmusic",
        "repo_or_weights_url": "",
        "pricing_model": "free",
        "cost_details": "Free web tier",
        "open_source": "false",
        "license": "Proprietary",
        "deployment": "cloud_web",
        "hardware_requirements": "Cloud only",
        "release_date": "2026-03-01",
        "github_stars": "",
        "version_history_notes": "",
        "source_video_dates": "2026-03-08",
        "source_video_urls": "https://www.youtube.com/watch?v=KRE8JqTAEQk&t=200",
        "last_verified": "2026-12-24",
    },
]


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=qe.COLUMNS, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        w.writerows(rows)


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )


class TestQueryEncyclopediaFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.csv_path = self.tmpdir / "test.csv"
        self.cache_path = self.tmpdir / "cache.sqlite"
        write_csv(self.csv_path, SAMPLE_ROWS)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _base(self) -> tuple[str, ...]:
        return ("--csv", str(self.csv_path), "--cache", str(self.cache_path))

    def test_validate_ok(self) -> None:
        res = run_cli("validate", *self._base())
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Validation OK: 6 rows", res.stdout)

    def test_validate_catches_errors(self) -> None:
        bad = dict(SAMPLE_ROWS[0])
        bad["id"] = "INVALID ID!"
        bad["category"] = "nonexistent"
        bad["short_description"] = "x" * 245
        bad["primary_url"] = "http://insecure.example.com"
        bad["github_stars"] = "12k"
        bad["release_date"] = "2026-13-40"
        bad["tags"] = "single"
        bad_csv = self.tmpdir / "bad.csv"
        write_csv(bad_csv, [bad])
        res = run_cli("validate", "--csv", str(bad_csv), "--cache", str(self.cache_path))
        self.assertEqual(res.returncode, 1)
        for token in ("invalid slug", "invalid category", "length 245", "invalid primary_url", "invalid github_stars", "invalid release_date", "tags must have 2-6"):
            self.assertIn(token, res.stderr)

    def test_summary_and_facets(self) -> None:
        s_txt = run_cli("summary", *self._base())
        self.assertEqual(s_txt.returncode, 0, s_txt.stderr)
        self.assertIn("Total entries: 6", s_txt.stdout)
        self.assertIn("video_gen=2", s_txt.stdout)

        s_json = run_cli("summary", "--format", "json", *self._base())
        data = json.loads(s_json.stdout)
        self.assertEqual(data["total_entries"], 6)
        self.assertEqual(data["pricing_model"]["free_oss"], 2)

        f_cat = run_cli("facets", "--field", "category", "--format", "json", *self._base())
        self.assertEqual(f_cat.returncode, 0, f_cat.stderr)
        counts = {item["value"]: item["count"] for item in json.loads(f_cat.stdout)["counts"]}
        self.assertEqual(counts["video_gen"], 2)

        f_tags = run_cli("facets", "--field", "tags", "--top", "3", *self._base())
        self.assertEqual(f_tags.returncode, 0, f_tags.stderr)
        self.assertIn("Showing top 3", f_tags.stderr)
        self.assertEqual(len(f_tags.stdout.strip().splitlines()), 3)

    def test_filters_and_fts(self) -> None:
        # Free-only + deployment local
        r = run_cli("query", "--free-only", "--deployment", "local", *self._base())
        self.assertEqual(r.returncode, 0, r.stderr)
        ids = [json.loads(line)["id"] for line in r.stdout.strip().splitlines()]
        self.assertEqual(set(ids), {"alpha-video-open", "beta-llm-weights", "delta-rag-cli"})

        # FTS text search
        r2 = run_cli("query", "streaming", "--category", "voice_tts", *self._base())
        self.assertEqual(r2.returncode, 0, r2.stderr)
        rows = [json.loads(line) for line in r2.stdout.strip().splitlines()]
        self.assertEqual([x["id"] for x in rows], ["gamma-tts-api"])

        # Open source modes
        r_true = run_cli("query", "--open-source", "true", "--format", "ids", *self._base())
        self.assertEqual(set(r_true.stdout.split()), {"alpha-video-open", "delta-rag-cli"})
        r_ow = run_cli("query", "--open-source", "open_weights", "--format", "ids", *self._base())
        self.assertEqual(r_ow.stdout.strip(), "beta-llm-weights")
        r_any = run_cli("query", "--open-source", "any_open", "--format", "ids", *self._base())
        self.assertEqual(set(r_any.stdout.split()), {"alpha-video-open", "beta-llm-weights", "delta-rag-cli"})

        # Tag AND vs OR
        r_and = run_cli("query", "--tag", "local", "--tag", "coding", "--format", "ids", *self._base())
        self.assertEqual(r_and.stdout.strip(), "delta-rag-cli")
        r_or = run_cli("query", "--tag", "comfyui", "--tag", "music", "--any-tag", "--format", "ids", *self._base())
        self.assertEqual(set(r_or.stdout.split()), {"alpha-video-open", "epsilon-music-free"})

        # Date range
        r_date = run_cli(
            "query",
            "--released-after",
            "2026-04-01",
            "--released-before",
            "2026-09-01",
            "--format",
            "ids",
            *self._base(),
        )
        self.assertEqual(set(r_date.stdout.split()), {"alpha-video-open", "beta-llm-weights", "gamma-tts-api"})

        # Min stars + sorting
        r_stars = run_cli("query", "--min-stars", "500", "--sort", "github_stars", "--format", "ids", *self._base())
        self.assertEqual(r_stars.stdout.strip().splitlines(), ["alpha-video-open", "beta-llm-weights"])

    def test_field_presets_formats_and_pagination(self) -> None:
        r_local = run_cli("query", "--fields", "local", "--limit", "1", *self._base())
        self.assertEqual(r_local.returncode, 0, r_local.stderr)
        rec = json.loads(r_local.stdout.strip())
        self.assertEqual(list(rec.keys()), qe.FIELD_PRESETS["local"])
        self.assertIn("Showing 1 of 6 matches.", r_local.stderr)

        r_p2 = run_cli("query", "--fields", "id,name", "--limit", "2", "--offset", "2", "--sort", "name", "--with-meta", *self._base())
        env = json.loads(r_p2.stdout)
        self.assertEqual(env["meta"]["total"], 6)
        self.assertEqual(env["meta"]["returned"], 2)
        self.assertTrue(env["meta"]["has_more"])
        self.assertEqual(len(env["results"]), 2)
        self.assertEqual(list(env["results"][0].keys()), ["id", "name"])

        r_md = run_cli("query", "--fields", "pricing", "--format", "md", "--limit", "2", *self._base())
        self.assertTrue(r_md.stdout.startswith("| id | name | pricing_model |"))

        r_csv = run_cli("query", "--fields", "id,category", "--format", "csv", "--limit", "2", *self._base())
        self.assertTrue(r_csv.stdout.startswith("id,category\n"))

    def test_get_and_missing_id(self) -> None:
        r_one = run_cli("get", "alpha-video-open", *self._base())
        self.assertEqual(r_one.returncode, 0, r_one.stderr)
        data = json.loads(r_one.stdout)
        self.assertEqual(len(data), 20)
        self.assertEqual(data["id"], "alpha-video-open")

        r_md = run_cli("get", "alpha-video-open", "beta-llm-weights", "--format", "md", *self._base())
        self.assertEqual(r_md.returncode, 0, r_md.stderr)
        self.assertIn("## AlphaVideo 2.0", r_md.stdout)
        self.assertIn("## BetaLLM 14B", r_md.stdout)

        r_miss = run_cli("get", "does-not-exist", *self._base())
        self.assertEqual(r_miss.returncode, 1)
        self.assertIn("not found", r_miss.stderr.lower())

    def test_auto_rebuild_index_on_csv_change(self) -> None:
        # Initial query populates SQLite cache
        r1 = run_cli("query", "zetasearch", *self._base())
        self.assertEqual(r1.stdout.strip(), "")
        self.assertTrue(self.cache_path.exists())

        # Append a new row to the CSV
        extra = dict(SAMPLE_ROWS[0])
        extra["id"] = "zeta-search-tool"
        extra["name"] = "ZetaSearch"
        extra["short_description"] = "Unique token zetasearch verification entry."
        time.sleep(0.02)
        write_csv(self.csv_path, SAMPLE_ROWS + [extra])

        # Query again without --rebuild-index — must detect change and rebuild automatically
        r2 = run_cli("query", "zetasearch", "--format", "ids", *self._base())
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(r2.stdout.strip(), "zeta-search-tool")

        # Also test explicit --rebuild-index
        r3 = run_cli("summary", "--rebuild-index", *self._base())
        self.assertEqual(r3.returncode, 0, r3.stderr)
        self.assertIn("Total entries: 7", r3.stdout)

    def test_in_memory_fallback_equivalence(self) -> None:
        store = qe.EncyclopediaStore(self.csv_path, self.cache_path)
        try:
            sq_rows, sq_total = store.query(
                text="video",
                free_only=True,
                deployments=["local"],
                open_source="any_open",
                min_stars=100,
            )
            store.rows_mem = qe._read_csv_rows(self.csv_path)
            mem_rows, mem_total = store._query_mem(
                text="video",
                cats=set(),
                etypes=set(),
                tag_list=[],
                any_tag=False,
                pricings=set(qe.FREE_PRICING_MODELS),
                open_source="any_open",
                deps={"local"},
                released_after=None,
                released_before=None,
                min_stars=100,
                sort="relevance",
                limit=10,
                offset=0,
            )
            self.assertEqual(sq_total, mem_total)
            self.assertEqual([r["id"] for r in sq_rows], [r["id"] for r in mem_rows])
        finally:
            store.close()


class TestMasterCSV(unittest.TestCase):
    def test_master_csv_valid(self) -> None:
        self.assertTrue(MASTER_CSV.exists(), f"Missing master CSV: {MASTER_CSV}")
        errors = qe.validate_csv(MASTER_CSV)
        self.assertEqual(errors, [], f"Master CSV validation errors: {errors[:10]}")
        rows = qe._read_csv_rows(MASTER_CSV)
        self.assertGreater(len(rows), 50, "Expected substantial 2026 encyclopedia entries.")

    def test_master_cli_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cache = Path(td) / "master.sqlite"
            r_sum = run_cli("summary", "--cache", str(cache))
            self.assertEqual(r_sum.returncode, 0, r_sum.stderr)
            r_q = run_cli("query", "--free-only", "--deployment", "local", "--limit", "5", "--cache", str(cache))
            self.assertEqual(r_q.returncode, 0, r_q.stderr)
            lines = [ln for ln in r_q.stdout.strip().splitlines() if ln]
            self.assertGreater(len(lines), 0)
            first_id = json.loads(lines[0])["id"]
            r_get = run_cli("get", first_id, "--cache", str(cache))
            self.assertEqual(r_get.returncode, 0, r_get.stderr)
            self.assertEqual(json.loads(r_get.stdout)["id"], first_id)


if __name__ == "__main__":
    unittest.main()
