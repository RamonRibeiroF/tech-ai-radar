"""Secondary tab: rule-based regulatory radar (unchanged logic, in Portuguese)."""

from __future__ import annotations

from datetime import date, datetime

import streamlit as st

from tech_ai_radar.database.dashboard_repository import (
    DashboardArticle,
    DashboardPipelineRun,
    DashboardRepository,
    DashboardSourceRun,
)
from tech_ai_radar.database.session import SessionFactory, initialize_database

LEVEL_LABELS = {
    "high": "Alta",
    "medium": "Média",
    "low": "Baixa",
    "not_analyzed": "Não analisada",
}
IMPACT_LABELS = {
    "baixo": "Baixo",
    "moderado": "Moderado",
    "alto": "Alto",
    "muito_alto": "Muito alto",
    "critico": "Crítico",
    "not_analyzed": "Não analisado",
}
STATUS_LABELS = {
    "success": "Sucesso",
    "partial": "Parcial",
    "failed": "Falha",
    "running": "Em execução",
}


@st.cache_data(ttl=60)
def load_dashboard_data() -> tuple[
    list[DashboardArticle],
    DashboardPipelineRun | None,
    list[DashboardSourceRun],
]:
    """Load publications, analyses and pipeline monitoring data."""

    initialize_database()

    with SessionFactory() as session:
        repository = DashboardRepository(session)
        return (
            repository.list_articles(),
            repository.get_latest_pipeline_run(),
            repository.list_latest_source_runs(),
        )


def format_datetime(value: datetime | None) -> str:
    """dd/mm/aaaa hh:mm, or a dash when missing."""

    return value.strftime("%d/%m/%Y %H:%M") if value else "—"


def filter_articles(
    articles: list[DashboardArticle],
    selected_sources: list[str],
    selected_levels: list[str],
    minimum_score: int,
    minimum_impact: int,
    data_inicial: date,
    data_final: date,
    relevant_only: bool,
    search_query: str,
) -> list[DashboardArticle]:
    """Filter publications using the tab's controls."""

    normalized_query = search_query.strip().lower()
    filtered_articles = []

    for article in articles:
        searchable_content = " ".join(
            (
                article.title,
                article.summary or "",
                " ".join(article.matched_keywords),
            )
        ).lower()

        if article.source not in selected_sources:
            continue
        if article.level not in selected_levels:
            continue
        if (article.score or 0) < minimum_score:
            continue
        if (article.impact_score or 0) < minimum_impact:
            continue
        # Only publications inside the chosen period.
        if article.published_at is None:
            continue
        if not data_inicial <= article.published_at.date() <= data_final:
            continue
        if relevant_only and not article.is_relevant:
            continue
        if normalized_query and normalized_query not in searchable_content:
            continue

        filtered_articles.append(article)

    # Relevance first, impact as tie-break.
    return sorted(
        filtered_articles,
        key=lambda article: (
            article.score or 0,
            article.impact_score or 0,
            article.id,
        ),
        reverse=True,
    )


def render_pipeline_monitoring(
    pipeline_run: DashboardPipelineRun | None,
    source_runs: list[DashboardSourceRun],
) -> None:
    """Last daily collection and the health of each source."""

    if pipeline_run is None:
        st.info("Nenhuma coleta automática registrada ainda.")
        return

    successful_sources = sum(run.status == "success" for run in source_runs)

    with st.container(horizontal=True):
        st.metric("Última coleta", f"#{pipeline_run.id}", border=True)
        st.metric(
            "Situação",
            STATUS_LABELS.get(pipeline_run.status, pipeline_run.status),
            border=True,
        )
        st.metric(
            "Fontes funcionando",
            f"{successful_sources}/{len(source_runs)}",
            border=True,
        )
        st.metric("Erros", pipeline_run.error_count, border=True)

    st.caption(f"Concluída em {format_datetime(pipeline_run.finished_at)}")

    with st.expander("Detalhes por fonte"):
        st.dataframe(
            [
                {
                    "Fonte": run.source,
                    "Situação": STATUS_LABELS.get(run.status, run.status),
                    "Concluída em": format_datetime(run.finished_at),
                    "Duração (s)": round(run.duration_seconds, 2),
                    "Coletadas": run.collected_count,
                    "Novas": run.inserted_count,
                    "Duplicadas": run.skipped_count,
                }
                for run in source_runs
            ],
            hide_index=True,
            width="stretch",
        )

        for run in source_runs:
            if run.status == "failed":
                st.error(f"{run.source}: {run.error_message or 'erro desconhecido'}")


def render_article(article: DashboardArticle, position: int) -> None:
    """One ranked regulatory publication."""

    with st.container(border=True):
        st.subheader(f"{position}. {article.title}", anchor=False)
        st.caption(
            f"{article.source} · publicada em "
            f"{format_datetime(article.published_at)}"
        )

        with st.container(horizontal=True):
            st.metric(
                "Relevância",
                article.score if article.score is not None else "—",
            )
            st.metric("Nível", LEVEL_LABELS.get(article.level, article.level))
            if article.local_rating is not None:
                st.metric(
                    "Estrelas",
                    "★" * article.local_rating + "☆" * (5 - article.local_rating),
                )
            if article.impact_score is not None:
                st.metric(
                    "Impacto regulatório",
                    f"{article.impact_score}/100 · "
                    f"{IMPACT_LABELS.get(article.impact_level, article.impact_level)}",
                )

        if article.summary:
            st.write(article.summary)

        with st.expander("Por que esta classificação"):
            st.caption(
                "Palavras-chave encontradas: "
                + (", ".join(article.matched_keywords) or "nenhuma")
            )
            if article.local_justification:
                st.write(f"**Relevância:** {article.local_justification}")
            if article.impact_justification:
                st.write(f"**Impacto:** {article.impact_justification}")

        st.link_button(
            "Abrir publicação original",
            article.url,
            icon=":material/open_in_new:",
        )


def render_regulation_tab() -> None:
    """Regulatory publications with their rule-based scores."""

    articles, pipeline_run, source_runs = load_dashboard_data()

    st.caption(
        "Publicações oficiais de 10 reguladores sobre IA, dados e finanças, "
        "coletadas uma vez por dia e classificadas por regras."
    )
    render_pipeline_monitoring(pipeline_run, source_runs)

    if not articles:
        st.warning(
            "Nenhuma publicação armazenada. Rode o pipeline antes de abrir "
            "esta aba."
        )
        return

    publication_dates = [
        article.published_at.date()
        for article in articles
        if article.published_at is not None
    ]
    first_date, last_date = min(publication_dates), max(publication_dates)
    available_sources = sorted({article.source for article in articles})

    with st.expander("Filtros", icon=":material/filter_list:"):
        first_row = st.columns(2)
        selected_sources = first_row[0].multiselect(
            "Fontes", options=available_sources, default=available_sources
        )
        selected_levels = first_row[1].multiselect(
            "Níveis de relevância",
            options=list(LEVEL_LABELS),
            default=list(LEVEL_LABELS),
            format_func=lambda level: LEVEL_LABELS[level],
        )
        second_row = st.columns(3)
        minimum_score = second_row[0].slider("Relevância mínima", 0, 100, 0)
        minimum_impact = second_row[1].slider("Impacto mínimo", 0, 100, 0)
        date_range = second_row[2].date_input(
            "Período de publicação",
            value=(first_date, last_date),
            min_value=first_date,
            max_value=last_date,
            format="DD/MM/YYYY",
        )
        third_row = st.columns([3, 1], vertical_alignment="bottom")
        search_query = third_row[0].text_input(
            "Buscar", placeholder="Título, resumo ou palavra-chave"
        )
        relevant_only = third_row[1].checkbox("Só relevantes")

    # While the user picks a range, use the same date on both ends.
    if isinstance(date_range, (tuple, list)):
        start_date = date_range[0]
        end_date = date_range[1] if len(date_range) > 1 else date_range[0]
    else:
        start_date = end_date = date_range

    filtered = filter_articles(
        articles=articles,
        selected_sources=selected_sources,
        selected_levels=selected_levels,
        minimum_score=minimum_score,
        minimum_impact=minimum_impact,
        data_inicial=start_date,
        data_final=end_date,
        relevant_only=relevant_only,
        search_query=search_query,
    )

    st.subheader("Publicações ordenadas por relevância", anchor=False)
    st.caption(f"{len(filtered)} de {len(articles)} publicações")

    if not filtered:
        st.info("Nenhuma publicação corresponde aos filtros.")
        return

    for position, article in enumerate(filtered, start=1):
        render_article(article, position)
