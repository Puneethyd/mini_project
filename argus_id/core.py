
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
    """)

    return c


def fingerprint(path):

    cap = cv2.VideoCapture(str(path))
    out = []

    try:

        fps = cap.get(cv2.CAP_PROP_FPS)

        if not cap.isOpened() or fps <= 0:
            raise ValueError("Unreadable video")

        step = max(1, round(fps))
        i = 0

        while i < step * 14400 and cap.grab():

            if i % step == 0:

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

            i += 1

    finally:
        cap.release()

    if len(out) < 3:
        raise ValueError(
            "Need at least three sampled frames"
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

    a, b = a[:600], b[:600]

    best = (0, 0, 0, 0)

    for offset in range(-len(b) + 3, len(a) - 2):

        start = max(0, offset)
        end = min(len(a), len(b) + offset)

        hits = [
            i for i in range(start, end)
            if (a[i] ^ b[i - offset]).bit_count() <= 8
        ]

        if len(hits) > best[0]:
            best = (
                len(hits),
                start,
                end,
                offset
            )

    n, start, end, offset = best

    return {
        "score": n / max(1, end - start),
        "coverage": n / len(a),
        "matched_samples": n,
        "offset_seconds_approx": offset
    }


def register(path, title):

    digest = sha(path)

    with db() as c:

        c.execute("BEGIN IMMEDIATE")

        existing = c.execute(
            "SELECT id FROM originals WHERE sha = ?",
            (digest,)
        ).fetchone()

        if existing:
            return existing["id"]

        fp = fingerprint(path)

        return c.execute(
            """
            INSERT INTO originals(title, sha, fp)
            VALUES (?, ?, ?)
            """,
            (title, digest, json.dumps(fp))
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


def scan():

    with db() as c:

        originals = c.execute(
            "SELECT * FROM originals"
        ).fetchall()

        errors = []
        count = 0

        for p in sorted(MEDIA.iterdir()):

            if not p.is_file():
                continue

            if p.suffix.lower() not in {
                ".mp4",
                ".avi",
                ".mov",
                ".mkv"
            }:
                continue

            try:

                fp = fingerprint(p)
                digest = sha(p)
                metadata = get_metadata(p)

            except Exception as e:

                errors.append(f"{p.name}: {e}")
                continue

            count += 1

            for o in originals:

                r = compare(
                    json.loads(o["fp"]),
                    fp
                )

                if (
                    r["score"] >= 0.8
                    and r["matched_samples"] >= 3
                ):

                    evidence = json.dumps({
                        **r,
                        "sha256": digest,
                        "original_sha256": o["sha"],
                        "method": "visual pHash baseline",
                        "original_title": o["title"],
                        "candidate_filename": p.name,
                        "source_metadata": metadata
                    })

                    c.execute(
                        """
                        INSERT OR IGNORE INTO cases(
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

        return {
            "processed": count,
            "errors": errors
        }
