"""Tests for pure Dashboard helpers without rendering Streamlit widgets."""

import pandas as pd

from views.dashboard import quick_search


def test_quick_search_finds_casefolded_duplicate_contacts() -> None:
    """The helper returns all contact matches and their comparison count."""
    contacts = pd.DataFrame(
        {
            "id": [4, 1, 2],
            "name": ["Morgan Lee", "  Alex Morgan", "alex morgan  "],
            "phone": ["000-555-0104", "000-555-0101", "000-555-0102"],
            "email": ["morgan@example.com", "alex1@example.com", "alex2@example.com"],
        }
    )
    dictionary = pd.DataFrame(
        {"id": [1], "word": ["binary"], "meaning": ["Split a sorted range."]}
    )

    result = quick_search(contacts, dictionary, " ALEX MORGAN ")

    assert result["query"] == "alex morgan"
    assert [row["id"] for row in result["contacts"]["records"]] == [1, 2]
    assert result["contacts"]["comparisons"] > 0
    assert result["dictionary"]["records"] == []


def test_quick_search_finds_dictionary_word_without_contact_match() -> None:
    """Both datasets are searched independently using the same query."""
    contacts = pd.DataFrame(
        {"id": [1], "name": ["Ada Lovelace"], "phone": ["000-555-0100"], "email": ["ada@example.com"]}
    )
    dictionary = pd.DataFrame(
        {
            "id": [2, 1],
            "word": ["search", "Binary"],
            "meaning": ["Look for a value.", "A search method."],
        }
    )

    result = quick_search(contacts, dictionary, "  bInArY ")

    assert result["contacts"]["records"] == []
    assert result["dictionary"]["records"][0]["word"] == "Binary"


def test_quick_search_returns_no_matches_for_missing_query() -> None:
    """A normal query with no matching rows returns empty result lists."""
    contacts = pd.DataFrame(
        {"id": [1], "name": ["Ada"], "phone": ["000-555-0100"], "email": ["ada@example.com"]}
    )
    dictionary = pd.DataFrame(
        {"id": [1], "word": ["binary"], "meaning": ["A search method."]}
    )

    result = quick_search(contacts, dictionary, "not present")

    assert result["contacts"]["records"] == []
    assert result["dictionary"]["records"] == []
    assert result["contacts"]["comparisons"] > 0
    assert result["dictionary"]["comparisons"] > 0


def test_quick_search_empty_query_returns_empty_results_without_searching() -> None:
    """Blank or whitespace-only input produces no results or comparisons."""
    contacts = pd.DataFrame(
        {"id": [1], "name": ["Ada"], "phone": ["000-555-0100"], "email": ["ada@example.com"]}
    )
    dictionary = pd.DataFrame(
        {"id": [1], "word": ["binary"], "meaning": ["A search method."]}
    )

    result = quick_search(contacts, dictionary, "   ")

    assert result["query"] == ""
    assert result["contacts"] == {"records": [], "comparisons": 0}
    assert result["dictionary"] == {"records": [], "comparisons": 0}