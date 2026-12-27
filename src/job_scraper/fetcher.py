import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Self
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from tenacity import (
    RetryCallState,
    Retrying,
    before_sleep_log,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from .errors import DisallowedByRobots, FetchError, RetryableFetchError
from .retry_policy import is_retryable_status

log = logging.getLogger(__name__)

USER_AGENT = "job-scraper/0.1 (learning project)"
TIMEOUT_SECONDS = 15
MAX_RETRY_AFTER_SECONDS = 300.0


class PoliteFetcher:
    """Fetches pages from one site within the limits its robots.txt sets."""

    def __init__(
        self,
        base_url: str,
        *,
        user_agent: str = USER_AGENT,
        min_delay: float = 2.0,
        max_attempts: int = 4,
        session: requests.Session | None = None,
        should_retry: Callable[[int], bool] = is_retryable_status,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._base_url = base_url
        self._user_agent = user_agent
        self._delay = min_delay
        self._max_attempts = max_attempts
        self._session = session or requests.Session()
        self._session.headers["User-Agent"] = user_agent
        self._should_retry = should_retry
        self._sleep = sleep
        self._clock = clock
        self._last_request_at: float | None = None
        self._robots: RobotFileParser | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self._session.close()

    def get(self, url: str) -> str:
        if urlsplit(url).netloc != urlsplit(self._base_url).netloc:
            raise FetchError(f"{url} is outside {self._base_url}")
        if not self._load_robots().can_fetch(self._user_agent, url):
            raise DisallowedByRobots(f"robots.txt disallows {url}")
        response = self._request_with_retries(url)
        if not response.ok:
            raise FetchError(f"{url} returned {response.status_code}")
        return response.text

    def _load_robots(self) -> RobotFileParser:
        if self._robots is None:
            self._robots = self._fetch_robots()
            crawl_delay = self._robots.crawl_delay(self._user_agent)
            self._delay = max(self._delay, float(crawl_delay or 0))
            log.info("waiting at least %.0fs between requests", self._delay)
        return self._robots

    def _fetch_robots(self) -> RobotFileParser:
        url = urljoin(self._base_url, "/robots.txt")
        response = self._request_with_retries(url)
        if response.status_code >= 500 or response.status_code == 429:
            raise FetchError(f"{url} returned {response.status_code}")
        robots = RobotFileParser(url)
        robots.parse(response.text.splitlines() if response.ok else [])
        return robots

    def _request_with_retries(self, url: str) -> requests.Response:
        retrying = Retrying(
            retry=retry_if_exception_type(RetryableFetchError),
            wait=_backoff_or_retry_after,
            stop=stop_after_attempt(self._max_attempts),
            sleep=self._sleep,
            before_sleep=before_sleep_log(log, logging.WARNING),
            reraise=True,
        )
        return retrying(self._request_once, url)

    def _request_once(self, url: str) -> requests.Response:
        self._wait_for_turn()
        log.info("GET %s", url)
        try:
            response = self._session.get(url, timeout=TIMEOUT_SECONDS)
        except (requests.ConnectionError, requests.Timeout) as exc:
            raise RetryableFetchError(f"{url} could not be reached: {exc}") from exc
        except requests.RequestException as exc:
            raise FetchError(f"{url} could not be requested: {exc}") from exc
        if not response.ok and self._should_retry(response.status_code):
            raise _temporary_failure(response)
        return response

    def _wait_for_turn(self) -> None:
        if self._last_request_at is not None:
            remaining = self._last_request_at + self._delay - self._clock()
            if remaining > 0:
                self._sleep(remaining)
        self._last_request_at = self._clock()


_backoff = wait_exponential_jitter(multiplier=2, max=60)


def _backoff_or_retry_after(state: RetryCallState) -> float:
    error = state.outcome.exception() if state.outcome else None
    requested = error.retry_after if isinstance(error, RetryableFetchError) else None
    return max(_backoff(state), requested or 0.0)


def _temporary_failure(response: requests.Response) -> FetchError:
    message = f"{response.url} returned {response.status_code}"
    retry_after = _parse_retry_after(response.headers.get("Retry-After"))
    if retry_after is not None and retry_after > MAX_RETRY_AFTER_SECONDS:
        return FetchError(f"{message} and asked for a {retry_after:.0f}s wait")
    return RetryableFetchError(message, retry_after)


def _parse_retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    if value.strip().isdigit():
        return float(value)
    try:
        moment = parsedate_to_datetime(value)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return max(0.0, (moment - datetime.now(UTC)).total_seconds())
