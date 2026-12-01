"""Tech AI Radar dashboard (Streamlit, local, in Portuguese).

Run from the project root:
    python -m streamlit run dashboard/app.py
"""

from __future__ import annotations

import streamlit as st

from tech_ai_radar.dashboard.news_tab import last_update_text, render_header, render_news_tab
from tech_ai_radar.dashboard.regulation_tab import (  # noqa: F401  (tests import it)
    filter_articles,
    render_regulation_tab,
)


def main() -> None:
    st.set_page_config(
        page_title="Tech AI Radar",
        page_icon=":material/radar:",
        layout="wide",
    )

    render_header(last_update_text())

    news_tab, regulation_tab = st.tabs(["Notícias de TI e IA", "Regulação"])

    with news_tab:
        render_news_tab()

    with regulation_tab:
        render_regulation_tab()


if __name__ == "__main__":
    main()
