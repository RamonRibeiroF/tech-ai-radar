from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from tech_ai_radar.news.feed_view import (
    NewsStory,
    SourceLink,
    day_label,
    filter_stories,
    format_last_update,
    group_by_day,
    window_start,
)

# 2026-12-01 19:00 UTC = 16:00 in Brasília (Tuesday).
NOW = datetime(2026, 12, 1, 19, 0, tzinfo=timezone.utc)


def story(article_id: int, published: datetime, **extra) -> NewsStory:
    values = {
        "article_id": article_id,
        "source": "OUTLET_A",
        "source_name": "Outlet A",
        "title": f"Notícia {article_id}",
        "url": f"https://a.example/{article_id}",
        "published_at": published,
        "excerpt": None,
    }
    values.update(extra)
    return NewsStory(**values)


class NewsFeedViewTests(unittest.TestCase):
    """Time window, filters and day labels of the news tab."""

    def test_window_uses_local_midnight_and_never_exceeds_seven_days(self) -> None:
        self.assertEqual(
            window_start(NOW, 1),
            datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(window_start(NOW, 30), window_start(NOW, 7))
        self.assertEqual(
            window_start(NOW, 7),
            datetime(2026, 11, 25, 3, 0, tzinfo=timezone.utc),
        )

    def test_period_filter_uses_brasilia_time(self) -> None:
        stories = [
            # 01/12 00:30 in Brasília: today.
            story(1, datetime(2026, 12, 1, 3, 30)),
            # 30/11 23:30 in Brasília (stored as naive UTC): yesterday.
            story(2, datetime(2026, 12, 1, 2, 30)),
            # 24/11: outside the 7-day window.
            story(3, datetime(2026, 11, 24, 12, 0)),
        ]

        self.assertEqual(
            [item.article_id for item in filter_stories(stories, now=NOW, period="Hoje")],
            [1],
        )
        self.assertEqual(
            [item.article_id for item in filter_stories(stories, now=NOW, period="7 dias")],
            [1, 2],
        )

    def test_source_and_accent_insensitive_search_filters(self) -> None:
        stories = [
            story(
                1,
                datetime(2026, 12, 1, 12),
                title="Regulação de IA avança",
                also_in=(SourceLink("OUTLET_B", "Outlet B", "https://b.example/1"),),
            ),
            story(2, datetime(2026, 12, 1, 13), excerpt="Nova ferramenta de dados"),
        ]

        by_other_outlet = filter_stories(stories, now=NOW, sources=["OUTLET_B"])
        by_text = filter_stories(stories, now=NOW, search="REGULACAO")

        self.assertEqual([item.article_id for item in by_other_outlet], [1])
        self.assertEqual([item.article_id for item in by_text], [1])
        self.assertEqual(
            [item.article_id for item in filter_stories(stories, now=NOW, search="dados")],
            [2],
        )

    def test_days_are_grouped_and_labelled_in_portuguese(self) -> None:
        stories = filter_stories(
            [
                story(1, datetime(2026, 12, 1, 15)),
                story(2, datetime(2026, 11, 30, 15)),
                story(3, datetime(2026, 11, 27, 15)),
            ],
            now=NOW,
        )

        labels = [label for label, _ in group_by_day(stories, NOW)]

        self.assertEqual(
            labels,
            [
                "Hoje · terça, 1 de dezembro",
                "Ontem · segunda, 30 de novembro",
                "Sexta, 27 de novembro",
            ],
        )
        self.assertEqual(day_label(date(2026, 3, 7), date(2026, 12, 1)), "Sábado, 7 de março")

    def test_last_update_text(self) -> None:
        self.assertEqual(format_last_update(None, NOW), "nunca")
        self.assertEqual(
            format_last_update(datetime(2026, 12, 1, 19, 52), NOW),
            "hoje às 16:52",
        )
        self.assertEqual(
            format_last_update(datetime(2026, 11, 27, 11, 0), NOW),
            "27/11 às 08:00",
        )


if __name__ == "__main__":
    unittest.main()
