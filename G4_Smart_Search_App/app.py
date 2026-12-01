"""Entry point for the G4 SearchLab Streamlit application."""

import streamlit as st

from ui.theme import apply_theme
from views.dashboard import render_dashboard
from views.placeholders import (
    render_algorithm_explorer,
    render_benchmark_studio,
    render_complexity_lab,
    render_contact_finder,
    render_data_manager,
    render_dictionary,
)

st.set_page_config(page_title="G4 SearchLab", page_icon="🔎", layout="wide")
apply_theme()

with st.sidebar:
    st.markdown(
        '<div class="g4-brand"><span class="g4-brand-mark">G4</span>SEARCHLAB</div>',
        unsafe_allow_html=True,
    )

pages = {
    "Workspace": [
        st.Page(render_dashboard, title="Dashboard", icon=":material/dashboard:", default=True),
        st.Page(render_contact_finder, title="Contact Finder", icon=":material/contacts:"),
        st.Page(render_dictionary, title="Smart Dictionary", icon=":material/menu_book:"),
    ],
    "Explore": [
        st.Page(render_algorithm_explorer, title="Algorithm Explorer", icon=":material/account_tree:"),
        st.Page(render_benchmark_studio, title="Benchmark Studio", icon=":material/query_stats:"),
        st.Page(render_complexity_lab, title="Complexity Lab", icon=":material/functions:"),
        st.Page(render_data_manager, title="Data Manager", icon=":material/database:"),
    ],
}
selected_page = st.navigation(pages)

with st.sidebar:
    st.markdown(
        '<div class="g4-sidebar-footer">Group G4<br>Binary Search + Master Method</div>',
        unsafe_allow_html=True,
    )

selected_page.run()