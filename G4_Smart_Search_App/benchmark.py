"""Measure manual search algorithms separately from data preparation."""

import random
import statistics
import time
from collections.abc import Callable, Sequence

import pandas as pd

from search_algorithms import binary_search, is_sorted, linear_search


BENCHMARK_COLUMNS = (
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

SUMMARY_COLUMNS = (
    "dataset_size",
    "linear_weighted_time_ns",
    "binary_weighted_time_ns",
    "speedup_ratio",
    "linear_avg_comparisons",
    "binary_avg_comparisons",
    "comparison_reduction_ratio",
)

BENCHMARK_EXPLANATIONS = [
    "Python interpreter overhead adds work around each comparison.",
    "CPU caching can make recently accessed data faster to read.",
    "Timer resolution and timer-call overhead affect very short searches.",
    "For small datasets, fixed costs can matter more than the growth rate.",
    "Operating-system scheduling can briefly pause one measurement.",
    "Comparing strings can cost more than comparing simple numbers.",
]

SearchFunction = Callable[[Sequence[object], object], tuple[int, int]]


def generate_synthetic_keys(n: int, seed: int = 42) -> list[str]:
    """Create n reproducible, sorted, unique keys with even numeric IDs.

    The sequence is deterministic without random choices; seed is accepted so
    this function has the same reproducible-data interface as target building.
    """
    del seed
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer.")

    keys = [f"user_{2 * (index + 1):06d}" for index in range(n)]
    if not is_sorted(keys):
        raise ValueError("Generated keys are not in normalized sorted order.")
    if len(set(keys)) != n:
        raise ValueError("Generated keys are not unique.")

    return keys


def _validate_generated_keys(keys: Sequence[str]) -> None:
    """Check that keys are the complete sorted even-ID sequence we expect."""
    if len(keys) < 2:
        raise ValueError(
            "At least two keys are required to create in-range missing targets."
        )
    if list(keys) != generate_synthetic_keys(len(keys)):
        raise ValueError(
            "keys must be the sorted even-ID sequence from generate_synthetic_keys."
        )


def _validate_count(value: int, label: str) -> None:
    """Raise a clear error when a target or repeat count is invalid."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer.")


def build_targets(
    keys: Sequence[str],
    num_found: int = 100,
    num_missing: int = 100,
    seed: int = 42,
) -> dict[str, list[str] | str]:
    """Build repeatable successful, unsuccessful, best, and worst targets.

    Successful keys show typical searches; missing odd IDs test unsuccessful
    searches inside the data range. The middle key is binary search's best case,
    while the final key is linear search's worst successful case.
    """
    _validate_count(num_found, "num_found")
    _validate_count(num_missing, "num_missing")
    _validate_generated_keys(keys)

    possible_missing_count = len(keys) - 1
    if num_missing > possible_missing_count:
        raise ValueError(
            "num_missing cannot exceed the number of odd IDs between the keys."
        )

    generator = random.Random(seed)
    found_targets = generator.choices(list(keys), k=num_found)

    first_id = int(keys[0].rsplit("_", maxsplit=1)[1])
    last_id = int(keys[-1].rsplit("_", maxsplit=1)[1])
    missing_ids = generator.sample(
        range(first_id + 1, last_id, 2), num_missing
    )
    missing_targets = [f"user_{identifier:06d}" for identifier in missing_ids]

    # Even dataset IDs cannot equal an odd ID strictly between their bounds.
    for target in missing_targets:
        identifier = int(target.rsplit("_", maxsplit=1)[1])
        if identifier % 2 == 0 or not first_id < identifier < last_id:
            raise ValueError("Generated missing target is not an in-range odd ID.")

    return {
        "found": found_targets,
        "missing": missing_targets,
        "best": keys[(len(keys) - 1) // 2],
        "worst_linear": keys[-1],
    }


def time_single_search(
    func: SearchFunction,
    keys: Sequence[str],
    target: str,
    repeats: int = 5,
) -> tuple[int, int, bool]:
    """Warm up, time only repeated searches, and return median time and result."""
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise ValueError("repeats must be a positive integer.")

    # Warm-up runs before the timer to reduce one-time interpreter effects.
    func(keys, target)
    durations: list[int] = []
    comparisons = 0
    found = False

    for _ in range(repeats):
        start_time = time.perf_counter_ns()
        index, comparisons = func(keys, target)
        durations.append(time.perf_counter_ns() - start_time)
        found = index != -1

    # The median is less affected than the mean by occasional OS scheduling spikes.
    median_ns = int(statistics.median(durations))
    return median_ns, comparisons, found


def _sample_successful_targets(
    keys: Sequence[str],
    count: int,
    excluded_first: str,
    excluded_second: str,
    seed: int,
) -> list[str]:
    """Sample successful keys without repeating either special-case target."""
    available_keys = [
        key
        for key in keys
        if key != excluded_first and key != excluded_second
    ]
    if count > 0 and not available_keys:
        raise ValueError(
            "At least one non-special key is required when num_found is positive."
        )

    return random.Random(seed).choices(available_keys, k=count)


def _benchmark_frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    """Build a result DataFrame with predictable numeric column types."""
    dataframe = pd.DataFrame.from_records(rows, columns=BENCHMARK_COLUMNS)
    integer_columns = (
        "dataset_size",
        "median_time_ns",
        "max_comparisons",
        "searches_run",
        "successes",
        "failures",
    )
    for column in integer_columns:
        dataframe[column] = dataframe[column].astype("int64")

    dataframe["median_time_us"] = dataframe["median_time_us"].astype("float64")
    dataframe["avg_comparisons"] = dataframe["avg_comparisons"].astype("float64")
    return dataframe


def run_benchmark(
    sizes: Sequence[int] = (1000, 10000, 50000, 100000),
    repeats: int = 5,
    num_found: int = 20,
    num_missing: int = 20,
    seed: int = 42,
    progress_callback: Callable[[int, int], None] | None = None,
) -> pd.DataFrame:
    """Compare both manual searches on identical prebuilt datasets and targets.

    The default target counts are 20 successful and 20 unsuccessful targets
    per size to keep the 100,000-item linear-search workload practical.
    """
    if not sizes:
        raise ValueError("sizes must contain at least one dataset size.")
    if any(isinstance(size, bool) or not isinstance(size, int) or size < 2 for size in sizes):
        raise ValueError("Every dataset size must be an integer of at least two.")
    if len(set(sizes)) != len(sizes):
        raise ValueError("sizes must not contain duplicate dataset sizes.")
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise ValueError("repeats must be a positive integer.")
    _validate_count(num_found, "num_found")
    _validate_count(num_missing, "num_missing")

    algorithms: tuple[tuple[str, SearchFunction], ...] = (
        ("linear", linear_search),
        ("binary", binary_search),
    )
    total_rows = len(sizes) * len(algorithms) * 2
    completed_rows = 0
    rows: list[dict[str, object]] = []

    for size in sizes:
        # Generate and sort once, outside every timer; both algorithms share it.
        keys = generate_synthetic_keys(size, seed=seed)
        targets = build_targets(
            keys,
            num_found=0,
            num_missing=num_missing,
            seed=seed + size,
        )
        best_target = targets["best"]
        worst_target = targets["worst_linear"]
        if not isinstance(best_target, str) or not isinstance(worst_target, str):
            raise ValueError("Special search targets must be strings.")

        random_successes = _sample_successful_targets(
            keys,
            count=num_found,
            excluded_first=best_target,
            excluded_second=worst_target,
            seed=seed + size,
        )
        successful_targets = random_successes + [best_target, worst_target]
        missing_targets = targets["missing"]
        if not isinstance(missing_targets, list):
            raise ValueError("Missing search targets must be a list.")

        scenarios = (
            ("successful", successful_targets),
            ("unsuccessful", missing_targets),
        )

        for algorithm_name, search_function in algorithms:
            for scenario_name, scenario_targets in scenarios:
                target_times: list[int] = []
                comparison_counts: list[int] = []
                successes = 0
                failures = 0

                for target in scenario_targets:
                    # These counts, unlike timing, do not depend on hardware or OS.
                    median_ns, comparisons, found = time_single_search(
                        search_function, keys, target, repeats=repeats
                    )
                    target_times.append(median_ns)
                    comparison_counts.append(comparisons)
                    if found:
                        successes += 1
                    else:
                        failures += 1

                searches_run = len(scenario_targets)
                median_time_ns = (
                    int(statistics.median(target_times)) if target_times else 0
                )
                average_comparisons = (
                    statistics.mean(comparison_counts) if comparison_counts else 0.0
                )
                maximum_comparisons = max(comparison_counts, default=0)
                rows.append(
                    {
                        "dataset_size": size,
                        "algorithm": algorithm_name,
                        "scenario": scenario_name,
                        "median_time_ns": median_time_ns,
                        "median_time_us": median_time_ns / 1000,
                        "avg_comparisons": average_comparisons,
                        "max_comparisons": maximum_comparisons,
                        "searches_run": searches_run,
                        "successes": successes,
                        "failures": failures,
                    }
                )

                completed_rows += 1
                if progress_callback is not None:
                    progress_callback(completed_rows, total_rows)

    return _benchmark_frame(rows)


def theoretical_curve(sizes: Sequence[int]) -> pd.DataFrame:
    """Return worst-case comparison counts, separate from measured timings."""
    rows: list[dict[str, int]] = []
    for size in sizes:
        if isinstance(size, bool) or not isinstance(size, int) or size < 1:
            raise ValueError("Every theoretical dataset size must be a positive integer.")
        rows.append(
            {
                "n": size,
                "binary_worst_case_comparisons": size.bit_length(),
                "linear_worst_case_comparisons": size,
            }
        )

    dataframe = pd.DataFrame.from_records(
        rows,
        columns=(
            "n",
            "binary_worst_case_comparisons",
            "linear_worst_case_comparisons",
        ),
    )
    for column in dataframe.columns:
        dataframe[column] = dataframe[column].astype("int64")
    return dataframe


def summarize_results(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Summarize measured speedup and comparison reduction for each size.

    Scenario comparison averages are weighted by searches_run. The speedup is
    the linear-to-binary ratio of search-count-weighted scenario medians. The
    comparison reduction ratio is 1 - (binary weighted comparisons / linear
    weighted comparisons), so a value of 0.9 means 90% fewer comparisons.
    """
    required_columns = {
        "dataset_size",
        "algorithm",
        "median_time_ns",
        "avg_comparisons",
        "searches_run",
    }
    missing_columns = required_columns.difference(dataframe.columns)
    if missing_columns:
        raise ValueError(
            "Benchmark results are missing columns: "
            + ", ".join(sorted(missing_columns))
        )

    summary_rows: list[dict[str, int | float]] = []
    for size, size_rows in dataframe.groupby("dataset_size", sort=True):
        algorithm_rows: dict[str, tuple[float, float]] = {}
        for algorithm_name in ("linear", "binary"):
            selected = size_rows.loc[size_rows["algorithm"].eq(algorithm_name)]
            total_searches = int(selected["searches_run"].sum())
            if total_searches == 0:
                raise ValueError(
                    f"No searches are available for {algorithm_name} at size {size}."
                )

            # Weight scenario summaries so scenarios with more searches count more.
            weighted_time = float(
                (selected["median_time_ns"] * selected["searches_run"]).sum()
                / total_searches
            )
            weighted_comparisons = float(
                (selected["avg_comparisons"] * selected["searches_run"]).sum()
                / total_searches
            )
            algorithm_rows[algorithm_name] = (weighted_time, weighted_comparisons)

        linear_time, linear_comparisons = algorithm_rows["linear"]
        binary_time, binary_comparisons = algorithm_rows["binary"]
        speedup_ratio = linear_time / binary_time if binary_time else 0.0
        comparison_reduction = (
            1.0 - binary_comparisons / linear_comparisons
            if linear_comparisons
            else 0.0
        )
        summary_rows.append(
            {
                "dataset_size": int(size),
                "linear_weighted_time_ns": linear_time,
                "binary_weighted_time_ns": binary_time,
                "speedup_ratio": speedup_ratio,
                "linear_avg_comparisons": linear_comparisons,
                "binary_avg_comparisons": binary_comparisons,
                "comparison_reduction_ratio": comparison_reduction,
            }
        )

    summary = pd.DataFrame.from_records(summary_rows, columns=SUMMARY_COLUMNS)
    summary["dataset_size"] = summary["dataset_size"].astype("int64")
    for column in SUMMARY_COLUMNS[1:]:
        summary[column] = summary[column].astype("float64")
    return summary