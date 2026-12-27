# scrapper-python

Scrapes [Hacker News Jobs](https://news.ycombinator.com/jobs) into typed Pydantic records.

```bash
uv sync
uv run job-scraper --pages 2 > jobs.jsonl
uv run pytest
```

The site's `robots.txt` asks for 30 seconds between requests, so two pages take about a minute.

## Use it as a module

```python
from job_scraper import PoliteFetcher, scrape_jobs

with PoliteFetcher("https://news.ycombinator.com") as fetcher:
    for job in scrape_jobs(fetcher, max_pages=2):
        print(job.company, job.role, job.url)
```

## Layout

| File | Responsibility |
| --- | --- |
| `models.py` | `JobPosting`, the validated record |
| `parser.py` | HTML string in, records out, no network |
| `retry_policy.py` | Which HTTP failures are worth retrying |
| `fetcher.py` | robots.txt, rate limit, retries with backoff |
| `scraper.py` | Follows pagination and removes duplicates |

`company`, `yc_batch` and `role` are `None` when a title does not follow the usual
"Company (YC S24) Is Hiring a Role" pattern. The original `title` is always kept.
`role` holds the rest of the title, so it may include a location.
