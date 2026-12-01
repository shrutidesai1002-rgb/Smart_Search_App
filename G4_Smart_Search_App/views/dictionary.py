"""Streamlit screens for searching and browsing the read-only dictionary."""

from html import escape
from pathlib import Path
from typing import cast

import pandas as pd
import streamlit as st

from data_loader import DICTIONARY_COLUMNS, load_csv, prepare_for_search
from search_algorithms import is_sorted
from services.dictionary_service import prefix_suggestions, search_word
from ui.components import empty_state, info_callout, page_header


DICTIONARY_PATH = Path(__file__).resolve().parents[1] / "data" / "dictionary.csv"
STATE_FRAME_KEY = "dictionary_sorted_frame"
STATE_KEYS_KEY = "dictionary_search_keys"


@st.cache_data(ttl=30, show_spinner="Loading dictionary...")
def _load_dictionary(path: str) -> pd.DataFrame:
    """Load the dictionary CSV and reuse its parsed data briefly across reruns."""
    return load_csv(path, DICTIONARY_COLUMNS)


def _rebuild_dictionary_state(dataframe: pd.DataFrame) -> None:
    """Prepare sorted words and retain the frame and keys for this browser session."""
    sorted_frame, keys = prepare_for_search(dataframe, "word")
    st.session_state[STATE_FRAME_KEY] = sorted_frame
    st.session_state[STATE_KEYS_KEY] = keys


def _load_dictionary_state() -> tuple[pd.DataFrame, list[str]]:
    """Return this session's prepared dictionary, loading it the first time."""
    if STATE_FRAME_KEY not in st.session_state or STATE_KEYS_KEY not in st.session_state:
        source = _load_dictionary(str(DICTIONARY_PATH))
        _rebuild_dictionary_state(source)

    sorted_frame = cast(pd.DataFrame, st.session_state[STATE_FRAME_KEY])
    keys = cast(list[str], st.session_state[STATE_KEYS_KEY])
    if len(keys) != len(sorted_frame) or not is_sorted(keys):
        raise ValueError("Dictionary data is not sorted for binary search.")
    return sorted_frame, keys


def _show_dictionary_search(
    dataframe: pd.DataFrame, keys: list[str], query: str
) -> None:
    """Show a matching meaning, a not-found state, and comparison counts."""
    result = search_word(dataframe, keys, query)
    if result["status"] == "empty_query":
        empty_state("Enter a word to search the dictionary.", "Search query is empty")
        return

    info_callout(
        f"Binary search used {result['comparisons']} comparisons; linear search "
        f"would use {result['linear_comparisons']}."
    )
    matches = cast(list[dict[str, object]], result["matches"])
    if result["status"] == "found":
        for record in matches:
            safe_word = escape(str(record.get("word", "")))
            safe_meaning = escape(str(record.get("meaning", "")))
            st.markdown(
                f"""
                <div class="g4-card">
                    <h3>{safe_word}</h3>
                    <p>{safe_meaning}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        return

    empty_state(f"No dictionary entry was found for “{query.strip()}”.", "Word not found")
    suggestions = prefix_suggestions(keys, dataframe, query, limit=5)
    if suggestions:
        st.markdown("**Did you mean...?**")
        st.write(" · ".join(suggestions))


def _render_search_tab(dataframe: pd.DataFrame, keys: list[str]) -> None:
    """Render the dictionary search form and results."""
    with st.form("dictionary_search_form"):
        query = st.text_input("Word", placeholder="Search a word")
        submitted = st.form_submit_button(
            "Search", type="primary", icon=":material/search:"
        )
    if submitted:
        _show_dictionary_search(dataframe, keys, query)
    else:
        empty_state("Search for a word to see its meaning.", "Ready to search")


def _render_browse_tab(dataframe: pd.DataFrame) -> None:
    """Show all dictionary words in normalized alphabetical order."""
    visible_frame = dataframe.drop(columns=["search_key"], errors="ignore")
    st.dataframe(visible_frame, hide_index=True, use_container_width=True)


def render_dictionary_view() -> None:
    """Render search and browse tabs for the read-only dictionary."""
    page_header("Smart Dictionary", "Find a word or browse the list alphabetically.")
    if st.button("Refresh dictionary", icon=":material/refresh:", key="refresh_dictionary"):
        _load_dictionary.clear()
        st.session_state.pop(STATE_FRAME_KEY, None)
        st.session_state.pop(STATE_KEYS_KEY, None)
        st.rerun()

    try:
        dataframe, keys = _load_dictionary_state()
    except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
        info_callout(
            f"Dictionary data is unavailable ({error}). Run `python generate_data.py` "
            "from the project root to create the CSV file.",
            tone="error",
        )
        return

    if not is_sorted(keys):
        info_callout("Dictionary data is not sorted. Refresh before searching.", tone="error")
        return

    info_callout("The dictionary is read-only in this version.")
    search_tab, browse_tab = st.tabs(["Search", "Browse words A-Z"])
    with search_tab:
        _render_search_tab(dataframe, keys)
    with browse_tab:
        _render_browse_tab(dataframe)