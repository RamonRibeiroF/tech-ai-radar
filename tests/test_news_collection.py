from __future__ import annotations

import unittest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from tech_ai_radar.database.base import Base
from tech_ai_radar.database.models import (
    TechNewsArticle,
    TechNewsRun,
    TechNewsSourceRun,
)
from tech_ai_radar.news.collection import NewsCollectionRunner
from tech_ai_radar.news.sources import DEFAULT_FEED_SOURCES, FeedSource


def feed(*items: tuple[str, str]) -> bytes:
    body = "".join(
        f"<item><title>{title}</title><link>{link}</link>"
        "<pubDate>Tue, 01 Dec 2026 10:00:00 -0300</pubDate>"
        "<description>Resumo fictício.</description></item>"
        for title, link in items
    )

    return (
        '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
        f"{body}</channel></rss>"
    ).encode("utf-8")


SOURCES = (
    FeedSource("OUTLET_A", "Outlet A", "https://a.example/feed", "https://a.example/"),
    FeedSource("OUTLET_B", "Outlet B", "https://b.example/feed", "https://b.example/"),
    FeedSource("OUTLET_C", "Outlet C", "https://c.example/feed", "https://c.example/"),
)

FEEDS = {
    "https://a.example/feed": feed(
        ("Fictícia AI adia treinamento de próximo modelo por segurança", "https://a.example/1"),
        ("Alfatech prepara robô humanoide para janeiro", "https://a.example/2"),
    ),
    "https://b.example/feed": feed(
        ("Fictícia AI adia lançamento de seu próximo modelo para março", "https://b.example/1"),
    ),
}


def fake_fetch(url: str) -> bytes:
    if url not in FEEDS:
        raise ConnectionError("simulated outage")

    return FEEDS[url]


class NewsCollectionRunnerTests(unittest.TestCase):
    """Run the on-demand collection against simulated feeds."""

    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
        )
        self.runner = NewsCollectionRunner(
            sources=SOURCES,
            fetch=fake_fetch,
            session_factory=self.session_factory,
            database_initializer=lambda: None,
        )

    def tearDown(self) -> None:
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def test_default_sources_are_the_eight_approved_outlets(self) -> None:
        self.assertEqual(
            [source.code for source in DEFAULT_FEED_SOURCES],
            [
                "TECNOBLOG",
                "CANALTECH",
                "OLHAR_DIGITAL",
                "CONVERGENCIA_DIGITAL",
                "TI_INSIDE",
                "MOBILE_TIME",
                "BAGUETE",
                "STARTUPS",
            ],
        )

    def test_failed_outlet_is_isolated_and_recorded(self) -> None:
        result = self.runner.run()

        self.assertEqual(result.status, "partial")
        self.assertEqual(result.total_inserted, 3)
        self.assertEqual(result.failed_sources, 1)

        with self.session_factory() as session:
            run = session.get(TechNewsRun, result.run_id)
            source_runs = session.scalars(
                select(TechNewsSourceRun).order_by(TechNewsSourceRun.source)
            ).all()

        self.assertEqual(run.status, "partial")
        self.assertEqual(run.total_inserted, 3)
        self.assertIn("OUTLET_C", run.error_message or "")
        self.assertEqual(
            [(item.source, item.status) for item in source_runs],
            [
                ("OUTLET_A", "success"),
                ("OUTLET_B", "success"),
                ("OUTLET_C", "failed"),
            ],
        )

    def test_second_run_skips_known_urls(self) -> None:
        self.runner.run()
        second = self.runner.run()

        self.assertEqual(second.total_inserted, 0)
        self.assertEqual(sum(item.skipped for item in second.sources), 3)

    def test_same_story_from_two_outlets_shares_one_story_id(self) -> None:
        result = self.runner.run()

        with self.session_factory() as session:
            articles = {
                article.url: article
                for article in session.scalars(select(TechNewsArticle))
            }

        first = articles["https://a.example/1"]
        second = articles["https://b.example/1"]
        unrelated = articles["https://a.example/2"]

        self.assertEqual(result.total_grouped, 1)
        self.assertEqual(first.story_id, first.id)
        self.assertEqual(second.story_id, first.id)
        self.assertEqual(unrelated.story_id, unrelated.id)

    def test_all_outlets_failing_marks_the_run_as_failed(self) -> None:
        runner = NewsCollectionRunner(
            sources=SOURCES[2:],
            fetch=fake_fetch,
            session_factory=self.session_factory,
            database_initializer=lambda: None,
        )

        self.assertEqual(runner.run().status, "failed")


if __name__ == "__main__":
    unittest.main()
