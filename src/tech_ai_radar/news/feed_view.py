"""Pure logic behind the news tab: time window, filters and day groups."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

# Step 1: Brasília time (no daylight saving since 2019).
BRAZIL_TIME = timezone(timedelta(hours=-3))
MAX_DAYS = 7

PERIOD_DAYS: dict[str, int] = {"Hoje": 1, "3 dias": 3, "7 dias": 7}

WEEKDAYS = (
    "segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo",
)
MONTHS = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
    "agosto", "setembro", "outubro", "novembro", "dezembro",
)


@dataclass(frozen=True, slots=True)
class SourceLink:
    """Another outlet that published the same story."""

    source: str
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class NewsStory:
    """One story as shown in the radar (first article + other outlets)."""

    article_id: int
    source: str
    source_name: str
    title: str
    url: str
    published_at: datetime
    excerpt: str | None
    also_in: tuple[SourceLink, ...] = field(default=())
    rating: int | None = None
    category: str | None = None
    relevance: int | None = None
    summary: str | None = None

    @property
    def sources(self) -> tuple[str, ...]:
        return (self.source, *(link.source for link in self.also_in))


def to_local(value: datetime) -> datetime:
    """Convert a stored datetime (naive UTC from SQLite) to Brasília time."""

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(BRAZIL_TIME)


def window_start(now: datetime, days: int) -> datetime:
    """Local midnight `days - 1` days before today: 'Hoje' = 1 day."""

    local_now = to_local(now)
    midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)

    return midnight - timedelta(days=max(1, min(days, MAX_DAYS)) - 1)


def _plain(text: str) -> str:
    return (
        unicodedata.normalize("NFKD", text)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )


def filter_stories(
    stories: Iterable[NewsStory],
    *,
    now: datetime,
    period: str = "7 dias",
    sources: Sequence[str] | None = None,
    search: str = "",
) -> list[NewsStory]:
    """Apply period, outlet and accent-insensitive text filters."""

    start = window_start(now, PERIOD_DAYS.get(period, MAX_DAYS))
    wanted_sources = set(sources) if sources else None
    query = _plain(search.strip())
    result = []

    for story in stories:
        if to_local(story.published_at) < start:
            continue

        # A story matches when any outlet that published it is selected.
        if wanted_sources is not None and not wanted_sources.intersection(
            story.sources
        ):
            continue

        if query and query not in _plain(
            f"{story.title} {story.excerpt or ''} {story.summary or ''}"
        ):
            continue

        result.append(story)

    return sorted(result, key=lambda story: story.published_at, reverse=True)


def day_label(day: date, today: date) -> str:
    """'Hoje · terça, 1 de dezembro', 'Ontem · …' or 'sexta, 27 de novembro'."""

    text = f"{WEEKDAYS[day.weekday()]}, {day.day} de {MONTHS[day.month - 1]}"

    if day == today:
        return f"Hoje · {text}"
    if day == today - timedelta(days=1):
        return f"Ontem · {text}"

    return text[0].upper() + text[1:]


def group_by_day(
    stories: Sequence[NewsStory],
    now: datetime,
) -> list[tuple[str, list[NewsStory]]]:
    """Group stories (already sorted newest first) by local day."""

    today = to_local(now).date()
    groups: list[tuple[str, list[NewsStory]]] = []
    current_day: date | None = None

    for story in stories:
        day = to_local(story.published_at).date()

        if day != current_day:
            groups.append((day_label(day, today), []))
            current_day = day

        groups[-1][1].append(story)

    return groups


def format_time(value: datetime) -> str:
    return to_local(value).strftime("%H:%M")


def format_last_update(value: datetime | None, now: datetime) -> str:
    """'hoje às 16:52', 'ontem às 09:10' or '27/11 às 08:00'."""

    if value is None:
        return "nunca"

    local = to_local(value)
    today = to_local(now).date()

    if local.date() == today:
        prefix = "hoje"
    elif local.date() == today - timedelta(days=1):
        prefix = "ontem"
    else:
        prefix = local.strftime("%d/%m")

    return f"{prefix} às {local:%H:%M}"
