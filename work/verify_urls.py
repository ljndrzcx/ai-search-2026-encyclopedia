#!/usr/bin/env python3
"""Verify all unique URLs from work/candidates/*.json with persistent caching in work/http_cache/.

Also resolves youtu.be/<id> links referencing @theAIsearch deep-dive videos to extract their primary links.
"""
import concurrent.futures
import gzip
import hashlib
import html
import json
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
CAND_DIR = WORK / "candidates"
VIDEOS_DIR = WORK / "videos"
CACHE_DIR = WORK / "http_cache" / "pages"
OUT_SUMMARY = WORK / "url_verification_summary.json"

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
META_DESC_RE = re.compile(
    r'<meta[^>]+(?:name=["\'](?:description|og:description)["\']|property=["\']og:description["\'])[^>]+content=["\'](.*?)["\']',
    re.I | re.S,
)
META_DESC_RE2 = re.compile(
    r'<meta[^>]+content=["\'](.*?)["\'][^>]+(?:name=["\'](?:description|og:description)["\']|property=["\']og:description["\'])',
    re.I | re.S,
)
META_DATE_RE = re.compile(
    r'(?:property=["\']article:published_time["\']|name=["\'](?:date|pubdate|publish-date)["\'])[^>]+content=["\']([^"\']+)["\']',
    re.I,
)
JSONLD_DATE_RE = re.compile(r'"datePublished"\s*:\s*"([^"]+)"', re.I)
GH_LINK_RE = re.compile(r"https?://github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+)(?:[/?#\"'<>\s]|$)")
HF_LINK_RE = re.compile(
    r"https?://huggingface\.co/(?:(spaces|datasets)/)?([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+)(?:[/?#\"'<>\s]|$)"
)
ARXIV_RE = re.compile(r"https?://arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5})")
HREF_RE = re.compile(r'href=["\'](https?://[^"\']+)["\']', re.I)
SCRIPT_STYLE_RE = re.compile(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", re.I | re.S)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

GH_IGNORE_OWNERS = {"login", "signup", "features", "pricing", "about", "site", "sponsors", "topics", "explore", "settings", "notifications", "issues", "pulls", "marketplace", "orgs", "users", "apps", "collections", "events", "readme", "security", "enterprise"}
HF_IGNORE_OWNERS = {"models", "datasets", "spaces", "docs", "blog", "papers", "posts", "login", "join", "pricing", "enterprise", "inference", "tasks", "organizations", "collections", "settings", "new", "api"}

host_locks = {}
host_locks_guard = threading.Lock()
host_last_hit = {}


def rate_limit_host(url: str, min_gap: float = 0.25):
    host = urllib.parse.urlparse(url).netloc.lower()
    with host_locks_guard:
        if host not in host_locks:
            host_locks[host] = threading.Lock()
        lock = host_locks[host]
    with lock:
        now = time.monotonic()
        last = host_last_hit.get(host, 0.0)
        wait = min_gap - (now - last)
        if wait > 0:
            time.sleep(wait)
        host_last_hit[host] = time.monotonic()


def cache_path(url: str) -> Path:
    h = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return CACHE_DIR / f"{h}.json"


def clean_html_text(raw: str) -> str:
    t = SCRIPT_STYLE_RE.sub(" ", raw)
    t = TAG_RE.sub(" ", t)
    t = html.unescape(t)
    t = WS_RE.sub(" ", t).strip()
    return t


def extract_links_and_signals(url: str, final_url: str, raw_html: str) -> dict:
    title_m = TITLE_RE.search(raw_html)
    title = html.unescape(WS_RE.sub(" ", title_m.group(1)).strip())[:200] if title_m else ""

    desc_m = META_DESC_RE.search(raw_html) or META_DESC_RE2.search(raw_html)
    meta_desc = html.unescape(WS_RE.sub(" ", desc_m.group(1)).strip())[:400] if desc_m else ""

    pub_date = ""
    dm = META_DATE_RE.search(raw_html) or JSONLD_DATE_RE.search(raw_html)
    if dm:
        pub_date = dm.group(1)[:32]

    gh_repos = []
    seen_gh = set()
    for owner, repo in GH_LINK_RE.findall(raw_html):
        repo_c = repo.rstrip(".,;:)\"'").removesuffix(".git")
        if owner.lower() in GH_IGNORE_OWNERS or repo_c.lower() in ("issues", "pulls", "stargazers", "forks", "actions", "releases", "wiki", "discussions", "network", "graphs"):
            continue
        if len(repo_c) < 2 or repo_c.startswith(("{{", "$")):
            continue
        key = f"{owner.lower()}/{repo_c.lower()}"
        if key not in seen_gh:
            seen_gh.add(key)
            gh_repos.append(f"https://github.com/{owner}/{repo_c}")

    hf_items = []
    seen_hf = set()
    for kind, org, repo in HF_LINK_RE.findall(raw_html):
        repo_c = repo.rstrip(".,;:)\"'")
        if org.lower() in HF_IGNORE_OWNERS or len(repo_c) < 2:
            continue
        if kind:
            u = f"https://huggingface.co/{kind}/{org}/{repo_c}"
        else:
            u = f"https://huggingface.co/{org}/{repo_c}"
        key = u.lower()
        if key not in seen_hf:
            seen_hf.add(key)
            hf_items.append(u)

    arxiv_ids = sorted(set(ARXIV_RE.findall(raw_html)))[:5]

    text = clean_html_text(raw_html)
    low = text.lower()

    coming_soon = bool(re.search(
        r"\b(code|weights|model|checkpoint|demo|release|source|github|repo)\b.{0,40}\b(coming soon|will be released|to be released|under construction|releasing soon|stay tuned)\b|\b(coming soon|stay tuned for code)\b",
        low,
    ))
    # More specific check: are "coming soon" badges right next to code/github button?
    has_waitlist = bool(re.search(r"\b(join (the )?waitlist|request (early )?access|sign up for (the )?waitlist|private beta|invite[- ]only)\b", low))
    has_contact_sales = bool(re.search(r"\b(contact sales|book a demo|schedule a demo|talk to sales)\b", low))
    has_pricing_link = bool(re.search(r'href=["\'][^"\']*pric(e|ing)[^"\']*["\']', raw_html, re.I))
    has_hf_or_gh = bool(gh_repos or hf_items)

    return {
        "title": title,
        "meta_description": meta_desc,
        "published_date": pub_date,
        "github_urls": gh_repos[:8],
        "hf_urls": hf_items[:8],
        "arxiv_ids": arxiv_ids,
        "coming_soon_signal": coming_soon,
        "waitlist_signal": has_waitlist,
        "contact_sales_signal": has_contact_sales,
        "has_pricing_link": has_pricing_link,
        "has_gh_or_hf": has_hf_or_gh,
        "text_snippet": text[:1400],
    }


def fetch_url(url: str) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cp = cache_path(url)
    if cp.exists():
        try:
            return json.loads(cp.read_text(encoding="utf-8"))
        except Exception:
            pass

    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc.lower()

    # For youtube/youtu.be internal links, don't waste HTTP — check local metadata!
    if host in ("youtu.be", "www.youtube.com", "youtube.com"):
        m = re.search(r"(?:youtu\.be/|v=)([A-Za-z0-9_\-]{11})", url)
        res = {"url": url, "final_url": url, "status": "youtube_local", "ok": True, "yt_id": m.group(1) if m else ""}
        if m:
            vdir = VIDEOS_DIR / m.group(1)
            if (vdir / "metadata.json").exists():
                meta = json.loads((vdir / "metadata.json").read_text(encoding="utf-8"))
                desc = meta.get("description") or ""
                # Extract non-footer URLs from that deep-dive video
                durls = []
                for line in desc.splitlines():
                    ll = line.lower().strip()
                    if ll.startswith(("newsletter:", "find ai tools", "here's my equipment", "thanks to our sponsor", "sponsored by")):
                        continue
                    for u in re.findall(r"https?://[^\s<>\"')\]]+", line):
                        uc = u.rstrip(".,;:!?)")
                        if not any(d in uc.lower() for d in ("aisearch.substack", "ai-search.io", "ko-fi.com", "amzn.to", "dell.com", "nvda.ws", "youtu.be", "youtube.com")):
                            durls.append(uc)
                res["yt_title"] = meta.get("title")
                res["yt_upload_date"] = meta.get("upload_date")
                res["yt_desc_urls"] = durls[:10]
        cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return res

    # Skip binary PDFs (just HEAD check or quick range)
    if parsed.path.lower().endswith(".pdf"):
        rate_limit_host(url, 0.2)
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
        ctx = ssl.create_default_context()
        try:
            with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                res = {"url": url, "final_url": resp.geturl(), "status": resp.status, "ok": resp.status < 400, "is_pdf": True}
        except urllib.error.HTTPError as e:
            res = {"url": url, "final_url": url, "status": e.code, "ok": e.code < 400, "is_pdf": True, "error": str(e)}
        except Exception as e:
            res = {"url": url, "final_url": url, "status": 0, "ok": False, "is_pdf": True, "error": str(e)[:150]}
        cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return res

    # Skip direct HF/GH API fetches here (we handle full metadata in enrich_github_hf.py) — still do lightweight check for HF/GH HTML or status!
    ctx = ssl.create_default_context()
    last_err = ""
    for attempt in range(2):
        rate_limit_host(url, 0.25)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=14, context=ctx) as resp:
                status = resp.status
                final_url = resp.geturl()
                ctype = resp.headers.get("Content-Type", "")
                raw_bytes = resp.read(600_000)
                if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                    try:
                        raw_bytes = gzip.decompress(raw_bytes)
                    except Exception:
                        pass
                raw_html = raw_bytes.decode("utf-8", errors="replace")
                info = {"url": url, "final_url": final_url, "status": status, "ok": 200 <= status < 400, "content_type": ctype[:60]}
                if "html" in ctype.lower() or raw_html.lstrip().startswith(("<!", "<html", "<HTML")):
                    info.update(extract_links_and_signals(url, final_url, raw_html))
                else:
                    info["text_snippet"] = raw_html[:500]
                cp.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
                return info
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            status = e.code
            if status in (404, 410):
                res = {"url": url, "final_url": url, "status": status, "ok": False, "error": last_err}
                cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
                return res
            if status in (403, 429, 503):
                # Some sites (OpenAI, Anthropic, Cloudflare) return 403 to urllib — record it clearly
                res = {"url": url, "final_url": url, "status": status, "ok": False, "blocked": status == 403, "error": last_err}
                if status == 429 and attempt == 0:
                    time.sleep(2.5)
                    continue
                cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
                return res
        except Exception as e:
            last_err = str(e)[:150]
            if attempt == 0:
                time.sleep(1.0)
                continue

    res = {"url": url, "final_url": url, "status": 0, "ok": False, "error": last_err}
    cp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


def main():
    uniq = []
    seen = set()
    for f in sorted(CAND_DIR.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for item in d["content_links"]:
            u = item["url"]
            if u not in seen:
                seen.add(u)
                uniq.append(u)

    print(f"Verifying {len(uniq)} unique URLs (cached in {CACHE_DIR})...", flush=True)
    results = {}
    done = 0
    ok_cnt = 0
    dead_cnt = 0
    blocked_cnt = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(fetch_url, u): u for u in uniq}
        for fut in concurrent.futures.as_completed(futs):
            u = futs[fut]
            r = fut.result()
            results[u] = r
            done += 1
            if r.get("ok"):
                ok_cnt += 1
            elif r.get("blocked") or r.get("status") == 403:
                blocked_cnt += 1
            else:
                dead_cnt += 1
            if done % 100 == 0 or done == len(uniq):
                print(f"[{done}/{len(uniq)}] ok={ok_cnt} blocked(403)={blocked_cnt} dead/err={dead_cnt}", flush=True)

    OUT_SUMMARY.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_SUMMARY}")


if __name__ == "__main__":
    main()
