"""Streamlit presentation for the real Linear versus Binary benchmark."""

from collections.abc import Mapping
from typing import cast

import pandas as pd
import plotly.express as px
import streamlit as st

from services.benchmark_service import (
    ALLOWED_SIZES,
    EXPLANATIONS,
    RESULT_COLUMNS,
    build_case_comparison,
    build_comparison_frame,
    build_headline_metrics,
    build_run_details,
    build_speedup_frame,
    build_theory_chart_frame,
    build_time_frame,
    estimate_linear_comparisons,
    filter_results,
    format_time,
    results_to_csv_bytes,
    run_benchmark_session,
    validate_settings,
)
from ui.components import empty_state, info_callout, metric_card, page_header


RESULTS_KEY = "benchmark_studio_results"
SETTINGS_KEY = "benchmark_studio_settings"
DETAILS_KEY = "benchmark_studio_details"
CASES_KEY = "benchmark_studio_cases"
RUNNING_KEY = "benchmark_studio_running"
ERROR_KEY = "benchmark_studio_error"
FIXED_SEED = 42
ALGORITHM_COLORS = {"linear": "#167C80", "binary": "#D17C2F"}
ALGORITHM_SYMBOLS = {"linear": "circle", "binary": "square"}


def _settings_panel(running: bool) -> dict[str, object]:
    """Draw validated run controls and explain the fixed random seed."""
    st.markdown("### Benchmark Settings")
    sizes = st.multiselect(
        "Dataset sizes",
        options=list(ALLOWED_SIZES),
        default=list(ALLOWED_SIZES),
        format_func=lambda size: f"{size:,}",
        disabled=running,
    )
    first_column, second_column = st.columns(2)
    with first_column:
        repeats = st.slider(
            "Repeats per search",
            min_value=1,
            max_value=15,
            value=5,
            disabled=running,
        )
        num_found = st.slider(
            "Successful targets per size",
            min_value=10,
            max_value=500,
            value=20,
            step=10,
            disabled=running,
        )
    with second_column:
        num_missing = st.slider(
            "Unsuccessful targets per size",
            min_value=10,
            max_value=500,
            value=20,
            step=10,
            disabled=running,
        )
        st.caption(f"Fixed random seed: {FIXED_SEED}")

    settings: dict[str, object] = {
        "sizes": tuple(sizes),
        "repeats": repeats,
        "num_found": num_found,
        "num_missing": num_missing,
        "seed": FIXED_SEED,
    }
    errors = validate_settings(sizes, repeats, num_found, num_missing)
    for error in errors:
        st.error(error)

    if 100000 in sizes:
        estimate = estimate_linear_comparisons(
            sizes, repeats, num_found, num_missing
        )
        st.warning(
            f"Including 100,000 items increases the linear-search workload. "
            f"A rough upper bound is {estimate:,} linear item checks, including warm-ups."
        )

    run_clicked = st.button(
        "Run Benchmark",
        type="primary",
        icon=":material/play_arrow:",
        disabled=running or bool(errors),
        key="run_benchmark_studio",
    )
    if run_clicked:
        st.session_state[SETTINGS_KEY] = settings
        st.session_state[RESULTS_KEY] = None
        st.session_state[DETAILS_KEY] = None
        st.session_state[CASES_KEY] = None
        st.session_state[ERROR_KEY] = None
        st.session_state[RUNNING_KEY] = True
        st.rerun()
    return settings


def _execute_saved_run() -> None:
    """Run the saved settings and keep live progress in Streamlit's UI."""
    settings = cast(Mapping[str, object], st.session_state[SETTINGS_KEY])
    progress = st.progress(0.0, text="Preparing benchmark data...")
    status = st.empty()

    def update_progress(done: int, total: int) -> None:
        fraction = done / total if total else 1.0
        progress.progress(fraction, text=f"Completed {done} of {total} result groups")
        status.write(f"Benchmark progress: {done}/{total} groups")

    try:
        results = run_benchmark_session(
            sizes=cast(tuple[int, ...], settings["sizes"]),
            repeats=int(settings["repeats"]),
            num_found=int(settings["num_found"]),
            num_missing=int(settings["num_missing"]),
            seed=int(settings["seed"]),
            progress_callback=update_progress,
        )
        if results.empty:
            raise ValueError("The benchmark returned no rows. Try different settings.")

        largest_size = max(cast(tuple[int, ...], settings["sizes"]))
        case_results = build_case_comparison(
            largest_size, int(settings["seed"]), results
        )
        run_details = build_run_details(
            cast(tuple[int, ...], settings["sizes"]),
            int(settings["repeats"]),
            int(settings["num_found"]),
            int(settings["num_missing"]),
            int(settings["seed"]),
        )
        st.session_state[RESULTS_KEY] = results
        st.session_state[CASES_KEY] = case_results
        st.session_state[DETAILS_KEY] = run_details
        st.session_state[ERROR_KEY] = None
    except Exception as error:
        st.session_state[RESULTS_KEY] = None
        st.session_state[CASES_KEY] = None
        st.session_state[DETAILS_KEY] = None
        st.session_state[ERROR_KEY] = str(error)
    finally:
        st.session_state[RUNNING_KEY] = False
        progress.empty()
        status.empty()
    st.rerun()


def _render_metrics(results: pd.DataFrame) -> None:
    """Show actual weighted speedup and comparison averages at the largest size."""
    metrics = build_headline_metrics(results)
    speedup = metrics["speedup_ratio"]
    reduction = metrics["comparison_reduction_ratio"]
    binary_average = metrics["binary_avg_comparisons"]
    linear_average = metrics["linear_avg_comparisons"]

    values = (
        (
            "Speedup",
            f"{speedup:.2f}×" if speedup is not None else "Not available",
            f"At dataset size {metrics['dataset_size']:,}"
            if metrics["dataset_size"] is not None
            else "",
        ),
        (
            "Comparison reduction",
            f"{reduction:.1%}" if reduction is not None else "Not available",
            "Binary versus linear average comparisons",
        ),
        (
            "Binary average comparisons",
            f"{binary_average:.2f}" if binary_average is not None else "Not available",
            "Search-count-weighted run average",
        ),
        (
            "Linear average comparisons",
            f"{linear_average:.2f}" if linear_average is not None else "Not available",
            "Search-count-weighted run average",
        ),
    )
    for row_start in (0, 2):
        columns = st.columns(2)
        for column, (label, value, caption) in zip(
            columns, values[row_start : row_start + 2]
        ):
            with column:
                metric_card(label, value, caption)


def _render_comparison_chart(results: pd.DataFrame, scenario: str) -> None:
    """Plot measured comparisons, the machine-independent algorithm evidence."""
    try:
        frame = build_comparison_frame(filter_results(results, scenario))
    except (KeyError, ValueError, TypeError) as error:
        info_callout(f"Comparison chart is unavailable: {error}", tone="warning")
        return
    if frame.empty:
        empty_state("No comparison rows are available for this scenario.", "No chart data")
        return

    log_axis = st.checkbox(
        "Logarithmic dataset-size axis",
        value=True,
        key="benchmark_comparison_log_axis",
    )
    figure = px.line(
        frame,
        x="dataset_size",
        y="value",
        color="algorithm",
        symbol="algorithm",
        line_dash="scenario",
        markers=True,
        color_discrete_map=ALGORITHM_COLORS,
        symbol_map=ALGORITHM_SYMBOLS,
        line_dash_map={"successful": "solid", "unsuccessful": "dash"},
        hover_data={"scenario": True, "dataset_size": ":,", "value": ":.2f"},
    )
    figure.update_xaxes(
        type="log" if log_axis else "linear",
        title="Dataset size (records)",
    )
    figure.update_yaxes(title="Average comparisons")
    figure.update_layout(legend_title_text="Algorithm / scenario")
    st.plotly_chart(figure, width="stretch", theme="streamlit")


def _render_time_chart(results: pd.DataFrame, scenario: str) -> None:
    """Plot measured median search time in microseconds."""
    try:
        frame = build_time_frame(filter_results(results, scenario))
    except (KeyError, ValueError, TypeError) as error:
        info_callout(f"Timing chart is unavailable: {error}", tone="warning")
        return
    if frame.empty:
        empty_state("No timing rows are available for this scenario.", "No chart data")
        return

    log_axes = st.checkbox(
        "Use log-log axes",
        value=True,
        key="benchmark_time_log_axes",
    )
    figure = px.line(
        frame,
        x="dataset_size",
        y="value",
        color="algorithm",
        symbol="algorithm",
        line_dash="scenario",
        markers=True,
        color_discrete_map=ALGORITHM_COLORS,
        symbol_map=ALGORITHM_SYMBOLS,
        line_dash_map={"successful": "solid", "unsuccessful": "dash"},
        hover_data={"scenario": True, "dataset_size": ":,", "value": ":.3f"},
    )
    figure.update_xaxes(
        type="log" if log_axes else "linear",
        title="Dataset size (records)",
    )
    figure.update_yaxes(
        type="log" if log_axes else "linear",
        title="Median search time (µs)",
    )
    figure.update_layout(legend_title_text="Algorithm / scenario")
    st.plotly_chart(figure, width="stretch", theme="streamlit")


def _render_theory_chart(results: pd.DataFrame, scenario: str) -> None:
    """Plot measured comparison averages beside worst-case theory curves."""
    try:
        theory_frame = build_theory_chart_frame(filter_results(results, scenario))
    except (KeyError, ValueError, TypeError) as error:
        info_callout(f"Theory comparison is unavailable: {error}", tone="warning")
        return
    if theory_frame.empty:
        empty_state("No theoretical comparison rows are available.", "No chart data")
        return

    figure = px.line(
        theory_frame,
        x="dataset_size",
        y="comparisons",
        color="algorithm",
        symbol="algorithm",
        line_dash="curve",
        markers=True,
        color_discrete_map=ALGORITHM_COLORS,
        symbol_map=ALGORITHM_SYMBOLS,
        line_dash_map={"Measured": "solid", "Worst-case theory": "dash"},
        hover_data={"curve": True, "dataset_size": ":,", "comparisons": ":.2f"},
    )
    figure.update_xaxes(type="log", title="Dataset size (records)")
    figure.update_yaxes(type="log", title="Comparisons")
    figure.update_layout(legend_title_text="Algorithm / curve")
    st.plotly_chart(figure, width="stretch", theme="streamlit")


def _render_speedup_chart(results: pd.DataFrame, scenario: str) -> None:
    """Plot linear-to-binary time ratios for each selected dataset size."""
    try:
        frame = build_speedup_frame(filter_results(results, scenario))
    except (KeyError, ValueError, TypeError) as error:
        info_callout(f"Speedup chart is unavailable: {error}", tone="warning")
        return
    if frame.empty:
        empty_state("No speedup rows are available for this scenario.", "No chart data")
        return

    figure = px.bar(
        frame,
        x="dataset_size",
        y="speedup_ratio",
        color_discrete_sequence=[ALGORITHM_COLORS["binary"]],
        hover_data={"dataset_size": ":,", "speedup_ratio": ":.2f"},
    )
    figure.update_xaxes(title="Dataset size (records)")
    figure.update_yaxes(title="Linear time / binary time", rangemode="tozero")
    st.plotly_chart(figure, width="stretch", theme="streamlit")


def _render_charts(results: pd.DataFrame, scenario: str) -> None:
    """Draw the four interactive chart views for the selected scenario."""
    chart_column, time_column = st.columns(2)
    with chart_column:
        st.markdown("#### Average comparisons")
        _render_comparison_chart(results, scenario)
    with time_column:
        st.markdown("#### Median search time")
        _render_time_chart(results, scenario)

    theory_column, speedup_column = st.columns(2)
    with theory_column:
        st.markdown("#### Theory versus measured comparisons")
        _render_theory_chart(results, scenario)
    with speedup_column:
        st.markdown("#### Speedup by dataset size")
        _render_speedup_chart(results, scenario)


def _render_results_table(results: pd.DataFrame, scenario: str) -> None:
    """Show all result columns and download the currently visible scenario rows."""
    try:
        visible_results = filter_results(results, scenario)
    except (KeyError, ValueError, TypeError) as error:
        info_callout(f"Results table is unavailable: {error}", tone="warning")
        return
    if visible_results.empty:
        empty_state("There are no result rows for this scenario.", "No result rows")
        return

    st.dataframe(visible_results, hide_index=True, width="stretch")
    st.download_button(
        "Download CSV",
        data=results_to_csv_bytes(visible_results),
        file_name="g4_searchlab_benchmark.csv",
        mime="text/csv",
        icon=":material/download:",
    )


def _render_case_panel(cases: pd.DataFrame) -> None:
    """Show actual best, measured-average, and worst-linear comparison examples."""
    if cases.empty:
        empty_state("Special-case comparison data is unavailable.", "No case examples")
        return

    case_order = {
        "Binary best target": 0,
        "Average successful searches": 1,
        "Linear worst target": 2,
    }
    display_frame = cases.copy(deep=True)
    display_frame["_order"] = display_frame["case"].map(case_order).fillna(3)
    display_frame = display_frame.sort_values("_order").drop(columns="_order")
    display_frame = display_frame.rename(
        columns={
            "case": "Case",
            "target": "Target",
            "algorithm": "Algorithm",
            "index": "Found index",
            "comparisons": "Comparisons",
        }
    )
    st.dataframe(display_frame, hide_index=True, width="stretch")
    st.caption(
        "The best target is the exact initial midpoint. The average row is weighted "
        "from this run's successful searches; the worst-linear target is the last key."
    )


def _render_run_details(details: Mapping[str, object]) -> None:
    """Show the actual interpreter, operating system, timer, and settings metadata."""
    left, right = st.columns(2)
    with left:
        st.write(f"Python: {details['python_version']}")
        st.write(f"Platform: {details['platform']}")
        st.write(
            "perf_counter_ns resolution: "
            f"{details['perf_counter_resolution_ns']:.0f} ns"
        )
    with right:
        st.write(f"Repeats: {details['repeats']}")
        st.write(f"Seed: {details['seed']}")
        st.write(
            "Sizes: "
            + ", ".join(f"{int(size):,}" for size in cast(list[int], details["sizes"]))
        )
        st.write(
            f"Targets per size: {details['num_found']} successful, "
            f"{details['num_missing']} unsuccessful"
        )


def _render_explanations() -> None:
    """Explain common timing variation and how to interpret the evidence."""
    for explanation in EXPLANATIONS:
        st.markdown(f"- {explanation}")
    info_callout(
        "Comparison counts are the machine-independent evidence for the complexity "
        "difference. Elapsed times are a hardware-dependent illustration."
    )


def _render_saved_results() -> None:
    """Draw metrics, charts, result rows, examples, and details from session state."""
    results = st.session_state.get(RESULTS_KEY)
    if not isinstance(results, pd.DataFrame):
        empty_state("No benchmark yet. Press Run Benchmark.", "No benchmark yet")
        return
    if results.empty:
        empty_state("The last run returned no results. Adjust settings and run again.", "No results")
        return

    missing_columns = [column for column in RESULT_COLUMNS if column not in results.columns]
    if missing_columns:
        info_callout(
            "Saved results are missing required columns: " + ", ".join(missing_columns),
            tone="error",
        )
        return

    _render_metrics(results)
    settings = cast(Mapping[str, object], st.session_state.get(SETTINGS_KEY, {}))
    largest_size = max(cast(tuple[int, ...], settings.get("sizes", ())))
    largest_rows = results.loc[results["dataset_size"].eq(largest_size)]
    if not largest_rows.empty:
        formatted_times = "; ".join(
            f"{row.algorithm} {row.scenario}: {format_time(row.median_time_ns)}"
            for row in largest_rows.itertuples(index=False)
        )
        st.caption(f"Largest-size scenario medians: {formatted_times}")

    scenario = st.selectbox(
        "Scenario",
        options=("Both", "Successful", "Unsuccessful"),
        key="benchmark_studio_scenario",
    )
    st.markdown("### Interactive Charts")
    _render_charts(results, scenario.casefold())
    st.caption(
        "On a log-log chart, a straight line indicates power-law growth; "
        "binary search grows so slowly that its curve looks almost flat."
    )

    st.markdown("### Results")
    _render_results_table(results, scenario.casefold())

    st.markdown("### Best, Average, and Worst Examples")
    cases = st.session_state.get(CASES_KEY)
    if isinstance(cases, pd.DataFrame):
        _render_case_panel(cases)
    else:
        empty_state("Case comparisons were not available for this run.", "No case examples")

    details = st.session_state.get(DETAILS_KEY)
    if isinstance(details, Mapping):
        with st.expander("Run details and timing notes", expanded=False):
            _render_run_details(details)
            st.markdown("#### Why measured time differs from Big-O")
            _render_explanations()


def render_benchmark_studio_view() -> None:
    """Render settings, run the benchmark on demand, and display saved results."""
    page_header(
        "Benchmark Studio",
        "Compare manual Linear and Binary Search on identical synthetic datasets.",
    )
    running = bool(st.session_state.get(RUNNING_KEY, False))
    _settings_panel(running)

    run_error = st.session_state.get(ERROR_KEY)
    if isinstance(run_error, str) and run_error:
        info_callout(f"The benchmark could not complete: {run_error}", tone="error")

    if running:
        _execute_saved_run()
        return

    results = st.session_state.get(RESULTS_KEY)
    if not isinstance(results, pd.DataFrame):
        empty_state("No benchmark yet. Press Run Benchmark.", "No benchmark yet")
        return
    _render_saved_results()