"""Dashboard and pure quick-search helper for G4 SearchLab."""

from pathlib import Path
from typing import TypedDict

import pandas as pd
import streamlit as st

from data_loader import (
    CONTACT_COLUMNS,
    DICTIONARY_COLUMNS,
    load_csv,
    prepare_for_search,
    validate_contacts,
    validate_dictionary,
)
from search_algorithms import binary_search_all, normalize_key
from ui.components import empty_state, info_callout, metric_card, page_header


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
CONTACTS_PATH = DATA_DIR / "contacts.csv"
DICTIONARY_PATH = DATA_DIR / "dictionary.csv"


class SearchGroup(TypedDict):
    """One dataset's matching rows and binary-search comparison count."""

    records: list[dict[str, object]]
    comparisons: int


class QuickSearchResult(TypedDict):
    """Quick Search results for both CSV datasets."""

    query: str
    contacts: SearchGroup
    dictionary: SearchGroup


@st.cache_data(ttl=30, show_spinner="Loading CSV datasets...")
def _load_dashboard_data(
    contacts_path: str, dictionary_path: str
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load both CSV files and reuse their parsed data for a short time."""
    contacts = load_csv(contacts_path, CONTACT_COLUMNS)
    dictionary = load_csv(dictionary_path, DICTIONARY_COLUMNS)
    return contacts, dictionary


def _search_dataset(
    dataframe: pd.DataFrame, column: str, query: str
) -> SearchGroup:
    """Find all normalized matches in one dataset using manual binary search."""
    prepared, keys = prepare_for_search(dataframe, column)
    indices, comparisons = binary_search_all(keys, query)
    visible_columns = [name for name in prepared.columns if name != "search_key"]
    records = prepared.iloc[indices][visible_columns].to_dict(orient="records")
    return {"records": records, "comparisons": comparisons}


def quick_search(
    contacts: pd.DataFrame,
    dictionary: pd.DataFrame,
    query: str,
) -> QuickSearchResult:
    """Search contacts and dictionary entries, returning data for the UI.

    This function does not render Streamlit elements, so its search behavior
    can be tested independently. The manual binary search finds all duplicates.
    """
    normalized_query = normalize_key(query)
    if not normalized_query:
        empty_group: SearchGroup = {"records": [], "comparisons": 0}
        return {
            "query": "",
            "contacts": empty_group,
            "dictionary": {"records": [], "comparisons": 0},
        }

    return {
        "query": normalized_query,
        "contacts": _search_dataset(contacts, "name", normalized_query),
        "dictionary": _search_dataset(dictionary, "word", normalized_query),
    }


def _show_validation_warnings(
    dataset_label: str, report: dict[str, object]
) -> None:
    """Display any non-fatal dataset validation issues as escaped callouts."""
    if report["valid"]:
        return

    issues = report["issues"]
    if isinstance(issues, list):
        for issue in issues:
            info_callout(f"{dataset_label}: {issue}", tone="warning")


def _render_hero() -> None:
    """Show the static dashboard hero banner."""
    st.markdown(
        """
        <section class="g4-hero dash-hero">
            <h1>SearchLab</h1>
            <p>Binary Search + Master Method | Smart Contact/Dictionary Search App</p>
        </section>
        """,
        unsafe_allow_html=True,
    )


def _render_metrics(contacts: pd.DataFrame, dictionary: pd.DataFrame) -> None:
    """Show live dataset counts beside the project's complexity facts."""
    metric_columns = st.columns(4)
    metrics: tuple[tuple[str, object, str], ...] = (
        ("Total contacts", len(contacts), "Loaded from contacts.csv"),
        ("Dictionary words", len(dictionary), "Loaded from dictionary.csv"),
        ("Binary Search", "Θ(log n)", "Average and worst-case time"),
        ("Auxiliary space", "O(1)", "Iterative implementation"),
    )
    for column, (label, value, caption) in zip(metric_columns, metrics):
        with column:
            with st.container(key=f"dash-metric-{label.lower().replace(' ', '-')}"):
                metric_card(label, value, caption)


def _render_quick_search(
    contacts: pd.DataFrame, dictionary: pd.DataFrame
) -> None:
    """Render a form that searches both datasets after the user submits it."""
    st.markdown('<div class="g4-section-title dash-section-title">Quick Search</div>', unsafe_allow_html=True)
    with st.container(key="dash-quick-panel"):
        with st.form("dashboard_quick_search", clear_on_submit=False):
            query = st.text_input("Name or word", placeholder="Search both datasets")
            submitted = st.form_submit_button(
                "Search", type="primary", icon=":material/search:"
            )

    if not submitted:
        empty_state("Search contacts and dictionary entries from one place.", "Ready to search")
        return

    result = quick_search(contacts, dictionary, query)
    if not result["query"]:
        empty_state("Enter a name or word before searching.", "Search query is empty")
        return

    # st.text renders the user query as text; CSV values stay in native data tables.
    st.text(f"Search results for: {query.strip()}")
    result_columns = st.columns(2)
    result_sections = (
        (result_columns[0], "Contacts", result["contacts"], "No matching contacts."),
        (
            result_columns[1],
            "Dictionary",
            result["dictionary"],
            "No matching words.",
        ),
    )

    for column, title, group, empty_message in result_sections:
        with column:
            st.markdown(f"#### {title}")
            records = group["records"]
            if records:
                st.caption(
                    f"{len(records)} match(es) | {group['comparisons']} comparisons"
                )
                st.dataframe(pd.DataFrame(records), hide_index=True, use_container_width=True)
            else:
                st.caption(f"0 matches | {group['comparisons']} comparisons")
                empty_state(empty_message, "No result")


def _render_algorithm_overview() -> None:
    """Compare binary and linear search complexity in concise cards."""
    st.markdown(
        '<div class="g4-section-title dash-section-title">Algorithm Overview</div>',
        unsafe_allow_html=True,
    )
    binary_column, linear_column = st.columns(2)
    with binary_column:
        st.markdown(
            """
            <div class="g4-card dash-algorithm-card dash-binary-card">
                <h3>Binary Search</h3>
                <p>Best: <span class="g4-complexity">O(1)</span></p>
                <p>Average: <span class="g4-complexity">O(log n)</span></p>
                <p>Worst: <span class="g4-complexity">O(log n)</span></p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with linear_column:
        st.markdown(
            """
            <div class="g4-card dash-algorithm-card dash-linear-card">
                <h3>Linear Search</h3>
                <p>Best: <span class="g4-complexity">O(1)</span></p>
                <p>Average: <span class="g4-complexity">O(n)</span></p>
                <p>Worst: <span class="g4-complexity">O(n)</span></p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_project_information() -> None:
    """Show the group's project topic and all seven planned modules."""
    st.markdown(
        '<div class="g4-section-title dash-section-title">Project Information</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div class="g4-card dash-project-card">
            <h3>Binary Search + Master Method</h3>
            <p>Smart Contact/Dictionary Search App</p>
            <p class="dash-module-list"><span class="dash-module-chip">Dashboard</span>
               <span class="dash-module-chip">Contact Finder</span>
               <span class="dash-module-chip">Dictionary</span>
               <span class="dash-module-chip">Algorithm Explorer</span>
               <span class="dash-module-chip">Benchmark Studio</span>
               <span class="dash-module-chip">Complexity Lab</span>
               <span class="dash-module-chip">Data Manager</span></p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_dashboard() -> None:
    """Render the real-data dashboard and its quick-search workflow."""
    _render_hero()
    page_header("Dashboard", "Search real CSV data and explore algorithm behavior.")

    if st.button("Refresh data", icon=":material/refresh:", key="refresh_dashboard_data"):
        _load_dashboard_data.clear()
        st.rerun()

    try:
        contacts, dictionary = _load_dashboard_data(
            str(CONTACTS_PATH), str(DICTIONARY_PATH)
        )
    except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
        info_callout(
            f"Could not load dashboard data ({error}). Run `python generate_data.py` "
            "from the project root to create the required CSV files.",
            tone="error",
        )
        return

    _show_validation_warnings("Contacts", validate_contacts(contacts))
    _show_validation_warnings("Dictionary", validate_dictionary(dictionary))
    _render_metrics(contacts, dictionary)
    _render_quick_search(contacts, dictionary)

    st.markdown(
        '<div class="g4-section-title dash-section-title">Performance Summary</div>',
        unsafe_allow_html=True,
    )
    with st.container(key="dash-performance-card"):
        info_callout("Run Benchmark Studio to see results.")

    _render_algorithm_overview()
    _render_project_information()
