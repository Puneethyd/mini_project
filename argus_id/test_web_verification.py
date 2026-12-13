
import json

from web_verification import verify_candidates


candidates = [
    {
        "title": "Test website video discovery",
        "url": "http://127.0.0.1:9000/index.html",
        "known_original": False,
        "visual_score": 85,
        "hybrid_score": 80
    },
    {
        "title": "Direct video discovery",
        "url": "http://127.0.0.1:9000/dupe.mp4",
        "known_original": False,
        "visual_score": 90,
        "hybrid_score": 85
    },
    {
        "title": "External video candidate",
        "url": "https://example.com/video.mp4",
        "known_original": False
    },
    {
        "title": "Known original video",
        "url": "https://www.youtube.com/watch?v=dEToV3noQfY",
        "known_original": True
    }
]

result = verify_candidates(candidates)

print("\nVERIFICATION TEST RESULT")
print("=" * 60)

print(json.dumps(result, indent=4))

assert result["eligible_candidates"] == 2
assert result["manual_review"] == 1
assert result["known_originals"] == 1
assert result["fingerprint_scan"] is not None
assert result["fingerprint_scan"]["detected"] > 0
assert not result["fingerprint_scan"]["errors"]
assert not result["errors"]

print("\nALL VERIFICATION TESTS PASSED")
