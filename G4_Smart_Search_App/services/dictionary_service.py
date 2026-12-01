"""Pure search operations for the read-only Smart Dictionary."""

from collections.abc import Sequence

import pandas as pd

from data_loader import prepare_for_search
from search_algorithms import (
    binary_search,
    binary_search_all,
    binary_search_first,
    is_sorted,
    linear_search,
    normalize_key,
)


def search_word(
    df_sorted: pd.DataFrame, keys: Sequence[str], query: str
) -> dict[str, object]:
    """Find dictionary rows and return meaning plus both comparison counts."""
    normalized_query = normalize_key(query)
    if not normalized_query:
        return {
            "matches": [],
            "comparisons": 0,
            "match_scan_comparisons": 0,
            "linear_comparisons": 0,
            "status": "empty_query",
        }
    if len(keys) != len(df_sorted) or not is_sorted(keys):
        raise ValueError("Dictionary keys must match the rows and be sorted before searching.")

    indices, comparisons = binary_search_all(keys, normalized_query)
    _, lookup_comparisons = binary_search(keys, normalized_query)
    _, linear_comparisons = linear_search(keys, normalized_query)
    visible_frame = df_sorted.drop(columns=["search_key"], errors="ignore")
    matches = visible_frame.iloc[indices].to_dict(orient="records")

    return {
        "matches": matches,
        "comparisons": lookup_comparisons,
        "match_scan_comparisons": (
            len(indices) + int(bool(indices) and indices[-1] < len(keys) - 1)
        ),
        "linear_comparisons": linear_comparisons,
        "status": "found" if matches else "not_found",
    }


def _lower_bound(keys: Sequence[str], prefix: str) -> int:
    """Find where a non-exact prefix belongs in sorted dictionary keys."""
    low = 0
    high = len(keys)
    while low < high:
        middle = low + (high - low) // 2
        if keys[middle] < prefix:
            low = middle + 1
        else:
            high = middle
    return low


def prefix_suggestions(
    keys: Sequence[str],
    df_sorted: pd.DataFrame,
    prefix: str,
    limit: int = 5,
) -> list[str]:
    """Return distinct dictionary keys starting with a prefix.

    Binary search finds the start in O(log n), followed by a scan of k prefix
    matches, so the overall work is O(log n + k).
    """
    del df_sorted  # The aligned frame is accepted for a shared service interface.
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("limit must be a non-negative integer.")
    normalized_prefix = normalize_key(prefix)
    if not normalized_prefix or limit == 0:
        return []
    if not is_sorted(keys):
        raise ValueError("Dictionary keys must be sorted before suggesting prefixes.")

    exact_index, _ = binary_search_first(keys, normalized_prefix)
    start = exact_index if exact_index >= 0 else _lower_bound(keys, normalized_prefix)
    suggestions: list[str] = []
    for index in range(start, len(keys)):
        key = keys[index]
        if not key.startswith(normalized_prefix):
            break
        if not suggestions or suggestions[-1] != key:
            suggestions.append(key)
            if len(suggestions) == limit:
                break
    return suggestions