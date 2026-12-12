
import os
import json
import requests
from pathlib import Path
from dotenv import load_dotenv
from core import db

ROOT = Path(__file__).resolve().parent

load_dotenv(ROOT / ".env")

API_KEY = os.getenv("SERPER_API_KEY")
SEARCH_URL = "https://google.serper.dev/search"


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
            "title": item.get("title"),
            "url": item.get("link"),
            "description": item.get("snippet")
        })

    return results


def get_originals():
    with db() as connection:
        rows = connection.execute(
            "SELECT id, title FROM originals"
        ).fetchall()

        return [dict(row) for row in rows]


def run_search():
    originals = get_originals()
    results = []

    for original in originals:
        title = original["title"]

        queries = [
            f'"{title}" video',
            f'"{title}" official video',
            f'"{title}" video repost'
        ]

        seen = set()

        for query in queries:
            print("Searching:", query)

            for item in search_web(query):
                url = item["url"]

                if not url or url in seen:
                    continue

                seen.add(url)

                results.append({
                    "original_id": original["id"],
                    "original_title": title,
                    "query": query,
                    **item,
                    "status": "review pending"
                })

    output = ROOT / "search_results.json"

    with open(output, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4)

    return results


if __name__ == "__main__":
    results = run_search()
    print(json.dumps(results, indent=4))
    print("Total results:", len(results))
