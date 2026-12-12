
from apscheduler.schedulers.blocking import BlockingScheduler
from datetime import datetime
from web_crawler import run_crawler, load_config
from search_api import run_search
import json


def scheduled_scan():
    print("\n" + "=" * 50)
    print("Crawler started:", datetime.now())

    try:
        result = run_crawler()
        print(json.dumps(result, indent=4))
    except Exception as e:
        print("Crawler failed:", e)

    print("Crawler finished:", datetime.now())
    print("=" * 50)


def scheduled_search():
    print("\n" + "=" * 50)
    print("Search started:", datetime.now())

    try:
        results = run_search()
        print("Search results discovered:", len(results))
        print("Saved to search_results.json")
    except Exception as e:
        print("Search failed:", e)

    print("Search finished:", datetime.now())
    print("=" * 50)


config = load_config()

crawl_interval = config["scan_interval_minutes"]
search_interval = config.get("search_interval_minutes", 60)

scheduler = BlockingScheduler()

scheduler.add_job(
    scheduled_scan,
    trigger="interval",
    minutes=crawl_interval,
    id="web_crawler",
    max_instances=1,
    coalesce=True,
    next_run_time=datetime.now()
)

scheduler.add_job(
    scheduled_search,
    trigger="interval",
    minutes=search_interval,
    id="search_api",
    max_instances=1,
    coalesce=True,
    next_run_time=datetime.now()
)

print("Argus-ID Monitoring System Started")
print(f"Web crawler: every {crawl_interval} minute(s)")
print(f"Search API: every {search_interval} minute(s)")

try:
    scheduler.start()
except (KeyboardInterrupt, SystemExit):
    print("Monitoring system stopped")
