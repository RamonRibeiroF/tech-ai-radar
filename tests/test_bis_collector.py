from __future__ import annotations

import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from tech_ai_radar.collectors.bis import (
    BISCollector,
    BISPublicationCandidate,
)
from tech_ai_radar.entities import NewsItem


class BISCollectorTests(unittest.TestCase):
    """Validate the BIS Innovation Hub collector rules."""

    def setUp(self) -> None:
        # Step 1: create a fresh collector for every test.
        self.collector = BISCollector()

    def _build_list_page(
        self,
        publications: list[
            tuple[str, str, str]
        ],
    ) -> BeautifulSoup:
        """Create a local page matching the official BIS list markup."""

        cards = "".join(
            f"""
            <div class="col-12">
                <div class="card-wrapper">
                    <a class="card-link" href="{path}">
                        <div class="card"><div class="card-body">
                            <div class="card-header">
                                <span class="badge">Publication</span>
                                <span class="card-date fs-sm">
                                    {publication_date}
                                </span>
                            </div>
                            <h5 class="card-heading">{title}</h5>
                            <div class="card-description">
                                Local description.
                            </div>
                        </div></div>
                    </a>
                </div>
            </div>
            """
            for (
                path,
                title,
                publication_date,
            ) in publications
        )

        return BeautifulSoup(
            f"""
            <html><body>
                <nav>
                    <a href="/publications/research">
                        Research and publications
                    </a>
                </nav>
                <main><div class="row g-10">{cards}</div></main>
            </body></html>
            """,
            "html.parser",
        )

    def test_candidates_are_sorted_newest_first(
        self,
    ) -> None:
        # Step 2: verify explicit newest-to-oldest ordering.
        list_page = self._build_list_page(
            [
                (
                    "/publications/project-older",
                    "Older BIS publication",
                    "29 Jan 2026",
                ),
                (
                    "/publications/project-newest",
                    "Newest BIS publication",
                    "08 Jul 2026",
                ),
                (
                    "/publications/project-middle",
                    "Middle BIS publication",
                    "27 May 2026",
                ),
            ]
        )

        candidates = self.collector._extract_candidates(
            list_page
        )

        self.assertEqual(len(candidates), 3)
        self.assertEqual(
            candidates[0].title,
            "Newest BIS publication",
        )
        self.assertEqual(
            candidates[1].title,
            "Middle BIS publication",
        )
        self.assertEqual(
            candidates[2].title,
            "Older BIS publication",
        )

    def test_duplicate_publications_are_removed(
        self,
    ) -> None:
        # Step 3: verify deduplication through canonical URLs
        # and that navigation links outside cards are ignored.
        list_page = self._build_list_page(
            [
                (
                    "/publications/project-repeated",
                    "Repeated BIS publication",
                    "08 Jul 2026",
                ),
                (
                    "/publications/project-repeated",
                    "Repeated BIS publication",
                    "08 Jul 2026",
                ),
                (
                    "/publications/project-without-date",
                    "Publication with invalid date",
                    "sometime in 2026",
                ),
            ]
        )

        candidates = self.collector._extract_candidates(
            list_page
        )

        self.assertEqual(len(candidates), 1)
        self.assertEqual(
            candidates[0].url,
            "https://www.bis.org/publications/"
            "project-repeated",
        )
        self.assertEqual(
            candidates[0].published_at,
            "2026-07-08",
        )

    def test_invalid_publication_paths_are_rejected(
        self,
    ) -> None:
        # Step 4: reject paths outside the official publication format.
        external_result = (
            self.collector._build_publication_url(
                "https://example.com/publication"
            )
        )

        press_result = (
            self.collector._build_publication_url(
                "/press/p260708"
            )
        )

        traversal_result = (
            self.collector._build_publication_url(
                "/publications/../private"
            )
        )

        self.assertIsNone(external_result)
        self.assertIsNone(press_result)
        self.assertIsNone(traversal_result)

    def test_publication_content_is_normalized(
        self,
    ) -> None:
        # Step 5: validate title, summary, body, date, and source.
        candidate = BISPublicationCandidate(
            title="Listing title",
            path="/publications/project-official",
            url=(
                "https://www.bis.org/"
                "publications/project-official"
            ),
            published_at="2026-07-08",
        )

        publication_page = BeautifulSoup(
            """
            <html>
                <head>
                    <meta
                        name="description"
                        content="
                            Official summary about artificial
                            intelligence and financial supervision.
                        "
                    >
                </head>
                <body>
                    <main>
                        <h1>
                            Official BIS Innovation Hub publication
                        </h1>
                        <div class="text__component">
                            <p>
                                This publication explains how
                                artificial intelligence can support
                                financial authorities and central
                                banks.
                            </p>
                        </div>
                        <div class="text__component">
                            <ul>
                                <li>
                                    Institutions must maintain
                                    effective governance and model
                                    risk controls.
                                </li>
                            </ul>
                        </div>
                    </main>
                </body>
            </html>
            """,
            "html.parser",
        )

        with patch.object(
            self.collector,
            "_get_page",
            return_value=publication_page,
        ):
            result = (
                self.collector._extract_publication(
                    candidate
                )
            )

        self.assertIsNotNone(result)

        if result is None:
            self.fail(
                "A valid BIS publication was not normalized."
            )

        self.assertEqual(result.source, "BIS")
        self.assertEqual(
            result.title,
            "Official BIS Innovation Hub publication",
        )
        self.assertEqual(
            result.published_at,
            "2026-07-08",
        )
        self.assertIn(
            "artificial intelligence",
            result.summary or "",
        )
        self.assertIn(
            "financial authorities",
            result.body or "",
        )
        self.assertIn(
            "model risk controls",
            result.body or "",
        )
        self.assertEqual(
            result.url,
            candidate.url,
        )

    def test_collection_stops_at_requested_limit(
        self,
    ) -> None:
        # Step 6: verify that extra detail pages are not requested.
        list_page = self._build_list_page(
            [
                (
                    "/publications/project-first",
                    "First BIS publication",
                    "08 Jul 2026",
                ),
                (
                    "/publications/project-second",
                    "Second BIS publication",
                    "29 May 2026",
                ),
                (
                    "/publications/project-third",
                    "Third BIS publication",
                    "27 May 2026",
                ),
            ]
        )

        def build_news_item(
            candidate: BISPublicationCandidate,
        ) -> NewsItem:
            return NewsItem(
                source="BIS",
                title=candidate.title,
                url=candidate.url,
                published_at=candidate.published_at,
                summary="Local BIS summary.",
                body="Local BIS publication body.",
                collected_at=(
                    "2026-08-21T10:00:00+00:00"
                ),
            )

        with (
            patch.object(
                self.collector,
                "_get_page",
                return_value=list_page,
            ),
            patch.object(
                self.collector,
                "_extract_publication",
                side_effect=build_news_item,
            ) as mocked_extraction,
        ):
            result = self.collector.collect(
                limit=2
            )

        self.assertEqual(len(result), 2)
        self.assertEqual(
            result[0].title,
            "First BIS publication",
        )
        self.assertEqual(
            result[1].title,
            "Second BIS publication",
        )
        self.assertEqual(
            mocked_extraction.call_count,
            2,
        )

    def test_non_positive_limit_avoids_requests(
        self,
    ) -> None:
        # Step 7: avoid network requests when no items are requested.
        with patch.object(
            self.collector,
            "_get_page",
        ) as mocked_request:
            result = self.collector.collect(
                limit=0
            )

        self.assertEqual(result, [])
        mocked_request.assert_not_called()


if __name__ == "__main__":
    # Step 8: allow this test file to run directly.
    unittest.main()