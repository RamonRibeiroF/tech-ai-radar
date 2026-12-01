"""Write the gold CSV for Excel and check the labels filled in by hand."""

from __future__ import annotations

import csv
import io
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta, timezone
from pathlib import Path

from tech_ai_radar.news.gold_sample import GoldRow
from tech_ai_radar.news.rubric import CATEGORIES, RELEVANCE_SCORES

# Step 1: Excel in Portuguese (Brazil) opens ";" separated files directly,
# and the UTF-8 BOM makes it read accents correctly.
CSV_DELIMITER = ";"
CSV_ENCODING = "utf-8-sig"
BRAZIL_TIME = timezone(timedelta(hours=-3))

GOLD_COLUMNS: tuple[str, ...] = (
    "id",
    "conjunto",
    "veiculo",
    "data",
    "titulo",
    "link",
    "trecho_rss",
    "categoria_ramon",
    "relevancia_ramon",
    "observacao",
)

LABEL_COLUMNS = ("categoria_ramon", "relevancia_ramon", "observacao")
SPONSORED_MARKERS = ("patrocinado", "publieditorial", "branded content")


def write_gold_csv(rows: list[GoldRow], path: Path) -> None:
    """Write the sample with empty label columns and no automatic hints."""

    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding=CSV_ENCODING, newline="") as handle:
        writer = csv.writer(handle, delimiter=CSV_DELIMITER)
        writer.writerow(GOLD_COLUMNS)

        for row in rows:
            news = row.news
            published = (
                news.published_at.replace(tzinfo=news.published_at.tzinfo or timezone.utc)
                .astimezone(BRAZIL_TIME)
                .strftime("%d/%m/%Y %H:%M")
                if news.published_at
                else ""
            )
            writer.writerow(
                (
                    news.id,
                    row.split,
                    news.source,
                    published,
                    news.title,
                    news.url,
                    news.excerpt or "",
                    "",
                    "",
                    "",
                )
            )


def _decode(raw: bytes) -> str:
    """Excel may save as UTF-8 (with or without BOM) or Windows-1252."""

    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue

    raise ValueError("Unrecognized file encoding.")


def _plain(value: str) -> str:
    """Lowercase, no accents, no surrounding spaces."""

    return (
        unicodedata.normalize("NFKD", value.strip())
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )


@dataclass(slots=True)
class GoldCheckReport:
    """Result of checking a (partially) labelled gold file."""

    total_rows: int = 0
    labelled_rows: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    categories: Counter[str] = field(default_factory=Counter)
    relevance: Counter[int] = field(default_factory=Counter)
    labelled_by_split: Counter[str] = field(default_factory=Counter)


def check_gold_file(raw: bytes) -> GoldCheckReport:
    """Validate labels against the rubric; never modifies the file."""

    text = _decode(raw)
    delimiter = ";" if text.split("\n", 1)[0].count(";") >= 3 else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    report = GoldCheckReport()

    missing = [column for column in GOLD_COLUMNS if column not in (reader.fieldnames or [])]
    if missing:
        report.errors.append(
            "Colunas ausentes ou renomeadas: " + ", ".join(missing)
        )
        return report

    valid_categories = set(CATEGORIES)
    seen_ids: set[str] = set()

    for line_number, row in enumerate(reader, start=2):
        report.total_rows += 1
        row_id = (row["id"] or "").strip()
        label = f"linha {line_number} (id {row_id or '?'})"

        if not row_id:
            report.errors.append(f"{label}: id vazio.")
        elif row_id in seen_ids:
            report.errors.append(f"{label}: id repetido.")
        seen_ids.add(row_id)

        category = _plain(row["categoria_ramon"] or "")
        relevance_text = (row["relevancia_ramon"] or "").strip()
        note = (row["observacao"] or "").strip()

        if not category and not relevance_text:
            if note:
                report.warnings.append(f"{label}: observação sem rótulo.")
            continue

        if not category or not relevance_text:
            report.errors.append(
                f"{label}: preencha categoria E relevância (só uma veio)."
            )
            continue

        if category not in valid_categories:
            report.errors.append(
                f"{label}: categoria '{row['categoria_ramon']}' fora da lista."
            )
            continue

        try:
            relevance_value = float(relevance_text.replace(",", "."))
        except ValueError:
            relevance_value = -1.0

        relevance = int(relevance_value)

        if relevance not in RELEVANCE_SCORES or relevance_value != relevance:
            report.errors.append(
                f"{label}: relevância '{relevance_text}' deve ser 1, 2, 3, 4 ou 5."
            )
            continue

        report.labelled_rows += 1
        report.categories[category] += 1
        report.relevance[relevance] += 1
        report.labelled_by_split[(row["conjunto"] or "").strip()] += 1

        # Step 2: consistency with the rubric (warnings, not errors).
        text_lower = f"{row['titulo']} {row['trecho_rss']}".lower()

        if category in ("consumo_ofertas", "outros") and relevance >= 4:
            report.warnings.append(
                f"{label}: {category} com nota {relevance} — confira se é mesmo destaque."
            )
        if relevance > 2 and any(marker in text_lower for marker in SPONSORED_MARKERS):
            report.warnings.append(
                f"{label}: parece patrocinado; a rubrica limita a nota a 2."
            )

    # Step 3: patterns that suggest fatigue or a misunderstanding.
    if report.labelled_rows >= 10:
        most_common_score, count = report.relevance.most_common(1)[0]
        if count / report.labelled_rows > 0.6:
            report.warnings.append(
                f"{count} de {report.labelled_rows} notas são {most_common_score}: "
                "confira se a escala está sendo usada inteira."
            )
        most_common_category, count = report.categories.most_common(1)[0]
        if count / report.labelled_rows > 0.5:
            report.warnings.append(
                f"{count} de {report.labelled_rows} rótulos são {most_common_category}."
            )

    return report
