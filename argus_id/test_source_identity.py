
from source_identity import (
    normalize_url,
    is_known_original
)

original = (
    "https://www.youtube.com/shorts/dEToV3noQfY"
)

tests = [
    (
        "YouTube Shorts",
        original,
        True
    ),
    (
        "YouTube Watch",
        "https://www.youtube.com/watch?v=dEToV3noQfY",
        True
    ),
    (
        "Mobile YouTube",
        "https://m.youtube.com/shorts/dEToV3noQfY",
        True
    ),
    (
        "Short URL",
        "https://youtu.be/dEToV3noQfY",
        True
    ),
    (
        "Tracking parameters",
        "https://youtu.be/dEToV3noQfY?si=abc123",
        True
    ),
    (
        "Different video",
        "https://www.youtube.com/watch?v=LGxqDHBuvWo",
        False
    ),
    (
        "Unrelated website",
        "https://example.com/video.mp4",
        False
    ),
    (
        "Missing URL",
        "",
        False
    )
]

passed = 0

for name, url, expected in tests:

    actual = is_known_original(
        original,
        url
    )

    success = actual == expected

    passed += int(success)

    print("\nTEST:", name)
    print("Normalized:", normalize_url(url))
    print("Expected:", expected)
    print("Actual:", actual)
    print("Result:", "PASS" if success else "FAIL")

print("\n" + "=" * 50)

print(
    f"TESTS PASSED: {passed}/{len(tests)}"
)
