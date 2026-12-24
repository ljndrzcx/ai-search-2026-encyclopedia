#!/usr/bin/env python3
"""Progressive, token-efficient CLI for querying ai_search_2026_encyclopedia.csv.

Designed for AI agents: zero third-party dependencies (Python stdlib only) with
a self-managed SQLite FTS5 BM25 index (and automatic in-memory fallback).

Examples:
  python3 query_encyclopedia.py summary
  python3 query_encyclopedia.py facets --field category
  python3 query_encyclopedia.py query "video editing" --free-only --deployment local
  python3 query_encyclopedia.py query --category llm --open-source any_open --min-stars 1000 --fields local
  python3 query_encyclopedia.py get qwen-4-open --format md
  python3 query_encyclopedia.py validate
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_CSV = SCRIPT_DIR / "ai_search_2026_encyclopedia.csv"
DEFAULT_CACHE = SCRIPT_DIR / ".encyclopedia_cache.sqlite"

COLUMNS = [
    "id",
    "name",
    "entity_type",
    "category",
    "tags",
    "short_description",
    "primary_url",
    "repo_or_weights_url",
    "pricing_model",
    "cost_details",
    "open_source",
    "license",
    "deployment",
    "hardware_requirements",
    "release_date",
    "github_stars",
    "version_history_notes",
    "source_video_dates",
    "source_video_urls",
    "last_verified",
]

FIELD_PRESETS = {
    "compact": [
        "id",
        "name",
        "category",
        "pricing_model",
        "open_source",
        "deployment",
        "primary_url",
        "short_description",
    ],
    "pricing": [
        "id",
        "name",
        "pricing_model",
        "cost_details",
        "license",
        "primary_url",
    ],
    "local": [
        "id",
        "name",
        "open_source",
        "license",
        "hardware_requirements",
        "repo_or_weights_url",
        "short_description",
    ],
    "full": list(COLUMNS),
}

FTS_COLUMNS = [
    "name",
    "short_description",
    "tags",
    "category",
    "cost_details",
    "version_history_notes",
]

FACET_FIELDS = {
    "category": False,
    "tags": True,
    "pricing_model": False,
    "deployment": True,
    "entity_type": False,
    "license": False,
    "open_source": False,
}

VALID_ENTITY_TYPES = {
    "model",
    "repo",
    "saas",
    "app",
    "api",
    "framework",
    "dataset",
    "extension",
    "cli",
}
VALID_CATEGORIES = {
    "llm",
    "image_gen",
    "video_gen",
    "audio_music",
    "voice_tts",
    "coding",
    "agents",
    "3d_world",
    "robotics",
    "search_rag",
    "productivity",
    "vision_ocr",
    "data_eval",
    "infra_runtime",
    "science_med",
    "security",
    "other",
}
VALID_PRICING_MODELS = {
    "free_oss",
    "free",
    "freemium",
    "paid_consumer",
    "usage_based_api",
}
FREE_PRICING_MODELS = {"free_oss", "free", "freemium"}
VALID_OPEN_SOURCE = {"true", "open_weights", "false"}
VALID_DEPLOYMENTS = {
    "local",
    "cloud_web",
    "api",
    "self_hosted",
    "desktop",
    "mobile",
    "cli",
}

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TAG_RE = re.compile(r"^[a-z0-9][a-z0-9.\-+_]*$")
ISO_FULL_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")


def _file_fingerprint(csv_path: Path) -> dict[str, Any]:
    stat = csv_path.stat()
    h = hashlib.sha256()
    with csv_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return {
        "path": str(csv_path.resolve()),
        "mtime_ns": stat.st_mtime_ns,
        "size": stat.st_size,
        "sha256": h.hexdigest(),
    }


def _supports_fts5() -> bool:
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE _t USING fts5(x)")
        conn.close()
        return True
    except sqlite3.Error:
        return False


def _is_valid_iso_date(value: str, allow_month: bool = False, allow_unknown: bool = False) -> bool:
    if allow_unknown and value == "unknown":
        return True
    if ISO_FULL_RE.match(value):
        y, m, d = (int(p) for p in value.split("-"))
        if not (1 <= m <= 12 and 1 <= d <= 31):
            return False
        if m in (4, 6, 9, 11) and d > 30:
            return False
        if m == 2:
            leap = (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
            if d > (29 if leap else 28):
                return False
        return True
    if allow_month and ISO_MONTH_RE.match(value):
        _, m = (int(p) for p in value.split("-"))
        return 1 <= m <= 12
    return False


def _is_valid_https_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc) and not any(ch.isspace() for ch in value)


def _date_key(value: str, for_upper_bound: bool = False) -> str:
    """Normalize YYYY-MM or YYYY-MM-DD for range comparisons."""
    if ISO_FULL_RE.match(value):
        return value
    if ISO_MONTH_RE.match(value):
        return f"{value}-31" if for_upper_bound else f"{value}-01"
    return ""


def _split_multi(values: list[str] | None) -> list[str]:
    if not values:
        return []
    out: list[str] = []
    for item in values:
        for part in item.split(","):
            s = part.strip().lower()
            if s:
                out.append(s)
    return out


def _read_csv_rows(csv_path: Path) -> list[dict[str, str]]:
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        # Check for UTF-8 BOM
        raw_start = f.read(1)
        if raw_start == "\ufeff":
            raise ValueError("CSV must be UTF-8 without BOM.")
        f.seek(0)
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration:
            return []
        if header != COLUMNS:
            raise ValueError(
                f"Invalid CSV header. Expected {len(COLUMNS)} columns {COLUMNS}, got {header}"
            )
        rows: list[dict[str, str]] = []
        for idx, values in enumerate(reader, start=2):
            if len(values) != len(COLUMNS):
                raise ValueError(
                    f"Row {idx} has {len(values)} columns; expected {len(COLUMNS)}."
                )
            rows.append(dict(zip(COLUMNS, values)))
        return rows


def _fts5_match_expr(query_text: str) -> str:
    """Convert arbitrary user text into a safe FTS5 MATCH expression."""
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-+_]*", query_text)
    if not tokens:
        return ""
    quoted = []
    for tok in tokens:
        safe = tok.replace('"', '""')
        # Prefix match on longer simple alphanumeric words improves recall slightly
        if re.fullmatch(r"[A-Za-z0-9]{3,}", tok):
            quoted.append(f'"{safe}"*')
        else:
            quoted.append(f'"{safe}"')
    return " AND ".join(quoted)


class EncyclopediaStore:
    """Loads encyclopedia rows from SQLite FTS5 cache or falls back to in-memory scan."""

    def __init__(self, csv_path: Path, cache_path: Path, force_rebuild: bool = False):
        self.csv_path = csv_path
        self.cache_path = cache_path
        self.has_fts5 = _supports_fts5()
        self.conn: sqlite3.Connection | None = None
        self.rows_mem: list[dict[str, str]] = []
        self.rebuilt = False

        if not self.csv_path.exists():
            raise FileNotFoundError(f"CSV file not found: {self.csv_path}")

        if self.has_fts5:
            try:
                self._init_sqlite(force_rebuild=force_rebuild)
            except sqlite3.Error as exc:
                print(
                    f"Warning: SQLite cache unavailable ({exc}); falling back to in-memory scan.",
                    file=sys.stderr,
                )
                self.has_fts5 = False
                self.conn = None
                self.rows_mem = _read_csv_rows(self.csv_path)
        else:
            self.rows_mem = _read_csv_rows(self.csv_path)

    def close(self) -> None:
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def _init_sqlite(self, force_rebuild: bool) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        # Fast metadata check first before computing full sha256 if cache exists
        stat = self.csv_path.stat()
        need_rebuild = force_rebuild or not self.cache_path.exists()
        conn = sqlite3.connect(str(self.cache_path))
        conn.row_factory = sqlite3.Row

        if not need_rebuild:
            try:
                meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
                if (
                    meta.get("csv_path") != str(self.csv_path.resolve())
                    or meta.get("size") != str(stat.st_size)
                    or meta.get("mtime_ns") != str(stat.st_mtime_ns)
                    or meta.get("schema_version") != "1"
                ):
                    fp = _file_fingerprint(self.csv_path)
                    if meta.get("sha256") != fp["sha256"] or meta.get("schema_version") != "1":
                        need_rebuild = True
                    else:
                        # Content identical, update mtime metadata
                        conn.execute(
                            "INSERT OR REPLACE INTO meta(key, value) VALUES ('mtime_ns', ?)",
                            (str(fp["mtime_ns"]),),
                        )
                        conn.commit()
            except sqlite3.Error:
                need_rebuild = True

        if need_rebuild:
            self._rebuild_sqlite(conn)
            self.rebuilt = True
        self.conn = conn

    def _rebuild_sqlite(self, conn: sqlite3.Connection) -> None:
        fp = _file_fingerprint(self.csv_path)
        rows = _read_csv_rows(self.csv_path)

        with conn:
            conn.execute("DROP TABLE IF EXISTS entries_fts")
            conn.execute("DROP TABLE IF EXISTS entries")
            conn.execute("DROP TABLE IF EXISTS meta")
            conn.execute(
                "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            col_defs = [
                "id TEXT PRIMARY KEY",
                "name TEXT NOT NULL",
                "entity_type TEXT NOT NULL",
                "category TEXT NOT NULL",
                "tags TEXT NOT NULL",
                "short_description TEXT NOT NULL",
                "primary_url TEXT NOT NULL",
                "repo_or_weights_url TEXT NOT NULL",
                "pricing_model TEXT NOT NULL",
                "cost_details TEXT NOT NULL",
                "open_source TEXT NOT NULL",
                "license TEXT NOT NULL",
                "deployment TEXT NOT NULL",
                "hardware_requirements TEXT NOT NULL",
                "release_date TEXT NOT NULL",
                "github_stars INTEGER",
                "version_history_notes TEXT NOT NULL",
                "source_video_dates TEXT NOT NULL",
                "source_video_urls TEXT NOT NULL",
                "last_verified TEXT NOT NULL",
                "latest_source_date TEXT NOT NULL",
            ]
            conn.execute(f"CREATE TABLE entries ({', '.join(col_defs)})")
            conn.execute("CREATE INDEX idx_entries_category ON entries(category)")
            conn.execute("CREATE INDEX idx_entries_pricing ON entries(pricing_model)")
            conn.execute("CREATE INDEX idx_entries_entity_type ON entries(entity_type)")
            conn.execute("CREATE INDEX idx_entries_open_source ON entries(open_source)")
            conn.execute("CREATE INDEX idx_entries_stars ON entries(github_stars)")
            conn.execute(
                """
                CREATE VIRTUAL TABLE entries_fts USING fts5(
                    id UNINDEXED,
                    name,
                    short_description,
                    tags,
                    category,
                    cost_details,
                    version_history_notes,
                    tokenize='unicode61 remove_diacritics 2'
                )
                """
            )

            insert_cols = COLUMNS + ["latest_source_date"]
            placeholders = ", ".join("?" for _ in insert_cols)
            for row in rows:
                stars_val = int(row["github_stars"]) if row["github_stars"] != "" else None
                src_dates = [d for d in row["source_video_dates"].split("|") if d]
                latest_src = max(src_dates) if src_dates else ""
                vals = [
                    stars_val if c == "github_stars" else row[c]
                    for c in COLUMNS
                ] + [latest_src]
                conn.execute(
                    f"INSERT INTO entries ({', '.join(insert_cols)}) VALUES ({placeholders})",
                    vals,
                )
                # Replace pipes in tags with spaces for cleaner FTS tokenization
                conn.execute(
                    """
                    INSERT INTO entries_fts
                        (id, name, short_description, tags, category, cost_details, version_history_notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["id"],
                        row["name"],
                        row["short_description"],
                        row["tags"].replace("|", " "),
                        row["category"].replace("_", " "),
                        row["cost_details"],
                        row["version_history_notes"],
                    ),
                )

            meta_items = [
                ("schema_version", "1"),
                ("csv_path", fp["path"]),
                ("mtime_ns", str(fp["mtime_ns"])),
                ("size", str(fp["size"])),
                ("sha256", fp["sha256"]),
                ("row_count", str(len(rows))),
            ]
            conn.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", meta_items)

    def all_rows(self) -> list[dict[str, str]]:
        if self.conn is not None:
            cur = self.conn.execute(f"SELECT {', '.join(COLUMNS)} FROM entries")
            return [self._row_to_dict(r) for r in cur.fetchall()]
        return [dict(r) for r in self.rows_mem]

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, str]:
        out: dict[str, str] = {}
        for c in COLUMNS:
            v = row[c]
            out[c] = "" if v is None else str(v)
        return out

    def get_by_ids(self, ids: list[str]) -> tuple[list[dict[str, str]], list[str]]:
        found_map: dict[str, dict[str, str]] = {}
        if self.conn is not None:
            placeholders = ", ".join("?" for _ in ids)
            cur = self.conn.execute(
                f"SELECT {', '.join(COLUMNS)} FROM entries WHERE id IN ({placeholders})",
                ids,
            )
            for r in cur.fetchall():
                d = self._row_to_dict(r)
                found_map[d["id"]] = d
        else:
            id_set = set(ids)
            for r in self.rows_mem:
                if r["id"] in id_set:
                    found_map[r["id"]] = dict(r)
        found = [found_map[i] for i in ids if i in found_map]
        missing = [i for i in ids if i not in found_map]
        return found, missing

    def query(
        self,
        text: str | None = None,
        categories: list[str] | None = None,
        entity_types: list[str] | None = None,
        tags: list[str] | None = None,
        any_tag: bool = False,
        pricing: list[str] | None = None,
        free_only: bool = False,
        open_source: str | None = None,
        deployments: list[str] | None = None,
        released_after: str | None = None,
        released_before: str | None = None,
        min_stars: int | None = None,
        sort: str = "relevance",
        limit: int = 10,
        offset: int = 0,
    ) -> tuple[list[dict[str, str]], int]:
        cats = set(_split_multi(categories))
        etypes = set(_split_multi(entity_types))
        tag_list = _split_multi(tags)
        pricings = set(_split_multi(pricing))
        if free_only:
            pricings = pricings.intersection(FREE_PRICING_MODELS) if pricings else set(FREE_PRICING_MODELS)
        deps = set(_split_multi(deployments))

        if self.conn is not None and self.has_fts5:
            return self._query_sqlite(
                text=text,
                cats=cats,
                etypes=etypes,
                tag_list=tag_list,
                any_tag=any_tag,
                pricings=pricings,
                open_source=open_source,
                deps=deps,
                released_after=released_after,
                released_before=released_before,
                min_stars=min_stars,
                sort=sort,
                limit=limit,
                offset=offset,
            )
        return self._query_mem(
            text=text,
            cats=cats,
            etypes=etypes,
            tag_list=tag_list,
            any_tag=any_tag,
            pricings=pricings,
            open_source=open_source,
            deps=deps,
            released_after=released_after,
            released_before=released_before,
            min_stars=min_stars,
            sort=sort,
            limit=limit,
            offset=offset,
        )

    def _query_sqlite(
        self,
        *,
        text: str | None,
        cats: set[str],
        etypes: set[str],
        tag_list: list[str],
        any_tag: bool,
        pricings: set[str],
        open_source: str | None,
        deps: set[str],
        released_after: str | None,
        released_before: str | None,
        min_stars: int | None,
        sort: str,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, str]], int]:
        where: list[str] = []
        params: list[Any] = []
        use_fts = False
        match_expr = ""

        if text and text.strip():
            match_expr = _fts5_match_expr(text.strip())
            if match_expr:
                use_fts = True
                where.append("entries_fts MATCH ?")
                params.append(match_expr)

        if cats:
            where.append(f"e.category IN ({', '.join('?' for _ in cats)})")
            params.extend(sorted(cats))
        if etypes:
            where.append(f"e.entity_type IN ({', '.join('?' for _ in etypes)})")
            params.extend(sorted(etypes))
        if pricings:
            where.append(f"e.pricing_model IN ({', '.join('?' for _ in pricings)})")
            params.extend(sorted(pricings))
        if open_source:
            if open_source == "any_open":
                where.append("e.open_source IN ('true', 'open_weights')")
            else:
                where.append("e.open_source = ?")
                params.append(open_source)
        if tag_list:
            sub = []
            for t in tag_list:
                sub.append("('|' || lower(e.tags) || '|') LIKE ?")
                params.append(f"%|{t}|%")
            joiner = " OR " if any_tag else " AND "
            where.append(f"({joiner.join(sub)})")
        if deps:
            sub = []
            for d in sorted(deps):
                sub.append("('|' || lower(e.deployment) || '|') LIKE ?")
                params.append(f"%|{d}|%")
            where.append(f"({' AND '.join(sub)})")
        if min_stars is not None:
            where.append("e.github_stars IS NOT NULL AND e.github_stars >= ?")
            params.append(min_stars)

        if use_fts:
            from_clause = "entries e JOIN entries_fts ON entries_fts.id = e.id"
            score_col = "bm25(entries_fts, 4.0, 2.0, 3.0, 1.5, 1.0, 1.0) AS _score"
        else:
            from_clause = "entries e"
            score_col = "0.0 AS _score"

        where_sql = f"WHERE {' AND '.join(where)}" if where else ""
        sql = f"SELECT {', '.join('e.' + c for c in COLUMNS)}, e.latest_source_date, {score_col} FROM {from_clause} {where_sql}"

        try:
            raw_rows = self.conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError:
            # Fallback to memory scan if FTS syntax is odd
            return self._query_mem(
                text=text,
                cats=cats,
                etypes=etypes,
                tag_list=tag_list,
                any_tag=any_tag,
                pricings=pricings,
                open_source=open_source,
                deps=deps,
                released_after=released_after,
                released_before=released_before,
                min_stars=min_stars,
                sort=sort,
                limit=limit,
                offset=offset,
            )

        # Apply date range filters consistently (handling YYYY-MM and unknown)
        after_key = _date_key(released_after, for_upper_bound=False) if released_after else ""
        before_key = _date_key(released_before, for_upper_bound=True) if released_before else ""

        filtered: list[tuple[dict[str, str], float, str]] = []
        for r in raw_rows:
            rd = r["release_date"]
            if after_key or before_key:
                low_k = _date_key(rd, for_upper_bound=False)
                high_k = _date_key(rd, for_upper_bound=True)
                if not low_k:
                    continue
                if after_key and high_k < after_key:
                    continue
                if before_key and low_k > before_key:
                    continue
            filtered.append((self._row_to_dict(r), float(r["_score"]), r["latest_source_date"]))

        def sort_key(item: tuple[dict[str, str], float, str]):
            d, score, latest_src = item
            stars = int(d["github_stars"]) if d["github_stars"] != "" else -1
            eff_date = _date_key(d["release_date"], for_upper_bound=True) or latest_src
            if sort == "relevance" and use_fts:
                return (score, d["name"].lower())
            if sort == "github_stars":
                return (-stars, d["name"].lower())
            if sort == "name":
                return (d["name"].lower(),)
            # Default release_date descending (also when sort=relevance without text)
            return (eff_date == "", eff_date, d["name"].lower())

        if sort == "release_date" or (sort == "relevance" and not use_fts):
            filtered.sort(
                key=lambda item: (
                    _date_key(item[0]["release_date"], for_upper_bound=True) or item[2],
                    item[0]["name"].lower(),
                ),
                reverse=False,
            )
            # Sort date desc, name asc
            filtered.sort(key=lambda item: item[0]["name"].lower())
            filtered.sort(
                key=lambda item: _date_key(item[0]["release_date"], for_upper_bound=True) or item[2],
                reverse=True,
            )
        else:
            filtered.sort(key=sort_key)

        total = len(filtered)
        page = [item[0] for item in filtered[offset : offset + limit]]
        return page, total

    def _query_mem(
        self,
        *,
        text: str | None,
        cats: set[str],
        etypes: set[str],
        tag_list: list[str],
        any_tag: bool,
        pricings: set[str],
        open_source: str | None,
        deps: set[str],
        released_after: str | None,
        released_before: str | None,
        min_stars: int | None,
        sort: str,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, str]], int]:
        tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-+_]*", text or "")]
        after_key = _date_key(released_after, for_upper_bound=False) if released_after else ""
        before_key = _date_key(released_before, for_upper_bound=True) if released_before else ""

        scored: list[tuple[dict[str, str], float]] = []
        for r in self.rows_mem:
            if cats and r["category"].lower() not in cats:
                continue
            if etypes and r["entity_type"].lower() not in etypes:
                continue
            if pricings and r["pricing_model"].lower() not in pricings:
                continue
            if open_source:
                if open_source == "any_open":
                    if r["open_source"] not in ("true", "open_weights"):
                        continue
                elif r["open_source"] != open_source:
                    continue
            row_tags = {t.lower() for t in r["tags"].split("|") if t}
            if tag_list:
                if any_tag:
                    if not any(t in row_tags for t in tag_list):
                        continue
                else:
                    if not all(t in row_tags for t in tag_list):
                        continue
            row_deps = {d.lower() for d in r["deployment"].split("|") if d}
            if deps and not deps.issubset(row_deps):
                continue
            if min_stars is not None:
                if r["github_stars"] == "" or int(r["github_stars"]) < min_stars:
                    continue
            if after_key or before_key:
                low_k = _date_key(r["release_date"], for_upper_bound=False)
                high_k = _date_key(r["release_date"], for_upper_bound=True)
                if not low_k:
                    continue
                if after_key and high_k < after_key:
                    continue
                if before_key and low_k > before_key:
                    continue

            score = 0.0
            if tokens:
                hay_weighted = [
                    (r["name"].lower(), 4.0),
                    (r["tags"].replace("|", " ").lower(), 3.0),
                    (r["short_description"].lower(), 2.0),
                    (r["category"].replace("_", " ").lower(), 1.5),
                    (r["cost_details"].lower(), 1.0),
                    (r["version_history_notes"].lower(), 1.0),
                ]
                all_text = " ".join(t for t, _ in hay_weighted)
                if not all(tok in all_text for tok in tokens):
                    continue
                for tok in tokens:
                    for field_text, weight in hay_weighted:
                        if tok in field_text:
                            score -= weight
            scored.append((dict(r), score))

        def eff_date(row: dict[str, str]) -> str:
            dk = _date_key(row["release_date"], for_upper_bound=True)
            if dk:
                return dk
            sd = [d for d in row["source_video_dates"].split("|") if d]
            return max(sd) if sd else ""

        if sort == "relevance" and tokens:
            scored.sort(key=lambda item: (item[1], item[0]["name"].lower()))
        elif sort == "github_stars":
            scored.sort(
                key=lambda item: (
                    -(int(item[0]["github_stars"]) if item[0]["github_stars"] != "" else -1),
                    item[0]["name"].lower(),
                )
            )
        elif sort == "name":
            scored.sort(key=lambda item: item[0]["name"].lower())
        else:
            scored.sort(key=lambda item: item[0]["name"].lower())
            scored.sort(key=lambda item: eff_date(item[0]), reverse=True)

        total = len(scored)
        page = [item[0] for item in scored[offset : offset + limit]]
        return page, total


def validate_csv(csv_path: Path) -> list[str]:
    """Validate master CSV strictly against schema. Returns list of error messages."""
    errors: list[str] = []
    if not csv_path.exists():
        return [f"File not found: {csv_path}"]

    raw_bytes = csv_path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        errors.append("CSV contains UTF-8 BOM; expected UTF-8 without BOM.")

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [f"Invalid UTF-8 encoding: {exc}"]

    if "\r" in text:
        errors.append("CSV contains CR (\\r) characters; expected LF (\\n) line endings.")

    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        header = next(reader)
    except StopIteration:
        return ["CSV is empty."]

    if header != COLUMNS:
        errors.append(f"Header mismatch. Expected {COLUMNS}, got {header}")
        return errors

    seen_ids: dict[str, int] = {}
    for line_no, values in enumerate(reader, start=2):
        if len(values) != len(COLUMNS):
            errors.append(f"Row {line_no}: expected {len(COLUMNS)} columns, got {len(values)}")
            continue
        row = dict(zip(COLUMNS, values))
        rid = row["id"]

        for col, val in row.items():
            if "\n" in val or "\r" in val:
                errors.append(f"Row {line_no} ({rid}): raw newline in column '{col}'")

        if not rid or not SLUG_RE.match(rid):
            errors.append(f"Row {line_no}: invalid slug id '{rid}'")
        elif rid in seen_ids:
            errors.append(f"Row {line_no}: duplicate id '{rid}' (first seen on row {seen_ids[rid]})")
        else:
            seen_ids[rid] = line_no

        if not row["name"].strip():
            errors.append(f"Row {line_no} ({rid}): empty name")

        if row["entity_type"] not in VALID_ENTITY_TYPES:
            errors.append(f"Row {line_no} ({rid}): invalid entity_type '{row['entity_type']}'")

        if row["category"] not in VALID_CATEGORIES:
            errors.append(f"Row {line_no} ({rid}): invalid category '{row['category']}'")

        tags = row["tags"].split("|") if row["tags"] else []
        if not (2 <= len(tags) <= 6):
            errors.append(f"Row {line_no} ({rid}): tags must have 2-6 items, got {len(tags)} ('{row['tags']}')")
        else:
            if len(tags) != len(set(tags)):
                errors.append(f"Row {line_no} ({rid}): duplicate tags in '{row['tags']}'")
            for t in tags:
                if t != t.lower() or " " in t or not TAG_RE.match(t):
                    errors.append(f"Row {line_no} ({rid}): invalid tag '{t}'")

        desc = row["short_description"]
        if not desc.strip():
            errors.append(f"Row {line_no} ({rid}): empty short_description")
        elif len(desc) > 240:
            errors.append(f"Row {line_no} ({rid}): short_description length {len(desc)} > 240")

        if not _is_valid_https_url(row["primary_url"]):
            errors.append(f"Row {line_no} ({rid}): invalid primary_url '{row['primary_url']}'")

        repo_url = row["repo_or_weights_url"]
        if repo_url:
            if not _is_valid_https_url(repo_url):
                errors.append(f"Row {line_no} ({rid}): invalid repo_or_weights_url '{repo_url}'")
            elif repo_url == row["primary_url"]:
                errors.append(f"Row {line_no} ({rid}): repo_or_weights_url duplicates primary_url")

        if row["pricing_model"] not in VALID_PRICING_MODELS:
            errors.append(f"Row {line_no} ({rid}): invalid pricing_model '{row['pricing_model']}'")

        if not row["cost_details"].strip():
            errors.append(f"Row {line_no} ({rid}): empty cost_details")

        if row["open_source"] not in VALID_OPEN_SOURCE:
            errors.append(f"Row {line_no} ({rid}): invalid open_source '{row['open_source']}'")

        if not row["license"].strip():
            errors.append(f"Row {line_no} ({rid}): empty license")

        deps = row["deployment"].split("|") if row["deployment"] else []
        if not deps:
            errors.append(f"Row {line_no} ({rid}): empty deployment")
        else:
            if len(deps) != len(set(deps)):
                errors.append(f"Row {line_no} ({rid}): duplicate deployment in '{row['deployment']}'")
            for d in deps:
                if d not in VALID_DEPLOYMENTS:
                    errors.append(f"Row {line_no} ({rid}): invalid deployment '{d}'")

        if not row["hardware_requirements"].strip():
            errors.append(f"Row {line_no} ({rid}): empty hardware_requirements")

        if not _is_valid_iso_date(row["release_date"], allow_month=True, allow_unknown=True):
            errors.append(f"Row {line_no} ({rid}): invalid release_date '{row['release_date']}'")

        stars = row["github_stars"]
        if stars != "":
            if not re.fullmatch(r"\d+", stars):
                errors.append(f"Row {line_no} ({rid}): invalid github_stars '{stars}'")

        src_dates = [d for d in row["source_video_dates"].split("|")] if row["source_video_dates"] else []
        src_urls = [u for u in row["source_video_urls"].split("|")] if row["source_video_urls"] else []
        if not src_dates or not src_urls:
            errors.append(f"Row {line_no} ({rid}): missing source_video_dates or source_video_urls")
        elif len(src_dates) != len(src_urls):
            errors.append(
                f"Row {line_no} ({rid}): source_video_dates ({len(src_dates)}) and source_video_urls ({len(src_urls)}) count mismatch"
            )
        else:
            for d in src_dates:
                if not _is_valid_iso_date(d):
                    errors.append(f"Row {line_no} ({rid}): invalid source_video_date '{d}'")
            for u in src_urls:
                if not _is_valid_https_url(u):
                    errors.append(f"Row {line_no} ({rid}): invalid source_video_url '{u}'")

        if not _is_valid_iso_date(row["last_verified"]):
            errors.append(f"Row {line_no} ({rid}): invalid last_verified '{row['last_verified']}'")

    return errors


def _format_md_table(rows: list[dict[str, str]], fields: list[str]) -> str:
    if not rows:
        return "_No matching entries._"
    header = "| " + " | ".join(fields) + " |"
    sep = "| " + " | ".join("---" for _ in fields) + " |"
    lines = [header, sep]
    for r in rows:
        cells = [str(r.get(f, "")).replace("|", "\\|").replace("\n", " ") for f in fields]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _format_record_md(row: dict[str, str]) -> str:
    lines = [f"## {row['name']} (`{row['id']}`)"]
    for c in COLUMNS:
        if c in ("id", "name"):
            continue
        val = row.get(c, "")
        if val != "":
            lines.append(f"- **{c}**: {val}")
    return "\n".join(lines)


def _parse_fields_arg(raw: str) -> list[str]:
    if raw in FIELD_PRESETS:
        return FIELD_PRESETS[raw]
    cols = [c.strip() for c in raw.split(",") if c.strip()]
    invalid = [c for c in cols if c not in COLUMNS]
    if invalid:
        raise ValueError(f"Unknown field(s): {', '.join(invalid)}. Valid fields: {', '.join(COLUMNS)}")
    if not cols:
        raise ValueError("--fields cannot be empty.")
    return cols


def cmd_summary(args: argparse.Namespace) -> int:
    store = EncyclopediaStore(Path(args.csv), Path(args.cache), force_rebuild=args.rebuild_index)
    try:
        rows = store.all_rows()
    finally:
        store.close()

    total = len(rows)
    rel_dates = sorted(r["release_date"] for r in rows if r["release_date"] and r["release_date"] != "unknown")
    all_src_dates = sorted(
        d for r in rows for d in r["source_video_dates"].split("|") if d
    )
    cats = Counter(r["category"] for r in rows)
    pricing = Counter(r["pricing_model"] for r in rows)
    etypes = Counter(r["entity_type"] for r in rows)
    os_counts = Counter(r["open_source"] for r in rows)

    payload = {
        "total_entries": total,
        "release_date_range": [rel_dates[0], rel_dates[-1]] if rel_dates else [],
        "source_video_date_range": [all_src_dates[0], all_src_dates[-1]] if all_src_dates else [],
        "index_backend": "sqlite_fts5" if store.has_fts5 else "in_memory_fallback",
        "categories": dict(cats.most_common()),
        "pricing_model": dict(pricing.most_common()),
        "entity_type": dict(etypes.most_common()),
        "open_source": dict(os_counts.most_common()),
        "columns": COLUMNS,
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    lines = [
        f"AI Search 2026 Encyclopedia — Summary",
        f"Total entries: {total}",
        f"Release dates: {rel_dates[0] if rel_dates else 'n/a'} .. {rel_dates[-1] if rel_dates else 'n/a'}",
        f"Source video dates: {all_src_dates[0] if all_src_dates else 'n/a'} .. {all_src_dates[-1] if all_src_dates else 'n/a'}",
        f"Index backend: {payload['index_backend']}",
        "Categories: " + ", ".join(f"{k}={v}" for k, v in cats.most_common()),
        "Pricing: " + ", ".join(f"{k}={v}" for k, v in pricing.most_common()),
        "Entity types: " + ", ".join(f"{k}={v}" for k, v in etypes.most_common()),
        "Open source: " + ", ".join(f"{k}={v}" for k, v in os_counts.most_common()),
        "Columns: " + ", ".join(COLUMNS),
        "Presets: compact, pricing, local, full",
    ]
    print("\n".join(lines))
    return 0


def cmd_facets(args: argparse.Namespace) -> int:
    field = args.field
    if field not in FACET_FIELDS:
        print(
            f"Error: unsupported facet field '{field}'. Choose from: {', '.join(sorted(FACET_FIELDS))}",
            file=sys.stderr,
        )
        return 2
    store = EncyclopediaStore(Path(args.csv), Path(args.cache), force_rebuild=args.rebuild_index)
    try:
        rows = store.all_rows()
    finally:
        store.close()

    is_multi = FACET_FIELDS[field]
    counter: Counter[str] = Counter()
    for r in rows:
        raw = r[field]
        if not raw:
            continue
        if is_multi:
            for part in raw.split("|"):
                if part:
                    counter[part] += 1
        else:
            counter[raw] += 1

    items = counter.most_common(args.top) if args.top else counter.most_common()
    if args.format == "json":
        print(json.dumps({"field": field, "counts": [{"value": k, "count": v} for k, v in items]}, indent=2))
    else:
        for k, v in items:
            print(f"{k}: {v}")
    if args.top and len(counter) > args.top:
        print(f"Showing top {args.top} of {len(counter)} distinct values for '{field}'.", file=sys.stderr)
    return 0


def cmd_query(args: argparse.Namespace) -> int:
    try:
        fields = _parse_fields_arg(args.fields)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.limit < 1:
        print("Error: --limit must be >= 1.", file=sys.stderr)
        return 2
    if args.offset < 0:
        print("Error: --offset must be >= 0.", file=sys.stderr)
        return 2

    for d_arg, d_val in (("--released-after", args.released_after), ("--released-before", args.released_before)):
        if d_val and not _is_valid_iso_date(d_val, allow_month=True):
            print(f"Error: invalid date for {d_arg}: '{d_val}' (use YYYY-MM-DD or YYYY-MM).", file=sys.stderr)
            return 2

    store = EncyclopediaStore(Path(args.csv), Path(args.cache), force_rebuild=args.rebuild_index)
    try:
        page, total = store.query(
            text=args.text,
            categories=args.category,
            entity_types=args.entity_type,
            tags=args.tag,
            any_tag=args.any_tag,
            pricing=args.pricing,
            free_only=args.free_only,
            open_source=args.open_source,
            deployments=args.deployment,
            released_after=args.released_after,
            released_before=args.released_before,
            min_stars=args.min_stars,
            sort=args.sort,
            limit=args.limit,
            offset=args.offset,
        )
    finally:
        store.close()

    projected = [{f: r.get(f, "") for f in fields} for r in page]
    has_more = (args.offset + len(projected)) < total

    if args.with_meta:
        envelope = {
            "meta": {
                "total": total,
                "returned": len(projected),
                "limit": args.limit,
                "offset": args.offset,
                "has_more": has_more,
                "fields": fields,
                "index_backend": "sqlite_fts5" if store.has_fts5 else "in_memory_fallback",
            },
            "results": projected,
        }
        print(json.dumps(envelope, indent=2, ensure_ascii=False))
        return 0

    if args.format == "jsonl":
        for rec in projected:
            print(json.dumps(rec, ensure_ascii=False))
    elif args.format == "md":
        print(_format_md_table(projected, fields))
    elif args.format == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(projected)
        sys.stdout.write(buf.getvalue())
    elif args.format == "ids":
        for r in page:
            print(r["id"])

    if total > args.offset + len(projected) or args.offset > 0:
        next_hint = f" Refine filters or pass --offset {args.offset + args.limit}." if has_more else ""
        shown_start = args.offset + 1 if projected else 0
        shown_end = args.offset + len(projected)
        if args.offset == 0:
            print(f"Showing {len(projected)} of {total} matches.{next_hint}", file=sys.stderr)
        else:
            print(f"Showing {shown_start}-{shown_end} of {total} matches.{next_hint}", file=sys.stderr)
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    store = EncyclopediaStore(Path(args.csv), Path(args.cache), force_rebuild=args.rebuild_index)
    try:
        found, missing = store.get_by_ids(args.ids)
    finally:
        store.close()

    if missing:
        print(f"Error: ID(s) not found: {', '.join(missing)}", file=sys.stderr)

    if found:
        if args.format == "md":
            print("\n\n".join(_format_record_md(r) for r in found))
        else:
            out: Any = found[0] if len(args.ids) == 1 else found
            print(json.dumps(out, indent=2, ensure_ascii=False))

    return 1 if missing else 0


def cmd_validate(args: argparse.Namespace) -> int:
    csv_path = Path(args.csv)
    errors = validate_csv(csv_path)
    if errors:
        print(f"Validation FAILED with {len(errors)} error(s):", file=sys.stderr)
        for err in errors[:100]:
            print(f"  - {err}", file=sys.stderr)
        if len(errors) > 100:
            print(f"  ... and {len(errors) - 100} more.", file=sys.stderr)
        return 1
    rows = _read_csv_rows(csv_path)
    print(f"Validation OK: {len(rows)} rows, {len(COLUMNS)} columns, 0 errors.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--csv",
        default=str(DEFAULT_CSV),
        help="Path to master CSV (default: ai_search_2026_encyclopedia.csv next to script).",
    )
    common.add_argument(
        "--cache",
        default=str(DEFAULT_CACHE),
        help="Path to SQLite FTS5 cache file.",
    )
    common.add_argument(
        "--rebuild-index",
        action="store_true",
        help="Force rebuilding the SQLite FTS5 index before running the command.",
    )

    parser = argparse.ArgumentParser(
        prog="query_encyclopedia.py",
        description="Progressive, token-efficient CLI for the AI Search 2026 Encyclopedia CSV.",
        epilog=(
            "Examples:\n"
            "  python3 query_encyclopedia.py summary\n"
            "  python3 query_encyclopedia.py facets --field tags --top 20\n"
            "  python3 query_encyclopedia.py query \"video\" --free-only --deployment local\n"
            "  python3 query_encyclopedia.py query --category llm --open-source any_open --fields local --limit 5\n"
            "  python3 query_encyclopedia.py get <id> --format md\n"
            "  python3 query_encyclopedia.py validate\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[common],
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sum = sub.add_parser("summary", help="Show compact dataset overview and counts.", parents=[common])
    p_sum.add_argument("--format", choices=["text", "json"], default="text")
    p_sum.set_defaults(func=cmd_summary)

    p_fac = sub.add_parser("facets", help="List distinct values and counts for a filterable field.", parents=[common])
    p_fac.add_argument("--field", required=True, choices=sorted(FACET_FIELDS))
    p_fac.add_argument("--top", type=int, default=0, help="Show only top N values (0 = all).")
    p_fac.add_argument("--format", choices=["text", "json"], default="text")
    p_fac.set_defaults(func=cmd_facets)

    p_q = sub.add_parser("query", help="Search (BM25 FTS5) and filter entries with field projection.", parents=[common])
    p_q.add_argument("text", nargs="?", default=None, help="Optional full-text search query.")
    p_q.add_argument("--category", action="append", help="Filter by category (repeatable or comma-separated).")
    p_q.add_argument("--entity-type", dest="entity_type", action="append", help="Filter by entity_type (repeatable or comma-separated).")
    p_q.add_argument("--tag", action="append", help="Filter by tag (repeatable; AND by default).")
    p_q.add_argument("--any-tag", action="store_true", help="Match ANY specified --tag instead of ALL.")
    p_q.add_argument("--pricing", action="append", help="Filter by pricing_model (repeatable or comma-separated).")
    p_q.add_argument("--free-only", action="store_true", help="Shortcut for pricing_model in free_oss,free,freemium.")
    p_q.add_argument("--open-source", dest="open_source", choices=["true", "open_weights", "any_open", "false"])
    p_q.add_argument("--deployment", action="append", help="Filter by deployment target (repeatable or comma-separated).")
    p_q.add_argument("--released-after", help="Filter release_date >= YYYY-MM-DD (or YYYY-MM).")
    p_q.add_argument("--released-before", help="Filter release_date <= YYYY-MM-DD (or YYYY-MM).")
    p_q.add_argument("--min-stars", type=int, default=None, help="Minimum github_stars.")
    p_q.add_argument("--sort", choices=["relevance", "release_date", "github_stars", "name"], default="relevance")
    p_q.add_argument("--fields", default="compact", help="Preset (compact|pricing|local|full) or comma-separated column names.")
    p_q.add_argument("--limit", type=int, default=10, help="Maximum results to return (default: 10).")
    p_q.add_argument("--offset", type=int, default=0, help="Pagination offset (default: 0).")
    p_q.add_argument("--format", choices=["jsonl", "md", "csv", "ids"], default="jsonl")
    p_q.add_argument("--with-meta", action="store_true", help="Wrap output JSON with pagination metadata.")
    p_q.set_defaults(func=cmd_query)

    p_get = sub.add_parser("get", help="Fetch full 20-column record(s) by exact ID.", parents=[common])
    p_get.add_argument("ids", nargs="+", help="One or more exact entry IDs.")
    p_get.add_argument("--format", choices=["json", "md"], default="json")
    p_get.set_defaults(func=cmd_get)

    p_val = sub.add_parser("validate", help="Validate master CSV schema, enums, URLs, dates, and uniqueness.", parents=[common])
    p_val.set_defaults(func=cmd_validate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except sqlite3.Error as exc:
        print(f"Database error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
