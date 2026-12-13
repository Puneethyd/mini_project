
import json
import time

from contextlib import closing
from core import db


def get_alerts(unread_only=False, limit=100):

    limit = max(1, min(int(limit), 500))

    with closing(db()) as c:

        query = """
            SELECT
                a.*,
                o.title AS original_title,
                d.source,
                d.score,
                d.coverage,
                d.status AS case_status,
                d.evidence
            FROM alerts a
            JOIN cases d ON a.case_id = d.id
            JOIN originals o ON a.original_id = o.id
        """

        if unread_only:

            query += " WHERE a.is_read = 0"

        query += """
            ORDER BY a.created DESC, a.id DESC
            LIMIT ?
        """

        rows = c.execute(
            query,
            (limit,)
        ).fetchall()

        alerts = []

        for row in rows:

            item = dict(row)

            try:

                evidence = json.loads(
                    item.get("evidence") or "{}"
                )

            except (ValueError, TypeError):

                evidence = {}

            if not isinstance(evidence, dict):

                evidence = {}

            metadata = (
                evidence.get("source_metadata") or {}
            )

            if not isinstance(metadata, dict):

                metadata = {}

            item["source_url"] = metadata.get(
                "video_url", ""
            )

            item["method"] = evidence.get(
                "method", "Unknown"
            )

            item["matched_duration"] = evidence.get(
                "matched_duration_approx", 0
            )

            item["is_read"] = bool(item["is_read"])

            alerts.append(item)

        return alerts


def get_alert_summary():

    with closing(db()) as c:

        row = c.execute("""
            SELECT
                COUNT(*) AS total,
                COALESCE(
                    SUM(
                        CASE WHEN is_read = 0
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS unread
            FROM alerts
        """).fetchone()

        total = row["total"]
        unread = row["unread"]

        return {
            "total": total,
            "unread": unread,
            "read": total - unread
        }


def mark_alert_read(alert_id):

    with closing(db()) as c:

        with c:

            existing = c.execute(
                "SELECT id FROM alerts WHERE id = ?",
                (alert_id,)
            ).fetchone()

            if not existing:

                return False

            c.execute(
                """
                UPDATE alerts
                SET is_read = 1,
                    read_at = ?
                WHERE id = ?
                AND is_read = 0
                """,
                (time.time(), alert_id)
            )

        return True


def mark_all_read():

    with closing(db()) as c:

        with c:

            cursor = c.execute(
                """
                UPDATE alerts
                SET is_read = 1,
                    read_at = ?
                WHERE is_read = 0
                """,
                (time.time(),)
            )

            updated = cursor.rowcount

        return {
            "marked_as_read": updated
        }


if __name__ == "__main__":

    print("ALERT SUMMARY")

    print(json.dumps(
        get_alert_summary(),
        indent=4
    ))

    print("\nNOTIFICATIONS")

    print(json.dumps(
        get_alerts(),
        indent=4
    ))
