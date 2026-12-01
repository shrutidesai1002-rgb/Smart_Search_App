"""Tests for pure Benchmark Studio formatting and analysis helpers."""

from io import BytesIO

import pandas as pd
import pytest

from services.benchmark_service import (
    build_case_comparison,
    build_comparison_frame,
    build_headline_metrics,
    build_speedup_frame,
    build_theory_chart_frame,
    build_theory_vs_measured,
    build_time_frame,
    estimate_linear_comparisons,
    filter_results,
    format_time,
    results_to_csv_bytes,
    validate_settings,
)


def _sample_results() -> pd.DataFrame:
    """Build small known result rows for deterministic service tests."""
    return pd.DataFrame(
        [
            {
                "dataset_size": 1000,
                "algorithm": "linear",
                "scenario": "successful",
                "median_time_ns": 1000,
                "median_time_us": 1.0,
                "avg_comparisons": 2.0,
                "max_comparisons": 3,
                "searches_run": 3,
                "successes": 3,
                "failures": 0,
            },
            {
                "dataset_size": 1000,
                "algorithm": "linear",
                "scenario": "unsuccessful",
                "median_time_ns": 2000,
                "median_time_us": 2.0,
                "avg_comparisons": 10.0,
                "max_comparisons": 10,
                "searches_run": 1,
                "successes": 0,
                "failures": 1,
            },
            {
                "dataset_size": 1000,
                "algorithm": "binary",
                "scenario": "successful",
                "median_time_ns": 100,
                "median_time_us": 0.1,
                "avg_comparisons": 2.0,
                "max_comparisons": 3,
                "searches_run": 3,
                "successes": 3,
                "failures": 0,
            },
            {
                "dataset_size": 1000,
                "algorithm": "binary",
                "scenario": "unsuccessful",
                "median_time_ns": 200,
                "median_time_us": 0.2,
                "avg_comparisons": 4.0,
                "max_comparisons": 10,
                "searches_run": 1,
                "successes": 0,
                "failures": 1,
            },
            {
                "dataset_size": 10000,
                "algorithm": "linear",
                "scenario": "successful",
                "median_time_ns": 10000,
                "median_time_us": 10.0,
                "avg_comparisons": 500.0,
                "max_comparisons": 1000,
                "searches_run": 3,
                "successes": 3,
                "failures": 0,
            },
            {
                "dataset_size": 10000,
                "algorithm": "linear",
                "scenario": "unsuccessful",
                "median_time_ns": 20000,
                "median_time_us": 20.0,
                "avg_comparisons": 10000.0,
                "max_comparisons": 10000,
                "searches_run": 1,
                "successes": 0,
                "failures": 1,
            },
            {
                "dataset_size": 10000,
                "algorithm": "binary",
                "scenario": "successful",
                "median_time_ns": 500,
                "median_time_us": 0.5,
                "avg_comparisons": 7.0,
                "max_comparisons": 14,
                "searches_run": 3,
                "successes": 3,
                "failures": 0,
            },
            {
                "dataset_size": 10000,
                "algorithm": "binary",
                "scenario": "unsuccessful",
                "median_time_ns": 800,
                "median_time_us": 0.8,
                "avg_comparisons": 14.0,
                "max_comparisons": 14,
                "searches_run": 1,
                "successes": 0,
                "failures": 1,
            },
        ]
    )


def test_validate_settings_accepts_valid_controls() -> None:
    """Valid size and count settings return no messages."""
    assert validate_settings((1000, 100000), 5, 20, 20) == []


@pytest.mark.parametrize(
    ("sizes", "repeats", "num_found", "num_missing", "message"),
    [
        ((), 5, 20, 20, "Choose at least one"),
        ((1000,), 0, 20, 20, "Repeats must"),
        ((1000,), 16, 20, 20, "Repeats must"),
        ((1000,), 5, 9, 20, "Successful target count"),
        ((1000,), 5, 20, 501, "Unsuccessful target count"),
    ],
)
def test_validate_settings_reports_invalid_controls(
    sizes: tuple[int, ...],
    repeats: int,
    num_found: int,
    num_missing: int,
    message: str,
) -> None:
    """Each invalid control is described without starting a benchmark."""
    errors = validate_settings(sizes, repeats, num_found, num_missing)

    assert any(message in error for error in errors)


@pytest.mark.parametrize(
    ("nanoseconds", "unit"),
    [(250, "ns"), (1000, "µs"), (1_000_000, "ms")],
)
def test_format_time_uses_readable_units(nanoseconds: int, unit: str) -> None:
    """Nanoseconds are rendered in a sensible unit at each scale."""
    assert unit in format_time(nanoseconds)


def test_format_time_rejects_negative_values() -> None:
    """Negative elapsed time is not a valid measurement."""
    with pytest.raises(ValueError, match="cannot be negative"):
        format_time(-1)


def test_filter_results_selects_each_scenario_without_mutating_input() -> None:
    """Each scenario returns a copy and Both retains every row."""
    results = _sample_results()
    original = results.copy(deep=True)

    successful = filter_results(results, "successful")
    unsuccessful = filter_results(results, "unsuccessful")
    both = filter_results(results, "both")

    assert set(successful["scenario"]) == {"successful"}
    assert set(unsuccessful["scenario"]) == {"unsuccessful"}
    assert len(both) == len(results)
    successful.loc[:, "avg_comparisons"] = 0
    pd.testing.assert_frame_equal(results, original)


def test_build_time_frame_has_positive_values_and_expected_columns() -> None:
    """Time chart values remain positive even for zero or negative source values."""
    results = pd.DataFrame(
        {
            "dataset_size": [1000, 1000],
            "algorithm": ["linear", "binary"],
            "scenario": ["successful", "successful"],
            "median_time_us": [0, -2],
        }
    )

    frame = build_time_frame(results)

    assert list(frame.columns) == ["dataset_size", "algorithm", "scenario", "value"]
    assert (frame["value"] > 0).all()
    assert frame["value"].tolist() == [0.001, 0.001]


def test_build_comparison_frame_has_tidy_expected_columns() -> None:
    """Comparison chart rows retain dataset, algorithm, and scenario labels."""
    results = _sample_results().head(2)

    frame = build_comparison_frame(results)

    assert list(frame.columns) == ["dataset_size", "algorithm", "scenario", "value"]
    assert frame["value"].tolist() == [2.0, 10.0]


def test_build_theory_vs_measured_uses_weighted_means_and_correct_theory() -> None:
    """Theoretical values use floor(log2(n)) + 1 and n, not measured timings."""
    results = _sample_results().iloc[:4].copy()

    frame = build_theory_vs_measured(results)
    binary_row = frame.loc[frame["algorithm"].eq("binary")].iloc[0]
    linear_row = frame.loc[frame["algorithm"].eq("linear")].iloc[0]

    assert list(frame.columns) == [
        "dataset_size",
        "algorithm",
        "measured_comparisons",
        "theoretical_comparisons",
    ]
    assert binary_row["measured_comparisons"] == pytest.approx(2.5)
    assert binary_row["theoretical_comparisons"] == 10
    assert linear_row["measured_comparisons"] == pytest.approx(4.0)
    assert linear_row["theoretical_comparisons"] == 1000


def test_build_theory_chart_frame_has_measured_and_theory_series() -> None:
    """The Plotly-ready frame labels both kinds of comparison curves."""
    frame = build_theory_chart_frame(_sample_results().iloc[:4])

    assert list(frame.columns) == [
        "dataset_size",
        "algorithm",
        "curve",
        "comparisons",
    ]
    assert set(frame["curve"]) == {"Measured", "Worst-case theory"}
    assert len(frame) == 4


def test_build_speedup_frame_returns_one_ratio_per_dataset_size() -> None:
    """The speedup chart uses the Stage 3 weighted summary for every size."""
    frame = build_speedup_frame(_sample_results())

    assert list(frame.columns) == ["dataset_size", "speedup_ratio"]
    assert frame["dataset_size"].tolist() == [1000, 10000]
    assert (frame["speedup_ratio"] > 0).all()


def test_build_headline_metrics_uses_largest_size_and_known_ratios() -> None:
    """Headline ratios and weighted averages come from the largest actual run."""
    metrics = build_headline_metrics(_sample_results())

    assert metrics["dataset_size"] == 10000
    assert metrics["speedup_ratio"] == pytest.approx(12500 / 575)
    assert metrics["comparison_reduction_ratio"] == pytest.approx(1 - 8.75 / 2875)
    assert metrics["linear_avg_comparisons"] == pytest.approx(2875.0)
    assert metrics["binary_avg_comparisons"] == pytest.approx(8.75)


def test_build_headline_metrics_returns_none_values_for_missing_data() -> None:
    """Empty or incomplete frames produce a safe all-None headline result."""
    empty_metrics = build_headline_metrics(pd.DataFrame())
    incomplete_metrics = build_headline_metrics(pd.DataFrame({"dataset_size": [1000]}))

    assert all(value is None for value in empty_metrics.values())
    assert all(value is None for value in incomplete_metrics.values())


def test_results_to_csv_bytes_round_trips_with_pandas() -> None:
    """The download bytes can be read back into the same result table."""
    results = _sample_results()

    restored = pd.read_csv(BytesIO(results_to_csv_bytes(results)))

    pd.testing.assert_frame_equal(restored, results)


def test_build_case_comparison_reports_real_special_case_comparisons() -> None:
    """Best and worst target examples call the existing search implementations."""
    cases = build_case_comparison(1000, seed=9)
    best = cases.loc[cases["case"].eq("Binary best target")].set_index("algorithm")
    worst = cases.loc[cases["case"].eq("Linear worst target")].set_index("algorithm")

    assert best.loc["binary", "comparisons"] == 1
    assert best.loc["binary", "index"] == 499
    assert worst.loc["linear", "comparisons"] == 1000
    assert worst.loc["linear", "index"] == 999


def test_build_case_comparison_adds_weighted_average_from_successful_run_rows() -> None:
    """Average example counts are weighted from the run's successful results."""
    cases = build_case_comparison(1000, seed=9, results=_sample_results())
    average_rows = cases.loc[cases["case"].eq("Average successful searches")]

    assert set(average_rows["algorithm"]) == {"linear", "binary"}
    assert set(average_rows["comparisons"]) == {2.0}


def test_estimate_linear_comparisons_includes_warmup_and_special_targets() -> None:
    """The workload estimate counts target calls plus one warm-up per search."""
    assert estimate_linear_comparisons((1000,), 2, 10, 10) == 1000 * 22 * 3