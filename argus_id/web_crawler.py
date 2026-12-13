
import requests
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from core import MEDIA, scan

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "sources.json"

VIDEO_EXTENSIONS = (".mp4", ".avi", ".mov", ".mkv")


def load_config():
    with open(CONFIG, "r", encoding="utf-8") as f:
        return json.load(f)


def same_origin(a, b):
    x = urlparse(a)
    y = urlparse(b)

    return (x.scheme, x.netloc) == (y.scheme, y.netloc)


def discover_videos(url):
    response = requests.get(
        url,
        timeout=20,
        allow_redirects=False
    )

    if response.status_code != 200:
        raise ValueError("Website unavailable")

    soup = BeautifulSoup(response.text, "html.parser")
    links = set()

    for tag in soup.find_all(["a", "video", "source"]):

        link = tag.get("href") or tag.get("src")

        if not link:
            continue

        full_url = urljoin(url, link)
        parsed = urlparse(full_url)

        if (
            parsed.scheme in ("http", "https")
            and same_origin(url, full_url)
            and parsed.path.lower().endswith(VIDEO_EXTENSIONS)
        ):
            links.add(full_url)

    return sorted(links)

def get_download_path(url):

    extension = Path(
        urlparse(url).path
    ).suffix.lower()

    identifier = hashlib.sha256(
        url.encode()
    ).hexdigest()[:16]

    return MEDIA / f"crawler_{identifier}{extension}"

def download_video(url, max_mb, website_url=None):

    destination = get_download_path(url)
    temporary = destination.with_suffix(".part")
    metadata_path = destination.with_suffix(".json")

    if destination.exists():
        return "skipped"

    limit = max_mb * 1024 * 1024
    size = 0

    try:

        with requests.get(
            url,
            stream=True,
            timeout=30,
            allow_redirects=False
        ) as response:

            if response.status_code != 200:
                raise ValueError("Download unavailable")

            with open(temporary, "wb") as f:

                for chunk in response.iter_content(65536):

                    size += len(chunk)

                    if size > limit:
                        raise ValueError(
                            "Download limit exceeded"
                        )

                    f.write(chunk)

        temporary.replace(destination)

        metadata = {
            "video_url": url,
            "website_url": website_url,
            "discovered_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "filename": destination.name,
            "size_bytes": size
        }

        with open(
            metadata_path,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(metadata, f, indent=4)

        return "downloaded"

    finally:

        temporary.unlink(missing_ok=True)


def run_crawler():

    config = load_config()

    result = {
        "discovered": 0,
        "downloaded": 0,
        "skipped": 0,
        "errors": []
    }

    for source in config["sources"]:

        if not source["enabled"]:
            continue

        if source["type"] != "website":
            continue

        try:

            links = discover_videos(source["url"])

            result["discovered"] += len(links)

            for link in links:

                try:

                    status = download_video(
                        link,
                        config["max_download_mb"],
                        source["url"]
                    )

                    result[status] += 1

                except Exception as e:

                    result["errors"].append(
                        f"{link}: {e}"
                    )

        except Exception as e:

            result["errors"].append(
                f"{source['name']}: {e}"
            )

    result["fingerprint_scan"] = scan()

    return result


if __name__ == "__main__":

    print(json.dumps(run_crawler(), indent=4))
