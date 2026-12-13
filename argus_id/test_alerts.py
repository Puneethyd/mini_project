
import json
import shutil
import uuid

from core import MEDIA, scan
from alerts import (
    get_alerts,
    get_alert_summary,
    mark_alert_read
)


def show(data):

    print(json.dumps(data, indent=4))


test_file = MEDIA / (
    f"alert_test_{uuid.uuid4().hex[:8]}.mp4"
)

before = get_alert_summary()

print("=" * 60)
print("INITIAL ALERT SUMMARY")
print("=" * 60)

show(before)

shutil.copy2(
    MEDIA / "copy.mp4",
    test_file
)

try:

    print("\n" + "=" * 60)
    print("TEST 1: AUTOMATIC ALERT GENERATION")
    print("=" * 60)

    result = scan(
        paths=[test_file],
        original_id=1
    )

    show(result)

    assert result["detected"] == 1
    assert result["new_cases"] == 1
    assert not result["errors"]

    after = get_alert_summary()

    show(after)

    assert after["total"] == before["total"] + 1
    assert after["unread"] == before["unread"] + 1

    case_id = result["results"][0]["case_id"]

    alert = next(
        item for item in get_alerts()
        if item["case_id"] == case_id
    )

    alert_id = alert["id"]

    assert alert["is_read"] is False

    print("AUTOMATIC ALERT GENERATION PASSED")


    print("\n" + "=" * 60)
    print("TEST 2: DUPLICATE ALERT PREVENTION")
    print("=" * 60)

    result = scan(
        paths=[test_file],
        original_id=1
    )

    assert result["detected"] == 1
    assert result["new_cases"] == 0
    assert result["updated_cases"] == 1
    assert not result["errors"]

    repeated = get_alert_summary()

    show(repeated)

    assert repeated == after

    print("DUPLICATE PREVENTION PASSED")


    print("\n" + "=" * 60)
    print("TEST 3: MARK ALERT AS READ")
    print("=" * 60)

    assert mark_alert_read(alert_id)

    read_summary = get_alert_summary()

    show(read_summary)

    assert read_summary["total"] == after["total"]
    assert read_summary["unread"] == after["unread"] - 1
    assert read_summary["read"] == after["read"] + 1

    print("MARK AS READ PASSED")


    print("\n" + "=" * 60)
    print("TEST 4: REPEATED READ OPERATION")
    print("=" * 60)

    assert mark_alert_read(alert_id)

    assert get_alert_summary() == read_summary

    print("REPEATED READ OPERATION PASSED")


    print("\n" + "=" * 60)
    print("TEST 5: INVALID ALERT ID")
    print("=" * 60)

    assert mark_alert_read(-1) is False

    print("INVALID ALERT HANDLING PASSED")


    print("\nALL ALERT TESTS PASSED")

finally:

    print("\nTest video:", test_file.name)
    print("Test video retained for dashboard testing.")
