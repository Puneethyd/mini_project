from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from pathlib import Path
import tempfile
from core import db, register, scan
app=FastAPI(title='Argus-ID local prototype')
@app.post('/originals')
@app.post("/originals")
def upload(
    title: str = Form(...),
    file: UploadFile = File(...),
    description: str = Form(None),
    keywords: str = Form(None),
    creator: str = Form(None)
):

    try:

        with tempfile.TemporaryDirectory() as d:

            extension = Path(
                file.filename or ""
            ).suffix.lower()

            if extension not in (
                ".mp4", ".avi", ".mov", ".mkv"
            ):
                raise ValueError(
                    "Unsupported video format"
                )

            p = Path(d) / f"original{extension}"

            size = 0

            with p.open("wb") as f:

                while chunk := file.file.read(1024 * 1024):

                    size += len(chunk)

                    if size > 200 * 1024 * 1024:

                        raise ValueError(
                            "200 MiB limit"
                        )

                    f.write(chunk)

            original_id = register(
                p,
                title,
                description=description,
                keywords=keywords,
                creator=creator
            )

            with db() as c:

                row = c.execute(
                    """
                    SELECT id, title, sha,
                           description, keywords,
                           creator, duration,
                           fp_version
                    FROM originals
                    WHERE id = ?
                    """,
                    (original_id,)
                ).fetchone()

            return dict(row)

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
@app.post('/scan')
def run_scan(): return scan()
@app.get('/cases')
def cases():
    with db() as c: return [dict(r) for r in c.execute('SELECT * FROM cases ORDER BY id DESC')]
@app.get("/originals")
def originals():

    with db() as c:

        rows = c.execute(
            """
            SELECT id,
                   title,
                   sha,
                   description,
                   keywords,
                   creator,
                   duration,
                   fp_version
            FROM originals
            ORDER BY id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]
@app.post('/cases/{id}/review')
def review(id:int,status:str):
    if status not in ('authorized','dismissed','approved for draft'): raise HTTPException(400,'Invalid status')
    with db() as c:
        if not c.execute('UPDATE cases SET status=? WHERE id=?',(status,id)).rowcount: raise HTTPException(404,'Case not found')
    return {'status':status}

import json

ROOT = Path(__file__).resolve().parent


@app.get("/search/results")
def get_search_results():
    path = ROOT / "search_results.json"

    if not path.exists():
        return []

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    except json.JSONDecodeError:
        raise HTTPException(
            503, "Search results are being updated"
        )


@app.get("/monitoring/sources")
def get_monitoring_sources():
    path = ROOT / "sources.json"

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/monitoring/summary")
def monitoring_summary():
    with db() as c:
        originals = c.execute(
            "SELECT COUNT(*) FROM originals"
        ).fetchone()[0]

        cases = c.execute(
            "SELECT COUNT(*) FROM cases"
        ).fetchone()[0]

        pending = c.execute(
            "SELECT COUNT(*) FROM cases "
            "WHERE status='review pending'"
        ).fetchone()[0]

    return {
        "registered_originals": originals,
        "search_results": len(get_search_results()),
        "detection_cases": cases,
        "pending_reviews": pending
    }


from urllib.parse import urlparse
from threading import Lock

source_lock = Lock()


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
            400, "Source is outside the approved test environment"
        )

    path = ROOT / "sources.json"

    with source_lock:

        config = get_monitoring_sources()

        for source in config["sources"]:
            if source["url"].rstrip("/") == url.rstrip("/"):
                return {
                    "status": "already exists"
                }

        config["sources"].append({
            "name": name,
            "type": "website",
            "url": url,
            "enabled": True
        })

        temporary = path.with_suffix(".tmp")

        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4)

        temporary.replace(path)

    return {
        "status": "source added",
        "name": name,
        "url": url
    }
