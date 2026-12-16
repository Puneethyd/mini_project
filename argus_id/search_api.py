
import re
import json
import time
import requests
from filelock import FileLock
from query_engine import generate_search_plan
from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime, timezone
from tempfile import NamedTemporaryFile

from core import db

from search_config import (
    API_KEY,
    SEARCH_URL,
    WEB_QUERY_LIMIT,
    VIDEO_QUERY_LIMIT,
    RESULTS_PER_QUERY
)

from thumbnail_search import (
    search_videos,
    download_thumbnail
)

from adaptive_visual import (
    extract_raw_frames,
    adaptive_compare_fast
)

from visual_search import hybrid_score

from source_identity import (
    normalize_url,
    youtube_id,
    ensure_source_schema,
    is_known_original
)


ROOT = Path(__file__).resolve().parent

OUTPUT = ROOT / "search_results.json"

VIDEO_EXTENSIONS = (
    ".mp4", ".avi", ".mov", ".mkv", ".webm"
)

VIDEO_PLATFORMS = (
    "youtube.com",
    "youtu.be",
    "vimeo.com",
    "dailymotion.com",
    "facebook.com",
    "instagram.com"
)


def utc_now():

    return datetime.now(
        timezone.utc
    ).isoformat()


def search_web(query):

    if not API_KEY:
        raise ValueError("SERPER_API_KEY is missing")

    response = requests.post(
        SEARCH_URL,
        headers={
            "X-API-KEY": API_KEY,
            "Content-Type": "application/json"
        },
        json={
            "q": query,
            "num": RESULTS_PER_QUERY
        },
        timeout=30
    )

    response.raise_for_status()

    return [
        {
            "title": item.get("title") or "",
            "url": item.get("link") or "",
            "description": item.get("snippet") or "",
            "search_type": "web"
        }
        for item in response.json().get("organic", [])
    ]


def get_originals():

    ensure_source_schema()

    connection = db()

    try:

        rows = connection.execute(
            """
            SELECT id, title, description,
                   keywords, creator, duration,
                   file_path, original_url
            FROM originals
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:

        connection.close()


def creator_variants(creator):

    creator = (creator or "").strip()

    variants = []

    if creator:

        variants.append(creator)

        handles = re.findall(
            r"@[\w.-]+",
            creator
        )

        variants.extend(handles)

        variants.extend(
            handle.lstrip("@")
            for handle in handles
        )

        name = re.sub(
            r"\([^)]*\)",
            "",
            creator
        ).strip()

        if name:
            variants.append(name)

    return list(dict.fromkeys(variants))


def generate_queries(original):

    title = original["title"].strip()

    creators = creator_variants(
        original.get("creator")
    )

    keywords = [
        word.strip()
        for word in (
            original.get("keywords") or ""
        ).split(",")
        if word.strip()
    ]

    description = (
        original.get("description") or ""
    ).strip()

    queries = [title]

    if creators:

        queries.append(
            f"{title} {creators[-1]}"
        )

    if keywords:

        queries.append(
            " ".join(keywords[:4])
        )

    if description:

        queries.append(
            " ".join(description.split()[:12])
        )

    queries.extend([
        f"{title} video",
        f"{title} repost",
        f"{title} clip"
    ])

    return list(dict.fromkeys(queries))


def classify_source(url):

    parsed = urlparse(url)

    domain = (parsed.hostname or "").lower()

    if parsed.path.lower().endswith(
        VIDEO_EXTENSIONS
    ):

        return "direct video"

    if youtube_id(url):

        return "video platform"

    if domain in (
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com"
    ):

        return "website"

    if any(
        domain == platform
        or domain.endswith("." + platform)
        for platform in VIDEO_PLATFORMS
    ):

        return "video platform"

    if domain == "t.me":

        return "telegram"

    return "website"


def tokenize(value):

    return set(
        re.findall(
            r"\w+",
            (value or "").lower()
        )
    )


def relevance_score(original, item):

    title = original["title"].lower().strip()

    result_title = (
        item.get("title") or ""
    ).lower()

    description = (
        item.get("description") or ""
    ).lower()

    channel = (
        item.get("channel") or ""
    ).lower()

    combined = " ".join([
        result_title,
        description,
        channel
    ])

    words = tokenize(combined)

    score = 0

    title_words = tokenize(title)

    if title_words:

        score += 35 * (
            len(title_words & words)
            / len(title_words)
        )

    if title and title in result_title:

        score += 15

    keyword_words = tokenize(
        original.get("keywords")
    )

    if keyword_words:

        score += 20 * (
            len(keyword_words & words)
            / len(keyword_words)
        )

    creators = creator_variants(
        original.get("creator")
    )

    if any(
        re.search(
            r"(?<!\w)"
            + re.escape(creator.lower())
            + r"(?!\w)",
            combined
        )
        for creator in creators
    ):

        score += 15

    stopwords = {
        "a", "an", "the", "is", "of",
        "in", "on", "and", "to", "with",
        "for", "this", "that", "it"
    }

    description_words = (
        tokenize(original.get("description"))
        - stopwords
    )

    if description_words:

        score += 10 * (
            len(description_words & words)
            / len(description_words)
        )

    if classify_source(item["url"]) in (
        "direct video",
        "video platform"
    ):

        score += 5

    return round(min(score, 100), 2)


def load_previous_results():

    if not OUTPUT.exists():
        return []

    with open(
        OUTPUT,
        "r",
        encoding="utf-8"
    ) as f:

        data = json.load(f)

    if not isinstance(data, list):

        raise ValueError(
            "Invalid search results format"
        )

    return data


def save_results(results):

    temporary = None

    try:

        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=OUTPUT.parent,
            suffix=".tmp",
            delete=False
        ) as f:

            temporary = Path(f.name)

            json.dump(
                results,
                f,
                indent=4,
                ensure_ascii=False
            )

        temporary.replace(OUTPUT)

    finally:

        if temporary and temporary.exists():

            temporary.unlink()


def load_original_frames(original):

    file_path = original.get("file_path")

    if not file_path:

        return []

    path = ROOT / file_path

    if not path.is_file():

        print("Original file missing:", path)

        return []

    try:

        return extract_raw_frames(path)

    except Exception as e:

        print("Frame extraction failed:", e)

        return []



def merge_candidate(candidates, item, query):

    url = normalize_url(
        item.get("url") or ""
    )

    if not url:
        return

    domain = (urlparse(url).hostname or "").lower()

    excluded_domains = (
        "t.me",
        "telegram.me",
        "telegram.org",
        "discord.com",
        "discord.gg",
        "discordapp.com"
    )

    if any(
        domain == excluded
        or domain.endswith("." + excluded)
        for excluded in excluded_domains
    ):
        return

    existing = candidates.get(url, {})

    merged = dict(existing)

    for key, value in item.items():

        if value not in (None, ""):

            merged[key] = value

    merged["url"] = url

    queries = list(
        existing.get("queries", [])
    )

    if query not in queries:

        queries.append(query)

    merged["queries"] = queries

    candidates[url] = merged


def collect_candidates(original):

    plan = generate_search_plan(original)

    candidates = {}
    errors = []
    successful_queries = 0

    for query in plan["web"][:WEB_QUERY_LIMIT]:

        print("Web search:", query)

        try:

            for item in search_web(query):

                merge_candidate(
                    candidates,
                    item,
                    query
                )

            successful_queries += 1

        except requests.RequestException as e:

            errors.append(
                f"Web search: {query}: {e}"
            )

        time.sleep(0.5)

    for query in plan["video"][:VIDEO_QUERY_LIMIT]:

        print("Video search:", query)

        try:

            for item in search_videos(
                query,
                num=RESULTS_PER_QUERY
            ):

                merge_candidate(
                    candidates,
                    item,
                    query
                )

            successful_queries += 1

        except requests.RequestException as e:

            errors.append(
                f"Video search: {query}: {e}"
            )

        time.sleep(0.5)

    return (
        candidates,
        successful_queries,
        errors
    )

def run_search(original_id=None):
    """Return saved discoveries, scoped to the requested video if supplied."""
    results = search_report(original_id)["results"]
    if original_id is None:
        return results
    return [row for row in results if row["original_id"] == original_id]


def search_report(original_id=None):
    # Serialize the whole read/merge/write across API and scheduler processes.
    with FileLock(str(OUTPUT) + ".lock", timeout=0):
        return _search_report(original_id)


def _search_report(target_id):

    if not API_KEY:

        raise ValueError(
            "SERPER_API_KEY is missing"
        )

    originals = get_originals()
    if target_id is not None:
        originals = [row for row in originals if row["id"] == target_id]
        if not originals:
            raise LookupError("Original video not found")

    previous = load_previous_results()

    records = {}

    original_map = {
        item["id"]: item
        for item in originals
    }

    untouched = []
    seen = set()
    for item in previous:
        if target_id is not None and item["original_id"] != target_id:
            untouched.append(item)
            continue

        url = normalize_url(
            item.get("url") or ""
        )

        if not url:
            continue

        original_id = item["original_id"]

        key = (original_id, url)

        record = {
            **item,
            "url": url
        }

        record.setdefault(
            "text_score",
            record.get("relevance_score", 0)
        )

        record.setdefault(
            "visual_score",
            None
        )

        record.setdefault(
            "hybrid_score",
            record.get("relevance_score", 0)
        )

        original = original_map.get(
            original_id, {}
        )

        known = is_known_original(
            original.get("original_url"),
            url
        )

        record["known_original"] = known

        if known:

            record["status"] = "known original"

        existing = records.get(key)

        if existing:

            old_status = existing.get(
                "status", "review pending"
            )

            new_status = record.get(
                "status", "review pending"
            )

            if (
                old_status != "review pending"
                and new_status == "review pending"
            ):

                record["status"] = old_status

        records[key] = record

    errors = []

    new_results = 0

    successful_queries = 0

    visual_count = 0

    thumbnail_cache = {}

    for original in originals:

        print("\n" + "=" * 60)

        print("Original:", original["title"])

        frames = load_original_frames(original)

        print("Original frames:", len(frames))

        candidates, success, failures = (
            collect_candidates(original)
        )

        successful_queries += success

        errors.extend(failures)

        print(
            "Unique candidates:",
            len(candidates)
        )

        for index, item in enumerate(
            candidates.values(),
            start=1
        ):

            url = item["url"]

            key = (original["id"], url)

            seen.add(key)
            text_score = relevance_score(
                original,
                item
            )

            visual_score = None

            visual_details = None

            thumbnail_url = item.get(
                "thumbnail_url"
            )

            if frames and thumbnail_url:

                try:

                    if thumbnail_url not in thumbnail_cache:

                        thumbnail_cache[thumbnail_url] = (
                            download_thumbnail(
                                thumbnail_url
                            )
                        )

                    thumbnail = thumbnail_cache[
                        thumbnail_url
                    ]

                    if thumbnail is not None:

                        visual_details = (
                            adaptive_compare_fast(
                                frames,
                                thumbnail
                            )
                        )

                        visual_score = (
                            visual_details["visual_score"]
                        )

                        visual_count += 1

                except Exception as e:

                    errors.append(
                        f"Thumbnail analysis: {url}: {e}"
                    )

            score = hybrid_score(
                text_score,
                visual_score
            )

            known = is_known_original(
                original.get("original_url"),
                url
            )

            existing = records.get(key, {})

            status = existing.get(
                "status",
                "review pending"
            )

            if known:

                status = "known original"

            elif status == "known original":

                status = "review pending"

            if key not in records:

                new_results += 1

            now = utc_now()

            records[key] = {
                **existing,
                **item,
                "original_id": original["id"],
                "original_title": original["title"],
                "query": item.get(
                    "queries", [""]
                )[0],
                "source_type": classify_source(url),
                "text_score": text_score,
                "visual_score": visual_score,
                "hybrid_score": score,
                "relevance_score": score,
                "visual_details": visual_details,
                "scoring_method": (
                    "hybrid"
                    if visual_score is not None
                    else "text only"
                ),
                "known_original": known,
                "status": status,
                "discovered_at": existing.get(
                    "discovered_at", now
                ),
                "last_seen": now
            }

            print(
                f"[{index}/{len(candidates)}]",
                item.get("title", "")[:60],
                "| Text:", text_score,
                "| Visual:", visual_score,
                "| Hybrid:", score,
                "|", status
            )

    results = sorted(
        [*untouched, *records.values()],
        key=lambda item: item.get(
            "relevance_score", 0
        ),
        reverse=True
    )

    save_results(results)

    print("\n" + "=" * 60)

    print("SEARCH SUMMARY")

    print("Successful queries:", successful_queries)

    print("New results:", new_results)

    print("Total stored results:", len(results))

    print("Thumbnails analyzed:", visual_count)

    print(
        "Known originals:",
        sum(
            bool(item.get("known_original"))
            for item in results
        )
    )

    print("Errors:", errors)

    return {
        "results": results,
        "current": [records[key] for key in sorted(seen)],
        "successful_queries": successful_queries,
        "new_results": new_results,
        "visual_analyses": visual_count,
        "errors": errors,
    }


if __name__ == "__main__":

    run_search()
