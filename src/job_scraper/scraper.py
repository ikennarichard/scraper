import logging
from collections.abc import Iterator
from typing import Protocol

from .errors import PageLayoutChanged
from .models import JobPosting
from .parser import parse_page

log = logging.getLogger(__name__)

JOBS_URL = "https://news.ycombinator.com/jobs"


class Fetcher(Protocol):
    def get(self, url: str) -> str: ...


def scrape_jobs(
    fetcher: Fetcher, *, start_url: str = JOBS_URL, max_pages: int = 3
) -> Iterator[JobPosting]:
    """Yield each job once, following "More" links for up to max_pages pages."""
    seen: set[int] = set()
    url: str | None = start_url
    for page_number in range(1, max_pages + 1):
        if url is None:
            return
        page = parse_page(fetcher.get(url), url)
        if not page.postings and (page.skipped or page_number == 1):
            raise PageLayoutChanged(f"no readable jobs on {url}")
        log.info(
            "page %d: %d jobs, %d skipped",
            page_number,
            len(page.postings),
            page.skipped,
        )
        for posting in page.postings:
            if posting.id not in seen:
                seen.add(posting.id)
                yield posting
        url = page.next_url
