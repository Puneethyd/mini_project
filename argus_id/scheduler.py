
import argparse
import json
import time

from pathlib import Path
from datetime import datetime, timezone, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.executors.pool import ThreadPoolExecutor

from filelock import FileLock, Timeout

from web_crawler import run_crawler, load_config
from search_api import run_search
from web_verification import verify_candidates

from monitoring_state import (
    start_run,
    finish_run,
    recover_interrupted_runs
)

ROOT = Path(__file__).resolve().parent

LOCK_PATH = ROOT / "scheduler.lock"


def execute_job(job_name, function):

    print("\n" + "=" * 60)
    print("Job:", job_name)
    print("Started:", datetime.now())

    run_id = start_run(job_name)

    started = time.perf_counter()

    status = "failed"
    details = {}

    try:

        result = function()

        if isinstance(result, dict):

            details = result

            verification = (
                result.get("verification") or {}
            )

            scan_result = (
                result.get("fingerprint_scan")
                or verification.get("fingerprint_scan")
                or {}
            )

            has_errors = (
                bool(result.get("errors"))
                or bool(verification.get("errors"))
                or bool(scan_result.get("errors"))
            )

            status = (
                "partial"
                if has_errors
                else "success"
            )

        elif isinstance(result, list):

            details = {
                "total_stored_results": len(result),
                "known_originals": sum(
                    bool(item.get("known_original"))
                    for item in result
                ),
                "visual_analyses": sum(
                    item.get("visual_score") is not None
                    for item in result
                ),
                "note": (
                    "Individual query errors are "
                    "not exposed by run_search."
                )
            }

            status = "success"

        else:

            details = {
                "result": str(result)
            }

            status = "success"

    except Exception as e:

        details = {
            "error": str(e),
            "error_type": type(e).__name__
        }

        status = "failed"

    duration = time.perf_counter() - started

    finish_run(
        run_id,
        status,
        duration,
        details
    )

    print("Status:", status)
    print("Duration:", round(duration, 3), "seconds")

    print(json.dumps(
        details,
        indent=4,
        default=str
    ))

    print("Finished:", datetime.now())
    print("=" * 60)

    return {
        "status": status,
        "duration": duration,
        "details": details
    }


def run_search_pipeline():

    print("\nSTAGE 1: SEARCH DISCOVERY")

    candidates = run_search()

    search_summary = {
        "total_stored_results": len(candidates),
        "known_originals": sum(
            bool(item.get("known_original"))
            for item in candidates
        ),
        "visual_analyses": sum(
            item.get("visual_score") is not None
            for item in candidates
        ),
        "query_error_reporting": "unavailable"
    }

    print("\nSTAGE 2: CANDIDATE VERIFICATION")

    try:

        verification = verify_candidates(candidates)

    except Exception as e:

        verification = {
            "errors": [str(e)],
            "fingerprint_scan": None
        }

    return {
        "search": search_summary,
        "verification": verification,
        "errors": [],
        "note": (
            "Search results include historical discoveries. "
            "Individual search query failures are not "
            "yet exposed by run_search."
        )
    }


def scheduled_scan():

    return execute_job(
        "web_crawler",
        run_crawler
    )


def scheduled_search():

    return execute_job(
        "hybrid_search",
        run_search_pipeline
    )


def scheduled_verification():

    return execute_job(
        "candidate_verification",
        verify_candidates
    )


def build_scheduler(config, crawler_only=False):

    settings = config.get("scheduler", {})

    crawl_interval = int(
        config.get("scan_interval_minutes", 1)
    )

    search_interval = int(
        config.get("search_interval_minutes", 60)
    )

    if crawl_interval <= 0 or search_interval <= 0:

        raise ValueError(
            "Scheduler intervals must be positive"
        )

    scheduler = BlockingScheduler(
        timezone="UTC",
        executors={
            "default": ThreadPoolExecutor(1)
        }
    )

    now = datetime.now(timezone.utc)

    if settings.get("crawler_enabled", True):

        crawl_start = (
            now
            if settings.get("crawler_on_startup", True)
            else now + timedelta(minutes=crawl_interval)
        )

        scheduler.add_job(
            scheduled_scan,
            trigger="interval",
            minutes=crawl_interval,
            id="web_crawler",
            max_instances=1,
            coalesce=True,
            misfire_grace_time=60,
            next_run_time=crawl_start
        )

    if (
        not crawler_only
        and settings.get("search_enabled", True)
    ):

        search_start = (
            now
            if settings.get("search_on_startup", False)
            else now + timedelta(minutes=search_interval)
        )

        scheduler.add_job(
            scheduled_search,
            trigger="interval",
            minutes=search_interval,
            id="hybrid_search",
            max_instances=1,
            coalesce=True,
            misfire_grace_time=300,
            next_run_time=search_start
        )

    return scheduler


def main():

    parser = argparse.ArgumentParser(
        description="ARGUS-ID Automatic Monitoring"
    )

    parser.add_argument(
        "--crawler-only",
        action="store_true",
        help="Disable scheduled API searches"
    )

    parser.add_argument(
        "--once",
        choices=[
            "crawler",
            "search",
            "verification"
        ],
        help="Execute one monitoring cycle"
    )

    args = parser.parse_args()

    lock = FileLock(str(LOCK_PATH))

    try:

        with lock.acquire(timeout=0):

            recovered = recover_interrupted_runs()

            if recovered:

                print(
                    "Recovered interrupted runs:",
                    recovered
                )

            if args.once == "crawler":

                scheduled_scan()
                return

            if args.once == "search":

                scheduled_search()
                return

            if args.once == "verification":

                scheduled_verification()
                return

            config = load_config()

            scheduler = build_scheduler(
                config,
                crawler_only=args.crawler_only
            )

            print("\nARGUS-ID Monitoring System")
            print("Scheduler started")

            print(
                "Crawler interval:",
                config["scan_interval_minutes"],
                "minute(s)"
            )

            print(
                "Search interval:",
                config.get(
                    "search_interval_minutes", 60
                ),
                "minute(s)"
            )

            print(
                "Crawler-only mode:",
                args.crawler_only
            )

            for job in scheduler.get_jobs():

                print(
                    "Scheduled job:",
                    job.id,
                    "| Next execution:",
                    job.next_run_time
                )

            try:

                scheduler.start()

            except (KeyboardInterrupt, SystemExit):

                print("Monitoring system stopped")

    except Timeout:

        print(
            "Another ARGUS-ID scheduler "
            "is already running."
        )


if __name__ == "__main__":

    main()
