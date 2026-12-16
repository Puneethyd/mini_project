
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from pathlib import Path
from urllib.parse import urlparse
from threading import Lock
from monitoring_state import (
    get_history,
    get_monitoring_summary
)
from verification_history import (
    get_verification_results,
    get_verification_summary
)
from alerts import (
    get_alerts,
    get_alert_summary,
    mark_alert_read,
    mark_all_read
)
from candidate_verifier import (
    classify_candidate,
    candidate_priority
)

from web_verification import is_authorized
from web_crawler import load_config

from filelock import FileLock, Timeout

import tempfile
import json

from core import db, register, scan
from search_api import search_report

from monitoring_state import (
    get_history,
    get_monitoring_summary
)

from filelock import FileLock, Timeout

from source_identity import (
    normalize_url,
    ensure_source_schema,
    set_original_url,
    is_known_original
)

ROOT = Path(__file__).resolve().parent

app = FastAPI(title="ARGUS-ID")

source_lock = Lock()

ensure_source_schema()


@app.post("/originals")
def upload(
    title: str = Form(...),
    file: UploadFile = File(...),
    description: str = Form(None),
    keywords: str = Form(None),
    creator: str = Form(None),
    original_url: str = Form(None)
):

    try:

        if not title.strip():
            raise ValueError("Video title is required")

        normalized_url = None

        if original_url and original_url.strip():

            normalized_url = normalize_url(original_url)

            if not normalized_url:
                raise ValueError("Invalid original source URL")

        with tempfile.TemporaryDirectory() as d:

            extension = Path(
                file.filename or ""
            ).suffix.lower()

            if extension not in (
                ".mp4", ".avi", ".mov", ".mkv"
            ):
                raise ValueError("Unsupported video format")

            p = Path(d) / f"original{extension}"

            size = 0

            with p.open("wb") as f:

                while chunk := file.file.read(1024 * 1024):

                    size += len(chunk)

                    if size > 200 * 1024 * 1024:
                        raise ValueError("200 MiB limit")

                    f.write(chunk)

            if size == 0:
                raise ValueError("Empty video file")

            original_id = register(
                p,
                title,
                description=description,
                keywords=keywords,
                creator=creator
            )

            if normalized_url:

                set_original_url(
                    original_id,
                    normalized_url
                )

            connection = db()

            try:

                row = connection.execute(
                    """
                    SELECT id, title, sha,
                           description, keywords,
                           creator, duration,
                           fp_version, original_url
                    FROM originals
                    WHERE id = ?
                    """,
                    (original_id,)
                ).fetchone()

                return dict(row)

            finally:

                connection.close()

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


@app.get("/originals")
def originals():

    connection = db()

    try:

        rows = connection.execute(
            """
            SELECT id, title, sha,
                   description, keywords,
                   creator, duration,
                   fp_version, original_url
            FROM originals
            ORDER BY id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:

        connection.close()


@app.post("/originals/{original_id}/source")
def update_original_source(
    original_id: int,
    url: str
):

    try:

        normalized = set_original_url(
            original_id,
            url
        )

        return {
            "id": original_id,
            "original_url": normalized,
            "status": "source updated"
        }

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


@app.post("/scan")
def run_scan():

    return scan()


@app.get("/cases")
def cases():

    connection = db()

    try:

        return [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM cases ORDER BY id DESC"
            )
        ]

    finally:

        connection.close()


@app.post("/cases/{id}/review")
def review(id: int, status: str):

    allowed = (
        "authorized",
        "dismissed",
        "approved for draft"
    )

    if status not in allowed:

        raise HTTPException(
            400, "Invalid status"
        )

    connection = db()

    try:

        cursor = connection.execute(
            "UPDATE cases SET status=? WHERE id=?",
            (status, id)
        )

        if not cursor.rowcount:

            raise HTTPException(
                404, "Case not found"
            )

        connection.commit()

        return {"status": status}

    finally:

        connection.close()


@app.post("/originals/{original_id}/search")
def search_original(original_id: int):
    try:
        report = search_report(original_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Timeout as exc:
        raise HTTPException(409, "Another search is running. Retry later.") from exc
    except ValueError as exc:
        raise HTTPException(503, "Check SERPER_API_KEY and saved search data.") from exc

    return {
        "original_id": original_id,
        "successful_queries": report["successful_queries"],
        "found": len(report["current"]),
        "new_results": report["new_results"],
        "error_count": len(report["errors"]),
    }


@app.get("/search/results")
def get_search_results():

    path = ROOT / "search_results.json"

    if not path.exists():
        return []

    try:

        with open(path, "r", encoding="utf-8") as f:

            results = json.load(f)

        if not isinstance(results, list):

            raise HTTPException(
                503, "Invalid search results format"
            )

        original_map = {
            item["id"]: item
            for item in originals()
        }

        for item in results:

            original = original_map.get(
                item.get("original_id"), {}
            )

            known = is_known_original(
                original.get("original_url"),
                item.get("url")
            )

            item["known_original"] = known

            if known:

                item["status"] = "known original"

            elif item.get("status") == "known original":

                item["status"] = "review pending"

            item.setdefault(
                "text_score",
                item.get("relevance_score", 0)
            )

            item.setdefault(
                "visual_score",
                None
            )

            item.setdefault(
                "hybrid_score",
                item.get("relevance_score", 0)
            )

            item["scoring_method"] = (
                "hybrid"
                if item["visual_score"] is not None
                else "text only"
            )

        return results

    except json.JSONDecodeError:

        raise HTTPException(
            503, "Search results are being updated"
        )


@app.get("/search/summary")
def search_summary():

    results = get_search_results()

    known = [
        item for item in results
        if item.get("known_original")
    ]

    candidates = [
        item for item in results
        if not item.get("known_original")
    ]

    hybrid = [
        item for item in candidates
        if item.get("visual_score") is not None
    ]

    text_only = [
        item for item in candidates
        if item.get("visual_score") is None
    ]

    return {
        "total_discoveries": len(results),
        "known_originals": len(known),
        "candidate_results": len(candidates),
        "hybrid_candidates": len(hybrid),
        "text_only_candidates": len(text_only),
        "visual_analyses": sum(
            item.get("visual_score") is not None
            for item in results
        ),
        "high_relevance_candidates": sum(
            item.get("hybrid_score", 0) >= 70
            for item in hybrid
        ),
        "pending_candidates": sum(
            item.get("status") == "review pending"
            for item in candidates
        )
    }


@app.get("/monitoring/sources")
def get_monitoring_sources():

    path = ROOT / "sources.json"

    with open(path, "r", encoding="utf-8") as f:

        return json.load(f)


@app.get("/monitoring/summary")
def monitoring_summary():

    connection = db()

    try:

        original_count = connection.execute(
            "SELECT COUNT(*) FROM originals"
        ).fetchone()[0]

        case_count = connection.execute(
            "SELECT COUNT(*) FROM cases"
        ).fetchone()[0]

        pending = connection.execute(
            """
            SELECT COUNT(*) FROM cases
            WHERE status='review pending'
            """
        ).fetchone()[0]

    finally:

        connection.close()

    summary = search_summary()

    return {
        "registered_originals": original_count,
        "search_results": summary["total_discoveries"],
        "detection_cases": case_count,
        "pending_reviews": pending,
        **summary
    }


@app.post("/monitoring/sources")
def add_source(
    name: str,
    url: str,
    authorized: bool = False
):

    if not authorized:

        raise HTTPException(
            400, "Source authorization is required"
        )

    parsed = urlparse(url)

    if (
        parsed.scheme != "http"
        or parsed.netloc != "127.0.0.1:9000"
    ):

        raise HTTPException(
            400,
            "Source is outside the approved test environment"
        )

    path = ROOT / "sources.json"

    with source_lock:

        config = get_monitoring_sources()

        for source in config["sources"]:

            if (
                source["url"].rstrip("/")
                == url.rstrip("/")
            ):

                return {"status": "already exists"}

        config["sources"].append({
            "name": name,
            "type": "website",
            "url": url,
            "enabled": True
        })

        temporary = path.with_suffix(".tmp")

        with open(
            temporary,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(config, f, indent=4)

        temporary.replace(path)

    return {
        "status": "source added",
        "name": name,
        "url": url
    }

@app.get("/monitoring/history")
def monitoring_history(limit: int = 50):

    if not 1 <= limit <= 500:
        raise HTTPException(
            400,
            "Limit must be between 1 and 500"
        )

    return get_history(limit)


@app.get("/monitoring/activity")
def monitoring_activity():

    summary = get_monitoring_summary()

    total_runs = sum(
        item["total_runs"]
        for item in summary
    )

    successful_runs = sum(
        item["successful_runs"]
        for item in summary
    )

    failed_runs = sum(
        item["failed_runs"]
        for item in summary
    )

    partial_runs = sum(
        item["partial_runs"]
        for item in summary
    )

    interrupted_runs = sum(
        item["interrupted_runs"]
        for item in summary
    )

    completed_runs = (
        successful_runs
        + failed_runs
        + partial_runs
        + interrupted_runs
    )

    success_rate = (
        successful_runs / completed_runs * 100
        if completed_runs
        else 0
    )

    lock = FileLock(
        str(ROOT / "scheduler.lock")
    )

    try:

        with lock.acquire(timeout=0):
            scheduler_running = False

    except Timeout:

        scheduler_running = True

    return {
        "scheduler_running": scheduler_running,
        "total_runs": total_runs,
        "successful_runs": successful_runs,
        "failed_runs": failed_runs,
        "partial_runs": partial_runs,
        "interrupted_runs": interrupted_runs,
        "running_jobs": total_runs - completed_runs,
        "success_rate": round(success_rate, 2),
        "jobs": summary,
        "configuration": get_monitoring_sources()
    }

@app.get("/verification/candidates")
def verification_candidates():

    results = get_search_results()
    config = load_config()

    candidates = []

    for item in results:

        candidate = dict(item)

        category = classify_candidate(candidate)

        candidate["verification_type"] = category

        candidate["verification_priority"] = (
            candidate_priority(candidate)
        )

        if category == "known original":

            status = "Known original"

        elif category == "excluded platform":

            status = "Excluded"

        elif is_authorized(candidate["url"], config):

            status = "Eligible for verification"

        else:

            status = "Manual review"

        candidate["verification_status"] = status

        candidates.append(candidate)

    return candidates

@app.get("/alerts")
def list_alerts(
    unread_only: bool = False,
    limit: int = 100
):

    return get_alerts(
        unread_only=unread_only,
        limit=limit
    )


@app.get("/alerts/summary")
def alert_summary():

    return get_alert_summary()


@app.post("/alerts/read-all")
def read_all_alerts():

    return mark_all_read()


@app.post("/alerts/{alert_id}/read")
def read_alert(alert_id: int):

    success = mark_alert_read(alert_id)

    if not success:

        raise HTTPException(
            status_code=404,
            detail="Alert not found"
        )

    return {
        "success": True,
        "alert_id": alert_id,
        "message": "Alert marked as read"
    }
@app.get("/verification/results")
def verification_results(limit: int = 100):

    return get_verification_results(limit)


@app.get("/verification/summary")
def verification_summary():

    return get_verification_summary()