from datetime import UTC, datetime
from pathlib import Path

import pytest

from job_scraper.parser import TitleParts, parse_page, parse_title

PAGE_URL = "https://news.ycombinator.com/jobs"
PAGE_ONE = (Path(__file__).parent / "fixtures" / "page_one.html").read_text("utf-8")


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        (
            "Statular (YC S23) Is Hiring a Founding Engineer",
            TitleParts("Statular", "S23", "Founding Engineer"),
        ),
        (
            "Tasklet (YC P26) Is Hiring for Customer Success in SF",
            TitleParts("Tasklet", "P26", "Customer Success in SF"),
        ),
        (
            "Autostep (YC P26) Is Hiring – AI/Software Engineering Contractor",
            TitleParts("Autostep", "P26", "AI/Software Engineering Contractor"),
        ),
        (
            "Weave (YC W25) is hiring ML, AI, product, & design engineers",
            TitleParts("Weave", "W25", "ML, AI, product, & design engineers"),
        ),
        (
            "9 Mothers (YC P26) Is Hiring in Austin, TX",
            TitleParts("9 Mothers", "P26", None),
        ),
        ("EasyPost (YC S13) Is Hiring", TitleParts("EasyPost", "S13", None)),
        ("Acme is hiring an analyst", TitleParts("Acme", None, "analyst")),
        ("Head of Software Engineering – NOX Metals", TitleParts()),
    ],
)
def test_parse_title(title, expected):
    assert parse_title(title) == expected


def test_parse_page_reads_fields_from_both_rows():
    job = parse_page(PAGE_ONE, PAGE_URL).postings[0]
    assert job.id == 101
    assert str(job.url) == "https://example.com/gtm"
    assert job.source_domain == "example.com"
    assert job.posted_at == datetime(2026, 12, 18, 12, 1, 11, tzinfo=UTC)


def test_parse_page_handles_relative_link_and_missing_domain():
    job = parse_page(PAGE_ONE, PAGE_URL).postings[1]
    assert str(job.url) == "https://news.ycombinator.com/item?id=102"
    assert job.source_domain is None
    assert job.company is None
    assert job.posted_at == datetime(2026, 11, 26, 9, tzinfo=UTC)


def test_parse_page_skips_broken_row_and_keeps_the_rest():
    page = parse_page(PAGE_ONE, PAGE_URL)
    assert [job.id for job in page.postings] == [101, 102]
    assert page.skipped == 1


def test_parse_page_finds_next_url():
    page = parse_page(PAGE_ONE, PAGE_URL)
    assert page.next_url == "https://news.ycombinator.com/jobs?next=102&n=31"
