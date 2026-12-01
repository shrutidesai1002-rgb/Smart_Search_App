"""Tests for pure Complexity Lab calculations and theory tables."""

import math

import pandas as pd
import pytest

from services.complexity_service import (
    LESSONS,
    binary_search_master_steps,
    complexity_table,
    growth_table,
    master_theorem_case,
    recursion_tree_levels,
)


@pytest.mark.parametrize(
    ("a", "b", "d", "expected_case", "theta_fragment"),
    [
        (1, 2, 0, 2, "log n"),
        (2, 2, 1, 2, "n log n"),
        (8, 2, 2, 1, "n^3"),
        (1, 2, 1, 3, "Theta(n)"),
    ],
)
def test_master_theorem_expected_cases(
    a: int, b: int, d: int, expected_case: int, theta_fragment: str
) -> None:
    """The calculator classifies cases and reports readable Theta results."""
    result = master_theorem_case(a, b, d)

    assert result["case"] == expected_case
    assert theta_fragment in str(result["theta_result"])
    assert result["steps"]


@pytest.mark.parametrize(
    ("a", "b", "d"),
    [(0, 2, 0), (1, 1, 0), (1, 2, -1), (float("inf"), 2, 0)],
)
def test_master_theorem_rejects_invalid_parameters(a: float, b: float, d: float) -> None:
    """Invalid recurrence parameters produce clear errors."""
    with pytest.raises(ValueError):
        master_theorem_case(a, b, d)


def test_binary_search_master_walkthrough_is_generated_by_the_calculator() -> None:
    """The walkthrough agrees with the fixed Master Theorem calculation."""
    result = master_theorem_case(1, 2, 0)
    steps = binary_search_master_steps()

    assert any("T(n) = T(n/2)" in step["formula"] for step in steps)
    assert any(result["theta_result"] in step["text"] for step in steps)
    assert any("Case 2" in " ".join(str(value) for value in step.values()) for step in steps)


@pytest.mark.parametrize(
    ("size", "expected_sizes"),
    [(8, [8, 4, 2, 1]), (1, [1])],
)
def test_recursion_tree_levels_reports_level_sizes_and_totals(
    size: int, expected_sizes: list[int]
) -> None:
    """Each level halves the problem until the base case of size one."""
    levels = recursion_tree_levels(size)

    assert [level["problem_size"] for level in levels] == expected_sizes
    assert len(levels) == math.floor(math.log2(size)) + 1
    assert all(level["work_at_level"] == 1 for level in levels)
    assert all(level["total_levels"] == len(expected_sizes) for level in levels)
    assert all(level["total_work"] == len(expected_sizes) for level in levels)


def test_recursion_tree_rejects_non_positive_sizes() -> None:
    """The recursion tree needs at least the one-item base case."""
    with pytest.raises(ValueError, match="positive"):
        recursion_tree_levels(0)


def test_complexity_table_has_both_searches_and_expected_costs() -> None:
    """The comparison table states time, space, and sorting requirements."""
    table = complexity_table().set_index("algorithm")

    assert table.loc["Linear Search", "best_time"] == "O(1)"
    assert table.loc["Linear Search", "average_time"] == "O(n)"
    assert table.loc["Linear Search", "worst_time"] == "O(n)"
    assert table.loc["Binary Search (iterative)", "best_time"] == "O(1)"
    assert table.loc["Binary Search (iterative)", "average_time"] == "O(log n)"
    assert table.loc["Binary Search (iterative)", "worst_time"] == "O(log n)"
    assert table.loc["Binary Search (iterative)", "auxiliary_space"] == "O(1)"
    assert "sorted" in table.loc["Binary Search (iterative)", "requirement"]
    assert "O(log n)" in table.loc["Binary Search (iterative)", "note"]


def test_growth_table_comparison_values_are_correct() -> None:
    """Worst-case counts match n and floor(log2(n)) + 1."""
    table = growth_table((1, 8, 1000, 1_000_000))

    assert list(table["linear_worst_case_comparisons"]) == [1, 8, 1000, 1_000_000]
    assert list(table["binary_worst_case_comparisons"]) == [1, 4, 10, 20]


def test_lessons_include_all_requested_beginner_topics() -> None:
    """The Learn tab has a simple lesson and example for each requested topic."""
    titles = {lesson["title"] for lesson in LESSONS}

    assert titles == {
        "What is Binary Search?",
        "What is Linear Search?",
        "Divide and Conquer",
        "Best, Average, and Worst Case",
        "Auxiliary Space",
        "Master Theorem",
        "Binary Search Recurrence",
        "Why the List Must Be Sorted",
    }
    assert all(lesson["text"] and lesson["example"] for lesson in LESSONS)