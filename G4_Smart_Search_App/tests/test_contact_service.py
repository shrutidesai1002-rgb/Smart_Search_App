"""Tests for pure contact search and CRUD operations."""

import math
from pathlib import Path

import pandas as pd
import pytest

from data_loader import CONTACT_COLUMNS, load_csv, prepare_for_search
from search_algorithms import is_sorted
from services.contact_service import (
    add_contact,
    delete_contact,
    edit_contact,
    prefix_suggestions,
    search_contacts,
)


@pytest.fixture
def prepared_contacts(tmp_path: Path) -> tuple[pd.DataFrame, list[str]]:
    """Load a tiny sorted test dataset from a temporary CSV file."""
    csv_path = tmp_path / "contacts.csv"
    source = pd.DataFrame(
        {
            "id": [3, 2, 1, 4],
            "name": ["Mina Chen", "Alex Morgan", " alex morgan ", "Riley Park"],
            "phone": ["000-555-0103", "000-555-0102", "000-555-0101", "000-555-0104"],
            "email": [
                "mina@example.com",
                "alex2@example.com",
                "alex1@example.com",
                "riley@example.com",
            ],
        }
    )
    source.to_csv(csv_path, index=False)
    loaded = load_csv(csv_path, CONTACT_COLUMNS)
    return prepare_for_search(loaded, "name")


def test_search_contacts_finds_exact_casefolded_and_padded_duplicate_names(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """Search returns both normalized duplicate-name rows and comparison counts."""
    dataframe, keys = prepared_contacts

    exact_result = search_contacts(dataframe, keys, "alex morgan")
    mixed_case_result = search_contacts(dataframe, keys, "  ALEX MORGAN  ")

    assert exact_result["status"] == "found"
    assert len(exact_result["matches"]) == 2
    assert exact_result["comparisons"] > 0
    assert exact_result["linear_comparisons"] > 0
    assert [row["id"] for row in mixed_case_result["matches"]] == [1, 2]


def test_search_contacts_returns_not_found_and_empty_query_statuses(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """Missing and blank queries have distinct, predictable statuses."""
    dataframe, keys = prepared_contacts

    missing_result = search_contacts(dataframe, keys, "Nobody Here")
    empty_result = search_contacts(dataframe, keys, "   ")

    assert missing_result["status"] == "not_found"
    assert missing_result["matches"] == []
    assert empty_result == {
        "matches": [],
        "comparisons": 0,
        "match_scan_comparisons": 0,
        "linear_comparisons": 0,
        "status": "empty_query",
    }


def test_search_contacts_binary_comparisons_stay_logarithmic_for_unique_key(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """For a unique match, binary-search comparisons meet the logarithmic bound."""
    dataframe, keys = prepared_contacts

    result = search_contacts(dataframe, keys, "Mina Chen")
    maximum = math.floor(math.log2(len(keys))) + 1

    assert len(result["matches"]) == 1
    assert result["comparisons"] <= maximum


def test_prefix_suggestions_find_prefix_without_exact_stored_key_and_respect_limit(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """Suggestions begin at a binary-searched insertion point and honor limit."""
    dataframe, keys = prepared_contacts

    assert prefix_suggestions(keys, dataframe, "ale") == ["alex morgan"]
    assert prefix_suggestions(keys, dataframe, "a", limit=1) == ["alex morgan"]
    assert prefix_suggestions(keys, dataframe, "zebra") == []


def test_add_contact_accepts_valid_contact_and_preserves_unique_sorted_ids(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """A valid contact receives a new ID and the returned rows are sorted."""
    dataframe, _ = prepared_contacts
    original = dataframe.copy(deep=True)

    updated, errors = add_contact(
        dataframe, "  Taylor Reed ", "+1 555-0105", "taylor@example.com"
    )
    sorted_frame, keys = prepare_for_search(updated, "name")

    assert errors == []
    assert len(updated) == len(dataframe) + 1
    assert len(set(updated["id"].tolist())) == len(updated)
    assert "Taylor Reed" in updated["name"].tolist()
    assert is_sorted(keys)
    pd.testing.assert_frame_equal(dataframe, original)
    assert "search_key" not in updated.columns
    assert sorted_frame["name"].tolist() == updated["name"].tolist()


def test_add_contact_reports_missing_name_bad_phone_and_bad_email(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """Invalid required fields are reported in plain language."""
    dataframe, _ = prepared_contacts

    unchanged, errors = add_contact(dataframe, "  ", "phone!", "bad-email")

    assert len(errors) == 3
    assert any("Name is required" in error for error in errors)
    assert any("Phone may contain" in error for error in errors)
    assert any("email address" in error for error in errors)
    pd.testing.assert_frame_equal(unchanged, dataframe.drop(columns=["search_key"]))


def test_add_contact_rejects_exact_duplicate_but_allows_same_name_other_phone(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """The name-and-phone pair must be new, but a different phone is allowed."""
    dataframe, _ = prepared_contacts

    rejected, errors = add_contact(
        dataframe, "ALEX MORGAN", "000-555-0101", "new@example.com"
    )
    accepted, accepted_errors = add_contact(
        dataframe, "Alex Morgan", "000-555-0199", "new@example.com"
    )

    assert errors == ["A contact with the same name and phone already exists."]
    assert len(rejected) == len(dataframe)
    assert accepted_errors == []
    assert len(accepted) == len(dataframe) + 1


def test_edit_contact_updates_contact_and_preserves_sorted_order_and_input(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """Editing returns an updated sorted copy while leaving the source untouched."""
    dataframe, _ = prepared_contacts
    original = dataframe.copy(deep=True)

    updated, errors = edit_contact(
        dataframe, 3, "Zara Lane", "000-555-0198", "zara@example.com"
    )
    _, keys = prepare_for_search(updated, "name")

    assert errors == []
    assert updated.loc[updated["id"].eq(3), "name"].item() == "Zara Lane"
    assert is_sorted(keys)
    pd.testing.assert_frame_equal(dataframe, original)


def test_edit_contact_reports_unknown_id_without_changing_input(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """An unknown ID returns an error and an unchanged copy."""
    dataframe, _ = prepared_contacts
    original = dataframe.copy(deep=True)

    returned, errors = edit_contact(
        dataframe, 999, "Zara Lane", "000-555-0198", "zara@example.com"
    )

    assert errors == ["No contact with ID 999 was found."]
    pd.testing.assert_frame_equal(returned, dataframe.drop(columns=["search_key"]))
    pd.testing.assert_frame_equal(dataframe, original)


def test_delete_contact_removes_row_and_preserves_sorted_order_and_input(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """Deleting returns sorted remaining rows and does not mutate the source."""
    dataframe, _ = prepared_contacts
    original = dataframe.copy(deep=True)

    updated, errors = delete_contact(dataframe, 2)
    _, keys = prepare_for_search(updated, "name")

    assert errors == []
    assert len(updated) == len(dataframe) - 1
    assert 2 not in updated["id"].tolist()
    assert is_sorted(keys)
    pd.testing.assert_frame_equal(dataframe, original)


def test_delete_contact_reports_unknown_id_without_changing_input(
    prepared_contacts: tuple[pd.DataFrame, list[str]],
) -> None:
    """Deleting an unknown ID returns an error and a clean copy of all rows."""
    dataframe, _ = prepared_contacts
    original = dataframe.copy(deep=True)

    returned, errors = delete_contact(dataframe, 999)

    assert errors == ["No contact with ID 999 was found."]
    pd.testing.assert_frame_equal(returned, dataframe.drop(columns=["search_key"]))
    pd.testing.assert_frame_equal(dataframe, original)