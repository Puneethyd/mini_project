
import json

from core import MEDIA, scan


print("=" * 60)
print("TEST 1: TARGETED MATCHING VIDEO")
print("=" * 60)

result = scan(
    paths=[MEDIA / "copy.mp4"],
    original_id=1
)

print(json.dumps(result, indent=4))

assert result["processed"] == 1
assert result["detected"] == 1
assert len(result["results"]) == 1
assert result["results"][0]["matched"] is True
assert result["results"][0]["score"] == 1.0
assert result["results"][0]["case_id"] is not None
assert not result["errors"]


print("\n" + "=" * 60)
print("TEST 2: UNRELATED VIDEO")
print("=" * 60)

result = scan(
    paths=[MEDIA / "scene.mp4"],
    original_id=1
)

print(json.dumps(result, indent=4))

assert result["processed"] == 1
assert result["detected"] == 0
assert len(result["results"]) == 1
assert result["results"][0]["matched"] is False
assert not result["errors"]


print("\n" + "=" * 60)
print("TEST 3: EMPTY TARGET LIST")
print("=" * 60)

result = scan(paths=[])

print(json.dumps(result, indent=4))

assert result["processed"] == 0
assert result["detected"] == 0
assert not result["errors"]


print("\n" + "=" * 60)
print("TEST 4: MISSING VIDEO")
print("=" * 60)

result = scan(
    paths=[MEDIA / "nonexistent.mp4"],
    original_id=1
)

print(json.dumps(result, indent=4))

assert result["processed"] == 0
assert result["detected"] == 0
assert len(result["errors"]) == 1


print("\n" + "=" * 60)
print("TEST 5: BACKWARD COMPATIBILITY")
print("=" * 60)

result = scan()

print(json.dumps({
    key: value
    for key, value in result.items()
    if key != "results"
}, indent=4))

assert result["processed"] > 0
assert result["detected"] > 0
assert not result["errors"]


print("\nALL TARGETED SCAN TESTS PASSED")
