"""Tests for pure read-only dictionary search operations."""

import math
from pathlib import Path

import pandas as pd
import pytest

from data_loader import DICTIONARY_COLUMNS, load_csv, prepare_for_search
from services.dictionary_service import prefix_suggestions, search_word


@pytest.fixture
def prepared_dictionary(tmp_path: Path) -> tuple[pd.DataFrame, list[str]]:
    """Load a small dictionary from a temporary CSV and prepare its keys."""
    csv_path = tmp_path / "dictionary.csv"
    source = pd.DataFrame(
        {
            "id": [3, 1, 2, 4],
            "word": ["linear", "Binary", "benchmark", "branch"],
            "meaning": [
                "Check items in order.",
                "Search by halving a sorted range.",
                "Measure a program's performance.",
                "A choice in a program.",
            ],
        }
    )
    source.to_csv(csv_path, index=False)
    loaded = load_csv(csv_path, DICTIONARY_COLUMNS)
    return prepare_for_search(loaded, "word")


def test_search_word_finds_exact_mixed_case_and_padded_query(
    prepared_dictionary: tuple[pd.DataFrame, list[str]],
) -> None:
    """The word search normalizes the query and returns its meaning."""
    dataframe, keys = prepared_dictionary

    result = search_word(dataframe, keys, "  bInArY ")

    assert result["status"] == "found"
    assert result["matches"][0]["word"] == "Binary"
    assert result["matches"][0]["meaning"] == "Search by halving a sorted range."
    assert result["comparisons"] > 0
    assert result["linear_comparisons"] > 0


def test_search_word_returns_not_found_and_empty_query_statuses(
    prepared_dictionary: tuple[pd.DataFrame, list[str]],
) -> None:
    """Missing and whitespace-only queries return clear statuses."""
    dataframe, keys = prepared_dictionary

    missing = search_word(dataframe, keys, "missingword")
    empty = search_word(dataframe, keys, "   ")

    assert missing["status"] == "not_found"
    assert missing["matches"] == []
    assert empty == {
        "matches": [],
        "comparisons": 0,
        "match_scan_comparisons": 0,
        "linear_comparisons": 0,
        "status": "empty_query",
    }


def test_search_word_binary_comparisons_meet_logarithmic_bound(
    prepared_dictionary: tuple[pd.DataFrame, list[str]],
) -> None:
    """A unique dictionary match takes no more than floor(log2(n)) + 1 checks."""
    dataframe, keys = prepared_dictionary

    result = search_word(dataframe, keys, "branch")
    maximum = math.floor(math.log2(len(keys))) + 1

    assert result["status"] == "found"
    assert result["comparisons"] <= maximum


def test_dictionary_prefix_suggestions_match_limit_and_no_match(
    prepared_dictionary: tuple[pd.DataFrame, list[str]],
) -> None:
    """Suggestions use a prefix insertion point and stop at the requested limit."""
    dataframe, keys = prepared_dictionary

    assert prefix_suggestions(keys, dataframe, "bi") == ["binary"]
    assert prefix_suggestions(keys, dataframe, "b", limit=1) == ["benchmark"]
    assert prefix_suggestions(keys, dataframe, "zz") == []


def test_dictionary_prefix_suggestions_reject_negative_limit(
    prepared_dictionary: tuple[pd.DataFrame, list[str]],
) -> None:
    """A negative limit is rejected with a clear argument error."""
    dataframe, keys = prepared_dictionary

    with pytest.raises(ValueError, match="non-negative integer"):
        prefix_suggestions(keys, dataframe, "b", limit=-1)