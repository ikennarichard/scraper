import argparse
import logging
import sys

from .errors import ScraperError
from .fetcher import PoliteFetcher
from .scraper import scrape_jobs


def main() -> None:
    arguments = _parse_arguments()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        with PoliteFetcher("https://news.ycombinator.com") as fetcher:
            for job in scrape_jobs(fetcher, max_pages=arguments.pages):
                sys.stdout.buffer.write(job.model_dump_json().encode() + b"\n")
                sys.stdout.buffer.flush()
    except ScraperError as exc:
        sys.exit(f"error: {exc}")


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Print Hacker News job listings as one JSON object per line."
    )
    parser.add_argument("--pages", type=int, default=1, help="how many pages to read")
    return parser.parse_args()


if __name__ == "__main__":
    main()
