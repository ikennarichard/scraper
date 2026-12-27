class ScraperError(Exception):
    """Base class for failures the scraper expects and can explain."""


class FetchError(ScraperError):
    """A request failed and repeating it will not help."""


class RetryableFetchError(FetchError):
    """A request failed in a way that may clear up on its own."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class DisallowedByRobots(ScraperError):
    """robots.txt does not allow this URL."""


class PageLayoutChanged(ScraperError):
    """The page loaded but no job could be read from it."""
