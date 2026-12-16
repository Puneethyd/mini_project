import shutil
import sqlite3
import json
import hashlib
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
MEDIA = ROOT / "media"
MEDIA.mkdir(exist_ok=True)
ORIGINALS = ROOT / "originals"
ORIGINALS.mkdir(exist_ok=True)
SAMPLE_FPS = 4
HAMMING_THRESHOLD = 18
MIN_MATCHES = 12
MIN_SIMILARITY = 0.80
FINGERPRINT_VERSION = 3

def db():

    c = sqlite3.connect(
        ROOT / "argus.sqlite",
        timeout=30
    )

    c.row_factory = sqlite3.Row

    c.executescript("""
        CREATE TABLE IF NOT EXISTS originals(
            id INTEGER PRIMARY KEY,
            title TEXT,
            sha TEXT,
            fp TEXT
        );

        CREATE TABLE IF NOT EXISTS cases(
            id INTEGER PRIMARY KEY,
            original_id INTEGER,
            source TEXT,
            score REAL,
            coverage REAL,
            status TEXT,
            created REAL,
            evidence TEXT,

            UNIQUE(original_id, source)
        );

        CREATE TABLE IF NOT EXISTS alerts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL UNIQUE,
            original_id INTEGER NOT NULL,
            alert_type TEXT NOT NULL,
            message TEXT NOT NULL,
            created REAL NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0,
            read_at REAL
        );

        CREATE INDEX IF NOT EXISTS idx_alerts_read
        ON alerts(is_read);

        CREATE TRIGGER IF NOT EXISTS create_detection_alert
        AFTER INSERT ON cases
        FOR EACH ROW
        BEGIN

            INSERT INTO alerts(
                case_id,
                original_id,
                alert_type,
                message,
                created,
                is_read
            )
            VALUES(
                NEW.id,
                NEW.original_id,
                'fingerprint_match',
                'New video fingerprint match detected',
                NEW.created,
                0
            );

        END;
    """)


    c.execute("BEGIN IMMEDIATE")

    columns = {
        row["name"]
        for row in c.execute(
            "PRAGMA table_info(originals)"
        )
    }

    migrations = {
        "file_path": "TEXT",
        "fp_version": "INTEGER DEFAULT 1",
        "description": "TEXT DEFAULT ''",
        "keywords": "TEXT DEFAULT ''",
        "creator": "TEXT DEFAULT ''",
        "duration": "REAL DEFAULT 0"
    }

    for column, definition in migrations.items():

        if column not in columns:

            c.execute(
                f"ALTER TABLE originals "
                f"ADD COLUMN {column} {definition}"
            )

    c.commit()

    return c

def fingerprint(path):

    cap = cv2.VideoCapture(str(path))
    out = []

    try:

        fps = cap.get(cv2.CAP_PROP_FPS)

        if not cap.isOpened() or fps <= 0:
            raise ValueError("Unreadable video")

        if fps < SAMPLE_FPS:
            raise ValueError("Video frame rate is too low")

        frame_index = 0
        sample_index = 0
        next_frame = 0

        while cap.grab():

            if frame_index >= next_frame:

                ok, frame = cap.retrieve()

                if not ok:
                    break

                gray = cv2.resize(
                    cv2.cvtColor(
                        frame,
                        cv2.COLOR_BGR2GRAY
                    ),
                    (32, 32)
                ).astype(np.float32)

                d = cv2.dct(gray)[:8, :8].flatten()

                bits = d > np.median(d[1:])
                bits[0] = False

                out.append(
                    int(
                        "".join(
                            "1" if b else "0"
                            for b in bits
                        ),
                        2
                    )
                )

                sample_index += 1

                next_frame = round(
                    sample_index * fps / SAMPLE_FPS
                )

            frame_index += 1

    finally:
        cap.release()

    if len(out) < MIN_MATCHES:
        raise ValueError(
            "Video has insufficient sampled frames"
        )

    return out

def sha(path):

    h = hashlib.sha256()

    with open(path, "rb") as f:

        for b in iter(
            lambda: f.read(1024 * 1024),
            b""
        ):
            h.update(b)

    return h.hexdigest()


def compare(a, b):

    best = (0, 0, 0, 0)
    best_rank = (False, 0, 0.0, 0)

    for offset in range(
        -len(b) + MIN_MATCHES,
        len(a) - MIN_MATCHES + 1
    ):

        start = max(0, offset)
        end = min(len(a), len(b) + offset)

        overlap = end - start

        if overlap < MIN_MATCHES:
            continue

        hits = sum(
            1 for i in range(start, end)
            if (
                a[i] ^ b[i - offset]
            ).bit_count() <= HAMMING_THRESHOLD
        )

        # A longer, noisy overlap must not hide a qualifying clip.
        similarity = hits / overlap
        qualifies = hits >= MIN_MATCHES and similarity >= MIN_SIMILARITY
        rank = (qualifies, hits, similarity, -abs(offset))
        if rank > best_rank:
            best_rank = rank

            best = (
                hits,
                start,
                end,
                offset
            )

    n, start, end, offset = best

    return {
        "score": n / max(1, end - start),
        "coverage": n / max(1, len(a)),
        "candidate_coverage": n / max(1, len(b)),
        "matched_samples": n,
        "overlap_samples": end - start,
        "offset_seconds_approx": offset / SAMPLE_FPS,
        "matched_duration_approx": n / SAMPLE_FPS
    }

def get_video_duration(path):

    cap = cv2.VideoCapture(str(path))

    try:

        if not cap.isOpened():
            raise ValueError("Unable to open video")

        fps = cap.get(cv2.CAP_PROP_FPS)

        frames = cap.get(
            cv2.CAP_PROP_FRAME_COUNT
        )

        if fps <= 0 or frames <= 0:
            return 0.0

        return round(frames / fps, 3)

    finally:

        cap.release()

def register(
    path,
    title,
    description=None,
    keywords=None,
    creator=None
):

    title = title.strip()

    if not title:
        raise ValueError("Video title is required")

    digest = sha(path)

    destination = ORIGINALS / f"{digest}.mp4"

    fp = fingerprint(path)

    duration = get_video_duration(path)

    with db() as c:

        c.execute("BEGIN IMMEDIATE")

        existing = c.execute(
            """
            SELECT id, title, description,
                   keywords, creator
            FROM originals
            WHERE sha = ?
            """,
            (digest,)
        ).fetchone()

        if not destination.exists():

            shutil.copy2(path, destination)

        relative_path = str(
            destination.relative_to(ROOT)
        )

        if existing:

            c.execute(
                """
                UPDATE originals
                SET title = ?,
                    fp = ?,
                    file_path = ?,
                    fp_version = ?,
                    description = ?,
                    keywords = ?,
                    creator = ?,
                    duration = ?
                WHERE id = ?
                """,
                (
                    title,
                    json.dumps(fp),
                    relative_path,
                    FINGERPRINT_VERSION,

                    existing["description"]
                    if description is None
                    else description.strip(),

                    existing["keywords"]
                    if keywords is None
                    else keywords.strip(),

                    existing["creator"]
                    if creator is None
                    else creator.strip(),

                    duration,
                    existing["id"]
                )
            )

            return existing["id"]

        return c.execute(
            """
            INSERT INTO originals(
                title,
                sha,
                fp,
                file_path,
                fp_version,
                description,
                keywords,
                creator,
                duration
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title,
                digest,
                json.dumps(fp),
                relative_path,
                FINGERPRINT_VERSION,
                (description or "").strip(),
                (keywords or "").strip(),
                (creator or "").strip(),
                duration
            )
        ).lastrowid

def get_metadata(path):

    metadata_path = path.with_suffix(".json")

    if metadata_path.exists():

        try:

            data = json.loads(
                metadata_path.read_text(
                    encoding="utf-8"
                )
            )

            if isinstance(data, dict):
                return data

        except (ValueError, OSError):
            pass

    return {}



def scan(paths=None, original_id=None):

    with db() as c:

        if original_id is None:

            originals = c.execute(
                "SELECT * FROM originals WHERE fp_version = ?",
                (FINGERPRINT_VERSION,)
            ).fetchall()

        else:

            originals = c.execute(
                """
                SELECT * FROM originals
                WHERE fp_version = ?
                AND id = ?
                """,
                (FINGERPRINT_VERSION, original_id)
            ).fetchall()

            if not originals:
                raise ValueError(
                    "Original not found or fingerprint outdated"
                )

        errors = []
        count = 0
        detected = 0
        new_cases = 0
        updated_cases = 0
        results = []

        if paths is None:

            files = sorted(MEDIA.iterdir())

        else:

            files = sorted({
                Path(path).resolve()
                for path in paths
            })

        for p in files:

            p = p.resolve()

            if p.parent != MEDIA.resolve():

                errors.append(
                    f"{p.name}: Outside media directory"
                )
                continue

            if not p.is_file():

                if paths is not None:
                    errors.append(
                        f"{p.name}: File not found"
                    )

                continue

            if p.suffix.lower() not in {
                ".mp4",
                ".avi",
                ".mov",
                ".mkv"
            }:
                continue

            try:

                digest = sha(p)
                metadata = get_metadata(p)
                fp = fingerprint(p)

            except Exception as e:

                errors.append(f"{p.name}: {e}")
                continue

            count += 1

            for o in originals:

                original_fp = json.loads(o["fp"])

                if digest == o["sha"]:

                    method = "Exact SHA-256 match"

                    r = {
                        "score": 1.0,
                        "coverage": 1.0,
                        "candidate_coverage": 1.0,
                        "matched_samples": len(fp),
                        "overlap_samples": len(fp),
                        "offset_seconds_approx": 0,
                        "matched_duration_approx":
                            len(fp) / SAMPLE_FPS
                    }

                else:

                    method = "Temporal perceptual hashing"

                    r = compare(original_fp, fp)

                matched = (
                    r["score"] >= MIN_SIMILARITY
                    and r["matched_samples"] >= MIN_MATCHES
                )

                comparison = {
                    "original_id": o["id"],
                    "original_title": o["title"],
                    "candidate_filename": p.name,
                    "source_metadata": metadata,
                    "method": method,
                    **r,
                    "matched": matched,
                    "case_id": None,
                    "case_action": "none"
                }

                if matched:

                    detected += 1

                    evidence = json.dumps({
                        **r,
                        "sha256": digest,
                        "original_sha256": o["sha"],
                        "method": method,
                        "fingerprint_version":
                            FINGERPRINT_VERSION,
                        "sampling_fps": SAMPLE_FPS,
                        "hamming_threshold":
                            HAMMING_THRESHOLD,
                        "original_title": o["title"],
                        "candidate_filename": p.name,
                        "source_metadata": metadata,
                        "last_scanned": time.time()
                    })

                    existing = c.execute(
                        """
                        SELECT id FROM cases
                        WHERE original_id = ?
                        AND source = ?
                        """,
                        (o["id"], p.name)
                    ).fetchone()

                    if existing:

                        c.execute(
                            """
                            UPDATE cases
                            SET score = ?,
                                coverage = ?,
                                evidence = ?
                            WHERE id = ?
                            """,
                            (
                                r["score"],
                                r["coverage"],
                                evidence,
                                existing["id"]
                            )
                        )

                        updated_cases += 1

                        comparison["case_id"] = existing["id"]
                        comparison["case_action"] = "updated"

                    else:

                        cursor = c.execute(
                            """
                            INSERT INTO cases(
                                original_id,
                                source,
                                score,
                                coverage,
                                status,
                                created,
                                evidence
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                o["id"],
                                p.name,
                                r["score"],
                                r["coverage"],
                                "review pending",
                                time.time(),
                                evidence
                            )
                        )

                        new_cases += 1

                        comparison["case_id"] = (
                            cursor.lastrowid
                        )

                        comparison["case_action"] = "created"

                results.append(comparison)

        return {
            "processed": count,
            "detected": detected,
            "new_cases": new_cases,
            "updated_cases": updated_cases,
            "errors": errors,
            "results": results
        }
