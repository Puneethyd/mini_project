
import re
import cv2
import numpy as np
import requests

from urllib.parse import urlparse
from search_config import API_KEY

VIDEO_SEARCH_URL = "https://google.serper.dev/videos"

MAX_IMAGE_BYTES = 2 * 1024 * 1024


def search_videos(query, num=10):

    if not API_KEY:
        raise ValueError("SERPER_API_KEY is missing")

    response = requests.post(
        VIDEO_SEARCH_URL,
        headers={
            "X-API-KEY": API_KEY,
            "Content-Type": "application/json"
        },
        json={
            "q": query,
            "num": num
        },
        timeout=30
    )

    response.raise_for_status()

    results = []

    for item in response.json().get("videos", []):

        results.append({
            "title": item.get("title") or "",
            "url": item.get("link") or "",
            "description": item.get("snippet") or "",
            "thumbnail_url": item.get("imageUrl") or "",
            "duration": item.get("duration") or "",
            "channel": item.get("channel") or "",
            "platform": item.get("source") or "",
            "published_date": item.get("date") or "",
            "search_type": "video"
        })

    return results


def download_thumbnail(url):

    if not url:
        return None

    parsed = urlparse(url)
    host = parsed.hostname or ""

    if (
        parsed.scheme != "https"
        or not re.fullmatch(
            r"encrypted-tbn\d+\.gstatic\.com",
            host
        )
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
    ):
        return None

    try:

        with requests.get(
            url,
            timeout=(5, 10),
            stream=True,
            allow_redirects=False
        ) as response:

            if response.status_code != 200:
                return None

            content_type = response.headers.get(
                "Content-Type", ""
            ).lower()

            if not content_type.startswith("image/"):
                return None

            data = bytearray()

            for chunk in response.iter_content(
                chunk_size=8192
            ):

                data.extend(chunk)

                if len(data) > MAX_IMAGE_BYTES:
                    return None

        image = cv2.imdecode(
            np.frombuffer(data, dtype=np.uint8),
            cv2.IMREAD_COLOR
        )

        return image

    except (requests.RequestException, cv2.error):

        return None
