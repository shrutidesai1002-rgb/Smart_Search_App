"""Tests for the pure Algorithm Explorer service."""

import math

import pytest

from search_algorithms import binary_search, is_sorted
from services.explorer_service import (
    MAX_EXPLORER_ITEMS,
    build_trace,
    cell_states,
    count_target_matches,
    describe_step,
    make_demo_list,
    parse_custom_input,
    prepare_explorer_data,
    remaining_sizes,
)


def test_parse_custom_input_accepts_trimmed_numbers_and_words() -> None:
    """Comma-separated values are trimmed and retain their requested types."""
    numbers, number_errors = parse_custom_input(" 10, 2, -4 ", "numbers")
    words, word_errors = parse_custom_input(" apple, Binary ,cat ", "words")

    assert numbers == [10, 2, -4]
    assert number_errors == []
    assert words == ["apple", "Binary", "cat"]
    assert word_errors == []


@pytest.mark.parametrize("text", ["", "   "])
def test_parse_custom_input_reports_empty_text(text: str) -> None:
    """Empty input asks the user to enter at least one item."""
    items, errors = parse_custom_input(text, "words")

    assert items == []
    assert errors
    assert "at least one" in errors[0].casefold()


@pytest.mark.parametrize(
    ("text", "mode"),
    [("one,,three", "words"), ("one,   ,three", "words"), ("1, ,3", "numbers")],
)
def test_parse_custom_input_rejects_blank_items(text: str, mode: str) -> None:
    """A blank comma-separated entry produces a plain-language error."""
    items, errors = parse_custom_input(text, mode)

    assert items == []
    assert any("blank" in error.casefold() for error in errors)


def test_parse_custom_input_rejects_non_numeric_values() -> None:
    """Number mode accepts whole numbers and explains invalid tokens."""
    items, errors = parse_custom_input("10, cat, 30", "numbers")

    assert items == []
    assert len(errors) == 1
    assert "not a whole number" in errors[0]


def test_parse_custom_input_rejects_more_than_40_items() -> None:
    """The parser keeps custom lists small enough for a readable visualization."""
    text = ",".join(str(number) for number in range(MAX_EXPLORER_ITEMS + 1))

    items, errors = parse_custom_input(text, "numbers")

    assert items == []
    assert any("no more than 40" in error for error in errors)


def test_make_demo_list_is_seeded_sorted_and_unique() -> None:
    """Demo values repeat for the same seed and are sorted with no duplicates."""
    numbers = make_demo_list("numbers", 12, seed=7)
    words = make_demo_list("words", 12, seed=7)

    assert numbers == make_demo_list("numbers", 12, seed=7)
    assert words == make_demo_list("words", 12, seed=7)
    assert numbers == sorted(numbers)
    assert len(set(numbers)) == len(numbers)
    assert is_sorted(words)
    assert len(set(words)) == len(words)


def test_prepare_explorer_data_reports_sorted_and_unsorted_without_mutation() -> None:
    """Sort status is checked while the user's original list remains unchanged."""
    sorted_numbers = [2, 10, 20]
    unsorted_numbers = [20, 2, 10]
    original_copy = list(unsorted_numbers)

    sorted_result = prepare_explorer_data(sorted_numbers, "numbers")
    unsorted_result = prepare_explorer_data(unsorted_numbers, "numbers")

    assert sorted_result["already_sorted"] is True
    assert sorted_result["sorted_items"] == [2, 10, 20]
    assert sorted_result["warning"] is None
    assert unsorted_result["items"] == original_copy
    assert unsorted_result["already_sorted"] is False
    assert unsorted_result["sorted_items"] == [2, 10, 20]
    assert "needs sorted data" in str(unsorted_result["warning"])
    assert unsorted_numbers == original_copy


def test_prepare_explorer_data_checks_word_order_case_insensitively() -> None:
    """Words are compared with the same casefolded key used by the search."""
    result = prepare_explorer_data(["zebra", " Apple ", "banana"], "words")

    assert result["already_sorted"] is False
    assert result["sorted_items"] == [" Apple ", "banana", "zebra"]
    assert result["items"] == ["zebra", " Apple ", "banana"]


@pytest.mark.parametrize(
    ("items", "target", "expected_index"),
    [
        ([10, 20, 30, 40, 50, 60, 70, 80], 10, 0),
        ([10, 20, 30, 40, 50, 60, 70, 80], 80, 7),
        ([10, 20, 30, 40, 50, 60, 70, 80], 60, 5),
        ([2, 10, 20, 30, 40], 10, 1),
        (["apple", "banana", "cherry"], "BANANA", 1),
    ],
)
def test_build_trace_finds_expected_first_last_middle_and_numeric_values(
    items: list[int] | list[str], target: int | str, expected_index: int
) -> None:
    """The trace reuses the core search and returns the expected array index."""
    mode = "numbers" if isinstance(items[0], int) else "words"

    trace = build_trace(items, target, mode)
    if mode == "numbers":
        comparable_items = [f"{int(item):03d}" for item in items]
        comparable_target = f"{int(target):03d}"
        expected_result, _ = binary_search(comparable_items, comparable_target)
    else:
        expected_result, _ = binary_search(items, target)

    assert trace["final_result"] == expected_index
    assert trace["final_result"] == expected_result
    assert trace["found"] is True
    assert trace["comparisons"] == len(trace["steps"])
    assert trace["theoretical_maximum"] == math.floor(math.log2(len(items))) + 1


def test_build_trace_missing_value_derives_terminal_low_greater_than_high() -> None:
    """A missing target ends with an explicit empty-range terminal state."""
    items = [10, 20, 30, 40, 50, 60, 70, 80]

    trace = build_trace(items, 65, "numbers")
    terminal = trace["terminal_state"]

    assert trace["final_result"] == -1
    assert trace["found"] is False
    assert trace["comparisons"] == 3
    assert terminal["low"] == 6
    assert terminal["high"] == 5
    assert terminal["low"] > terminal["high"]
    assert trace["theoretical_maximum"] == 4


def test_build_trace_duplicate_values_returns_the_existing_binary_match_index() -> None:
    """Duplicate matches return the index selected by the existing binary search."""
    trace = build_trace([10, 20, 20, 30], 20, "numbers")

    assert trace["found"] is True
    assert trace["final_result"] == 1


def test_count_target_matches_normalizes_words_and_numbers() -> None:
    """Duplicate notices count casefolded words and equal numeric values."""
    assert count_target_matches(["Ada", "ADA", "Grace"], " ada ", "words") == 2
    assert count_target_matches([10, 20, 20, 30], 20, "numbers") == 2


def test_build_trace_target_smaller_than_all_items_exhausts_left_edge() -> None:
    """A target below the first value finishes with low greater than high."""
    trace = build_trace([10, 20, 30, 40], 5, "numbers")
    terminal = trace["terminal_state"]

    assert trace["final_result"] == -1
    assert terminal["low"] == 0
    assert terminal["high"] == -1


def test_build_trace_target_larger_than_all_items_exhausts_right_edge() -> None:
    """A target above the final value finishes beyond the last list index."""
    trace = build_trace([10, 20, 30, 40], 50, "numbers")
    terminal = trace["terminal_state"]

    assert trace["final_result"] == -1
    assert terminal["low"] == len([10, 20, 30, 40])
    assert terminal["high"] == len([10, 20, 30, 40]) - 1


def test_build_trace_target_between_items_is_not_found() -> None:
    """A gap target is not treated as an approximate match."""
    trace = build_trace([10, 20, 30, 40], 25, "numbers")

    assert trace["found"] is False
    assert trace["final_result"] == -1
    assert trace["terminal_state"]["low"] == 2
    assert trace["terminal_state"]["high"] == 1


def test_build_trace_reports_linear_comparisons_for_found_and_missing_targets() -> None:
    """Linear counts are index plus one for a hit and n for a miss."""
    items = [10, 20, 30, 40]

    found_trace = build_trace(items, 30, "numbers")
    missing_trace = build_trace(items, 25, "numbers")

    assert found_trace["linear_comparisons"] == found_trace["final_result"] + 1
    assert missing_trace["linear_comparisons"] == len(items)


def test_build_trace_handles_empty_and_single_item_lists() -> None:
    """Empty data has no comparisons; a one-item hit needs one step."""
    empty_trace = build_trace([], 4, "numbers")
    single_found = build_trace([42], 42, "numbers")
    single_missing = build_trace([42], 57, "numbers")

    assert empty_trace["steps"] == []
    assert empty_trace["comparisons"] == 0
    assert empty_trace["theoretical_maximum"] == 0
    assert empty_trace["terminal_state"]["low"] == 0
    assert empty_trace["terminal_state"]["high"] == -1
    assert single_found["final_result"] == 0
    assert single_found["comparisons"] == 1
    assert single_missing["final_result"] == -1
    assert single_missing["terminal_state"]["low"] > single_missing["terminal_state"]["high"]


@pytest.mark.parametrize(
    ("items", "target"),
    [([10, 20, 30, 40, 50, 60, 70, 80], 60), ([2, 10, 20, 30, 40], 99)],
)
def test_trace_bounds_are_valid_and_search_range_shrinks(
    items: list[int], target: int
) -> None:
    """Each trace midpoint is in its active range and every range gets smaller."""
    trace = build_trace(items, target, "numbers")
    prior_size = len(items)

    for step in trace["steps"]:
        assert 0 <= step["low"] <= step["mid"] <= step["high"] < len(items)
        assert step["remaining_range_size"] < prior_size
        prior_size = step["remaining_range_size"]


def test_comparison_count_respects_theoretical_maximum() -> None:
    """A trace never exceeds floor(log2(n)) + 1 loop comparisons."""
    items = list(range(1, 80, 2))
    trace = build_trace(items, 44, "numbers")

    assert trace["comparisons"] <= trace["theoretical_maximum"]


def test_cell_states_mark_active_eliminated_mid_found_and_terminal_cells() -> None:
    """Cell labels represent the active interval and current comparison clearly."""
    trace = build_trace([10, 20, 30, 40, 50, 60, 70, 80], 60, "numbers")
    first_step, found_step = trace["steps"]
    first_states = cell_states(8, first_step)
    found_states = cell_states(8, found_step)
    terminal_trace = build_trace([10, 20, 30, 40, 50, 60, 70, 80], 65, "numbers")
    terminal_states = cell_states(8, terminal_trace["terminal_state"])

    assert len(first_states) == 8
    assert first_states == ["active"] * 3 + ["mid"] + ["active"] * 4
    assert cell_states(8, trace["steps"][1]) == ["eliminated"] * 4 + [
        "active",
        "found",
        "active",
        "active",
    ]
    assert found_states[5] == "found"
    assert found_states.count("found") == 1
    assert terminal_states == ["eliminated"] * 8


def test_cell_states_have_one_mid_for_each_non_final_comparison() -> None:
    """An ordinary less/greater step has exactly one highlighted midpoint."""
    trace = build_trace([10, 20, 30, 40, 50, 60, 70, 80], 65, "numbers")

    for step in trace["steps"]:
        states = cell_states(8, step)
        assert len(states) == 8
        assert states.count("mid") == 1
        assert [index for index, state in enumerate(states) if state == "eliminated"] == [
            index for index in range(8) if index < step["low"] or index > step["high"]
        ]


def test_describe_step_explains_less_greater_equal_and_terminal_cases() -> None:
    """Step descriptions name the middle value, direction, or exhausted range."""
    items = [10, 20, 30, 40, 50, 60, 70, 80]
    greater_trace = build_trace(items, 60, "numbers")
    less_trace = build_trace(items, 10, "numbers")
    equal_trace = build_trace(items, 40, "numbers")
    missing_trace = build_trace(items, 65, "numbers")

    greater_description = describe_step(greater_trace["steps"][0], 60)
    less_description = describe_step(less_trace["steps"][0], 10)
    equal_description = describe_step(equal_trace["steps"][0], 40)
    terminal_description = describe_step(missing_trace["terminal_state"], 65)

    assert "40" in greater_description
    assert "right half" in greater_description
    assert "left half" in less_description
    assert "40" in less_description
    assert "40" in equal_description
    assert "found at index 3" in equal_description
    assert "low is 6" in terminal_description
    assert "high is 5" in terminal_description
    assert "not in the list" in terminal_description


@pytest.mark.parametrize(
    ("items", "target"),
    [([10, 20, 30, 40, 50, 60, 70, 80], 60), ([10, 20, 30, 40], 99)],
)
def test_remaining_sizes_are_non_increasing_and_end_at_one_or_zero(
    items: list[int], target: int
) -> None:
    """Chart data starts at n and shrinks to one found cell or an empty range."""
    trace = build_trace(items, target, "numbers")
    sizes = remaining_sizes(trace)

    assert sizes[0] == len(items)
    assert sizes == sorted(sizes, reverse=True)
    assert sizes[-1] in {0, 1}


def test_prepare_explorer_data_empty_list_is_sorted_and_has_empty_sorted_copy() -> None:
    """An empty list is a valid sorted input and does not create trace steps."""
    result = prepare_explorer_data([], "numbers")
    trace = build_trace([], 1, "numbers")

    assert result["already_sorted"] is True
    assert result["sorted_items"] == []
    assert trace["steps"] == []
    assert remaining_sizes(trace) == [0]