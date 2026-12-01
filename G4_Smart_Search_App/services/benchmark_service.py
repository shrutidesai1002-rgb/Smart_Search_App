"""Pure result formatting and analysis helpers for Benchmark Studio."""

import platform
import sys
import time
from collections.abc import Callable, Sequence

import pandas as pd

from benchmark import (
    BENCHMARK_EXPLANATIONS as EXPLANATIONS,
    build_targets,
    generate_synthetic_keys,
    run_benchmark,
    summarize_results,
    theoretical_curve,
)
from search_algorithms import binary_search, linear_search


ALLOWED_SIZES = (1000, 10000, 50000, 100000)
RESULT_COLUMNS = (
    "dataset_size",
    "algorithm",
    "scenario",
    "median_time_ns",
    "median_time_us",
    "avg_comparisons",
    "max_comparisons",
    "searches_run",
    "successes",
    "failures",
)


def validate_settings(
    sizes: Sequence[int], repeats: int, num_found: int, num_missing: int
) -> list[str]:
    """Return plain-language errors for benchmark controls before a run starts."""
    errors: list[str] = []
    if not sizes:
        errors.append("Choose at least one dataset size.")
    elif any(size not in ALLOWED_SIZES for size in sizes):
        errors.append("Choose dataset sizes from 1,000, 10,000, 50,000, and 100,000.")
    elif len(set(sizes)) != len(sizes):
        errors.append("Do not select a dataset size more than once.")

    if isinstance(repeats, bool) or not isinstance(repeats, int) or not 1 <= repeats <= 15:
        errors.append("Repeats must be between 1 and 15.")
    if isinstance(num_found, bool) or not isinstance(num_found, int) or not 10 <= num_found <= 500:
        errors.append("Successful target count must be between 10 and 500.")
    if isinstance(num_missing, bool) or not isinstance(num_missing, int) or not 10 <= num_missing <= 500:
        errors.append("Unsuccessful target count must be between 10 and 500.")
    return errors


def run_benchmark_session(
    sizes: Sequence[int],
    repeats: int,
    num_found: int,
    num_missing: int,
    seed: int,
    progress_callback: Callable[[int, int], None] | None = None,
) -> pd.DataFrame:
    """Validate settings, then delegate the actual timing run to Stage 3."""
    errors = validate_settings(sizes, repeats, num_found, num_missing)
    if errors:
        raise ValueError(" ".join(errors))
    return run_benchmark(
        sizes=sizes,
        repeats=repeats,
        num_found=num_found,
        num_missing=num_missing,
        seed=seed,
        progress_callback=progress_callback,
    )


def format_time(nanoseconds: int | float) -> str:
    """Display nanoseconds as nanoseconds, microseconds, or milliseconds."""
    value = float(nanoseconds)
    if value < 0:
        raise ValueError("Elapsed time cannot be negative.")
    if value < 1000:
        return f"{value:.3g} ns"
    if value < 1_000_000:
        return f"{value / 1000:.3g} µs"
    return f"{value / 1_000_000:.3g} ms"


def _require_columns(dataframe: pd.DataFrame, required: Sequence[str]) -> None:
    """Raise a readable error when a result frame lacks fields a helper needs."""
    missing = [column for column in required if column not in dataframe.columns]
    if missing:
        raise ValueError(f"Benchmark results are missing columns: {', '.join(missing)}.")


def filter_results(dataframe: pd.DataFrame, scenario: str) -> pd.DataFrame:
    """Return a copy containing successful rows, unsuccessful rows, or both."""
    normalized_scenario = scenario.strip().casefold()
    if normalized_scenario not in {"successful", "unsuccessful", "both"}:
        raise ValueError("Scenario must be Successful, Unsuccessful, or Both.")
    if dataframe.empty:
        return dataframe.copy(deep=True)
    _require_columns(dataframe, ("scenario",))
    if normalized_scenario == "both":
        return dataframe.copy(deep=True)
    return dataframe.loc[dataframe["scenario"].eq(normalized_scenario)].copy(deep=True)


def build_time_frame(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Make a tidy chart frame of median time in microseconds."""
    _require_columns(dataframe, ("dataset_size", "algorithm", "scenario"))
    if "median_time_us" in dataframe.columns:
        time_values = pd.to_numeric(dataframe["median_time_us"], errors="coerce")
    elif "median_time_ns" in dataframe.columns:
        time_values = pd.to_numeric(dataframe["median_time_ns"], errors="coerce") / 1000
    else:
        raise ValueError("Benchmark results need median_time_us or median_time_ns.")

    frame = dataframe[["dataset_size", "algorithm", "scenario"]].copy()
    # Keep zero or invalid times positive so a logarithmic axis remains defined.
    frame["value"] = time_values.fillna(0).clip(lower=0.001).astype("float64")
    return frame


def build_comparison_frame(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Make a tidy chart frame of average comparison counts."""
    _require_columns(
        dataframe, ("dataset_size", "algorithm", "scenario", "avg_comparisons")
    )
    frame = dataframe[["dataset_size", "algorithm", "scenario"]].copy()
    frame["value"] = pd.to_numeric(
        dataframe["avg_comparisons"], errors="coerce"
    ).fillna(0).astype("float64")
    return frame


def build_theory_vs_measured(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Join weighted measured comparisons with each algorithm's worst-case theory."""
    _require_columns(
        dataframe,
        ("dataset_size", "algorithm", "avg_comparisons", "searches_run"),
    )
    if dataframe.empty:
        return pd.DataFrame(
            columns=(
                "dataset_size",
                "algorithm",
                "measured_comparisons",
                "theoretical_comparisons",
            )
        )

    weighted_rows: list[dict[str, int | float | str]] = []
    for (size, algorithm), group in dataframe.groupby(
        ["dataset_size", "algorithm"], sort=True
    ):
        weights = pd.to_numeric(group["searches_run"], errors="coerce").fillna(0)
        comparisons = pd.to_numeric(
            group["avg_comparisons"], errors="coerce"
        ).fillna(0)
        total_searches = float(weights.sum())
        measured = (
            float((comparisons * weights).sum() / total_searches)
            if total_searches
            else 0.0
        )
        weighted_rows.append(
            {
                "dataset_size": int(size),
                "algorithm": str(algorithm),
                "measured_comparisons": measured,
            }
        )

    sizes = sorted({int(row["dataset_size"]) for row in weighted_rows})
    theory = theoretical_curve(sizes).set_index("n")
    for row in weighted_rows:
        size = int(row["dataset_size"])
        algorithm = str(row["algorithm"])
        if algorithm == "binary":
            row["theoretical_comparisons"] = int(
                theory.loc[size, "binary_worst_case_comparisons"]
            )
        elif algorithm == "linear":
            row["theoretical_comparisons"] = int(
                theory.loc[size, "linear_worst_case_comparisons"]
            )
        else:
            row["theoretical_comparisons"] = 0

    return pd.DataFrame.from_records(
        weighted_rows,
        columns=(
            "dataset_size",
            "algorithm",
            "measured_comparisons",
            "theoretical_comparisons",
        ),
    )


def build_theory_chart_frame(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Return long-form measured and theoretical comparison lines for Plotly."""
    theory = build_theory_vs_measured(dataframe)
    if theory.empty:
        return pd.DataFrame(
            columns=("dataset_size", "algorithm", "curve", "comparisons")
        )
    chart_frame = theory.melt(
        id_vars=("dataset_size", "algorithm"),
        value_vars=("measured_comparisons", "theoretical_comparisons"),
        var_name="curve",
        value_name="comparisons",
    )
    chart_frame["curve"] = chart_frame["curve"].replace(
        {
            "measured_comparisons": "Measured",
            "theoretical_comparisons": "Worst-case theory",
        }
    )
    return chart_frame


def _empty_headline_metrics() -> dict[str, int | float | None]:
    """Return an all-None headline result when there is no complete run."""
    return {
        "dataset_size": None,
        "speedup_ratio": None,
        "comparison_reduction_ratio": None,
        "binary_avg_comparisons": None,
        "linear_avg_comparisons": None,
    }


def build_headline_metrics(dataframe: pd.DataFrame) -> dict[str, int | float | None]:
    """Calculate speedup and comparisons at the largest size, or return None values."""
    if dataframe.empty:
        return _empty_headline_metrics()
    try:
        summary = summarize_results(dataframe)
    except (KeyError, TypeError, ValueError):
        return _empty_headline_metrics()
    if summary.empty:
        return _empty_headline_metrics()

    largest = summary.sort_values("dataset_size").iloc[-1]
    return {
        "dataset_size": int(largest["dataset_size"]),
        "speedup_ratio": float(largest["speedup_ratio"]),
        "comparison_reduction_ratio": float(largest["comparison_reduction_ratio"]),
        "binary_avg_comparisons": float(largest["binary_avg_comparisons"]),
        "linear_avg_comparisons": float(largest["linear_avg_comparisons"]),
    }


def build_speedup_frame(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Return the measured linear-to-binary time ratio at each dataset size."""
    if dataframe.empty:
        return pd.DataFrame(columns=("dataset_size", "speedup_ratio"))
    summary = summarize_results(dataframe)
    return summary[["dataset_size", "speedup_ratio"]].copy(deep=True)


def results_to_csv_bytes(dataframe: pd.DataFrame) -> bytes:
    """Encode the current results as downloadable UTF-8 CSV data."""
    return dataframe.to_csv(index=False).encode("utf-8")


def build_case_comparison(
    size: int, seed: int = 42, results: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Measure best/worst targets and optionally add the actual successful-run average."""
    keys = generate_synthetic_keys(size, seed=seed)
    targets = build_targets(keys, num_found=0, num_missing=0, seed=seed)
    cases = (
        ("Binary best target", str(targets["best"])),
        ("Linear worst target", str(targets["worst_linear"])),
    )
    rows: list[dict[str, int | str]] = []
    for case_name, target in cases:
        for algorithm_name, search_function in (
            ("binary", binary_search),
            ("linear", linear_search),
        ):
            index, comparisons = search_function(keys, target)
            rows.append(
                {
                    "case": case_name,
                    "target": target,
                    "algorithm": algorithm_name,
                    "index": index,
                    "comparisons": comparisons,
                }
            )
    if results is not None and not results.empty:
        _require_columns(
            results,
            ("dataset_size", "algorithm", "scenario", "avg_comparisons", "searches_run"),
        )
        successful = results.loc[
            results["dataset_size"].eq(size) & results["scenario"].eq("successful")
        ]
        for algorithm_name in ("binary", "linear"):
            algorithm_rows = successful.loc[
                successful["algorithm"].eq(algorithm_name)
            ]
            total_searches = float(algorithm_rows["searches_run"].sum())
            if total_searches:
                average_comparisons = float(
                    (
                        algorithm_rows["avg_comparisons"]
                        * algorithm_rows["searches_run"]
                    ).sum()
                    / total_searches
                )
                rows.append(
                    {
                        "case": "Average successful searches",
                        "target": "Measured successful scenario",
                        "algorithm": algorithm_name,
                        "index": None,
                        "comparisons": average_comparisons,
                    }
                )
    return pd.DataFrame.from_records(
        rows, columns=("case", "target", "algorithm", "index", "comparisons")
    )


def build_run_details(
    sizes: Sequence[int], repeats: int, num_found: int, num_missing: int, seed: int
) -> dict[str, object]:
    """Collect runtime and timer metadata to make a benchmark run reproducible."""
    clock = time.get_clock_info("perf_counter")
    return {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "perf_counter_resolution_ns": clock.resolution * 1_000_000_000,
        "repeats": repeats,
        "seed": seed,
        "sizes": list(sizes),
        "num_found": num_found,
        "num_missing": num_missing,
    }


def estimate_linear_comparisons(
    sizes: Sequence[int], repeats: int, num_found: int, num_missing: int
) -> int:
    """Estimate an upper-bound linear workload, including warm-ups and special hits."""
    searches_per_size = num_found + num_missing + 2
    return sum(size * searches_per_size * (repeats + 1) for size in sizes)