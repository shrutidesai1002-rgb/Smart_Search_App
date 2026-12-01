"""Streamlit presentation for loading, validating, and preparing CSV datasets."""

from typing import cast

import pandas as pd
import streamlit as st

from services.data_manager_service import (
    analyze_dataset,
    clean_dataset,
    dataset_to_csv_bytes,
    load_bundled_dataset,
    load_uploaded_file,
    preparation_steps,
    prepare_dataset_for_export,
    search_dataset,
)
from ui.components import empty_state, info_callout, page_header


DATAFRAME_KEY = "data_manager_dataframe"
DATASET_KIND_KEY = "data_manager_dataset_kind"
DATASET_SOURCE_KEY = "data_manager_dataset_source"
UPLOAD_SIGNATURE_KEY = "data_manager_upload_signature"
LOAD_ERRORS_KEY = "data_manager_load_errors"


def _show_load_result(result: dict[str, object], selection: tuple[str, str], signature: tuple[object, ...] | None = None) -> None:
    """Store a successful dataset in this session or retain friendly errors."""
    st.session_state[DATASET_KIND_KEY] = selection[0]
    st.session_state[DATASET_SOURCE_KEY] = selection[1]
    st.session_state[UPLOAD_SIGNATURE_KEY] = signature
    st.session_state[LOAD_ERRORS_KEY] = list(result["errors"])
    dataframe = result.get("dataframe")
    st.session_state[DATAFRAME_KEY] = dataframe if isinstance(dataframe, pd.DataFrame) else None


def _load_tab() -> None:
    """Choose bundled or uploaded data and keep the result in session state only."""
    st.markdown("### Dataset source")
    kind_label = st.radio(
        "Dataset type",
        options=("Contacts", "Dictionary"),
        horizontal=True,
        key="data_manager_kind_radio",
    )
    source_label = st.radio(
        "Source",
        options=("Bundled data", "Upload CSV"),
        horizontal=True,
        key="data_manager_source_radio",
    )
    kind = kind_label.casefold()
    source = "bundled" if source_label == "Bundled data" else "upload"
    selection = (kind, source)

    if (
        st.session_state.get(DATASET_KIND_KEY),
        st.session_state.get(DATASET_SOURCE_KEY),
    ) != selection:
        st.session_state.pop(DATAFRAME_KEY, None)
        st.session_state.pop(UPLOAD_SIGNATURE_KEY, None)
        st.session_state[DATASET_KIND_KEY] = kind
        st.session_state[DATASET_SOURCE_KEY] = source

    if source == "bundled":
        if st.button("Reload bundled CSV", icon=":material/refresh:"):
            st.session_state.pop(DATAFRAME_KEY, None)
        if DATAFRAME_KEY not in st.session_state:
            _show_load_result(load_bundled_dataset(kind), selection)
    else:
        st.info(
            "Uploaded files stay in this browser session. They never overwrite "
            "data/contacts.csv or data/dictionary.csv."
        )
        uploaded_file = st.file_uploader(
            "Choose a UTF-8 CSV file (maximum 5 MB and 200,000 rows)",
            type=("csv",),
            key="data_manager_upload",
        )
        if uploaded_file is not None:
            signature = (kind, uploaded_file.name, uploaded_file.size)
            if st.session_state.get(UPLOAD_SIGNATURE_KEY) != signature:
                result = load_uploaded_file(uploaded_file, kind)
                _show_load_result(result, selection, signature)
        elif DATASET_KIND_KEY not in st.session_state:
            st.session_state[DATAFRAME_KEY] = None

    errors = st.session_state.get(LOAD_ERRORS_KEY, [])
    if isinstance(errors, list):
        for error in errors:
            st.error(str(error))

    dataframe = st.session_state.get(DATAFRAME_KEY)
    if not isinstance(dataframe, pd.DataFrame):
        if source == "upload" and not errors:
            empty_state("Choose a CSV file to begin.", "No file loaded")
        return

    st.success(f"Loaded {len(dataframe):,} data row(s).")
    st.dataframe(dataframe.head(20), hide_index=True, width="stretch")


def _active_dataset() -> tuple[pd.DataFrame | None, str | None]:
    """Return the currently loaded session dataframe and its dataset kind."""
    dataframe = st.session_state.get(DATAFRAME_KEY)
    kind = st.session_state.get(DATASET_KIND_KEY)
    if isinstance(dataframe, pd.DataFrame) and isinstance(kind, str):
        return dataframe, kind
    return None, None


def _validate_tab() -> None:
    """Show actual dataset summary, per-column missing values, and validation issues."""
    dataframe, kind = _active_dataset()
    if dataframe is None or kind is None:
        empty_state("Load a bundled or uploaded CSV first.", "No dataset to validate")
        return

    try:
        analysis = analyze_dataset(dataframe, kind)
    except (ValueError, KeyError) as error:
        info_callout(f"This dataset could not be analyzed: {error}", tone="error")
        return

    summary = cast(dict[str, object], analysis["summary"])
    metrics = st.columns(4)
    metrics[0].metric("Rows", int(summary["row_count"]))
    metrics[1].metric("Columns", len(summary["columns"]))
    metrics[2].metric("Missing values", int(summary["missing_count"]))
    metrics[3].metric("Duplicate rows", int(summary["duplicate_count"]))

    st.markdown("#### Missing values by column")
    missing_values = cast(pd.DataFrame, analysis["missing_values"])
    if missing_values.empty:
        empty_state("The file has no columns to inspect.", "No missing-value rows")
    else:
        st.dataframe(missing_values, hide_index=True, width="stretch")

    validation = cast(dict[str, object], analysis["validation"])
    issues = validation.get("issues", [])
    if validation.get("valid"):
        info_callout("No validation issues found.", tone="success")
    elif isinstance(issues, list):
        st.markdown("#### Validation issues")
        for issue in issues:
            st.warning(str(issue))


def _render_preparation(dataframe: pd.DataFrame, kind: str) -> None:
    """Render actual pipeline counts and preview samples from the service."""
    try:
        steps = preparation_steps(dataframe, kind)
    except (ValueError, KeyError) as error:
        info_callout(f"This dataset cannot be prepared: {error}", tone="error")
        return

    for step in steps:
        with st.expander(f"{step['title']} ({step['rows']:,} rows)", expanded=step["stage"] == "verified"):
            if "removed_rows" in step:
                st.write(f"Removed rows at this stage: {step['removed_rows']}")
            if "is_sorted" in step:
                if step["is_sorted"]:
                    st.success("is_sorted() verified the search keys are in order.")
                else:
                    st.error("is_sorted() did not verify the search-key order.")
                st.write(f"First normalized keys: {step['sample_keys']}")
            sample = step.get("sample", [])
            if isinstance(sample, list) and sample:
                st.dataframe(pd.DataFrame(sample), hide_index=True, width="stretch")
            elif not sample:
                st.caption("No sample rows at this stage.")


def _render_test_search(dataframe: pd.DataFrame, kind: str) -> None:
    """Search the uploaded or bundled data using the existing manual binary search."""
    st.markdown("#### Test Binary Search on this dataset")
    with st.form("data_manager_search_form"):
        query = st.text_input("Search key", placeholder="Name or word")
        submitted = st.form_submit_button("Search prepared data", type="primary")

    if not submitted:
        return
    try:
        result = search_dataset(dataframe, kind, query)
    except (ValueError, KeyError) as error:
        info_callout(f"Search could not run: {error}", tone="error")
        return

    if result["status"] == "empty_query":
        empty_state("Enter a name or word to search.", "Search query is empty")
    elif result["status"] == "not_found":
        empty_state(f"No match for {query.strip()}.", "No matching row")
        st.caption(f"Binary Search comparisons: {result['comparisons']}")
    else:
        matches = cast(list[dict[str, object]], result["matches"])
        st.success(f"Found {len(matches)} matching row(s).")
        st.caption(f"Binary Search comparisons: {result['comparisons']}")
        st.dataframe(pd.DataFrame(matches), hide_index=True, width="stretch")


def _prepare_tab() -> None:
    """Explain and display the preparation pipeline and optional session cleanup."""
    dataframe, kind = _active_dataset()
    if dataframe is None or kind is None:
        empty_state("Load a bundled or uploaded CSV first.", "No dataset to prepare")
        return

    st.markdown("### Preparation pipeline")
    info_callout(
        "Binary Search needs keys sorted by the exact normalized form used by the "
        "search. Strip whitespace and casefold text first; otherwise sorted-looking "
        "raw data can still be in the wrong comparison order."
    )
    _render_preparation(dataframe, kind)

    if st.button("Clean dataset", icon=":material/cleaning_services:"):
        try:
            cleaned, actions = clean_dataset(dataframe, kind)
        except ValueError as error:
            info_callout(f"Dataset could not be cleaned: {error}", tone="error")
        else:
            st.session_state[DATAFRAME_KEY] = cleaned
            dataframe = cleaned
            st.success("Cleaned a session copy. The bundled CSV and uploaded source were not overwritten.")
            for action in actions:
                st.write(f"- {action}")
            _render_preparation(dataframe, kind)

    st.divider()
    _render_test_search(dataframe, kind)


def _export_tab() -> None:
    """Offer a sorted, normalized-key-prepared CSV download."""
    dataframe, kind = _active_dataset()
    if dataframe is None or kind is None:
        empty_state("Load a bundled or uploaded CSV first.", "Nothing to export")
        return
    try:
        prepared = prepare_dataset_for_export(dataframe, kind)
    except (ValueError, KeyError) as error:
        info_callout(f"This dataset cannot be exported as prepared data: {error}", tone="error")
        return
    if prepared.empty:
        empty_state("No nonblank search keys remain to export.", "Prepared dataset is empty")
        return

    st.dataframe(prepared.head(20), hide_index=True, width="stretch")
    st.download_button(
        "Download prepared CSV",
        data=dataset_to_csv_bytes(prepared),
        file_name=f"prepared_{kind}.csv",
        mime="text/csv",
        icon=":material/download:",
    )


def render_data_manager_view() -> None:
    """Render Load, Validate, Prepare, and Export tabs for CSV datasets."""
    page_header("Data Manager", "Load, inspect, prepare, and export your CSV datasets.")
    info_callout(
        "Uploaded CSV files are kept in this browser session only. They never "
        "overwrite data/contacts.csv or data/dictionary.csv."
    )
    load_tab, validate_tab, prepare_tab, export_tab = st.tabs(
        ["Load", "Validate", "Prepare", "Export"]
    )
    with load_tab:
        _load_tab()
    with validate_tab:
        _validate_tab()
    with prepare_tab:
        _prepare_tab()
    with export_tab:
        _export_tab()