"""Main tab: IT and AI news from the last 7 days."""

from __future__ import annotations

from datetime import datetime, timezone

import streamlit as st

from tech_ai_radar.database.news_dashboard_repository import (
    NewsDashboardRepository,
)
from tech_ai_radar.database.session import SessionFactory, initialize_database
from tech_ai_radar.news.collection import NewsCollectionRunner
from tech_ai_radar.news.feed_view import (
    PERIOD_DAYS,
    NewsStory,
    filter_stories,
    format_last_update,
    format_time,
    group_by_day,
)
from tech_ai_radar.news.sources import DEFAULT_FEED_SOURCES

PAGE_SIZE = 60
SOURCE_NAMES = {source.code: source.name for source in DEFAULT_FEED_SOURCES}


def refresh_news() -> None:
    """Button callback: collect every feed now (on demand)."""

    with st.spinner("Coletando notícias dos 8 veículos…"):
        result = NewsCollectionRunner().run()

    failed = [item.source for item in result.sources if item.status == "failed"]
    message = f"{result.total_inserted} notícias novas."

    if failed:
        message += " Sem resposta: " + ", ".join(
            SOURCE_NAMES.get(code, code) for code in failed
        ) + "."

    st.session_state["news_refresh_message"] = message
    st.session_state["news_page_size"] = PAGE_SIZE


def save_rating(article_id: int, widget_key: str) -> None:
    """Star widget callback: 0-4 index from Streamlit becomes 1-5."""

    value = st.session_state.get(widget_key)

    with SessionFactory() as session:
        NewsDashboardRepository(session).save_rating(
            article_id,
            None if value is None else value + 1,
        )


def render_header(last_update: str) -> None:
    """Title, last collection time and the refresh button."""

    title_column, action_column = st.columns([3, 2], vertical_alignment="center")

    with title_column:
        st.title("Tech AI Radar", anchor=False)
        st.caption(
            "Notícias de TI, IA e dados de 8 veículos brasileiros · "
            "últimos 7 dias"
        )

    with action_column:
        with st.container(horizontal=True, horizontal_alignment="right",
                          vertical_alignment="center"):
            st.caption(f"Atualizado {last_update}")
            st.button(
                "Atualizar notícias",
                type="primary",
                icon=":material/refresh:",
                on_click=refresh_news,
                help="Lê agora os feeds dos 8 veículos e guarda as novidades.",
            )

    message = st.session_state.pop("news_refresh_message", None)

    if message:
        st.toast(message, icon=":material/check_circle:")


def render_story(story: NewsStory) -> None:
    """One line of the feed; opens to show the excerpt, link and stars."""

    extra = f" +{len(story.also_in)}" if story.also_in else ""
    label = (
        f"{format_time(story.published_at)} · **{story.title}** "
        f"· {story.source_name}{extra}"
    )

    with st.expander(label):
        if story.summary:
            st.write(story.summary)
        elif story.excerpt:
            st.caption("Trecho do RSS")
            st.write(story.excerpt)

        if story.also_in:
            st.caption(
                "Também em: " + " · ".join(
                    f"[{link.name}]({link.url})" for link in story.also_in
                )
            )

        with st.container(horizontal=True, vertical_alignment="center"):
            st.link_button(
                f"Ler no {story.source_name}",
                story.url,
                icon=":material/open_in_new:",
            )
            st.caption("Sua nota:")
            widget_key = f"rating_{story.article_id}"
            st.feedback(
                "stars",
                key=widget_key,
                default=None if story.rating is None else story.rating - 1,
                on_change=save_rating,
                args=(story.article_id, widget_key),
            )


def render_news_tab() -> None:
    """Filters, (future) highlights and the day-by-day feed."""

    now = datetime.now(timezone.utc)
    initialize_database()

    with SessionFactory() as session:
        repository = NewsDashboardRepository(session)
        stories = repository.list_recent_stories(now)

    # Step 1: one horizontal filter bar (no sidebar).
    with st.container(horizontal=True, vertical_alignment="bottom"):
        period = st.segmented_control(
            "Período",
            options=list(PERIOD_DAYS),
            default="7 dias",
            required=True,
            label_visibility="collapsed",
        )
        with st.popover("Veículos", icon=":material/filter_list:"):
            selected_sources = st.multiselect(
                "Veículos",
                options=[source.code for source in DEFAULT_FEED_SOURCES],
                default=[source.code for source in DEFAULT_FEED_SOURCES],
                format_func=lambda code: SOURCE_NAMES.get(code, code),
                label_visibility="collapsed",
            )
        search = st.text_input(
            "Buscar",
            placeholder="Buscar por palavra, empresa ou tema",
            label_visibility="collapsed",
            width=360,
        )

    visible = filter_stories(
        stories,
        now=now,
        period=period or "7 dias",
        sources=selected_sources,
        search=search,
    )

    st.info(
        "Categorias, notas de relevância e destaques aparecem quando o "
        "classificador por IA estiver ativo (Fase 4). Por enquanto, o radar "
        "mostra o trecho do RSS de cada notícia.",
        icon=":material/info:",
    )

    # Step 2: the feed, grouped by day, newest first.
    outlets = len({source for story in visible for source in story.sources})
    st.subheader("Todas as notícias", anchor=False)
    st.caption(f"{len(visible)} notícias · {outlets} veículos")

    if not visible:
        st.write(
            "Nenhuma notícia neste filtro. Se o radar está vazio, clique em "
            "**Atualizar notícias**."
        )
        return

    page_size = st.session_state.setdefault("news_page_size", PAGE_SIZE)

    for label, day_stories in group_by_day(visible[:page_size], now):
        st.markdown(f"**{label}**")
        for story in day_stories:
            render_story(story)

    if len(visible) > page_size:
        if st.button(f"Mostrar mais ({len(visible) - page_size} restantes)"):
            st.session_state["news_page_size"] = page_size + PAGE_SIZE
            st.rerun()

    st.caption(
        "Mostra só os últimos 7 dias. O radar guarda apenas título, trecho "
        "do RSS e link; a matéria fica no site do veículo."
    )


def last_update_text() -> str:
    """Text for the header: when the last collection finished."""

    initialize_database()

    with SessionFactory() as session:
        run = NewsDashboardRepository(session).last_run()

    return format_last_update(
        run.finished_at if run else None,
        datetime.now(timezone.utc),
    )
