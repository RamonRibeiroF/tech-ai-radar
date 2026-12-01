"""Read the last 7 days of news for the radar and save the user's stars."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tech_ai_radar.database.models import (
    TechNewsArticle,
    TechNewsRating,
    TechNewsRun,
)
from tech_ai_radar.news.feed_view import (
    MAX_DAYS,
    NewsStory,
    SourceLink,
    window_start,
)
from tech_ai_radar.news.sources import DEFAULT_FEED_SOURCES

SOURCE_NAMES = {source.code: source.name for source in DEFAULT_FEED_SOURCES}


@dataclass(frozen=True, slots=True)
class LastNewsRun:
    finished_at: datetime | None
    total_inserted: int
    status: str


def _naive_utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None)


class NewsDashboardRepository:
    """Queries used by the news tab."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def list_recent_stories(self, now: datetime) -> list[NewsStory]:
        """One entry per story published in the last 7 local days."""

        # Step 1: the window is bounded in SQL, never more than 7 days.
        start = _naive_utc(window_start(now, MAX_DAYS))
        published = func.coalesce(
            TechNewsArticle.published_at,
            TechNewsArticle.collected_at,
        )
        articles = list(
            self.session.scalars(
                select(TechNewsArticle)
                .where(published >= start)
                .order_by(TechNewsArticle.id)
            )
        )

        ratings = dict(
            self.session.execute(
                select(TechNewsRating.article_id, TechNewsRating.rating)
            ).all()
        )

        # Step 2: group by story; the first stored article leads it.
        by_story: dict[int, list[TechNewsArticle]] = defaultdict(list)

        for article in articles:
            by_story[article.story_id or article.id].append(article)

        stories = []

        for members in by_story.values():
            lead, others = members[0], members[1:]
            seen_sources = {lead.source}
            also_in = []

            for other in others:
                if other.source in seen_sources:
                    continue
                seen_sources.add(other.source)
                also_in.append(
                    SourceLink(
                        source=other.source,
                        name=SOURCE_NAMES.get(other.source, other.source),
                        url=other.url,
                    )
                )

            stories.append(
                NewsStory(
                    article_id=lead.id,
                    source=lead.source,
                    source_name=SOURCE_NAMES.get(lead.source, lead.source),
                    title=lead.title,
                    url=lead.url,
                    published_at=(lead.published_at or lead.collected_at),
                    excerpt=lead.excerpt,
                    also_in=tuple(also_in),
                    rating=ratings.get(lead.id),
                )
            )

        return stories

    def last_run(self) -> LastNewsRun | None:
        run = self.session.scalar(
            select(TechNewsRun)
            .where(TechNewsRun.finished_at.is_not(None))
            .order_by(TechNewsRun.id.desc())
            .limit(1)
        )

        if run is None:
            return None

        return LastNewsRun(
            finished_at=run.finished_at,
            total_inserted=run.total_inserted,
            status=run.status,
        )

    def save_rating(self, article_id: int, rating: int | None) -> None:
        """Create, change or (rating None) remove the user's stars."""

        existing = self.session.scalar(
            select(TechNewsRating).where(TechNewsRating.article_id == article_id)
        )

        if rating is None:
            if existing is not None:
                self.session.delete(existing)
        elif not 1 <= rating <= 5:
            raise ValueError("Rating must be between 1 and 5.")
        elif existing is None:
            self.session.add(TechNewsRating(article_id=article_id, rating=rating))
        else:
            existing.rating = rating

        self.session.commit()
