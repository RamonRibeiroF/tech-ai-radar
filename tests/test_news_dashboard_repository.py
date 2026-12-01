from __future__ import annotations

import unittest
from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from tech_ai_radar.database.base import Base
from tech_ai_radar.database.models import TechNewsArticle, TechNewsRating
from tech_ai_radar.database.news_dashboard_repository import (
    NewsDashboardRepository,
)

NOW = datetime(2026, 12, 1, 19, 0, tzinfo=timezone.utc)


class NewsDashboardRepositoryTests(unittest.TestCase):
    """Stories for the news tab and the user's star ratings."""

    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.session = sessionmaker(bind=self.engine, expire_on_commit=False)()

        def add(article_id, source, story_id, published):
            self.session.add(
                TechNewsArticle(
                    id=article_id,
                    source=source,
                    title=f"Notícia {article_id}",
                    url=f"https://{source.lower()}.example/{article_id}",
                    published_at=published,
                    excerpt="Trecho.",
                    story_id=story_id,
                    collected_at=NOW,
                )
            )

        add(1, "TECNOBLOG", 1, datetime(2026, 12, 1, 12))
        add(2, "CANALTECH", 1, datetime(2026, 12, 1, 13))  # same story
        add(3, "BAGUETE", 3, datetime(2026, 11, 30, 12))
        add(4, "STARTUPS", 4, datetime(2026, 11, 20, 12))  # older than 7 days
        self.session.commit()
        self.repository = NewsDashboardRepository(self.session)

    def tearDown(self) -> None:
        self.session.close()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def test_one_entry_per_story_within_seven_days(self) -> None:
        stories = {
            story.article_id: story
            for story in self.repository.list_recent_stories(NOW)
        }

        self.assertEqual(set(stories), {1, 3})
        self.assertEqual(stories[1].source_name, "Tecnoblog")
        self.assertEqual(
            [(link.name, link.url) for link in stories[1].also_in],
            [("Canaltech", "https://canaltech.example/2")],
        )

    def test_rating_is_created_changed_and_removed(self) -> None:
        self.repository.save_rating(1, 4)
        self.repository.save_rating(1, 2)

        stories = {s.article_id: s for s in self.repository.list_recent_stories(NOW)}
        self.assertEqual(stories[1].rating, 2)
        self.assertEqual(
            len(self.session.scalars(select(TechNewsRating)).all()),
            1,
        )

        self.repository.save_rating(1, None)
        self.assertEqual(self.session.scalars(select(TechNewsRating)).all(), [])

        with self.assertRaises(ValueError):
            self.repository.save_rating(1, 6)


if __name__ == "__main__":
    unittest.main()
