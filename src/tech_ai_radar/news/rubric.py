"""Closed category list and relevance scale from docs/rubrica_noticias.md."""

from __future__ import annotations

# Step 1: categories in tie-break priority order (rubric v1.0).
CATEGORIES: tuple[str, ...] = (
    "negocios_mercado",
    "dados_analytics",
    "ferramentas_programacao",
    "regulacao_politicas",
    "seguranca_privacidade",
    "ia_produtos",
    "pesquisa",
    "hardware_infraestrutura",
    "consumo_ofertas",
    "outros",
)

RELEVANCE_SCORES: tuple[int, ...] = (1, 2, 3, 4, 5)

# Relevance 4 or 5 is a highlight ("destaque").
HIGHLIGHT_MIN_SCORE = 4

RUBRIC_VERSION = "v1.0"
