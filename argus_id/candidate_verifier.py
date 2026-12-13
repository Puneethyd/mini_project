
import json

from pathlib import Path
from collections import Counter
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent

SEARCH_RESULTS = ROOT / "search_results.json"

VIDEO_EXTENSIONS = (
    ".mp4", ".avi", ".mov",
    ".mkv", ".webm"
)

VIDEO_PLATFORMS = (
    "youtube.com",
    "youtu.be",
    "vimeo.com",
    "dailymotion.com",
    "tiktok.com",
    "facebook.com",
    "instagram.com"
)

STOCK_PLATFORMS = (
    "vecteezy.com",
    "shutterstock.com",
    "pixabay.com",
    "pexels.com",
    "stock.adobe.com",
    "storyblocks.com",
    "videezy.com",
    "motionarray.com"
)

EXCLUDED_PLATFORMS = (
    "t.me",
    "telegram.me",
    "telegram.org",
    "discord.com",
    "discord.gg",
    "discordapp.com"
)


def domain_matches(domain, platforms):

    return any(
        domain == platform
        or domain.endswith("." + platform)
        for platform in platforms
    )


def classify_candidate(item):

    url = item.get("url", "")

    parsed = urlparse(url)

    domain = (parsed.hostname or "").lower()

    if item.get("known_original"):

        return "known original"

    if domain_matches(domain, EXCLUDED_PLATFORMS):

        return "excluded platform"

    if domain_matches(domain, ("google.com",)):

        return "unresolved search link"

    if domain_matches(domain, STOCK_PLATFORMS):

        return "stock footage review"

    if domain_matches(domain, VIDEO_PLATFORMS):

        return "platform review"

    if (
        parsed.scheme == "http"
        and parsed.netloc == "127.0.0.1:9000"
    ):

        if parsed.path.lower().endswith(
            VIDEO_EXTENSIONS
        ):

            return "local direct video"

        return "local webpage"

    if parsed.path.lower().endswith(
        VIDEO_EXTENSIONS
    ):

        return "authorization required"

    return "webpage review"


def candidate_priority(item):

    visual = item.get("visual_score")

    hybrid = item.get("hybrid_score", 0)

    if item.get("known_original"):

        return "excluded"

    if visual is None:

        return "text only"

    if visual >= 70 or hybrid >= 70:

        return "high"

    if visual >= 55 or hybrid >= 55:

        return "medium"

    return "low"


def analyze_candidates():

    with open(
        SEARCH_RESULTS,
        encoding="utf-8"
    ) as f:

        results = json.load(f)

    candidates = []

    for item in results:

        candidate = dict(item)

        candidate["verification_type"] = (
            classify_candidate(item)
        )

        candidate["verification_priority"] = (
            candidate_priority(item)
        )

        candidates.append(candidate)

    return candidates


if __name__ == "__main__":

    candidates = analyze_candidates()

    print("\nVERIFICATION CLASSIFICATION")
    print("=" * 60)

    counts = Counter(
        item["verification_type"]
        for item in candidates
    )

    for name, count in counts.most_common():

        print(name, ":", count)

    print("\nCANDIDATE PRIORITIES")
    print("=" * 60)

    priorities = Counter(
        item["verification_priority"]
        for item in candidates
    )

    for name, count in priorities.most_common():

        print(name, ":", count)

    print("\nHIGH PRIORITY CANDIDATES")
    print("=" * 60)

    for item in candidates:

        if item["verification_priority"] == "high":

            print("Title:", item["title"])

            print(
                "Type:",
                item["verification_type"]
            )

            print(
                "Visual:",
                item.get("visual_score")
            )

            print("-" * 60)
