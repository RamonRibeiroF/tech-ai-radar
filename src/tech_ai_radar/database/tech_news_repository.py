from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tech_ai_radar.database.models import (
    TechNewsArticle,
    TechNewsRun,
    TechNewsSourceRun,
)
from tech_ai_radar.news.grouping import (
    GROUPING_WINDOW,
    StoryCandidate,
    as_naive_utc,
    find_story,
)
from tech_ai_radar.news.rss import FeedEntry


@dataclass(frozen=True, slots=True)
class TechNewsSaveResult:
    """Counts returned after saving one batch of feed entries."""

    inserted: int
    skipped: int
    grouped: int


class TechNewsRepository:
    """Persist IT/AI news, deduplicated by URL and grouped by story."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def _story_candidates(
        self,
        published_at: datetime | None,
    ) -> list[StoryCandidate]:
        """Stored articles published close to the given date."""

        if published_at is None:
            return []

        reference = as_naive_utc(published_at)
        rows = self.session.execute(
            select(
                TechNewsArticle.id,
                TechNewsArticle.story_id,
                TechNewsArticle.source,
                TechNewsArticle.title,
                TechNewsArticle.published_at,
            ).where(
                TechNewsArticle.published_at.between(
                    reference - GROUPING_WINDOW,
                    reference + GROUPING_WINDOW,
                )
            )
        ).all()

        return [
            StoryCandidate(
                article_id=row.id,
                story_id=row.story_id or row.id,
                source=row.source,
                title=row.title,
                published_at=row.published_at,
            )
            for row in rows
        ]

    def save_entries(
        self,
        entries: Iterable[FeedEntry],
        *,
        collected_at: datetime | None = None,
    ) -> TechNewsSaveResult:
        """Insert new URLs, skip known ones, and assign a story_id."""

        collected_at = collected_at or datetime.now(timezone.utc)
        inserted = 0
        skipped = 0
        grouped = 0

        try:
            for entry in entries:
                # Step 1: deduplicate by canonical URL.
                existing_id = self.session.scalar(
                    select(TechNewsArticle.id).where(
                        TechNewsArticle.url == entry.url
                    )
                )

                if existing_id is not None:
                    skipped += 1
                    continue

                # Step 2: look for the same story from another outlet
                # before inserting, so the article is not its own match.
                story_id = find_story(
                    source=entry.source,
                    title=entry.title,
                    published_at=entry.published_at,
                    candidates=self._story_candidates(entry.published_at),
                )

                article = TechNewsArticle(
                    source=entry.source,
                    title=entry.title,
                    url=entry.url,
                    published_at=entry.published_at,
                    excerpt=entry.excerpt,
                    story_id=story_id,
                    collected_at=collected_at,
                )
                self.session.add(article)

                # Step 3: flush to get the id; a new story points to itself.
                self.session.flush()

                if story_id is None:
                    article.story_id = article.id
                else:
                    grouped += 1

                inserted += 1

            self.session.commit()

        except Exception:
            self.session.rollback()
            raise

        return TechNewsSaveResult(
            inserted=inserted,
            skipped=skipped,
            grouped=grouped,
        )

    def count_by_source(self) -> dict[str, int]:
        """Number of stored articles per outlet."""

        rows = self.session.execute(
            select(
                TechNewsArticle.source,
                func.count(TechNewsArticle.id),
            ).group_by(TechNewsArticle.source)
        ).all()

        return {source: total for source, total in rows}


class TechNewsRunRepository:
    """Record the history of news collection runs."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def start_run(self) -> TechNewsRun:
        run = TechNewsRun(status="running")
        self.session.add(run)
        self.session.commit()

        return run

    def record_source_run(
        self,
        *,
        run_id: int,
        source: str,
        status: str,
        started_at: datetime,
        finished_at: datetime,
        collected_count: int,
        inserted_count: int,
        skipped_count: int,
        error_message: str | None,
    ) -> None:
        self.session.add(
            TechNewsSourceRun(
                run_id=run_id,
                source=source,
                status=status,
                started_at=started_at,
                finished_at=finished_at,
                duration_seconds=round(
                    (finished_at - started_at).total_seconds(),
                    3,
                ),
                collected_count=collected_count,
                inserted_count=inserted_count,
                skipped_count=skipped_count,
                error_message=error_message,
            )
        )
        self.session.commit()

    def finish_run(
        self,
        *,
        run_id: int,
        status: str,
        total_collected: int,
        total_inserted: int,
        total_skipped: int,
        total_grouped: int,
        error_messages: list[str],
    ) -> None:
        run = self.session.get(TechNewsRun, run_id)

        if run is None:
            raise ValueError(f"News run {run_id} was not found.")

        run.status = status
        run.finished_at = datetime.now(timezone.utc)
        run.total_collected = total_collected
        run.total_inserted = total_inserted
        run.total_skipped = total_skipped
        run.total_grouped = total_grouped
        run.error_count = len(error_messages)
        run.error_message = "\n".join(error_messages) or None
        self.session.commit()
