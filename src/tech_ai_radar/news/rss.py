from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup


# Step 1: storage rules. The public repository never keeps article text;
# the local database keeps only the short description the feed offers,
# capped at a fixed size. content:encoded (full article) is never read.
MAX_EXCERPT_CHARS = 300
MAX_TITLE_CHARS = 500
MAX_ITEMS_PER_FEED = 100

USER_AGENT = (
    "TechAIRadar/0.1 (personal RSS reader; "
    "+https://github.com/RamonRibeiroF/tech-ai-radar)"
)

WORDPRESS_FOOTER_PATTERN = re.compile(
    r"\s*O post .{0,600}? apareceu primeiro em .{0,200}?\.?\s*$",
    flags=re.IGNORECASE | re.DOTALL,
)

TRACKING_PARAMETER_PREFIXES = (
    "utm_",
    "fbclid",
    "gclid",
)


@dataclass(frozen=True, slots=True)
class FeedEntry:
    """One normalized RSS item: only metadata and a short excerpt."""

    source: str
    title: str
    url: str
    published_at: datetime | None
    excerpt: str | None


SPACE_BEFORE_PUNCTUATION_PATTERN = re.compile(r"\s+([.,;:!?])")


def clean_text(text: str) -> str:
    """Collapse whitespace and remove spaces left before punctuation."""

    return SPACE_BEFORE_PUNCTUATION_PATTERN.sub(r"\1", " ".join(text.split()))


def html_to_text(value: str) -> str:
    """Remove HTML tags and decode entities such as &aacute;."""

    if "<" not in value and "&" not in value:
        return clean_text(value)

    return clean_text(
        BeautifulSoup(value, "html.parser").get_text(" ")
    )


def truncate_at_word(text: str, limit: int) -> str:
    """Cut text at the last whole word before the limit."""

    if len(text) <= limit:
        return text

    cut = text[: limit - 1]
    last_space = cut.rfind(" ")

    if last_space > limit // 2:
        cut = cut[:last_space]

    return cut.rstrip(" ,;:-–—") + "…"


def build_excerpt(
    description: str | None,
    title: str,
) -> str | None:
    """Turn an RSS description into a short, clean excerpt."""

    if not description:
        return None

    text = html_to_text(description)

    # Step 2: drop the WordPress "O post ... apareceu primeiro em" footer.
    text = WORDPRESS_FOOTER_PATTERN.sub("", text).strip()

    # Step 3: drop the title when the feed repeats it inside the text.
    if title:
        if text.startswith(title):
            text = text[len(title):].strip()
        if text.endswith(title):
            text = text[: -len(title)].strip()

    if not text:
        return None

    return truncate_at_word(text, MAX_EXCERPT_CHARS)


def normalize_url(raw_url: str) -> str | None:
    """Keep http(s) links only, without fragments or tracking parameters."""

    parsed = urlparse(raw_url.strip())

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None

    query = urlencode(
        [
            (key, value)
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.lower().startswith(TRACKING_PARAMETER_PREFIXES)
        ]
    )

    return urlunparse(
        (
            parsed.scheme,
            parsed.netloc.lower(),
            parsed.path,
            "",
            query,
            "",
        )
    )


def parse_rss_date(value: str | None) -> datetime | None:
    """Parse an RFC 822 pubDate and convert it to UTC."""

    if not value:
        return None

    try:
        parsed = parsedate_to_datetime(value.strip())
    except (TypeError, ValueError):
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def _child_text(item: ElementTree.Element, tag: str) -> str:
    element = item.find(tag)

    return (element.text or "") if element is not None else ""


def parse_feed(
    content: bytes,
    source: str,
) -> list[FeedEntry]:
    """Parse RSS 2.0 bytes into normalized entries."""

    # Step 4: parse the XML; a broken feed raises and is isolated upstream.
    root = ElementTree.fromstring(content)

    entries_by_url: dict[str, FeedEntry] = {}

    for item in root.iter("item"):
        title = clean_text(html_to_text(_child_text(item, "title")))
        url = normalize_url(_child_text(item, "link"))

        if not title or url is None:
            continue

        # Step 5: read only title, link, date and description.
        entry = FeedEntry(
            source=source,
            title=title[:MAX_TITLE_CHARS],
            url=url,
            published_at=parse_rss_date(_child_text(item, "pubDate")),
            excerpt=build_excerpt(_child_text(item, "description"), title),
        )

        entries_by_url.setdefault(url, entry)

        if len(entries_by_url) >= MAX_ITEMS_PER_FEED:
            break

    return list(entries_by_url.values())


class RSSClient:
    """Download RSS feeds with a polite, identified HTTP client."""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": (
                    "application/rss+xml, application/xml;q=0.9, "
                    "text/xml;q=0.8"
                ),
            }
        )

    def fetch(self, url: str) -> bytes:
        """Download one feed and raise on HTTP errors."""

        response = self.session.get(url, timeout=(10, 30))
        response.raise_for_status()

        return response.content
