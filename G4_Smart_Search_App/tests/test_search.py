"""Tests for the project's manually implemented search algorithms."""

import math
import random

import pytest

from search_algorithms import (
    binary_search,
    binary_search_all,
    binary_search_first,
    binary_search_steps,
    is_sorted,
    linear_search,
    normalize_key,
)


def test_normalize_key_handles_spacing_case_and_missing_values() -> None:
    """Normalization makes equivalent text keys compare the same way."""
    assert normalize_key("  MiXeD Name  ") == "mixed name"
    assert normalize_key(None) == ""
    assert normalize_key(float("nan")) == ""


@pytest.mark.parametrize(
    ("items", "target", "expected_index"),
    [
        ([], "ant", -1),
        (["ant"], "ant", 0),
        (["ant"], "bee", -1),
        (["ant", "bee", "cat", "dog", "eel", "fox", "gnu"], "ant", 0),
        (["ant", "bee", "cat", "dog", "eel", "fox", "gnu"], "gnu", 6),
        (["ant", "bee", "cat", "dog", "eel", "fox", "gnu"], "dog", 3),
        (["ant", "bee", "cat", "dog", "eel", "fox", "gnu"], "aardvark", -1),
        (["ant", "bee", "cat", "dog", "eel", "fox", "gnu"], "zebra", -1),
        (["ant", "bee", "cat", "dog", "eel", "fox", "gnu"], "cow", -1),
    ],
)
def test_basic_search_cases(
    items: list[str], target: str, expected_index: int
) -> None:
    """Both algorithms return the expected position for ordinary search cases."""
    binary_index, _ = binary_search(items, target)
    linear_index, _ = linear_search(items, target)

    assert binary_index == expected_index
    assert linear_index == expected_index


def test_searches_normalize_target_and_items() -> None:
    """Case and surrounding whitespace do not change a text match."""
    items = ["Ada Lovelace", "Grace Hopper", "Linus Torvalds"]

    assert binary_search(items, "  gRaCe hOpPeR  ")[0] == 1
    assert linear_search(items, "  gRaCe hOpPeR  ")[0] == 1


def test_binary_search_first_returns_leftmost_duplicate() -> None:
    """The duplicate helper continues left after finding a match."""
    items = ["Ada", "Bob", "bob", "Cara", "Dora"]

    index, comparisons = binary_search_first(items, " BOB ")

    assert index == 1
    assert comparisons > 0


def test_binary_search_all_returns_consecutive_duplicate_indices() -> None:
    """All matching indices are collected after locating the first one."""
    items = ["Ada", "Bob", "bob", "BOB", "Cara"]

    indices, comparisons = binary_search_all(items, "bob")

    assert indices == [1, 2, 3]
    assert comparisons > 0


def test_binary_search_and_linear_search_agree_on_1000_random_cases() -> None:
    """A fixed random seed makes this broad comparison repeatable."""
    generator = random.Random(2026)

    for _ in range(1000):
        values = generator.sample(range(10000), generator.randrange(51))
        # Fixed-width values sort lexically in the same order as their numbers.
        items = [f"{value:05d}" for value in sorted(values)]
        target = f"{generator.randrange(10000):05d}"

        binary_index, _ = binary_search(items, target)
        linear_index, _ = linear_search(items, target)

        assert binary_index == linear_index


def test_binary_search_comparison_count_has_logarithmic_bound() -> None:
    """A search uses no more than floor(log2(n)) + 1 iterations."""
    for size in range(257):
        items = [f"{index:03d}" for index in range(size)]
        _, comparisons = binary_search(items, "999")
        maximum = math.floor(math.log2(size)) + 1 if size else 0

        assert comparisons <= maximum


@pytest.mark.parametrize("target", ["dog", "cow", "aardvark"])
def test_binary_search_steps_agree_with_binary_search(target: str) -> None:
    """The trace ends with the same result as the ordinary search."""
    items = ["ant", "bee", "cat", "dog", "eel", "fox", "gnu"]

    expected_index, _ = binary_search(items, target)
    result_index, steps = binary_search_steps(items, target)

    assert result_index == expected_index
    for step_number, step in enumerate(steps, start=1):
        assert step["step"] == step_number
        assert step["remaining_range_size"] >= 0
        assert step["comparison"] in {"less", "equal", "greater"}


def test_is_sorted_uses_normalized_keys() -> None:
    """Sortedness is checked with the same keys used by search."""
    assert is_sorted([" Alpha ", "alpha", "Beta"])
    assert is_sorted([])
    assert is_sorted(["only one"])
    assert not is_sorted(["Beta", "Alpha"])