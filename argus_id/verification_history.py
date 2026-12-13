
import json

from monitoring_state import connect


def get_verification_results(limit=100):

    limit = max(1, min(int(limit), 500))

    connection = connect()

    try:

        rows = connection.execute(
            """
            SELECT *
            FROM job_runs
            WHERE job_name IN (
                'candidate_verification',
                'hybrid_search'
            )
            AND status IN (
                'success',
                'partial'
            )
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

    finally:

        connection.close()

    results = {}

    for row in rows:

        details = json.loads(
            row["details"] or "{}"
        )

        if row["job_name"] == "hybrid_search":

            verification = (
                details.get("verification") or {}
            )

        else:

            verification = details

        for item in verification.get(
            "verification_results", []
        ):

            for comparison in item.get(
                "comparisons", []
            ):

                original_id = comparison.get(
                    "original_id"
                )

                video_url = item.get("video_url")

                key = (
                    original_id,
                    video_url
                )

                if key in results:

                    existing = results[key]

                    if existing["run_id"] == row["id"]:

                        candidate_url = item.get(
                            "candidate_url"
                        )

                        if (
                            candidate_url
                            and candidate_url not in
                            existing["candidate_urls"]
                        ):

                            existing[
                                "candidate_urls"
                            ].append(candidate_url)

                    continue

                if item.get("errors"):

                    status = "Verification error"

                elif comparison.get("matched"):

                    status = "Fingerprint match"

                else:

                    status = "No fingerprint match"

                results[key] = {
                    "run_id": row["id"],
                    "job_name": row["job_name"],
                    "run_status": row["status"],
                    "verified_at": row["finished_at"],
                    "original_id": original_id,
                    "original_title": comparison.get(
                        "original_title"
                    ),
                    "candidate_urls": [
                        item.get("candidate_url")
                    ],
                    "video_url": video_url,
                    "filename": item.get("filename"),
                    "status": status,
                    "score": comparison.get("score", 0),
                    "coverage": comparison.get(
                        "coverage", 0
                    ),
                    "candidate_coverage": comparison.get(
                        "candidate_coverage", 0
                    ),
                    "matched_samples": comparison.get(
                        "matched_samples", 0
                    ),
                    "matched_duration": comparison.get(
                        "matched_duration_approx", 0
                    ),
                    "method": comparison.get("method"),
                    "case_id": comparison.get("case_id"),
                    "evidence": comparison
                }

    return list(results.values())


def get_verification_summary():

    results = get_verification_results()

    return {
        "total_verified": len(results),

        "fingerprint_matches": sum(
            r["status"] == "Fingerprint match"
            for r in results
        ),

        "non_matches": sum(
            r["status"] == "No fingerprint match"
            for r in results
        ),

        "verification_errors": sum(
            r["status"] == "Verification error"
            for r in results
        )
    }


if __name__ == "__main__":

    print("VERIFICATION SUMMARY")

    print(json.dumps(
        get_verification_summary(),
        indent=4
    ))

    print("\nVERIFICATION RESULTS")

    print(json.dumps(
        get_verification_results(),
        indent=4
    ))
