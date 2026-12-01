"""Interactive Streamlit screen for the step-by-step Algorithm Explorer."""

from html import escape
from typing import cast

import pandas as pd
import plotly.express as px
import streamlit as st

from services.explorer_service import (
    ExplorerItem,
    build_trace,
    cell_states,
    count_target_matches,
    describe_step,
    make_demo_list,
    parse_custom_input,
    prepare_explorer_data,
    remaining_sizes,
)
from ui.components import empty_state, info_callout, page_header


MODE_KEY = "explorer_mode"
SOURCE_KEY = "explorer_list_source"
STEP_KEY = "explorer_step_position"
SIGNATURE_KEY = "explorer_walk_signature"
CUSTOM_ITEMS_KEY = "explorer_custom_items"
CUSTOM_MODE_KEY = "explorer_custom_mode"
CUSTOM_ERROR_KEY = "explorer_custom_error"
PRESET_OPTIONS = {
    "Eight-item preset": (8, 42),
    "Twelve-item preset": (12, 7),
}
MAX_CUSTOM_SIZE = 40


def _render_input_panel() -> tuple[str, str, list[ExplorerItem], list[str]]:
    """Draw mode/list inputs and return the active list plus validation messages."""
    st.markdown("### Input List")
    mode_label = st.radio(
        "Value type",
        options=("Numbers", "Words"),
        horizontal=True,
        key=MODE_KEY,
    )
    mode = mode_label.casefold()
    source_label = st.radio(
        "List source",
        options=("Preset", "Random", "Custom"),
        horizontal=True,
        key=SOURCE_KEY,
    )
    source = source_label.casefold()
    errors: list[str] = []

    if source == "preset":
        preset_name = st.selectbox("Preset list", options=tuple(PRESET_OPTIONS))
        size, seed = PRESET_OPTIONS[preset_name]
        items = make_demo_list(mode, size, seed=seed)
    elif source == "random":
        maximum_size = min(MAX_CUSTOM_SIZE, 40)
        if mode == "words":
            maximum_size = min(maximum_size, 50)
        size = st.slider(
            "Random list size",
            min_value=0,
            max_value=maximum_size,
            value=8,
            key="explorer_random_size",
        )
        seed = st.number_input(
            "Random seed",
            min_value=0,
            max_value=2_147_483_647,
            value=42,
            step=1,
            key="explorer_random_seed",
        )
        st.caption("Change the seed to generate a different reproducible sample.")
        items = make_demo_list(mode, int(size), seed=int(seed))
    else:
        custom_text = st.text_area(
            "Comma-separated values",
            placeholder="For example: 10, 20, 30, 40" if mode == "numbers" else "For example: apple, binary, search",
            key="explorer_custom_text",
        )
        if st.button("Load custom list", icon=":material/upload_file:"):
            parsed_items, errors = parse_custom_input(custom_text, mode)
            st.session_state[CUSTOM_ERROR_KEY] = errors
            if not errors:
                st.session_state[CUSTOM_ITEMS_KEY] = parsed_items
                st.session_state[CUSTOM_MODE_KEY] = mode

        saved_errors = st.session_state.get(CUSTOM_ERROR_KEY, [])
        if isinstance(saved_errors, list):
            errors.extend(str(error) for error in saved_errors)
        if st.session_state.get(CUSTOM_MODE_KEY) == mode:
            items = cast(list[ExplorerItem], st.session_state.get(CUSTOM_ITEMS_KEY, []))
        else:
            items = []
            if st.session_state.get(CUSTOM_MODE_KEY) is not None:
                errors.append("Reload the custom list after changing Numbers / Words mode.")

    for error in errors:
        st.error(error)
    return mode, source, list(items), errors


def _render_target_panel(items: list[ExplorerItem], mode: str) -> ExplorerItem | None:
    """Let a user choose a list value or enter any custom target."""
    st.markdown("### Search Target")
    options: list[ExplorerItem | None] = [None, *items]
    selected = st.selectbox(
        "Choose a target from the list",
        options=options,
        format_func=lambda value: "Choose a listed value" if value is None else str(value),
        key="explorer_dropdown_target",
    )
    custom_text = st.text_input(
        "Or type a target (use this to try a missing value)",
        key="explorer_custom_target_text",
    )

    if custom_text.strip():
        parsed, errors = parse_custom_input(custom_text, mode)
        if errors:
            for error in errors:
                st.error(error)
            return None
        if len(parsed) != 1:
            st.error("Enter one target value, without commas.")
            return None
        return parsed[0]
    return selected


def _render_array(items: list[ExplorerItem], step: dict[str, object]) -> None:
    """Draw accessible horizontal array cells and LOW/MID/HIGH pointers."""
    states = cell_states(len(items), step)
    low = step.get("low")
    high = step.get("high")
    middle = step.get("mid")
    cell_parts: list[str] = []

    for index, value in enumerate(items):
        labels: list[str] = []
        if low == index:
            labels.append("LOW")
        if middle == index:
            labels.append("MID")
        if high == index:
            labels.append("HIGH")
        pointer_labels = " · ".join(labels) if labels else "&nbsp;"
        safe_value = escape(str(value))
        state = states[index]
        cell_parts.append(
            f'<div class="explorer-cell-column">'
            f'<div class="explorer-cell explorer-{state}">'
            f'<span class="explorer-index">index {index}</span>'
            f'<strong>{safe_value}</strong>'
            f"</div><div class=\"explorer-pointers\">{pointer_labels}</div></div>"
        )

    st.markdown(
        """
        <style>
        .explorer-array-scroll { overflow-x: auto; max-width: 100%; padding: 0.25rem 0 0.75rem; }
        .explorer-array { display: flex; gap: 0.4rem; width: max-content; min-width: 100%; }
        .explorer-cell-column { flex: 0 0 78px; text-align: center; }
        .explorer-cell { min-height: 76px; padding: 0.5rem 0.3rem; border: 2px solid transparent; border-radius: 7px; display: flex; flex-direction: column; justify-content: center; gap: 0.3rem; color: var(--text-color); background: var(--secondary-background-color); }
        .explorer-cell strong { overflow-wrap: anywhere; }
        .explorer-index { font-size: 0.68rem; color: var(--text-color); opacity: 0.75; }
        .explorer-active { border-color: var(--g4-accent); background: color-mix(in srgb, var(--g4-accent) 9%, var(--secondary-background-color)); }
        .explorer-eliminated { border-color: color-mix(in srgb, var(--text-color) 25%, transparent); border-style: dashed; opacity: 0.55; }
        .explorer-mid { border-color: var(--g4-warning); background: color-mix(in srgb, var(--g4-warning) 22%, var(--secondary-background-color)); font-weight: 700; }
        .explorer-found { border-color: var(--g4-success); background: color-mix(in srgb, var(--g4-success) 18%, var(--secondary-background-color)); font-weight: 700; }
        .explorer-pointers { min-height: 1.2rem; margin-top: 0.25rem; font-size: 0.66rem; font-weight: 700; color: var(--text-color); }
        .explorer-legend { display: flex; flex-wrap: wrap; gap: 0.45rem 1rem; margin: 0.3rem 0 0.8rem; }
        .explorer-legend span { padding: 0.2rem 0.45rem; border-radius: 4px; border: 1px solid color-mix(in srgb, var(--text-color) 18%, transparent); font-size: 0.78rem; color: var(--text-color); }
        </style>
        """,
        unsafe_allow_html=True,
    )

    legend = (
        '<div class="explorer-legend">'
        '<span class="explorer-active">Active range</span>'
        '<span class="explorer-eliminated">Eliminated</span>'
        '<span class="explorer-mid">Current middle</span>'
        '<span class="explorer-found">Found</span>'
        "</div>"
    )
    if not items:
        empty_state("This list has no items.", "Empty list")
    else:
        st.markdown(
            legend
            + '<div class="explorer-array-scroll"><div class="explorer-array">'
            + "".join(cell_parts)
            + "</div></div>",
            unsafe_allow_html=True,
        )

    if isinstance(low, int) and low >= len(items):
        st.caption(f"LOW is at index {low}, just beyond the last list item.")
    if isinstance(high, int) and high < 0:
        st.caption("HIGH is before index 0; the search range is empty.")


def _make_initial_step(item_count: int) -> dict[str, object]:
    """Describe the full search interval before the first comparison."""
    return {
        "step": 0,
        "low": 0,
        "mid": None,
        "high": item_count - 1,
        "mid_value": None,
        "comparison": "ready",
        "eliminated_half": "none yet",
        "remaining_range_size": item_count,
    }


def _step_label(position: int, step_count: int, has_terminal: bool) -> str:
    """Make the slider's current position understandable in plain language."""
    if position == 0:
        return "Ready: before first comparison"
    if has_terminal and position > step_count:
        return "Search complete: range exhausted"
    return f"Comparison {position} of {step_count}"


def _render_step_controls(
    step_count: int, has_terminal: bool, signature: tuple[object, ...]
) -> int:
    """Draw navigation controls and reset the saved position for new inputs."""
    if st.session_state.get(SIGNATURE_KEY) != signature:
        st.session_state[SIGNATURE_KEY] = signature
        st.session_state[STEP_KEY] = 0

    last_position = step_count + int(has_terminal)
    position = int(st.session_state.get(STEP_KEY, 0))
    position = min(max(position, 0), last_position)
    st.session_state[STEP_KEY] = position

    previous_column, next_column, reset_column, end_column = st.columns(4)
    with previous_column:
        if st.button("Previous", icon=":material/arrow_back:", disabled=position <= 0):
            st.session_state[STEP_KEY] = max(0, position - 1)
    with next_column:
        if st.button("Next", icon=":material/arrow_forward:", disabled=position >= last_position):
            st.session_state[STEP_KEY] = min(last_position, position + 1)
    with reset_column:
        if st.button("Reset", icon=":material/restart_alt:"):
            st.session_state[STEP_KEY] = 0
    with end_column:
        if st.button("Jump to end", icon=":material/last_page:"):
            st.session_state[STEP_KEY] = last_position

    # Keep the widget key stable; updating its session value above keeps its position in range.
    st.slider(
        "Step position",
        min_value=0,
        max_value=last_position,
        key=STEP_KEY,
    )
    st.caption(
        _step_label(int(st.session_state[STEP_KEY]), step_count, has_terminal)
    )
    st.caption(
        "The step resets when the list, mode, or target changes. Without this reset, "
        "the previous slider index could point past the new search trace."
    )
    return int(st.session_state[STEP_KEY])


def _render_step_details(
    step: dict[str, object], target: ExplorerItem, position: int, comparisons_so_far: int
) -> None:
    """Present the current bounds, comparison, remaining area, and explanation."""
    detail_columns = st.columns(4)
    details = (
        ("Step", position),
        ("LOW", step.get("low", "—")),
        ("MID", step.get("mid", "—")),
        ("HIGH", step.get("high", "—")),
        ("Middle element", step.get("mid_value") if step.get("mid") is not None else "—"),
        ("Comparison", step.get("comparison", "ready")),
        ("Eliminated", step.get("eliminated_half", "none yet")),
        ("Remaining area", step.get("remaining_range_size", 0)),
        ("Comparisons so far", comparisons_so_far),
    )
    for index, (label, value) in enumerate(details):
        with detail_columns[index % len(detail_columns)]:
            st.metric(label, str(value))
    if step.get("comparison") == "ready":
        st.info("The full list is active. Select Next to compare its middle value.")
    else:
        st.markdown(f"**Step explanation:** {describe_step(step, target)}")


def _render_final_result(
    trace: dict[str, object], items: list[ExplorerItem], target: ExplorerItem, mode: str
) -> None:
    """Show the actual outcome, duplicate note, and binary/linear comparison."""
    result_index = int(trace["final_result"])
    if trace["found"]:
        st.success(f"Found {target!s} at index {result_index}.")
        match_count = count_target_matches(items, target, mode)
        if match_count > 1:
            st.info(
                f"{match_count} items share this value. This Binary Search result is "
                f"index {result_index}; it may not be the first matching index."
            )
    else:
        terminal = cast(dict[str, object], trace["terminal_state"])
        if not items:
            empty_state("There are no items to search.", "Empty list")
        elif terminal["low"] == 0:
            empty_state(f"{target!s} is smaller than every item.", "Target below the list")
        elif terminal["low"] >= len(items):
            empty_state(f"{target!s} is larger than every item.", "Target above the list")
        else:
            empty_state(
                f"{target!s} falls between list values and is not present.",
                "Target not found",
            )

    binary_comparisons = int(trace["comparisons"])
    theoretical = int(trace["theoretical_maximum"])
    linear_comparisons = int(trace["linear_comparisons"])
    info_callout(
        f"Binary Search: {binary_comparisons} comparisons (theoretical maximum "
        f"{theoretical}). Linear Search: {linear_comparisons} comparisons."
    )


def _render_trace(items: list[ExplorerItem], target: ExplorerItem, mode: str) -> None:
    """Build and render the complete trace for a sorted list and chosen target."""
    try:
        trace = build_trace(items, target, mode)
    except ValueError as error:
        info_callout(str(error), tone="error")
        return

    steps = cast(list[dict[str, object]], trace["steps"])
    terminal_state = cast(dict[str, object] | None, trace["terminal_state"])
    has_terminal = terminal_state is not None
    signature = (mode, tuple(items), target)
    position = _render_step_controls(len(steps), has_terminal, signature)

    if position == 0:
        current_step = _make_initial_step(len(items))
        comparisons_so_far = 0
    elif position <= len(steps):
        current_step = steps[position - 1]
        comparisons_so_far = position
    else:
        current_step = cast(dict[str, object], terminal_state)
        comparisons_so_far = len(steps)

    _render_array(items, current_step)
    st.markdown("### Current Step")
    _render_step_details(current_step, target, position, comparisons_so_far)
    st.markdown("### Final Result")
    _render_final_result(trace, items, target, mode)

    sizes = remaining_sizes(trace)
    chart_frame = pd.DataFrame(
        {"Step": list(range(len(sizes))), "Remaining items": sizes}
    )
    chart = px.line(
        chart_frame,
        x="Step",
        y="Remaining items",
        markers=True,
        title="The search range shrinks at each comparison",
    )
    chart.update_xaxes(title="Search step (0 is the full list)")
    chart.update_yaxes(title="Remaining search area (items)", rangemode="tozero")
    st.plotly_chart(chart, width="stretch", theme="streamlit")
    st.caption(
        "Binary Search follows T(n) = T(n/2) + O(1): each comparison keeps at most "
        "half the remaining items and does constant work."
    )


def render_algorithm_explorer_view() -> None:
    """Render list controls, an interactive binary-search trace, and its chart."""
    page_header(
        "Algorithm Explorer",
        "Follow each Binary Search comparison and see why half the range disappears.",
    )
    mode, source, items, errors = _render_input_panel()

    if source == "custom" and errors:
        empty_state("Fix the custom list errors, then load it again.", "Custom list not loaded")
        return

    prepared = prepare_explorer_data(items, mode)
    sorted_items = cast(list[ExplorerItem], prepared["sorted_items"])
    st.markdown("#### Current list")
    st.write(items)

    if not prepared["already_sorted"]:
        st.warning("Binary Search needs sorted data. The list has not been changed.")
        if st.button("Sort it for me", icon=":material/sort:"):
            st.session_state[CUSTOM_ITEMS_KEY] = sorted_items
            st.session_state[CUSTOM_MODE_KEY] = mode
            st.session_state[STEP_KEY] = 0
            st.rerun()
        return

    st.caption("The list is sorted with the same normalized order used by Binary Search.")
    if not items:
        empty_state("Choose or load values to create an array.", "Empty list")
    elif len(items) == 1:
        st.info("This list has one item. A matching target takes one comparison.")

    target = _render_target_panel(items, mode)
    if target is None:
        if not items:
            empty_state("The empty list is ready; enter a target to see the not-found result.", "No target selected")
        return

    _render_trace(items, target, mode)
