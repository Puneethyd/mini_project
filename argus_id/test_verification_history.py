
import json

from scheduler import execute_job
from web_verification import verify_candidates
from verification_history import (
    get_verification_results,
    get_verification_summary
)

candidates = [
    {
        "original_id": 1,
        "url": "http://127.0.0.1:9000/index.html",
        "known_original": False,
        "visual_score": 85,
        "hybrid_score": 80
    },
    {
        "original_id": 1,
        "url": "http://127.0.0.1:9000/dupe.mp4",
        "known_original": False,
        "visual_score": 90,
        "hybrid_score": 85
    }
]

run = execute_job(
    "candidate_verification",
    lambda: verify_candidates(candidates)
)

assert run["status"] == "success"

results = get_verification_results()

local_results = [
    item for item in results
    if item["original_id"] == 1
    and item["video_url"].startswith(
        "http://127.0.0.1:9000/"
    )
]

print("\nPERSISTENT VERIFICATION RESULTS")

print(json.dumps(local_results, indent=4))

assert len(local_results) == 3

assert sum(
    r["status"] == "Fingerprint match"
    for r in local_results
) == 2

assert sum(
    r["status"] == "No fingerprint match"
    for r in local_results
) == 1

trimmed = next(
    r for r in local_results
    if r["video_url"].endswith("/dupe.mp4")
)

assert len(trimmed["candidate_urls"]) == 2

print("\nVERIFICATION SUMMARY")

print(json.dumps(
    get_verification_summary(),
    indent=4
))

print("\nALL VERIFICATION HISTORY TESTS PASSED")
