# Agent Usage Guide — AI Search 2026 Encyclopedia

Never load `ai_search_2026_encyclopedia.csv` directly into your context window.
Use `query_encyclopedia.py` (Python 3 stdlib only; auto-builds SQLite FTS5 cache `.encyclopedia_cache.sqlite` on first run and refreshes automatically when the CSV changes).

## 3-Step Progressive Pattern

### 1. Discover schema & counts (`summary` / `facets`)
```bash
python3 query_encyclopedia.py summary
python3 query_encyclopedia.py facets --field category
python3 query_encyclopedia.py facets --field tags --top 25
```

### 2. Search & filter with compact projection (`query`)
Defaults: `--fields compact`, `--limit 10`, `--format jsonl`. Pagination hints go to `stderr`.
```bash
# Free local video tools
python3 query_encyclopedia.py query "video" --free-only --deployment local

# Top open-weights LLMs by GitHub stars (hardware/license preset)
python3 query_encyclopedia.py query --category llm --open-source any_open --min-stars 500 --sort github_stars --fields local --limit 8

# Pricing comparison for a topic
python3 query_encyclopedia.py query "tts" --fields pricing --format md

# Combine multiple filters + pagination
python3 query_encyclopedia.py query --category image_gen --tag comfyui --released-after 2026-06-01 --limit 10 --offset 10
```

### 3. Fetch full 20-column records (`get`)
```bash
python3 query_encyclopedia.py get <id-1> <id-2> --format json
python3 query_encyclopedia.py get <id-1> --format md
```

## Quick Reference
- **Field presets**: `compact` (default), `pricing`, `local`, `full`, or comma-separated columns.
- **Formats**: `jsonl` (default), `md`, `csv`, `ids`; add `--with-meta` for a JSON envelope with `total` and `has_more`.
- **Key filters**: `--category`, `--entity-type`, `--tag` (AND; add `--any-tag` for OR), `--pricing`, `--free-only`, `--open-source` (`true|open_weights|any_open|false`), `--deployment`, `--released-after`, `--released-before`, `--min-stars`, `--sort` (`relevance|release_date|github_stars|name`).
- **Validation & index**: `python3 query_encyclopedia.py validate` | `--rebuild-index`.
- **Exit codes**: `0` ok, `1` data/validation/ID-not-found error, `2` CLI usage error.
- **Dual-regime entries**: When a product family splits open/local vs. closed/cloud releases, both IDs are kept and cross-referenced in `version_history_notes`.
