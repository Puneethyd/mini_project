
import json
import sqlite3

from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent

DATABASE = ROOT / "monitoring.sqlite"


def utc_now():

    return datetime.now(
        timezone.utc
    ).isoformat()


def connect():

    connection = sqlite3.connect(
        DATABASE,
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS job_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_name TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            duration_seconds REAL,
            status TEXT NOT NULL,
            details TEXT
        )
        """
    )

    connection.commit()

    return connection


def start_run(job_name):

    connection = connect()

    try:

        cursor = connection.execute(
            """
            INSERT INTO job_runs (
                job_name,
                started_at,
                status
            )
            VALUES (?, ?, ?)
            """,
            (
                job_name,
                utc_now(),
                "running"
            )
        )

        connection.commit()

        return cursor.lastrowid

    finally:

        connection.close()


def finish_run(
    run_id,
    status,
    duration,
    details
):

    connection = connect()

    try:

        connection.execute(
            """
            UPDATE job_runs
            SET finished_at = ?,
                duration_seconds = ?,
                status = ?,
                details = ?
            WHERE id = ?
            """,
            (
                utc_now(),
                round(duration, 3),
                status,
                json.dumps(
                    details,
                    ensure_ascii=False,
                    default=str
                ),
                run_id
            )
        )

        connection.commit()

    finally:

        connection.close()


def recover_interrupted_runs():

    connection = connect()

    try:

        cursor = connection.execute(
            """
            UPDATE job_runs
            SET status = 'interrupted',
                finished_at = ?
            WHERE status = 'running'
            """,
            (utc_now(),)
        )

        connection.commit()

        return cursor.rowcount

    finally:

        connection.close()


def get_history(limit=50):

    connection = connect()

    try:

        rows = connection.execute(
            """
            SELECT *
            FROM job_runs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

        results = []

        for row in rows:

            item = dict(row)

            if item["details"]:

                item["details"] = json.loads(
                    item["details"]
                )

            results.append(item)

        return results

    finally:

        connection.close()


def get_monitoring_summary():

    connection = connect()

    try:

        rows = connection.execute(
            """
            SELECT job_name,
                   COUNT(*) AS total_runs,

                   SUM(
                       CASE WHEN status = 'success'
                       THEN 1 ELSE 0 END
                   ) AS successful_runs,

                   SUM(
                       CASE WHEN status = 'partial'
                       THEN 1 ELSE 0 END
                   ) AS partial_runs,

                   SUM(
                       CASE WHEN status = 'failed'
                       THEN 1 ELSE 0 END
                   ) AS failed_runs,

                   SUM(
                       CASE WHEN status = 'interrupted'
                       THEN 1 ELSE 0 END
                   ) AS interrupted_runs,

                   AVG(duration_seconds)
                       AS average_duration

            FROM job_runs
            GROUP BY job_name
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:

        connection.close()
