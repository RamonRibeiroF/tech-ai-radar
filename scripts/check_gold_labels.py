"""Check the labels in evals/gabarito_noticias.csv against the rubric.

Usage (from the project root):
    python scripts/check_gold_labels.py
    python scripts/check_gold_labels.py caminho\\para\\arquivo.csv

Read-only: the file is never modified.
"""

from __future__ import annotations

import sys
from pathlib import Path

from tech_ai_radar.news.gold_labels import check_gold_file

DEFAULT_FILE = Path(__file__).resolve().parents[1] / "evals" / "gabarito_noticias.csv"


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE
    report = check_gold_file(path.read_bytes())

    print(f"Arquivo: {path}")
    print(f"Linhas: {report.total_rows}  Rotuladas: {report.labelled_rows}  "
          f"por conjunto: {dict(report.labelled_by_split)}")

    if report.categories:
        print("Categorias: " + ", ".join(
            f"{name}={count}" for name, count in report.categories.most_common()))
        print("Relevância: " + ", ".join(
            f"{score}={report.relevance[score]}" for score in sorted(report.relevance)))

    print(f"\nErros ({len(report.errors)}):")
    for message in report.errors:
        print(f"  - {message}")
    print(f"\nAvisos ({len(report.warnings)}):")
    for message in report.warnings:
        print(f"  - {message}")

    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
