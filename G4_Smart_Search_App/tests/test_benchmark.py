"""Tests for the benchmark engine using small, repeatable datasets."""

import math
from collections.abc import Callable

import pandas as pd
import pytest

from benchmark import (
    BENCHMARK_COLUMNS,
    BENCHMARK_EXPLANATIONS,
    SUMMARY_COLUMNS,
    build_targets,
    generate_synthetic_keys,
    run_benchmark,
    summarize_results,
    theoretical_curve,
    time_single_search,
)
from search_algorithms import binary_search, is_sorted, linear_search


def test_generate_synthetic_keys_are_sorted_unique_and_reproducible() -> None:
    """Generated keys have even IDs, requested length, and stable output."""
    first = generate_synthetic_keys(100, seed=17)
    second = generate_synthetic_keys(100, seed=17)

    assert len(first) == 100
    assert is_sorted(first)
    assert len(set(first)) == 100
    assert first == second
    assert first[0] == "user_000002"
    assert first[-1] == "user_000200"


def test_generate_synthetic_keys_rejects_negative_size() -> None:
    """A negative count is rejected instead of silently creating no data."""
    with pytest.raises(ValueError, match="non-negative integer"):
        generate_synthetic_keys(-1)


def test_build_targets_contains_existing_and_in_range_missing_keys() -> None:
    """Targets include random hits, odd-ID misses, and both special cases."""
    keys = generate_synthetic_keys(100, seed=12)

    targets = build_targets(keys, num_found=10, num_missing=10, seed=29)

    assert len(targets["found"]) == 10
    assert set(targets["found"]).issubset(set(keys))
    assert len(targets["missing"]) == 10
    assert set(targets["missing"]).isdisjoint(set(keys))
    for missing_target in targets["missing"]:
        identifier = int(missing_target.rsplit("_", maxsplit=1)[1])
        assert identifier % 2 == 1
        assert keys[0] < missing_target < keys[-1]
    assert targets["best"] == keys[(len(keys) - 1) // 2]
    assert targets["worst_linear"] == keys[-1]


def test_build_targets_rejects_impossible_in_range_missing_requests() -> None:
    """A one-key list cannot provide an in-range odd missing target."""
    with pytest.raises(ValueError, match="At least two keys"):
        build_targets(generate_synthetic_keys(1), num_missing=1)

    with pytest.raises(ValueError, match="cannot exceed"):
        build_targets(generate_synthetic_keys(2), num_missing=2)


def test_binary_search_comparisons_stay_within_the_logarithmic_bound() -> None:
    """Every generated hit, miss, and best/worst target respects the bound."""
    keys = generate_synthetic_keys(1000)
    targets = build_targets(keys, num_found=20, num_missing=20, seed=91)
    all_targets = (
        targets["found"]
        + targets["missing"]
        + [targets["best"], targets["worst_linear"]]
    )
    maximum = math.floor(math.log2(len(keys))) + 1

    for target in all_targets:
        _, comparisons = binary_search(keys, target)
        assert comparisons <= maximum


def test_linear_search_last_and_missing_targets_use_n_comparisons() -> None:
    """Linear search checks every item for the final key and for a miss."""
    keys = generate_synthetic_keys(100)
    missing_target = "user_000101"

    last_index, last_comparisons = linear_search(keys, keys[-1])
    missing_index, missing_comparisons = linear_search(keys, missing_target)

    assert last_index == len(keys) - 1
    assert last_comparisons == len(keys)
    assert missing_index == -1
    assert missing_comparisons == len(keys)


def test_time_single_search_returns_positive_median_and_found_flag() -> None:
    """One helper call reports a real duration, comparisons, and search outcome."""
    keys = generate_synthetic_keys(100)

    median_ns, comparisons, found = time_single_search(
        binary_search, keys, keys[-1], repeats=3
    )
    missing_median_ns, _, missing_found = time_single_search(
        binary_search, keys, "user_000101", repeats=3
    )

    assert median_ns > 0
    assert comparisons > 0
    assert found is True
    assert missing_median_ns > 0
    assert missing_found is False


def test_run_benchmark_returns_expected_rows_and_numeric_columns() -> None:
    """Each size has one row per algorithm and scenario with consistent counts."""
    progress: list[tuple[int, int]] = []

    results = run_benchmark(
        sizes=(100, 1000),
        repeats=1,
        num_found=3,
        num_missing=3,
        seed=7,
        progress_callback=lambda done, total: progress.append((done, total)),
    )

    assert list(results.columns) == list(BENCHMARK_COLUMNS)
    assert len(results) == 2 * 2 * 2
    assert set(results["dataset_size"]) == {100, 1000}
    assert set(results["algorithm"]) == {"linear", "binary"}
    assert set(results["scenario"]) == {"successful", "unsuccessful"}
    assert pd.api.types.is_integer_dtype(results["median_time_ns"])
    assert pd.api.types.is_float_dtype(results["median_time_us"])
    assert pd.api.types.is_float_dtype(results["avg_comparisons"])
    assert pd.api.types.is_integer_dtype(results["searches_run"])

    for row in results.itertuples(index=False):
        assert row.successes + row.failures == row.searches_run
        if row.scenario == "successful":
            assert row.failures == 0
        else:
            assert row.successes == 0

    assert progress[-1] == (len(results), len(results))


def test_run_benchmark_does_not_duplicate_special_targets_in_random_hits() -> None:
    """Successful test runs include two distinct special targets plus random hits."""
    results = run_benchmark(
        sizes=(100,), repeats=1, num_found=5, num_missing=2, seed=41
    )
    successful_rows = results.loc[results["scenario"].eq("successful")]

    assert set(successful_rows["searches_run"]) == {7}
    assert (successful_rows["successes"] == 7).all()


def test_theoretical_curve_uses_unambiguous_comparison_columns() -> None:
    """Theory counts remain separate from measured benchmark timings."""
    curve = theoretical_curve((1, 8, 1000))

    assert list(curve.columns) == [
        "n",
        "binary_worst_case_comparisons",
        "linear_worst_case_comparisons",
    ]
    assert curve["binary_worst_case_comparisons"].tolist() == [1, 4, 10]
    assert curve["linear_worst_case_comparisons"].tolist() == [1, 8, 1000]
    assert all(pd.api.types.is_integer_dtype(curve[column]) for column in curve)


def test_summarize_results_weights_comparisons_by_search_count() -> None:
    """Scenario comparison averages use search counts rather than equal weights."""
    results = pd.DataFrame(
        [
            {
                "dataset_size": 10,
                "algorithm": "linear",
                "scenario": "successful",
                "median_time_ns": 100,
                "avg_comparisons": 2.0,
                "searches_run": 9,
            },
            {
                "dataset_size": 10,
                "algorithm": "linear",
                "scenario": "unsuccessful",
                "median_time_ns": 200,
                "avg_comparisons": 10.0,
                "searches_run": 1,
            },
            {
                "dataset_size": 10,
                "algorithm": "binary",
                "scenario": "successful",
                "median_time_ns": 10,
                "avg_comparisons": 2.0,
                "searches_run": 9,
            },
            {
                "dataset_size": 10,
                "algorithm": "binary",
                "scenario": "unsuccessful",
                "median_time_ns": 20,
                "avg_comparisons": 4.0,
                "searches_run": 1,
            },
        ]
    )

    summary = summarize_results(results)

    assert list(summary.columns) == list(SUMMARY_COLUMNS)
    assert summary.loc[0, "linear_avg_comparisons"] == pytest.approx(2.8)
    assert summary.loc[0, "binary_avg_comparisons"] == pytest.approx(2.2)
    assert summary.loc[0, "speedup_ratio"] == pytest.approx(10.0)
    assert summary.loc[0, "comparison_reduction_ratio"] == pytest.approx(
        1.0 - 2.2 / 2.8
    )


def test_benchmark_explanations_cover_common_measurement_differences() -> None:
    """The UI can later explain common reasons measurements vary from theory."""
    explanation_text = " ".join(BENCHMARK_EXPLANATIONS).casefold()

    assert len(BENCHMARK_EXPLANATIONS) >= 5
    assert "interpreter" in explanation_text
    assert "caching" in explanation_text
    assert "timer" in explanation_text
    assert "scheduling" in explanation_text


def test_binary_is_faster_than_linear_at_100000_keys() -> None:
    """The large-input timing check measures both algorithms on the same data."""
    results = run_benchmark(
        sizes=(100000,),
        repeats=1,
        num_found=5,
        num_missing=5,
        seed=11,
    )
    successful = results.loc[results["scenario"].eq("successful")].set_index(
        "algorithm"
    )

    assert successful.loc["binary", "median_time_ns"] < successful.loc[
        "linear", "median_time_ns"
    ]