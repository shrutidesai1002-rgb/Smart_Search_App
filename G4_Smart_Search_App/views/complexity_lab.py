"""Streamlit presentation for the beginner-friendly Complexity Lab."""

import math
from typing import cast

import pandas as pd
import plotly.express as px
import streamlit as st

from services.complexity_service import (
    LESSONS,
    binary_search_master_steps,
    complexity_table,
    growth_table,
    master_theorem_case,
    recursion_tree_levels,
)
from ui.components import info_callout, page_header


PRESETS: dict[str, tuple[float, float, float]] = {
    "Custom": (1.0, 2.0, 0.0),
    "Binary Search (1, 2, 0)": (1.0, 2.0, 0.0),
    "Merge Sort example (2, 2, 1)": (2.0, 2.0, 1.0),
    "Case 1 example (8, 2, 2)": (8.0, 2.0, 2.0),
}


def _render_learn_tab() -> None:
    """Show each beginner lesson and its small example in an expander."""
    for lesson in LESSONS:
        with st.expander(str(lesson["title"])):
            st.write(lesson["text"])
            st.caption(f"Example: {lesson['example']}")
    st.markdown(
        "**Related modules:** Algorithm Explorer shows the comparisons; "
        "Benchmark Studio measures them on generated data."
    )


def _render_master_tab() -> None:
    """Present the computed Binary Search derivation and interactive calculator."""
    st.markdown("### Binary Search walkthrough")
    st.latex(r"T(n) = T(n/2) + \Theta(1)")
    for step in binary_search_master_steps():
        with st.expander(str(step["title"]), expanded=step["title"] == "Write the recurrence"):
            formula = str(step["formula"])
            if formula:
                st.latex(formula)
            st.write(step["text"])

    st.markdown("### Master Theorem calculator")
    preset_name = st.selectbox("Preset", options=tuple(PRESETS), key="complexity_preset")
    selected_preset = PRESETS[preset_name]
    if st.session_state.get("complexity_previous_preset") != preset_name:
        if preset_name != "Custom":
            st.session_state["complexity_a"] = selected_preset[0]
            st.session_state["complexity_b"] = selected_preset[1]
            st.session_state["complexity_d"] = selected_preset[2]
        st.session_state["complexity_previous_preset"] = preset_name

    first, second, third = st.columns(3)
    with first:
        a = st.number_input("a", min_value=0.0, value=1.0, step=1.0, key="complexity_a")
    with second:
        b = st.number_input("b", min_value=0.0, value=2.0, step=1.0, key="complexity_b")
    with third:
        d = st.number_input("d", min_value=0.0, value=0.0, step=1.0, key="complexity_d")

    st.latex(rf"T(n) = {a:g}\,T(n/{b:g}) + \Theta(n^{{{d:g}}})")
    if preset_name.startswith("Merge Sort"):
        st.info("Merge Sort is only a Master Theorem calculator example in this project.")

    try:
        result = master_theorem_case(a, b, d)
    except ValueError as error:
        st.error(str(error))
        return

    result_columns = st.columns(3)
    result_columns[0].metric("Case", str(result["case"]))
    result_columns[1].metric("Critical exponent", f"{result['critical_exponent']:.4g}")
    result_columns[2].metric("Theta result", str(result["theta_result"]))
    for step in cast(list[str], result["steps"]):
        st.write(f"- {step}")


def _render_compare_tab() -> None:
    """Show complexity facts, known-size counts, and a readable Plotly chart."""
    st.markdown("### Search complexity table")
    st.dataframe(complexity_table(), hide_index=True, width="stretch")
    st.caption(
        "The iterative Binary Search implementation uses O(1) auxiliary space. "
        "A recursive version needs O(log n) stack space."
    )

    sizes = (10, 100, 1000, 10000, 100000, 1000000)
    growth = growth_table(sizes)
    st.markdown("### Worst-case comparisons")
    st.dataframe(growth, hide_index=True, width="stretch")

    log_axis = st.checkbox("Use logarithmic comparison axis", value=True)
    long_frame = growth.melt(
        id_vars="n",
        value_vars=("linear_worst_case_comparisons", "binary_worst_case_comparisons"),
        var_name="algorithm",
        value_name="comparisons",
    )
    long_frame["algorithm"] = long_frame["algorithm"].replace(
        {
            "linear_worst_case_comparisons": "Linear Search",
            "binary_worst_case_comparisons": "Binary Search",
        }
    )
    figure = px.line(
        long_frame,
        x="n",
        y="comparisons",
        color="algorithm",
        symbol="algorithm",
        line_dash="algorithm",
        markers=True,
        color_discrete_map={"Linear Search": "#167C80", "Binary Search": "#D17C2F"},
        symbol_map={"Linear Search": "circle", "Binary Search": "square"},
        line_dash_map={"Linear Search": "solid", "Binary Search": "dash"},
        hover_data={"n": ":,", "comparisons": ":,"},
    )
    figure.update_xaxes(type="log", title="Input size n (items)")
    figure.update_yaxes(
        type="log" if log_axis else "linear",
        title="Worst-case comparisons",
    )
    st.plotly_chart(figure, width="stretch", theme="streamlit")
    st.caption(
        "Theta(log n) is much smaller than Theta(n): doubling a large list adds "
        "about one Binary Search step, but roughly doubles Linear Search work."
    )


def _render_recursion_tree_tab() -> None:
    """Show work at each halving level for a chosen input size."""
    n = st.number_input(
        "Input size n (power of two recommended)",
        min_value=1,
        max_value=1_000_000,
        value=1024,
        step=1,
        key="recursion_tree_n",
    )
    levels = recursion_tree_levels(int(n))
    frame = pd.DataFrame(levels)
    total_levels = int(levels[0]["total_levels"])
    total_work = int(levels[0]["total_work"])
    metric_a, metric_b = st.columns(2)
    metric_a.metric("Total levels", total_levels)
    metric_b.metric("Total work (unit operations)", total_work)
    st.dataframe(frame[["level", "problem_size", "work_at_level"]], hide_index=True, width="stretch")

    chart = px.bar(
        frame,
        x="level",
        y="problem_size",
        color_discrete_sequence=["#0D7A72"],
        hover_data={"level": True, "problem_size": ":,", "work_at_level": True},
    )
    chart.update_xaxes(title="Recursion level")
    chart.update_yaxes(title="Problem size at level", rangemode="tozero")
    st.plotly_chart(chart, width="stretch", theme="streamlit")
    st.latex(r"T(n) = T(n/2) + \Theta(1)")


def render_complexity_lab_view() -> None:
    """Render Learn, Master Theorem, Compare, and Recursion Tree tabs."""
    page_header("Complexity Lab", "Connect the search steps to time and space complexity.")
    learn_tab, master_tab, compare_tab, tree_tab = st.tabs(
        ["Learn", "Master Theorem", "Compare", "Recursion Tree"]
    )
    with learn_tab:
        _render_learn_tab()
    with master_tab:
        _render_master_tab()
    with compare_tab:
        _render_compare_tab()
    with tree_tab:
        _render_recursion_tree_tab()