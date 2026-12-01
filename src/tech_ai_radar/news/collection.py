from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from tech_ai_radar.database.session import (
    SessionFactory,
    initialize_database,
)
from tech_ai_radar.database.tech_news_repository import (
    TechNewsRepository,
    TechNewsRunRepository,
)
from tech_ai_radar.news.rss import RSSClient, parse_feed
from tech_ai_radar.news.sources import DEFAULT_FEED_SOURCES, FeedSource


@dataclass(frozen=True, slots=True)
class SourceCollectionResult:
    """Outcome of one outlet in a collection run."""

    source: str
    status: str
    collected: int
    inserted: int
    skipped: int
    grouped: int
    error: str | None


@dataclass(frozen=True, slots=True)
class NewsCollectionResult:
    """Outcome of a whole collection run."""

    run_id: int
    status: str
    sources: tuple[SourceCollectionResult, ...] = field(default=())

    @property
    def total_inserted(self) -> int:
        return sum(item.inserted for item in self.sources)

    @property
    def total_grouped(self) -> int:
        return sum(item.grouped for item in self.sources)

    @property
    def failed_sources(self) -> int:
        return sum(item.status == "failed" for item in self.sources)


class NewsCollectionRunner:
    """Collect every feed on demand, isolating failures per outlet."""

    def __init__(
        self,
        sources: Sequence[FeedSource] = DEFAULT_FEED_SOURCES,
        fetch: Callable[[str], bytes] | None = None,
        session_factory: Callable[[], Session] = SessionFactory,
        database_initializer: Callable[[], None] = initialize_database,
    ) -> None:
        self.sources = tuple(sources)
        self.fetch = fetch or RSSClient().fetch
        self.session_factory = session_factory
        self.database_initializer = database_initializer

    def run(self) -> NewsCollectionResult:
        """Download, parse, deduplicate, group and record every feed."""

        # Step 1: make sure the tables exist and open the run record.
        self.database_initializer()

        with self.session_factory() as session:
            run_id = TechNewsRunRepository(session).start_run().id

        results: list[SourceCollectionResult] = []
        errors: list[str] = []

        # Step 2: each outlet runs independently; one failure never stops
        # the others.
        for source in self.sources:
            started_at = datetime.now(timezone.utc)
            collected = inserted = skipped = grouped = 0
            error: str | None = None

            try:
                entries = parse_feed(self.fetch(source.feed_url), source.code)
                collected = len(entries)

                with self.session_factory() as session:
                    saved = TechNewsRepository(session).save_entries(
                        entries,
                        collected_at=started_at,
                    )

                inserted, skipped, grouped = (
                    saved.inserted,
                    saved.skipped,
                    saved.grouped,
                )
            except Exception as exception:
                error = f"{type(exception).__name__}: {exception}"[:500]
                errors.append(f"{source.code}: {error}")

            status = "failed" if error else "success"
            results.append(
                SourceCollectionResult(
                    source=source.code,
                    status=status,
                    collected=collected,
                    inserted=inserted,
                    skipped=skipped,
                    grouped=grouped,
                    error=error,
                )
            )

            # Step 3: record the per-outlet result in the run history.
            with self.session_factory() as session:
                TechNewsRunRepository(session).record_source_run(
                    run_id=run_id,
                    source=source.code,
                    status=status,
                    started_at=started_at,
                    finished_at=datetime.now(timezone.utc),
                    collected_count=collected,
                    inserted_count=inserted,
                    skipped_count=skipped,
                    error_message=error,
                )

        # Step 4: close the run with its final status.
        failed = sum(item.status == "failed" for item in results)

        if failed == 0:
            status = "success"
        elif failed == len(results):
            status = "failed"
        else:
            status = "partial"

        with self.session_factory() as session:
            TechNewsRunRepository(session).finish_run(
                run_id=run_id,
                status=status,
                total_collected=sum(item.collected for item in results),
                total_inserted=sum(item.inserted for item in results),
                total_skipped=sum(item.skipped for item in results),
                total_grouped=sum(item.grouped for item in results),
                error_messages=errors,
            )

        return NewsCollectionResult(
            run_id=run_id,
            status=status,
            sources=tuple(results),
        )
