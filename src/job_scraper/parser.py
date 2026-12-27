import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from .models import JobPosting

log = logging.getLogger(__name__)

HIRING_TITLE = re.compile(
    r"^(?P<company>.+?)\s*(?:\(YC (?P<batch>[A-Z]{1,2}\d{2})\))?\s+is hiring\b(?P<rest>.*)$",
    re.IGNORECASE,
)
ROLE_PREFIX = re.compile(r"^[\s:–—-]*(?:(?:for|an|a)\s+)*", re.IGNORECASE)


@dataclass(frozen=True)
class TitleParts:
    company: str | None = None
    yc_batch: str | None = None
    role: str | None = None


@dataclass(frozen=True)
class ParsedPage:
    postings: list[JobPosting]
    skipped: int
    next_url: str | None


def parse_title(title: str) -> TitleParts:
    match = HIRING_TITLE.match(title)
    if match is None:
        return TitleParts()
    return TitleParts(
        company=match["company"].strip(),
        yc_batch=match["batch"],
        role=_clean_role(match["rest"]),
    )


def parse_page(html: str, page_url: str) -> ParsedPage:
    soup = BeautifulSoup(html, "html.parser")
    postings: list[JobPosting] = []
    skipped = 0
    for row in soup.select("tr.athing"):
        try:
            postings.append(_parse_row(row, page_url))
        except ValueError as exc:
            skipped += 1
            log.warning("skipped row %s: %s", row.get("id"), exc)
    return ParsedPage(postings, skipped, _next_url(soup, page_url))


def _parse_row(
    row: Tag, page_url: str
) -> JobPosting:  # private function to parse a single job posting row
    link = _required(row, ".titleline > a")
    details = row.find_next_sibling("tr")
    if details is None:
        raise ValueError("no details row after the title row")
    title = link.get_text(" ", strip=True)
    parts = parse_title(title)
    domain = row.select_one(".sitestr")
    return JobPosting.model_validate(
        {
            "id": _attribute(row, "id"),
            "title": title,
            "url": urljoin(page_url, _attribute(link, "href")),
            "posted_at": _posted_at(_required(details, ".age")),
            "company": parts.company,
            "yc_batch": parts.yc_batch,
            "role": parts.role,
            "source_domain": domain.get_text(strip=True) if domain else None,
        }
    )


def _clean_role(rest: str) -> str | None:
    role = ROLE_PREFIX.sub("", rest).strip()
    if not role or role.lower().startswith("in "):
        return None
    return role


def _posted_at(age: Tag) -> datetime:
    timestamp = _attribute(age, "title").split()[0]
    return datetime.fromisoformat(timestamp).replace(tzinfo=UTC)


def _next_url(soup: BeautifulSoup, page_url: str) -> str | None:
    more = soup.select_one("a.morelink")
    return urljoin(page_url, _attribute(more, "href")) if more else None


def _required(parent: Tag, selector: str) -> Tag:
    found = parent.select_one(selector)
    if found is None:
        raise ValueError(f"no element matches {selector!r}")
    return found


def _attribute(tag: Tag, name: str) -> str:
    value = tag.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"<{tag.name}> has no usable {name!r} attribute")
    return value
