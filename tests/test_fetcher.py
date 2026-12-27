import pytest
import requests

from job_scraper import (
    DisallowedByRobots,
    FetchError,
    PoliteFetcher,
    RetryableFetchError,
)

BASE = "https://jobs.test"
ROBOTS = "User-agent: *\nCrawl-delay: 30\nDisallow: /vote?\n"


def reply(status=200, body="", headers=None):
    response = requests.Response()
    response.status_code = status
    response._content = body.encode()
    response.encoding = "utf-8"
    response.url = BASE
    response.headers.update(headers or {})
    return response


class FakeSession:
    def __init__(self, *replies):
        self.headers = {}
        self.replies = list(replies)
        self.requested = []

    def get(self, url, timeout):
        self.requested.append(url)
        result = self.replies.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class FakeTime:
    def __init__(self):
        self.now = 0.0

    def sleep(self, seconds):
        self.now += seconds

    def clock(self):
        return self.now


@pytest.fixture
def time():
    return FakeTime()


@pytest.fixture
def make_fetcher(time):
    def make(*replies, **options):
        session = FakeSession(*replies)
        fetcher = PoliteFetcher(
            BASE,
            session=session,
            should_retry=lambda status: status == 503,
            sleep=time.sleep,
            clock=time.clock,
            **options,
        )
        return fetcher, session

    return make


def test_waits_for_crawl_delay_between_requests(make_fetcher, time):
    fetcher, _ = make_fetcher(reply(body=ROBOTS), reply(body="a"), reply(body="b"))
    assert fetcher.get(f"{BASE}/jobs") == "a"
    assert time.now == 30
    assert fetcher.get(f"{BASE}/jobs?next=1") == "b"
    assert time.now == 60


def test_disallowed_url_is_never_requested(make_fetcher):
    fetcher, session = make_fetcher(reply(body=ROBOTS))
    with pytest.raises(DisallowedByRobots):
        fetcher.get(f"{BASE}/vote?id=1")
    assert session.requested == [f"{BASE}/robots.txt"]


def test_other_hosts_are_rejected(make_fetcher):
    fetcher, session = make_fetcher()
    with pytest.raises(FetchError):
        fetcher.get("https://elsewhere.test/jobs")
    assert session.requested == []


def test_missing_robots_allows_everything(make_fetcher):
    fetcher, _ = make_fetcher(reply(404), reply(body="a"))
    assert fetcher.get(f"{BASE}/jobs") == "a"


def test_unavailable_robots_stops_the_scrape(make_fetcher):
    fetcher, _ = make_fetcher(reply(500))
    with pytest.raises(FetchError):
        fetcher.get(f"{BASE}/jobs")


@pytest.mark.parametrize("failure", [reply(503), requests.ConnectionError("reset")])
def test_retry_recovers_and_still_respects_crawl_delay(make_fetcher, time, failure):
    fetcher, session = make_fetcher(reply(body=ROBOTS), failure, reply(body="a"))
    assert fetcher.get(f"{BASE}/jobs") == "a"
    assert len(session.requested) == 3
    assert time.now >= 60


def test_waits_grow_between_retries(make_fetcher, time):
    fetcher, _ = make_fetcher(
        reply(404), reply(503), reply(503), reply(503), reply(503), min_delay=0
    )
    with pytest.raises(RetryableFetchError):
        fetcher.get(f"{BASE}/jobs")
    assert 2 + 4 + 8 <= time.now <= 2 + 4 + 8 + 3


def test_retry_after_header_overrides_shorter_backoff(make_fetcher, time):
    busy = reply(503, headers={"Retry-After": "120"})
    fetcher, _ = make_fetcher(reply(404), busy, reply(body="a"))
    fetcher.get(f"{BASE}/jobs")
    assert time.now >= 120


def test_very_long_retry_after_gives_up(make_fetcher):
    busy = reply(503, headers={"Retry-After": "86400"})
    fetcher, session = make_fetcher(reply(404), busy)
    with pytest.raises(FetchError):
        fetcher.get(f"{BASE}/jobs")
    assert len(session.requested) == 2


def test_permanent_failure_is_not_retried(make_fetcher):
    fetcher, session = make_fetcher(reply(body=ROBOTS), reply(404))
    with pytest.raises(FetchError):
        fetcher.get(f"{BASE}/jobs")
    assert len(session.requested) == 2
