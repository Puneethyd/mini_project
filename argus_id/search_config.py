
import os

from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent

load_dotenv(ROOT / ".env")

API_KEY = os.getenv("SERPER_API_KEY")

SEARCH_URL = "https://google.serper.dev/search"

VIDEO_SEARCH_URL = "https://google.serper.dev/videos"

WEB_QUERY_LIMIT = 3

VIDEO_QUERY_LIMIT = 3

RESULTS_PER_QUERY = 10
