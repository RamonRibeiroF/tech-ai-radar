from __future__ import annotations

import unittest
from datetime import datetime, timezone
from xml.etree.ElementTree import ParseError

from tech_ai_radar.news.rss import (
    MAX_EXCERPT_CHARS,
    build_excerpt,
    normalize_url,
    parse_feed,
)


def make_feed(items: str) -> bytes:
    """Wrap <item> blocks in a minimal RSS 2.0 document."""

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel><title>Fictional outlet</title>{items}</channel></rss>
""".encode("utf-8")


LONG_PARAGRAPH = " ".join(
    f"Frase fictícia número {index} sobre plataformas de dados."
    for index in range(40)
)


class RSSParserTests(unittest.TestCase):
    """Validate the storage rules for RSS items (no network)."""

    def test_full_text_description_is_cut_to_the_excerpt_limit(self) -> None:
        # Some feeds put the whole article in <description>.
        feed = make_feed(
            f"""<item><title>Empresa fictícia lança ferramenta</title>
            <link>https://example.com/a</link>
            <pubDate>Tue, 01 Dec 2026 10:00:00 -0300</pubDate>
            <description><![CDATA[<p>{LONG_PARAGRAPH}</p>]]></description>
            </item>"""
        )

        entry = parse_feed(feed, "FICTIONAL")[0]

        self.assertLessEqual(len(entry.excerpt or ""), MAX_EXCERPT_CHARS)
        self.assertTrue((entry.excerpt or "").endswith("…"))
        self.assertFalse((entry.excerpt or "").endswith(" …"))

    def test_content_encoded_is_never_read(self) -> None:
        feed = make_feed(
            """<item><title>Título fictício</title>
            <link>https://example.com/b</link>
            <description>Resumo curto.</description>
            <content:encoded><![CDATA[<p>TEXTO COMPLETO DA MATÉRIA</p>]]></content:encoded>
            </item>"""
        )

        entry = parse_feed(feed, "FICTIONAL")[0]

        self.assertEqual(entry.excerpt, "Resumo curto.")
        self.assertNotIn("TEXTO COMPLETO", repr(entry))

    def test_wordpress_footer_html_and_repeated_title_are_removed(self) -> None:
        excerpt = build_excerpt(
            "<p>Banco fict&iacute;cio adota IA generativa no atendimento.</p>"
            " O post Banco adota IA apareceu primeiro em Portal Fictício.",
            "Banco adota IA",
        )
        self.assertEqual(
            excerpt,
            "Banco fictício adota IA generativa no atendimento.",
        )

        self.assertEqual(
            build_excerpt("Título repetido Texto do resumo.", "Título repetido"),
            "Texto do resumo.",
        )
        self.assertEqual(
            build_excerpt("Texto do resumo. Título repetido", "Título repetido"),
            "Texto do resumo.",
        )

    def test_links_are_canonical_and_invalid_items_are_skipped(self) -> None:
        feed = make_feed(
            """
            <item><title>Válida</title>
              <link>https://Example.com/c?utm_source=rss&amp;id=7#topo</link></item>
            <item><title>Repetida</title>
              <link>https://example.com/c?id=7&amp;utm_medium=feed</link></item>
            <item><title>Sem link http</title><link>javascript:alert(1)</link></item>
            <item><title></title><link>https://example.com/sem-titulo</link></item>
            """
        )

        entries = parse_feed(feed, "FICTIONAL")

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].url, "https://example.com/c?id=7")
        self.assertIsNone(normalize_url("ftp://example.com/x"))

    def test_dates_are_converted_to_utc_and_invalid_dates_become_none(
        self,
    ) -> None:
        feed = make_feed(
            """
            <item><title>Com data</title><link>https://example.com/d</link>
              <pubDate>Tue, 01 Dec 2026 10:00:00 -0300</pubDate></item>
            <item><title>Data inválida</title><link>https://example.com/e</link>
              <pubDate>ontem à tarde</pubDate></item>
            """
        )

        with_date, without_date = parse_feed(feed, "FICTIONAL")

        self.assertEqual(
            with_date.published_at,
            datetime(2026, 12, 1, 13, 0, tzinfo=timezone.utc),
        )
        self.assertIsNone(without_date.published_at)

    def test_malformed_feed_raises(self) -> None:
        with self.assertRaises(ParseError):
            parse_feed(b"<html><body>not a feed", "FICTIONAL")


if __name__ == "__main__":
    unittest.main()
