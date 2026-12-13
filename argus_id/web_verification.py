
import json

from urllib.parse import urlparse

from candidate_verifier import (
    analyze_candidates,
    classify_candidate
)

from web_crawler import (
    load_config,
    discover_videos,
    download_video,
    get_download_path,
    same_origin
)

from core import scan


VIDEO_EXTENSIONS = (
    ".mp4", ".avi", ".mov", ".mkv"
)


def is_authorized(url, config):

    parsed = urlparse(url)

    if (
        parsed.scheme != "http"
        or parsed.netloc != "127.0.0.1:9000"
    ):
        return False

    for source in config["sources"]:

        if not source.get("enabled"):
            continue

        if source.get("type") != "website":
            continue

        if same_origin(url, source["url"]):
            return True

    return False


def verify_candidates(candidates=None):

    config = load_config()

    if candidates is None:
        candidates = analyze_candidates()

    result = {
        "total_candidates": len(candidates),
        "known_originals": 0,
        "eligible_candidates": 0,
        "manual_review": 0,
        "excluded": 0,
        "discovered_videos": 0,
        "downloaded": 0,
        "skipped": 0,
        "errors": [],
        "fingerprint_scan": None,
        "verification_results": []
    }

    downloaded_paths = {}
    comparison_cache = {}

    scan_summary = {
        "processed": 0,
        "detected": 0,
        "new_cases": 0,
        "updated_cases": 0,
        "errors": [],
        "results": []
    }

    for candidate in candidates:

        url = candidate.get("url", "")
        original_id = candidate.get("original_id")

        category = classify_candidate(candidate)

        if category == "known original":

            result["known_originals"] += 1
            continue

        if category == "excluded platform":

            result["excluded"] += 1
            continue

        if not is_authorized(url, config):

            result["manual_review"] += 1
            continue

        result["eligible_candidates"] += 1

        print("Verifying:", url)

        try:

            parsed = urlparse(url)

            if parsed.path.lower().endswith(
                VIDEO_EXTENSIONS
            ):

                links = [url]

            else:

                links = discover_videos(url)

            for link in links:

                if not is_authorized(link, config):
                    continue

                try:

                    if link not in downloaded_paths:

                        result["discovered_videos"] += 1

                        status = download_video(
                            link,
                            config["max_download_mb"],
                            url
                        )

                        result[status] += 1

                        path = get_download_path(link)

                        if not path.is_file():

                            raise ValueError(
                                "Downloaded file not found"
                            )

                        downloaded_paths[link] = path

                    path = downloaded_paths[link]

                    comparison_key = (
                        link,
                        original_id
                    )

                    if comparison_key not in comparison_cache:

                        scan_result = scan(
                            paths=[path],
                            original_id=original_id
                        )

                        comparison_cache[
                            comparison_key
                        ] = scan_result

                        for key in [
                            "processed",
                            "detected",
                            "new_cases",
                            "updated_cases"
                        ]:

                            scan_summary[key] += (
                                scan_result[key]
                            )

                        scan_summary["errors"].extend(
                            scan_result["errors"]
                        )

                        scan_summary["results"].extend(
                            scan_result["results"]
                        )

                    scan_result = comparison_cache[
                        comparison_key
                    ]

                    if scan_result["errors"]:

                        verification_status = (
                            "Verification error"
                        )

                    elif not scan_result["results"]:

                        verification_status = (
                            "No comparison available"
                        )

                    elif scan_result["detected"] > 0:

                        verification_status = (
                            "Fingerprint match"
                        )

                    else:

                        verification_status = (
                            "No fingerprint match"
                        )

                    result["verification_results"].append({
                        "candidate_url": url,
                        "video_url": link,
                        "original_id": original_id,
                        "filename": path.name,
                        "status": verification_status,
                        "comparisons": scan_result["results"],
                        "errors": scan_result["errors"]
                    })

                except Exception as e:

                    result["errors"].append(
                        f"{link}: {e}"
                    )

        except Exception as e:

            result["errors"].append(
                f"{url}: {e}"
            )

    if comparison_cache:

        result["fingerprint_scan"] = scan_summary

    return result


if __name__ == "__main__":

    print(json.dumps(
        verify_candidates(),
        indent=4
    ))
