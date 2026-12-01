"""Manual search algorithms for normalized, sorted text data."""

import math
from collections.abc import Sequence


def normalize_key(text: object) -> str:
    """Prepare a value so names compare without case or extra spaces."""
    if text is None:
        return ""
    if isinstance(text, float) and math.isnan(text):
        return ""

    # Sorting and searching both use this exact normalized form.
    return str(text).strip().casefold()


def linear_search(items: Sequence[object], target: object) -> tuple[int, int]:
    """Check each item from left to right and return the first match."""
    normalized_target = normalize_key(target)
    comparisons = 0

    for index, item in enumerate(items):
        comparisons += 1
        if normalize_key(item) == normalized_target:
            return index, comparisons

    return -1, comparisons


def binary_search(items: Sequence[object], target: object) -> tuple[int, int]:
    """Search sorted items by repeatedly keeping only one half."""
    normalized_target = normalize_key(target)
    low = 0
    high = len(items) - 1
    comparisons = 0

    while low <= high:
        # This midpoint formula avoids adding low and high directly.
        mid = low + (high - low) // 2
        mid_key = normalize_key(items[mid])
        # Count one comparison per loop iteration, as our project defines it.
        comparisons += 1

        if mid_key == normalized_target:
            return mid, comparisons
        if mid_key < normalized_target:
            low = mid + 1
        else:
            high = mid - 1

    return -1, comparisons


def binary_search_first(items: Sequence[object], target: object) -> tuple[int, int]:
    """Return the leftmost matching position, including when names repeat."""
    normalized_target = normalize_key(target)
    low = 0
    high = len(items) - 1
    first_match = -1
    comparisons = 0

    while low <= high:
        mid = low + (high - low) // 2
        mid_key = normalize_key(items[mid])
        comparisons += 1

        if mid_key == normalized_target:
            # Save the match, then continue left in case an earlier one exists.
            first_match = mid
            high = mid - 1
        elif mid_key < normalized_target:
            low = mid + 1
        else:
            high = mid - 1

    return first_match, comparisons


def binary_search_all(
    items: Sequence[object], target: object
) -> tuple[list[int], int]:
    """Return every matching index in a sorted list and the comparison count.

    Binary search locates the first match in O(log n) time. Reading its k
    consecutive duplicates takes O(k), so the total time is O(log n + k).
    """
    normalized_target = normalize_key(target)
    first_match, comparisons = binary_search_first(items, normalized_target)
    matches: list[int] = []

    if first_match == -1:
        return matches, comparisons

    index = first_match
    while index < len(items):
        # Count each item checked while collecting duplicates, including a stop.
        comparisons += 1
        if normalize_key(items[index]) != normalized_target:
            break
        matches.append(index)
        index += 1

    return matches, comparisons


def binary_search_steps(
    items: Sequence[object], target: object
) -> tuple[int, list[dict[str, object]]]:
    """Return a binary-search result and a record of each search step."""
    normalized_target = normalize_key(target)
    low = 0
    high = len(items) - 1
    steps: list[dict[str, object]] = []
    result = -1

    while low <= high:
        # Keep the range at the start of the step for a clear visualization.
        step_low = low
        step_high = high
        mid = low + (high - low) // 2
        mid_value = items[mid]
        mid_key = normalize_key(mid_value)

        if mid_key == normalized_target:
            comparison = "equal"
            eliminated_half = "none (found)"
            result = mid
            remaining_range_size = 1
        elif normalized_target < mid_key:
            comparison = "less"
            eliminated_half = "right half"
            high = mid - 1
            remaining_range_size = high - low + 1
        else:
            comparison = "greater"
            eliminated_half = "left half"
            low = mid + 1
            remaining_range_size = high - low + 1

        steps.append(
            {
                "step": len(steps) + 1,
                "low": step_low,
                "mid": mid,
                "high": step_high,
                "mid_value": mid_value,
                "comparison": comparison,
                "eliminated_half": eliminated_half,
                "remaining_range_size": max(0, remaining_range_size),
            }
        )

        if comparison == "equal":
            break

    return result, steps


def is_sorted(items: Sequence[object]) -> bool:
    """Check that normalized item keys are in ascending order."""
    for index in range(1, len(items)):
        # A descending neighboring pair means binary search is not safe to use.
        if normalize_key(items[index - 1]) > normalize_key(items[index]):
            return False

    return True