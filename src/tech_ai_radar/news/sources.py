from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FeedSource:
    """Describe one Brazilian technology outlet and its RSS feed."""

    code: str
    name: str
    feed_url: str
    homepage: str


# Step 1: register the approved outlets (phase 1 review, 2026-12-01).
# Discarded: IT Forum (HTTP 403 and terms forbid even partial
# reproduction), The Shift (empty feed) and Tecmundo (no short
# description in the feed, only full articles).
DEFAULT_FEED_SOURCES: tuple[FeedSource, ...] = (
    FeedSource(
        code="TECNOBLOG",
        name="Tecnoblog",
        feed_url="https://tecnoblog.net/feed/",
        homepage="https://tecnoblog.net/",
    ),
    FeedSource(
        code="CANALTECH",
        name="Canaltech",
        feed_url="https://canaltech.com.br/rss/",
        homepage="https://canaltech.com.br/",
    ),
    FeedSource(
        code="OLHAR_DIGITAL",
        name="Olhar Digital",
        feed_url="https://olhardigital.com.br/feed/",
        homepage="https://olhardigital.com.br/",
    ),
    FeedSource(
        code="CONVERGENCIA_DIGITAL",
        name="Convergência Digital",
        feed_url="https://convergenciadigital.com.br/feed/",
        homepage="https://convergenciadigital.com.br/",
    ),
    FeedSource(
        code="TI_INSIDE",
        name="TI Inside",
        feed_url="https://tiinside.com.br/feed/",
        homepage="https://tiinside.com.br/",
    ),
    FeedSource(
        code="MOBILE_TIME",
        name="Mobile Time",
        feed_url="https://www.mobiletime.com.br/feed/",
        homepage="https://www.mobiletime.com.br/",
    ),
    FeedSource(
        code="BAGUETE",
        name="Baguete",
        feed_url="https://www.baguete.com.br/rss/noticias/feed",
        homepage="https://www.baguete.com.br/",
    ),
    FeedSource(
        code="STARTUPS",
        name="Startups",
        feed_url="https://startups.com.br/feed/",
        homepage="https://startups.com.br/",
    ),
)
