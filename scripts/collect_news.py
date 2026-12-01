"""Collect IT and AI news from the Brazilian RSS feeds (on demand).

Usage (from the project root):
    python scripts/collect_news.py
"""

from __future__ import annotations

import sys

from tech_ai_radar.database.session import SessionFactory
from tech_ai_radar.database.tech_news_repository import TechNewsRepository
from tech_ai_radar.news.collection import NewsCollectionRunner


def main() -> int:
    print("=" * 70)
    print("TECH AI RADAR - news collection")
    print("=" * 70)

    result = NewsCollectionRunner().run()

    print(f"\nRun ID: {result.run_id}  Status: {result.status}\n")
    print(f"{'Source':<22}{'Status':<9}{'Feed':>6}{'New':>6}{'Dup':>6}{'Grouped':>9}")

    for item in result.sources:
        print(
            f"{item.source:<22}{item.status:<9}{item.collected:>6}"
            f"{item.inserted:>6}{item.skipped:>6}{item.grouped:>9}"
        )
        if item.error:
            print(f"    error: {item.error}")

    with SessionFactory() as session:
        totals = TechNewsRepository(session).count_by_source()

    print(
        f"\nNew articles: {result.total_inserted}  "
        f"(grouped with another outlet: {result.total_grouped})"
    )
    print("Stored per source: " + ", ".join(
        f"{source}={total}" for source, total in sorted(totals.items())
    ))
    print(f"Total stored: {sum(totals.values())}")

    return 0 if result.status != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
