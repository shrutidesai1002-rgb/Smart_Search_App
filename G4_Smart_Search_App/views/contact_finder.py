"""Streamlit screens for searching and managing the contact CSV."""

from html import escape
from pathlib import Path
from typing import cast

import pandas as pd
import streamlit as st

from data_loader import CONTACT_COLUMNS, load_csv, prepare_for_search, save_csv
from search_algorithms import is_sorted
from services.contact_service import (
    add_contact,
    delete_contact,
    edit_contact,
    prefix_suggestions,
    search_contacts,
)
from ui.components import empty_state, info_callout, page_header


CONTACTS_PATH = Path(__file__).resolve().parents[1] / "data" / "contacts.csv"
STATE_FRAME_KEY = "contact_finder_sorted_frame"
STATE_KEYS_KEY = "contact_finder_search_keys"


@st.cache_data(ttl=30, show_spinner="Loading contacts...")
def _load_contacts(path: str) -> pd.DataFrame:
    """Load contacts from disk and reuse the parsed CSV briefly across reruns."""
    return load_csv(path, CONTACT_COLUMNS)


def _rebuild_contact_state(dataframe: pd.DataFrame) -> None:
    """Prepare sorted contact data and save the frame and keys in session state."""
    sorted_frame, keys = prepare_for_search(dataframe, "name")
    st.session_state[STATE_FRAME_KEY] = sorted_frame
    st.session_state[STATE_KEYS_KEY] = keys


def _load_contact_state() -> tuple[pd.DataFrame, list[str]]:
    """Return this browser session's prepared contacts, loading them if needed."""
    if STATE_FRAME_KEY not in st.session_state or STATE_KEYS_KEY not in st.session_state:
        source = _load_contacts(str(CONTACTS_PATH))
        _rebuild_contact_state(source)

    sorted_frame = cast(pd.DataFrame, st.session_state[STATE_FRAME_KEY])
    keys = cast(list[str], st.session_state[STATE_KEYS_KEY])
    if len(keys) != len(sorted_frame) or not is_sorted(keys):
        raise ValueError("Contact data is not sorted for binary search.")
    return sorted_frame, keys


def _show_contact_card(record: dict[str, object]) -> None:
    """Render one contact card while escaping all CSV-provided text."""
    safe_name = escape(str(record.get("name", "")))
    safe_phone = escape(str(record.get("phone", "")))
    safe_email = escape(str(record.get("email", "")))
    safe_id = escape(str(record.get("id", "")))
    st.markdown(
        f"""
        <div class="g4-card">
            <h3>{safe_name}</h3>
            <p>Phone: {safe_phone}</p>
            <p>Email: {safe_email}</p>
            <p>Contact ID: {safe_id}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _show_search_results(
    dataframe: pd.DataFrame, keys: list[str], query: str
) -> None:
    """Display search outcomes, duplicate notices, suggestions, and counts."""
    result = search_contacts(dataframe, keys, query)
    if result["status"] == "empty_query":
        empty_state("Enter a name to search the contact list.", "Search query is empty")
        return

    binary_comparisons = int(result["comparisons"])
    linear_comparisons = int(result["linear_comparisons"])
    scan_comparisons = int(result["match_scan_comparisons"])
    info_callout(
        f"Binary lookup used {binary_comparisons} comparisons; linear search would "
        f"use {linear_comparisons}. Collecting duplicate rows used "
        f"{scan_comparisons} additional checks."
    )

    matches = cast(list[dict[str, object]], result["matches"])
    if result["status"] == "found":
        if len(matches) > 1:
            st.info(f"{len(matches)} contacts share this name.")
        result_columns = st.columns(min(len(matches), 2))
        for index, record in enumerate(matches):
            with result_columns[index % len(result_columns)]:
                _show_contact_card(record)
        return

    empty_state(f"No contact named “{query.strip()}” was found.", "No matching contact")
    suggestions = prefix_suggestions(keys, dataframe, query, limit=5)
    if suggestions:
        st.markdown("**Did you mean...?**")
        st.write(" · ".join(suggestions))


def _render_search_tab(dataframe: pd.DataFrame, keys: list[str]) -> None:
    """Render the contact search form and its data-backed results."""
    with st.form("contact_search_form"):
        query = st.text_input("Contact name", placeholder="Search by name")
        submitted = st.form_submit_button(
            "Search", type="primary", icon=":material/search:"
        )
    if submitted:
        _show_search_results(dataframe, keys, query)
    else:
        empty_state("Search names case-insensitively, including duplicate contacts.", "Ready to search")


def _render_browse_tab(dataframe: pd.DataFrame) -> None:
    """Show all contacts in sorted order with a downloadable CSV copy."""
    visible_frame = dataframe.drop(columns=["search_key"], errors="ignore")
    st.dataframe(visible_frame, hide_index=True, use_container_width=True)
    st.download_button(
        "Download contacts CSV",
        data=visible_frame.to_csv(index=False).encode("utf-8"),
        file_name="contacts.csv",
        mime="text/csv",
        icon=":material/download:",
    )


def _save_contact_changes(new_dataframe: pd.DataFrame, message: str) -> None:
    """Persist validated changes, clear stale caches, and refresh session state."""
    try:
        save_csv(new_dataframe, CONTACTS_PATH)
    except OSError as error:
        st.error(f"Could not save contacts: {error}")
        return

    # Disk writes do not invalidate cached reads automatically, so clear them now.
    st.cache_data.clear()
    _rebuild_contact_state(new_dataframe)
    st.success(message)


def _show_validation_errors(errors: list[str]) -> None:
    """Display each service validation message in plain language."""
    for error in errors:
        st.error(error)


def _render_add_form(dataframe: pd.DataFrame) -> None:
    """Collect a new contact and save only if service validation succeeds."""
    with st.form("add_contact_form", clear_on_submit=True):
        name = st.text_input("Name", key="new_contact_name")
        phone = st.text_input("Phone", key="new_contact_phone")
        email = st.text_input("Email", key="new_contact_email")
        submitted = st.form_submit_button("Add contact", type="primary")

    if submitted:
        updated, errors = add_contact(dataframe, name, phone, email)
        if errors:
            _show_validation_errors(errors)
        else:
            _save_contact_changes(updated, "Contact added and saved.")


def _contact_options(dataframe: pd.DataFrame) -> tuple[list[str], dict[str, dict[str, object]]]:
    """Build ID choices and display labels without relying on a name search."""
    records = dataframe.drop(columns=["search_key"], errors="ignore").to_dict(
        orient="records"
    )
    record_by_id = {str(record["id"]): record for record in records}
    options = list(record_by_id)
    return options, record_by_id


def _render_edit_form(dataframe: pd.DataFrame) -> None:
    """Let the user choose a contact by ID and submit validated field updates."""
    options, record_by_id = _contact_options(dataframe)
    if not options:
        empty_state("Add a contact before trying to edit one.", "No contacts to edit")
        return

    with st.form("edit_contact_form"):
        selected_id = st.selectbox(
            "Choose a contact by name and ID",
            options,
            format_func=lambda contact_id: (
                f"{record_by_id[contact_id]['name']} (ID {contact_id})"
            ),
        )
        selected = record_by_id[selected_id]
        name = st.text_input("Name", value=str(selected["name"]), key="edit_contact_name")
        phone = st.text_input("Phone", value=str(selected["phone"]), key="edit_contact_phone")
        email = st.text_input("Email", value=str(selected["email"]), key="edit_contact_email")
        submitted = st.form_submit_button("Save changes", type="primary")

    if submitted:
        updated, errors = edit_contact(dataframe, selected_id, name, phone, email)
        if errors:
            _show_validation_errors(errors)
        else:
            _save_contact_changes(updated, "Contact updated and saved.")


def _render_delete_form(dataframe: pd.DataFrame) -> None:
    """Require an explicit confirmation before deleting a selected contact."""
    options, record_by_id = _contact_options(dataframe)
    if not options:
        empty_state("There are no contacts to delete.", "No contacts available")
        return

    with st.form("delete_contact_form"):
        selected_id = st.selectbox(
            "Choose a contact by name and ID",
            options,
            format_func=lambda contact_id: (
                f"{record_by_id[contact_id]['name']} (ID {contact_id})"
            ),
            key="delete_contact_id",
        )
        confirm = st.checkbox("I confirm that this contact should be deleted.")
        submitted = st.form_submit_button("Delete contact", type="primary")

    if submitted:
        if not confirm:
            st.warning("Check the confirmation box before deleting this contact.")
            return
        updated, errors = delete_contact(dataframe, selected_id)
        if errors:
            _show_validation_errors(errors)
        else:
            _save_contact_changes(updated, "Contact deleted and saved.")


def _render_manage_tab(dataframe: pd.DataFrame) -> None:
    """Group the add, edit, and confirmed-delete forms under one management tab."""
    add_tab, edit_tab, delete_tab = st.tabs(["Add", "Edit", "Delete"])
    with add_tab:
        _render_add_form(dataframe)
    with edit_tab:
        _render_edit_form(dataframe)
    with delete_tab:
        _render_delete_form(dataframe)


def render_contact_finder_view() -> None:
    """Render search, browse, and contact-management tabs."""
    page_header("Smart Contact Finder", "Search and manage the fictional contact list.")
    if st.button("Refresh contacts", icon=":material/refresh:", key="refresh_contacts"):
        _load_contacts.clear()
        st.session_state.pop(STATE_FRAME_KEY, None)
        st.session_state.pop(STATE_KEYS_KEY, None)
        st.rerun()

    try:
        dataframe, keys = _load_contact_state()
    except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
        info_callout(
            f"Contact data is unavailable ({error}). Run `python generate_data.py` "
            "from the project root to create the CSV file.",
            tone="error",
        )
        return

    if not is_sorted(keys):
        info_callout("Contact data is not sorted. Refresh contacts before searching.", tone="error")
        return

    search_tab, browse_tab, manage_tab = st.tabs(
        ["Search", "Browse All", "Add / Edit / Delete"]
    )
    with search_tab:
        _render_search_tab(dataframe, keys)
    with browse_tab:
        _render_browse_tab(dataframe)
    with manage_tab:
        _render_manage_tab(dataframe)