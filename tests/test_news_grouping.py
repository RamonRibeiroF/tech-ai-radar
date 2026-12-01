from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from tech_ai_radar.news.grouping import (
    StoryCandidate,
    find_story,
    is_same_story,
    title_names,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def candidate(
    article_id: int,
    source: str,
    title: str,
    published_at: datetime | None = NOW,
) -> StoryCandidate:
    return StoryCandidate(
        article_id=article_id,
        story_id=article_id,
        source=source,
        title=title,
        published_at=published_at,
    )


class StoryGroupingTests(unittest.TestCase):
    """Fictional headlines that mirror patterns seen in real feeds."""

    def test_different_headlines_about_the_same_subject_are_grouped(self) -> None:
        self.assertTrue(
            is_same_story(
                "Fictícia AI adia lançamento de seu próximo modelo para março",
                "Fictícia AI adia treinamento de próximo modelo por segurança",
            )
        )

    def test_same_topic_with_different_companies_is_not_grouped(self) -> None:
        # Same words, different subject: the proper-name rule separates them.
        self.assertFalse(
            is_same_story(
                "Alfatech prepara robô humanoide para janeiro",
                "Betacorp pode lançar seu primeiro robô humanoide em janeiro",
            )
        )

    def test_generic_capitalized_words_do_not_count_as_names(self) -> None:
        self.assertEqual(
            title_names("IA no Brasil: Governo testa App da Fictícia"),
            frozenset({"ficticia"}),
        )

    def test_find_story_respects_outlet_and_time_window(self) -> None:
        title = "Operadora Fictícia libera chamadas de voz no 5G em três regiões"
        same_story = "Operadora Fictícia inicia chamadas de voz na rede 5G"

        candidates = [
            candidate(1, "OUTLET_A", same_story),
            candidate(2, "OUTLET_B", same_story, NOW - timedelta(days=5)),
            candidate(3, "OUTLET_C", same_story, None),
        ]

        # Another outlet, same day: grouped with article 1.
        self.assertEqual(
            find_story(
                source="OUTLET_D",
                title=title,
                published_at=NOW,
                candidates=candidates,
            ),
            1,
        )

        # Same outlet as the only close match: not grouped.
        self.assertIsNone(
            find_story(
                source="OUTLET_A",
                title=title,
                published_at=NOW,
                candidates=candidates[:1],
            )
        )

        # Outside the 48-hour window or without a date: not grouped.
        self.assertIsNone(
            find_story(
                source="OUTLET_D",
                title=title,
                published_at=NOW,
                candidates=candidates[1:],
            )
        )

    def test_naive_database_dates_compare_with_aware_dates(self) -> None:
        naive = candidate(
            7,
            "OUTLET_A",
            "Fictícia AI adia treinamento de próximo modelo por segurança",
            NOW.replace(tzinfo=None),
        )

        self.assertEqual(
            find_story(
                source="OUTLET_B",
                title="Fictícia AI adia lançamento de seu próximo modelo",
                published_at=NOW,
                candidates=[naive],
            ),
            7,
        )


if __name__ == "__main__":
    unittest.main()
