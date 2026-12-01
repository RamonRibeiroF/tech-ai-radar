from tech_ai_radar.collectors.iapp import (
    IAPPCollector,
)
from tech_ai_radar.database.repository import (
    NewsRepository,
)
from tech_ai_radar.database.session import (
    SessionFactory,
    initialize_database,
)


def main() -> None:
    """Collect and persist recent IAPP news articles."""

    print("=" * 70)
    print("REGULATORY AI RADAR")
    print(
        "Collector: International Association "
        "of Privacy Professionals"
    )
    print("=" * 70)

    # Step 1: create the database and its tables when necessary.
    initialize_database()

    # Step 2: create the IAPP news collector.
    collector = IAPPCollector()

    print("\nFetching IAPP news articles...\n")

    # Step 3: request up to five recent official publications.
    news_items = collector.collect(
        limit=5
    )

    print(
        f"{len(news_items)} articles collected."
    )

    if not news_items:
        print(
            "No articles were available for persistence."
        )
        return

    # Step 4: open a database session and persist the articles.
    with SessionFactory() as session:
        repository = NewsRepository(
            session
        )

        result = repository.save_many(
            news_items
        )

        total_articles = repository.count()

    # Step 5: display the database operation summary.
    print("\nDatabase summary:")
    print(f"- Inserted: {result.inserted}")
    print(f"- Skipped as duplicates: {result.skipped}")
    print(f"- Total stored: {total_articles}")

    # Step 6: display article titles, dates, and URLs.
    print("\nCollected articles:")

    for index, item in enumerate(
        news_items,
        start=1,
    ):
        print(f"\n{index}. {item.title}")
        print(f"   Published at: {item.published_at}")
        print(f"   {item.url}")


# Run main() only when this file is executed directly.
if __name__ == "__main__":
    main()