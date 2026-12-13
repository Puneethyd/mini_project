
import re

from urllib.parse import (
    urlsplit,
    urlunsplit,
    parse_qs
)

from core import db


YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "www.youtu.be"
}


def youtube_id(url):

    try:
        parsed = urlsplit(url)

        host = (parsed.hostname or "").lower()

        if host not in YOUTUBE_HOSTS:
            return None

        parts = parsed.path.strip("/").split("/")

        video_id = None

        if host in {"youtu.be", "www.youtu.be"}:

            video_id = parts[0]

        elif parsed.path == "/watch":

            video_id = parse_qs(
                parsed.query
            ).get("v", [None])[0]

        elif (
            len(parts) >= 2
            and parts[0] in {
                "shorts", "embed", "live"
            }
        ):

            video_id = parts[1]

        if video_id and re.fullmatch(
            r"[A-Za-z0-9_-]{11}",
            video_id
        ):

            return video_id

    except ValueError:
        pass

    return None


def normalize_url(url):

    if not url:
        return ""

    try:

        parsed = urlsplit(url.strip())

        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            return ""

        port = parsed.port

        video_id = youtube_id(url)

        if video_id:

            return (
                "https://www.youtube.com/watch?v="
                + video_id
            )

        return urlunsplit((
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path or "/",
            parsed.query,
            ""
        ))

    except ValueError:

        return ""


def ensure_source_schema():

    connection = db()

    try:

        connection.execute("BEGIN IMMEDIATE")

        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(originals)"
            )
        }

        if "original_url" not in columns:

            connection.execute(
                """
                ALTER TABLE originals
                ADD COLUMN original_url
                TEXT DEFAULT ''
                """
            )

        connection.commit()

    finally:

        connection.close()


def set_original_url(original_id, url):

    normalized = normalize_url(url)

    if not normalized:
        raise ValueError("Invalid original URL")

    ensure_source_schema()

    connection = db()

    try:

        cursor = connection.execute(
            """
            UPDATE originals
            SET original_url = ?
            WHERE id = ?
            """,
            (normalized, original_id)
        )

        if cursor.rowcount == 0:
            raise ValueError("Original ID not found")

        connection.commit()

        return normalized

    finally:

        connection.close()


def is_known_original(original_url, candidate_url):

    original = normalize_url(original_url)

    candidate = normalize_url(candidate_url)

    return bool(
        original
        and candidate
        and original == candidate
    )
