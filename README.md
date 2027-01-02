# Web Scraper

This is a learning project for practising web scraping in Python. It is a small command line tool and package that reads [Hacker News Jobs](https://news.ycombinator.com/jobs) and turns each listing into a validated, typed record.

## Table of contents

- [Overview](#overview)
  - [The challenge](#the-challenge)
  - [Sample output](#sample-output)
  - [Links](#links)
- [Getting started](#getting-started)
  - [Requirements](#requirements)
  - [Setup](#setup)
  - [Usage](#usage)
  - [Running the tests](#running-the-tests)
- [My process](#my-process)
  - [Built with](#built-with)
  - [How it works](#how-it-works)
  - [Project structure](#project-structure)
  - [What I learned](#what-i-learned)
  - [Continued development](#continued-development)
  - [Useful resources](#useful-resources)
- [Limitations](#limitations)
- [Author](#author)

## Overview

### The challenge

Users should be able to:

- Scrape job listings from the command line and choose how many pages to read
- Get one JSON record per job, with no duplicates
- Save or pipe the records without log messages mixed in
- Use the scraper from their own Python code

The scraper should also follow the site's `robots.txt`, retry temporary failures and keep going when one listing is broken.

### Sample output

Each job is printed as one line of JSON:

```json
{"id":51060154,"title":"9 Mothers (YC P26) Is Hiring in Austin, TX","url":"https://9mothers.com/careers","posted_at":"2026-12-26T12:00:09Z","company":"9 Mothers","yc_batch":"P26","role":null,"source_domain":"9mothers.com"}
```

| Field | Type | Notes |
| --- | --- | --- |
| `id` | integer | Hacker News item ID, used to remove duplicates |
| `title` | string | The listing's full title |
| `url` | URL | Relative links are made absolute |
| `posted_at` | datetime | In UTC |
| `company`, `yc_batch`, `role` | string or null | Taken from the title, or null when they cannot be found |
| `source_domain` | string or null | Null when the listing shows no domain |

### Links

- Repository: [github.com/ikennarichard/scraper](https://github.com/ikennarichard/scraper)

## Getting started

### Requirements

- [Python](https://www.python.org/) 3.12 or newer
- [uv](https://docs.astral.sh/uv/), which installs the packages and runs the project

### Setup

1. Clone the repository and go into the folder:

   ```bash
   git clone https://github.com/ikennarichard/scraper.git
   cd scraper
   ```

2. Install the packages:

   ```bash
   uv sync
   ```

### Usage

Print the jobs on the first page:

```bash
uv run job-scraper
```

Read more pages with `--pages`, and save the records to a file:

```bash
uv run job-scraper --pages 2 > jobs.jsonl
```

Two pages take about a minute, because the site asks for 30 seconds between requests. Progress messages still appear in the terminal, because they go to stderr and the records go to stdout.

You can also use it from Python:

```python
from job_scraper import PoliteFetcher, scrape_jobs

with PoliteFetcher("https://news.ycombinator.com") as fetcher:
    for job in scrape_jobs(fetcher, max_pages=2):
        print(job.company, job.role, job.url)
```

### Running the tests

```bash
# Run the tests
uv run pytest

# Check the types
uv run mypy

# Check the code style and formatting
uv run ruff check .
uv run ruff format --check .
```

The tests use saved HTML, a fake HTTP session and a fake clock, so they need no network and do not wait for real delays.

## My process

### Built with

- [Python](https://www.python.org/)
- [Requests](https://requests.readthedocs.io/), to download pages
- [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/), to read the HTML
- [Pydantic](https://docs.pydantic.dev/), to validate each record
- [Tenacity](https://tenacity.readthedocs.io/), to retry failed requests
- [uv](https://docs.astral.sh/uv/), to manage packages
- [pytest](https://docs.pytest.org/), [mypy](https://mypy.readthedocs.io/) and [Ruff](https://docs.astral.sh/ruff/), to test and check the code

### How it works

1. The fetcher reads `robots.txt` to find out which pages are allowed and how long to wait between requests.
2. It downloads a jobs page, and retries if the failure looks temporary.
3. The parser turns each row of the page into a `JobPosting`. A broken row is logged and skipped.
4. The scraper yields each job it has not seen before, then follows the "More" link.
5. Steps 2 to 4 repeat until there are no more pages, or until it reaches the page limit.

When something goes wrong:

| Situation | What it does |
| --- | --- |
| Connection error, timeout, 408, 429, or 5xx except 501 and 505 | Tries up to 4 times, waiting about 2, 4 and 8 seconds, or longer if the crawl delay requires it |
| A retryable response has a `Retry-After` header | Waits as long as asked, up to 5 minutes. A longer wait stops the run |
| Any other 4xx, 501 or 505 | Stops without retrying |
| `robots.txt` does not allow the URL | Stops without requesting it |
| `robots.txt` still returns 408, 429 or 5xx after any retries | Stops, because the rules are unknown |
| `robots.txt` returns any other 4xx | Carries on as if there were no restrictions |
| No job can be read from the first page | Stops, because the page layout has probably changed |

When it stops, the command prints the error to stderr and exits with status 1. Records already printed are kept.

### Project structure

```text
scraper/
├── src/job_scraper/
│   ├── __main__.py        # The command line tool
│   ├── scraper.py         # Follows pages and removes duplicates
│   ├── fetcher.py         # Downloads pages: robots.txt, delays, retries
│   ├── retry_policy.py    # Decides which HTTP statuses to retry
│   ├── parser.py          # Turns HTML into records
│   ├── models.py          # The JobPosting model
│   └── errors.py          # The errors the scraper can raise
└── tests/
    ├── fixtures/          # Saved HTML pages
    └── test_*.py          # Tests for each part
```

### What I learned

**1. A scraper should follow the site's rules.** `robots.txt` can say how long to wait between requests, so I read the delay instead of guessing it:

```python
crawl_delay = self._robots.crawl_delay(self._user_agent)
self._delay = max(self._delay, float(crawl_delay or 0))
```

- `crawl_delay()` returns `None` when the site sets no delay, so `or 0` turns that into a number.
- `max(...)` keeps my own minimum of 2 seconds if the site asks for less.
- The delay applies to retries too. Otherwise a 2 second retry would break a 30 second rule.

**2. Only some failures are worth retrying.** A busy server may recover, but a missing page will still be missing:

```python
if status_code in RETRYABLE_STATUS_CODES:
    return True
if 500 <= status_code <= 599:
    return status_code not in NON_RETRYABLE_5XX_CODES
return False
```

- 408 (timeout) and 429 (too many requests) are 4xx codes, but they are temporary.
- 501 and 505 are 5xx codes, but they mean the server does not support the request, so asking again will not help.
- Each wait is longer than the last and includes a small random amount, so that clients that failed together do not all retry together.

**3. One bad row should not lose the whole page.** Each row has its own `try`, so a broken one is counted and skipped:

```python
try:
    postings.append(_parse_row(row, page_url))
except ValueError as exc:
    skipped += 1
    log.warning("skipped row %s: %s", row.get("id"), exc)
```

- Pydantic's `ValidationError` is a kind of `ValueError`, so this also catches records that fail validation.
- Titles are typed by hand, so a field I cannot find becomes `None` instead of a wrong guess.

**4. An empty result can hide a bug.** If the site changes its HTML, the parser finds nothing, which looks the same as having no jobs. I raise an error instead:

```python
if not page.postings and (page.skipped or page_number == 1):
    raise PageLayoutChanged(f"no readable jobs on {url}")
```

**5. Code is easier to test when the network is kept in one place.** `scrape_jobs` accepts anything with a matching `get` method:

```python
class Fetcher(Protocol):
    def get(self, url: str) -> str: ...
```

- The real program passes in `PoliteFetcher`, and the tests pass in a fake that returns saved HTML.
- `PoliteFetcher` also accepts its own `sleep` and `clock`, so tests can check a 30 second wait without waiting.

### Continued development

Ideas I would like to work on next:

- Remember jobs between runs, so that only new ones are printed
- Separate the location from the role, such as "Founding GTM in Chicago"
- Compare the results with the official Hacker News API

### Useful resources

- [Beautiful Soup documentation](https://www.crummy.com/software/BeautifulSoup/bs4/doc/) - Covers finding elements with CSS selectors.
- [Tenacity documentation](https://tenacity.readthedocs.io/) - Explains the retry, wait and stop options.
- [Python `urllib.robotparser` documentation](https://docs.python.org/3/library/urllib.robotparser.html) - Shows how to read `robots.txt`.
- [MDN: HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status) - Helped me decide which failures to retry.

## Limitations

This is a learning project, and it scrapes HTML on purpose.

- For real use, the [official Hacker News API](https://github.com/HackerNews/API) would be a better choice.
- It depends on the current Hacker News HTML, so a redesign would need parser changes.
- `role` is whatever is left of the title, so it can include a location.
- Each run starts from the first page, and nothing is stored between runs.

## Author

- GitHub: [@ikennarichard](https://github.com/ikennarichard)
