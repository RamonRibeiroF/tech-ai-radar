from __future__ import annotations

import unittest
from collections import Counter

from tech_ai_radar.news.gold_sample import (
    StoredNews,
    probable_category,
    select_gold_sample,
    source_quotas,
)


def news(
    article_id: int,
    source: str,
    title: str = "Empresa fictícia anuncia novidade",
    url: str | None = None,
    story_id: int | None = None,
) -> StoredNews:
    return StoredNews(
        id=article_id,
        source=source,
        title=title,
        url=url or f"https://{source.lower()}.example/noticias/{article_id}",
        published_at=None,
        excerpt=None,
        story_id=story_id or article_id,
    )


class GoldSampleTests(unittest.TestCase):
    """Stratified sampling for the manual gold set (no database)."""

    def test_quotas_are_even_and_respect_availability(self) -> None:
        self.assertEqual(
            source_quotas({"A": 50, "B": 50, "C": 3}, 30),
            {"A": 14, "B": 13, "C": 3},
        )

    def test_url_sections_and_keywords_give_topic_hints(self) -> None:
        self.assertEqual(
            probable_category(news(1, "T", url="https://t.example/achados/x")),
            "consumo_ofertas",
        )
        self.assertEqual(
            probable_category(news(2, "T", title="Startup fictícia capta R$ 5 milhões")),
            "negocios_mercado",
        )

    def test_same_story_enters_once_and_split_is_stratified(self) -> None:
        items = [news(1, "A", story_id=1), news(2, "B", story_id=1)]
        items += [news(index, "A") for index in range(3, 40)]
        items += [news(index, "B") for index in range(40, 80)]

        rows = select_gold_sample(items, size=20, dev_size=4, seed=1)
        selected_ids = [row.news.id for row in rows]

        self.assertEqual(len(rows), 20)
        self.assertEqual(len(set(selected_ids)), 20)
        self.assertNotIn(2, selected_ids)  # duplicate story of article 1
        self.assertEqual(Counter(row.split for row in rows), {"teste": 16, "dev": 4})
        self.assertEqual(
            set(row.news.source for row in rows if row.split == "dev"),
            {"A", "B"},
        )
        self.assertEqual([row.split for row in rows[:4]], ["dev"] * 4)

    def test_deals_and_entertainment_are_capped(self) -> None:
        deals = [
            news(index, "A", url=f"https://a.example/achados/{index}")
            for index in range(1, 30)
        ]
        other = [
            news(index, "A", title="Startup fictícia capta investimento")
            for index in range(30, 40)
        ]

        rows = select_gold_sample(deals + other, size=10, dev_size=2, seed=3)
        hints = Counter(row.hint for row in rows)

        self.assertLessEqual(hints["consumo_ofertas"], 3)

    def test_same_seed_gives_same_sample(self) -> None:
        items = [news(index, "AB"[index % 2]) for index in range(1, 60)]

        first = [row.news.id for row in select_gold_sample(items, size=15, dev_size=3, seed=9)]
        second = [row.news.id for row in select_gold_sample(items, size=15, dev_size=3, seed=9)]

        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
