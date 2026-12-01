"""Export a stratified sample of news to evals/gabarito_noticias.csv.

Usage (from the project root):
    python scripts/export_gold_sample.py              # 100 rows, 20 dev
    python scripts/export_gold_sample.py --size 100 --dev 20 --seed 42

The file holds no automatic classification. It refuses to overwrite an
existing file, so labels are never lost; use --force only on purpose.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from sqlalchemy import select

from tech_ai_radar.database.models import TechNewsArticle
from tech_ai_radar.database.session import SessionFactory, initialize_database
from tech_ai_radar.news.gold_labels import write_gold_csv
from tech_ai_radar.news.gold_sample import StoredNews, select_gold_sample

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = PROJECT_ROOT / "evals" / "gabarito_noticias.csv"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--size", type=int, default=100)
    parser.add_argument("--dev", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    arguments = parser.parse_args()

    if arguments.output.exists() and not arguments.force:
        print(
            f"{arguments.output} already exists and may contain labels. "
            "Nothing was written (use --force to replace it)."
        )
        return 1

    initialize_database()

    with SessionFactory() as session:
        news_items = [
            StoredNews(
                id=article.id,
                source=article.source,
                title=article.title,
                url=article.url,
                published_at=article.published_at,
                excerpt=article.excerpt,
                story_id=article.story_id,
            )
            for article in session.scalars(select(TechNewsArticle))
        ]

    rows = select_gold_sample(
        news_items,
        size=arguments.size,
        dev_size=arguments.dev,
        seed=arguments.seed,
    )
    write_gold_csv(rows, arguments.output)

    print(f"Stored articles: {len(news_items)}")
    print(f"Exported rows:   {len(rows)} -> {arguments.output}")
    print("Split:      ", dict(Counter(row.split for row in rows)))
    print("Per source: ", dict(sorted(Counter(row.news.source for row in rows).items())))

    return 0


if __name__ == "__main__":
    sys.exit(main())
