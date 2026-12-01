from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tech_ai_radar.news.gold_labels import (
    GOLD_COLUMNS,
    check_gold_file,
    write_gold_csv,
)
from tech_ai_radar.news.gold_sample import GoldRow, StoredNews

HEADER = ";".join(GOLD_COLUMNS)


def gold_file(*rows: str, header: str = HEADER, encoding: str = "utf-8-sig") -> bytes:
    return "\n".join((header, *rows)).encode(encoding)


def row(row_id: int, category: str, relevance: str, title: str = "Título", note: str = "") -> str:
    return (
        f"{row_id};teste;FONTE;01/12/2026 10:00;{title};https://x.example/{row_id};"
        f"Trecho;{category};{relevance};{note}"
    )


class GoldLabelsTests(unittest.TestCase):
    """CSV for Excel and label validation (no network, no database)."""

    def test_written_file_opens_in_excel_and_hides_hints(self) -> None:
        sample = [
            GoldRow(
                news=StoredNews(
                    id=7,
                    source="FONTE",
                    title="Notícia com acentuação",
                    url="https://x.example/7",
                    published_at=datetime(2026, 12, 1, 13, 0, tzinfo=timezone.utc),
                    excerpt="Trecho; com ponto e vírgula",
                    story_id=7,
                ),
                split="dev",
                hint="ia_produtos",
            )
        ]

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "gabarito.csv"
            write_gold_csv(sample, path)
            raw = path.read_bytes()

        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))  # BOM for Excel
        text = raw.decode("utf-8-sig")
        self.assertIn("Notícia com acentuação", text)
        self.assertIn("01/12/2026 10:00", text)  # Brasília time
        self.assertIn('"Trecho; com ponto e vírgula"', text)
        self.assertNotIn("ia_produtos", text)  # no automatic hint

        report = check_gold_file(raw)
        self.assertEqual((report.total_rows, report.labelled_rows), (1, 0))
        self.assertEqual(report.errors, [])

    def test_valid_labels_are_counted(self) -> None:
        report = check_gold_file(
            gold_file(
                row(1, "ia_produtos", "4"),
                row(2, " Negócios_Mercado ", "2"),
                row(3, "", ""),
            )
        )

        self.assertEqual(report.errors, [])
        self.assertEqual(report.labelled_rows, 2)
        self.assertEqual(report.categories["negocios_mercado"], 1)

    def test_invalid_values_are_reported(self) -> None:
        report = check_gold_file(
            gold_file(
                row(1, "inteligencia", "3"),
                row(2, "ia_produtos", "6"),
                row(3, "ia_produtos", "4,5"),
                row(4, "ia_produtos", ""),
                row(4, "outros", "1"),
            )
        )

        joined = "\n".join(report.errors)
        self.assertIn("fora da lista", joined)
        self.assertIn("'6'", joined)
        self.assertIn("'4,5'", joined)
        self.assertIn("só uma veio", joined)
        self.assertIn("id repetido", joined)

    def test_rubric_warnings(self) -> None:
        report = check_gold_file(
            gold_file(
                row(1, "consumo_ofertas", "5"),
                row(2, "dados_analytics", "4", title="Branded content sobre dados"),
            )
        )

        joined = "\n".join(report.warnings)
        self.assertIn("confira se é mesmo destaque", joined)
        self.assertIn("patrocinado", joined)

    def test_excel_ansi_and_comma_files_are_read(self) -> None:
        header = ",".join(GOLD_COLUMNS)
        content = gold_file(
            "1,teste,FONTE,,Notícia,https://x.example/1,Trecho,pesquisa,3,",
            header=header,
            encoding="cp1252",
        )

        report = check_gold_file(content)

        self.assertEqual(report.errors, [])
        self.assertEqual(report.labelled_rows, 1)

    def test_renamed_columns_stop_the_check(self) -> None:
        report = check_gold_file(gold_file(header=HEADER.replace("categoria_ramon", "categoria")))

        self.assertIn("categoria_ramon", report.errors[0])


if __name__ == "__main__":
    unittest.main()
