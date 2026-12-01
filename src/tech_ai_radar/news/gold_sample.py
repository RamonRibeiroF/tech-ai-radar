"""Pick a stratified sample of stored news for manual labelling.

The probable category computed here is only a sampling hint, so the gold
set is not dominated by phone deals and games. It is never written to the
gold file (the labeller must not be influenced) and it is not the keyword
baseline of phase 4, which sees only title and excerpt.
"""

from __future__ import annotations

import math
import random
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse

# Step 1: URL sections that already reveal the topic (checked on real data).
SECTION_HINTS: dict[str, str] = {
    "achados": "consumo_ofertas",
    "guias": "consumo_ofertas",
    "publieditoriais": "outros",
    "smartphone": "consumo_ofertas",
    "tablet": "consumo_ofertas",
    "produtos": "consumo_ofertas",
    "eletro": "consumo_ofertas",
    "caixa-de-som": "consumo_ofertas",
    "reviews": "consumo_ofertas",
    "games": "outros",
    "games-e-consoles": "outros",
    "entretenimento": "outros",
    "cinema-e-streaming": "outros",
    "carros": "outros",
    "ciencia-e-espaco": "outros",
    "inteligencia-artificial": "ia_produtos",
    "seguranca": "seguranca_privacidade",
    "hardware": "hardware_infraestrutura",
    "telecom": "hardware_infraestrutura",
    "mercado": "negocios_mercado",
    "negocios": "negocios_mercado",
    "danca-das-cadeiras": "negocios_mercado",
    "governo": "regulacao_politicas",
    "software": "ferramentas_programacao",
}

# Step 2: keyword hints for outlets without topical URL sections,
# in rubric priority order.
KEYWORD_HINTS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (category, re.compile(pattern, re.IGNORECASE))
    for category, pattern in (
        ("negocios_mercado", r"\b(capta|aporte|aquisi|adquire|compra d|ipo|investe|investimento|receita|lucro|fus[aã]o|assume|contrata|novo (diretor|executivo|gerente|cto|ceo))"),
        ("dados_analytics", r"\b(dados|analytics|bi\b|power bi|data lake|warehouse|governan[cç]a de dados|anal[ií]tic)"),
        ("ferramentas_programacao", r"\b(desenvolvedor|programa[cç][aã]o|c[oó]digo|github|python|linux|open source|api\b|sdk|mcp\b|framework)"),
        ("regulacao_politicas", r"\b(lei\b|projeto de lei|\bpl\b|regula|anpd|cade|anatel|stf|tse|senado|c[aâ]mara|governo|minist[eé]rio|norma)"),
        ("seguranca_privacidade", r"\b(ataque|hacker|vazamento|vazad|golpe|vulnerabilidade|falha cr[ií]tica|malware|ransomware|spyware|ciberseguran|lgpd|privacidade)"),
        ("ia_produtos", r"\b(ia\b|intelig[eê]ncia artificial|chatgpt|openai|anthropic|claude|gemini|llm|modelo de ia|agente|agentic|ag[eê]ntic)"),
        ("pesquisa", r"\b(pesquisa(dores)?|estudo|cientistas|universidade|paper|laborat[oó]rio)"),
        ("hardware_infraestrutura", r"\b(chip|processador|gpu|nvidia|amd|intel\b|data ?center|nuvem|cloud|servidor|5g|fibra|sat[eé]lite|telecom|operadora)"),
        ("consumo_ofertas", r"\b(oferta|desconto|cupom|black friday|cyber monday|pre[cç]o|galaxy|iphone|smartphone|celular|fone|tv\b)"),
    )
)

LOW_VALUE_HINTS = frozenset({"consumo_ofertas", "outros"})
LOW_VALUE_SHARE = 0.3
UNKNOWN_HINT = "indefinida"


@dataclass(frozen=True, slots=True)
class StoredNews:
    """The fields of a stored article needed for sampling and export."""

    id: int
    source: str
    title: str
    url: str
    published_at: datetime | None
    excerpt: str | None
    story_id: int | None


@dataclass(frozen=True, slots=True)
class GoldRow:
    """One selected article with its split (dev or test)."""

    news: StoredNews
    split: str
    hint: str


def url_section(url: str) -> str | None:
    """First non-numeric path segment of a multi-segment URL path."""

    parts = [
        part
        for part in urlparse(url).path.split("/")
        if part and not part.isdigit()
    ]

    return parts[0] if len(parts) > 1 else None


def probable_category(news: StoredNews) -> str:
    """Cheap topic hint used only to diversify the sample."""

    section = url_section(news.url)

    if section in SECTION_HINTS:
        return SECTION_HINTS[section]

    text = f"{news.title} {news.excerpt or ''}"

    for category, pattern in KEYWORD_HINTS:
        if pattern.search(text):
            return category

    return UNKNOWN_HINT


def one_per_story(news_items: list[StoredNews]) -> list[StoredNews]:
    """Keep the first stored article of each story (no repeated stories)."""

    by_story: dict[int, StoredNews] = {}

    for news in sorted(news_items, key=lambda item: item.id):
        by_story.setdefault(news.story_id or news.id, news)

    return list(by_story.values())


def source_quotas(counts: dict[str, int], size: int) -> dict[str, int]:
    """Split the sample as evenly as possible across outlets."""

    quotas = {source: 0 for source in counts}
    remaining = min(size, sum(counts.values()))

    # Step 3: hand out one slot at a time to the outlet with the fewest
    # slots that still has unused articles.
    while remaining > 0:
        open_sources = [
            source for source in counts if quotas[source] < counts[source]
        ]
        source = min(open_sources, key=lambda item: (quotas[item], item))
        quotas[source] += 1
        remaining -= 1

    return quotas


def pick_from_source(
    news_items: list[StoredNews],
    quota: int,
    rng: random.Random,
) -> list[tuple[StoredNews, str]]:
    """Round-robin over topic hints, limiting deals and entertainment."""

    groups: dict[str, list[StoredNews]] = defaultdict(list)

    for news in news_items:
        groups[probable_category(news)].append(news)

    for items in groups.values():
        rng.shuffle(items)

    hints = sorted(groups)
    rng.shuffle(hints)
    low_value_cap = max(1, math.ceil(quota * LOW_VALUE_SHARE))
    low_value_taken = 0
    picked: list[tuple[StoredNews, str]] = []

    # Step 4: one article per hint per round, until the quota is filled.
    while len(picked) < quota and any(groups.values()):
        progress = False

        for hint in hints:
            if len(picked) >= quota or not groups[hint]:
                continue
            if hint in LOW_VALUE_HINTS and low_value_taken >= low_value_cap:
                continue

            picked.append((groups[hint].pop(), hint))
            low_value_taken += hint in LOW_VALUE_HINTS
            progress = True

        if not progress:
            # Only capped low-value articles are left: allow them so the
            # outlet still reaches its quota.
            low_value_cap = quota

    return picked


def select_gold_sample(
    news_items: list[StoredNews],
    *,
    size: int = 100,
    dev_size: int = 20,
    seed: int = 42,
) -> list[GoldRow]:
    """Stratified sample by outlet and topic hint, split into dev/test."""

    rng = random.Random(seed)
    unique = one_per_story(news_items)

    by_source: dict[str, list[StoredNews]] = defaultdict(list)

    for news in unique:
        by_source[news.source].append(news)

    quotas = source_quotas(
        {source: len(items) for source, items in by_source.items()},
        size,
    )

    picked: list[tuple[StoredNews, str]] = []

    for source in sorted(by_source):
        picked.extend(pick_from_source(by_source[source], quotas[source], rng))

    # Step 5: dev set = every k-th item after ordering by outlet and hint,
    # so dev and test both cover all outlets and topics.
    picked.sort(key=lambda item: (item[0].source, item[1], item[0].id))
    step = len(picked) / dev_size if dev_size else math.inf
    dev_positions = {
        int(index * step) for index in range(min(dev_size, len(picked)))
    }

    rows = [
        GoldRow(
            news=news,
            split="dev" if position in dev_positions else "teste",
            hint=hint,
        )
        for position, (news, hint) in enumerate(picked)
    ]

    # Step 6: random order inside each split, dev first.
    dev_rows = [row for row in rows if row.split == "dev"]
    test_rows = [row for row in rows if row.split == "teste"]
    rng.shuffle(dev_rows)
    rng.shuffle(test_rows)

    return dev_rows + test_rows
