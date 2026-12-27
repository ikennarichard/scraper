# Web Scraper

A command-line tool and Python package that turns [Hacker News Jobs](https://news.ycombinator.com/jobs)
listings into validated, typed records. It follows pagination, obeys the site's `robots.txt`,
and retries temporary failures with exponential backoff.

This is a learning project. The focus is on reliable fetching, tolerant parsing and
code that can be tested without a network.

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer.

```bash
git clone https://github.com/ikennarichard/scraper.git
cd scraper
uv sync
uv run job-scraper --pages 2 > jobs.jsonl
```

Two pages take about a minute, because the site asks for 30 seconds between requests.
Records go to stdout and logs go to stderr, so the output can be piped or redirected.

## Output

One JSON object per line:

```json
{"id":51060154,"title":"9 Mothers (YC P26) Is Hiring in Austin, TX","url":"https://9mothers.com/careers","posted_at":"2026-12-26T12:00:09Z","company":"9 Mothers","yc_batch":"P26","role":null,"source_domain":"9mothers.com"}
```

| Field | Type | Notes |
| --- | --- | --- |
| `id` | integer | Hacker News item ID, used to remove duplicates |
| `title` | string | Original title, always kept |
| `url` | URL | Relative links are made absolute |
| `posted_at` | datetime | UTC |
| `company`, `yc_batch`, `role` | string or null | Parsed from the title; null when they cannot be found |
| `source_domain` | string or null | Null when the listing shows no domain |

## Use as a package

```python
from job_scraper import PoliteFetcher, scrape_jobs

with PoliteFetcher("https://news.ycombinator.com") as fetcher:
    for job in scrape_jobs(fetcher, max_pages=2):
        print(job.company, job.role, job.url)
```

`scrape_jobs` is a generator, so each page's records are available before the next page is requested.

## Architecture

```mermaid
flowchart LR
    CLI[__main__.py] --> S[scraper.py<br/>pagination, duplicates]
    S --> F[fetcher.py<br/>robots.txt, rate limit, retries]
    F --> R[retry_policy.py<br/>which statuses to retry]
    S --> P[parser.py<br/>HTML to records]
    P --> M[models.py<br/>JobPosting]
```

Only `fetcher.py` uses the network. `parser.py` takes an HTML string and returns records.

## Design decisions

| Decision | Reason |
| --- | --- |
| Read the crawl delay from `robots.txt` | The scraper adapts if the site changes its limit. Two seconds is the minimum. |
| Apply the rate limit to retries too | A short backoff would otherwise break the 30-second crawl delay. |
| Add random jitter to the backoff | Clients that failed together do not all retry together. |
| Skip and log a broken row | One bad listing should not lose the rest of the page. |
| Stop with an error when no row can be read | A changed layout should not look like a successful empty result. |
| Use null for fields that cannot be parsed | Titles are typed by hand, and a missing value is safer than a wrong guess. |

## Failure handling

| Situation | Behaviour |
| --- | --- |
| Connection error, timeout, 408, 429, or 5xx except 501 and 505 | Up to 4 attempts, with waits of about 2, 4 and 8 seconds, or longer if the crawl delay requires it |
| `Retry-After` header on a retryable response | Honoured up to 5 minutes; a longer wait stops the run |
| Any other 4xx, 501 or 505 | Stops without retrying |
| URL disallowed by `robots.txt` | Never requested |
| `robots.txt` still returns 408, 429 or 5xx after any retries | Stops, because the rules are unknown |
| `robots.txt` returns any other 4xx | Treated as no restrictions |

Expected failures derive from `ScraperError`. The command prints the message to stderr and exits with status 1.
Records written before the failure are kept.

## Development

```bash
uv run pytest
uv run mypy
uv run ruff check .
uv run ruff format --check .
```

The tests use HTML fixtures, a fake HTTP session and a fake clock. They make no network
requests and do not wait for real delays. `mypy` runs in strict mode.

## Limitations

- It depends on the current Hacker News HTML, so a redesign would need parser changes.
- `role` is the remainder of the title, so it can include a location, such as "Founding GTM in Chicago".
- Each run starts from the first page. Nothing is stored between runs.
- Hacker News has an [official API](https://github.com/HackerNews/API), which would be the better
  choice in production. This project scrapes HTML on purpose, to practise doing it well.
