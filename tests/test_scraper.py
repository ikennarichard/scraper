from pathlib import Path

import pytest

from job_scraper import PageLayoutChanged, scrape_jobs

FIXTURES = Path(__file__).parent / "fixtures"
FIRST = "https://news.ycombinator.com/jobs"
SECOND = "https://news.ycombinator.com/jobs?next=102&n=31"


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def get(self, url):
        self.requested.append(url)
        return self.pages[url]


@pytest.fixture
def fetcher():
    return FakeFetcher(
        {
            FIRST: (FIXTURES / "page_one.html").read_text("utf-8"),
            SECOND: (FIXTURES / "page_two.html").read_text("utf-8"),
        }
    )


def test_follows_pages_and_removes_duplicates(fetcher):
    assert [job.id for job in scrape_jobs(fetcher, max_pages=9)] == [101, 102, 104]
    assert fetcher.requested == [FIRST, SECOND]


def test_stops_at_max_pages(fetcher):
    assert [job.id for job in scrape_jobs(fetcher, max_pages=1)] == [101, 102]
    assert fetcher.requested == [FIRST]


def test_empty_first_page_is_reported():
    with pytest.raises(PageLayoutChanged):
        list(scrape_jobs(FakeFetcher({FIRST: "<html></html>"})))
