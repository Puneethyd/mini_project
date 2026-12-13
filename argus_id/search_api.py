import os
import re
import json
import time
import requests

from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime, timezone
from tempfile import NamedTemporaryFile
from dotenv import load_dotenv
from core import db

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "search_results.json"

load_dotenv(ROOT / ".env")

API_KEY = os.getenv("SERPER_API_KEY")
SEARCH_URL = "https://google.serper.dev/search"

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
            "num": 10
        },
        timeout=30
    )

    response.raise_for_status()

    results = []

    for item in response.json().get("organic", []):

        results.append({
            "title": item.get("title") or "",
            "url": item.get("link") or "",
            "description": item.get("snippet") or ""
        })

    return results


def get_originals():

    with db() as connection:

        rows = connection.execute(
            """
            SELECT id, title, description,
                   keywords, creator, duration
            FROM originals
            """
        ).fetchall()

        return [dict(row) for row in rows]


def generate_queries(original):

    title = original["title"].strip()

    creator = (original.get("creator") or "").strip()

    description = (
        original.get("description") or ""
    ).strip()

    keywords = [
        word.strip()
        for word in (original.get("keywords") or "").split(",")
        if word.strip()
    ]

    keyword_text = " ".join(keywords[:4])

    queries = [
        f'"{title}" video'
    ]

    if creator:
        queries.append(
            f'"{title}" "{creator}" video'
        )

    if keyword_text:
        queries.append(
            f'"{title}" {keyword_text}'
        )

    if description:
        short_description = " ".join(
            description.split()[:12]
        )

        queries.append(
            f'"{title}" {short_description}'
        )

    queries.extend([
        f'"{title}" video repost',
        f'"{title}" video clip',
        f'"{title}" full video'
    ])

    return list(dict.fromkeys(queries))[:5]

def classify_source(url):

    parsed = urlparse(url)
    domain = (parsed.hostname or "").lower()

    if parsed.path.lower().endswith(VIDEO_EXTENSIONS):
        return "direct video"

    if any(
        domain == platform
        or domain.endswith("." + platform)
        for platform in VIDEO_PLATFORMS
    ):
        return "video platform"

    if domain == "t.me":
        return "telegram"

    return "website"


def relevance_score(original, item):

    def tokenize(value):
        return set(
            re.findall(
                r"\w+",
                (value or "").lower()
            )
        )

    title = original["title"].lower().strip()

    result_title = (item.get("title") or "").lower()

    description = (
        item.get("description") or ""
    ).lower()

    combined = result_title + " " + description

    combined_words = tokenize(combined)

    score = 0

    title_words = tokenize(title)

    if title_words:

        title_matches = len(
            title_words & combined_words
        )

        score += 35 * (
            title_matches / len(title_words)
        )

    if title and title in result_title:
        score += 15

    keyword_words = tokenize(
        original.get("keywords")
    )

    if keyword_words:

        keyword_matches = len(
            keyword_words & combined_words
        )

        score += 20 * (
            keyword_matches / len(keyword_words)
        )

    creator = (
        original.get("creator") or ""
    ).lower().strip()

    if creator and creator in combined:
        score += 15

    description_words = tokenize(
        original.get("description")
    )

    stopwords = {
        "a", "an", "the", "is", "of",
        "in", "on", "and", "to", "with",
        "for", "this", "that", "it"
    }

    description_words -= stopwords

    if description_words:

        description_matches = len(
            description_words & combined_words
        )

        score += 10 * (
            description_matches /
            len(description_words)
        )

    source_type = classify_source(item["url"])

    if source_type in (
        "direct video", "video platform"
    ):
        score += 5

    return round(min(score, 100), 2)

def load_previous_results():

    if not OUTPUT.exists():
        return []

    with open(OUTPUT, "r", encoding="utf-8") as f:

        data = json.load(f)

        if not isinstance(data, list):
            raise ValueError("Invalid search results format")

        return data


def save_results(results):

    temporary = None

    try:

        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=ROOT,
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


def run_search():

    if not API_KEY:
        raise ValueError("SERPER_API_KEY is missing")

    originals = get_originals()

    previous = load_previous_results()

    records = {
        (item["original_id"], item["url"]): item
        for item in previous
    }

    errors = []
    new_results = 0
    successful_queries = 0

    for original in originals:

        title = original["title"]

        queries = generate_queries(original)

        for query in queries:

            print("Searching:", query)

            try:

                items = search_web(query)
                successful_queries += 1

            except requests.RequestException as e:

                errors.append(
                    f"{query}: {e}"
                )

                continue

            for item in items:

                url = item["url"]

                parsed = urlparse(url)

                if (
                    parsed.scheme not in ("http", "https")
                    or not parsed.hostname
                ):
                    continue

                key = (original["id"], url)

                now = datetime.now(
                    timezone.utc
                ).isoformat()

                score = relevance_score(original, item)

                existing = records.get(key)

                if existing:

                    existing.update({
                        **item,
                        "original_title": title,
                        "relevance_score": score,
                        "source_type": classify_source(url),
                        "last_seen": now
                    })

                    continue

                records[key] = {
                    "original_id": original["id"],
                    "original_title": title,
                    "query": query,
                    **item,
                    "source_type": classify_source(url),
                    "relevance_score": score,
                    "status": "review pending",
                    "discovered_at": now,
                    "last_seen": now
                }

                new_results += 1

            time.sleep(0.5)

    results = sorted(
        records.values(),
        key=lambda x: x.get("relevance_score", 0),
        reverse=True
    )

    save_results(results)

    print("Successful queries:", successful_queries)
    print("New results:", new_results)
    print("Total stored results:", len(results))
    print("Errors:", errors)

    return results


if __name__ == "__main__":

    results = run_search()

    print(json.dumps(results, indent=4))