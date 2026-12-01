"""Tests for loading and preparing CSV data without touching project datasets."""

import io
from pathlib import Path

import pandas as pd
import pytest

from data_loader import (
    detect_missing,
    get_dataset_summary,
    load_csv,
    prepare_for_search,
    save_csv,
    validate_contacts,
    validate_dictionary,
)
from search_algorithms import binary_search_all, is_sorted


def test_load_csv_reads_a_valid_path(tmp_path: Path) -> None:
    """A valid CSV path becomes a DataFrame with its required columns."""
    csv_path = tmp_path / "contacts.csv"
    expected = pd.DataFrame(
        {"id": [1], "name": ["Ada"], "phone": ["000-555-0100"], "email": ["ada@example.com"]}
    )
    expected.to_csv(csv_path, index=False)

    result = load_csv(csv_path, ("id", "name", "phone", "email"))

    pd.testing.assert_frame_equal(result, expected)


def test_load_csv_accepts_an_uploaded_file_object() -> None:
    """A file-like object can be loaded the same way as a path."""
    uploaded_file = io.StringIO("id,word,meaning\n1,search,look for a value\n")
    uploaded_file.name = "dictionary.csv"

    result = load_csv(uploaded_file, ("id", "word", "meaning"))

    assert result.loc[0, "word"] == "search"


def test_load_csv_reports_a_missing_file(tmp_path: Path) -> None:
    """A missing path raises a clear file-not-found error."""
    with pytest.raises(FileNotFoundError, match="CSV file not found"):
        load_csv(tmp_path / "missing.csv", ("id",))


def test_load_csv_reports_an_empty_file(tmp_path: Path) -> None:
    """An empty CSV raises a helpful error instead of returning unusable data."""
    csv_path = tmp_path / "empty.csv"
    csv_path.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="CSV file is empty"):
        load_csv(csv_path, ("id",))


def test_load_csv_reports_missing_columns(tmp_path: Path) -> None:
    """A CSV with a header but missing required fields names those fields."""
    csv_path = tmp_path / "partial.csv"
    csv_path.write_text("id,name\n1,Ada\n", encoding="utf-8")

    with pytest.raises(ValueError, match="email"):
        load_csv(csv_path, ("id", "name", "email"))


def test_detect_missing_counts_null_and_whitespace_values() -> None:
    """Null and whitespace-only cells are both included in per-column counts."""
    dataframe = pd.DataFrame(
        {
            "name": ["Ada", "   ", None],
            "email": [None, " ", "ada@example.com"],
        }
    )

    report = detect_missing(dataframe).set_index("column")

    assert report.loc["name", "null_count"] == 1
    assert report.loc["name", "blank_count"] == 1
    assert report.loc["name", "missing_count"] == 2
    assert report.loc["email", "missing_count"] == 2


def test_validate_contacts_reports_duplicate_ids_blank_names_and_bad_emails() -> None:
    """Contact validation returns readable issues instead of raising errors."""
    dataframe = pd.DataFrame(
        {
            "id": [1, 1, 3],
            "name": ["Ada", "  ", "Grace"],
            "phone": ["000-555-0100", "000-555-0101", "000-555-0102"],
            "email": ["ada@example.com", "not-an-email", "grace@example.com"],
        }
    )

    report = validate_contacts(dataframe)

    assert report["valid"] is False
    assert report["issue_count"] == 3
    issues = report["issues"]
    assert isinstance(issues, list)
    issue_text = " ".join(issues).casefold()
    assert "blank name" in issue_text
    assert "duplicate id" in issue_text
    assert "email" in issue_text


def test_validate_dictionary_reports_blank_words_and_duplicate_ids() -> None:
    """Dictionary validation checks its word field and record identifiers."""
    dataframe = pd.DataFrame(
        {
            "id": [1, 1],
            "word": ["binary", "  "],
            "meaning": ["search method", "split a range"],
        }
    )

    report = validate_dictionary(dataframe)

    assert report["valid"] is False
    issues = report["issues"]
    assert isinstance(issues, list)
    issue_text = " ".join(issues).casefold()
    assert "blank word" in issue_text
    assert "duplicate id" in issue_text


def test_prepare_for_search_sorts_normalized_keys_and_keeps_source_unchanged() -> None:
    """Preparation drops blank names, sorts normalized copies, and keeps duplicates."""
    original = pd.DataFrame(
        {
            "id": [4, 2, 1, 3],
            "name": ["Zoe", "  ALEX ", "alex", "   "],
            "phone": ["p4", "p2", "p1", "p3"],
        }
    )
    unchanged_copy = original.copy(deep=True)

    prepared, keys = prepare_for_search(original, "name")

    assert keys == ["alex", "alex", "zoe"]
    assert prepared["id"].tolist() == [1, 2, 4]
    assert prepared["search_key"].tolist() == keys
    assert is_sorted(keys)
    pd.testing.assert_frame_equal(original, unchanged_copy)
    assert "search_key" not in original.columns


def test_binary_search_all_finds_both_duplicate_prepared_contacts() -> None:
    """The prepared key list can be searched by the manual duplicate search."""
    contacts = pd.DataFrame(
        {
            "id": [3, 1, 2],
            "name": ["Taylor", "  Alex Morgan", "alex morgan  "],
        }
    )

    _, keys = prepare_for_search(contacts, "name")
    indices, _ = binary_search_all(keys, " Alex Morgan ")

    assert len(indices) == 2
    assert [keys[index] for index in indices] == ["alex morgan", "alex morgan"]


def test_prepare_for_search_reports_an_unknown_column() -> None:
    """A misspelled search column gets a clear error before sorting."""
    with pytest.raises(ValueError, match="Search column does not exist"):
        prepare_for_search(pd.DataFrame({"name": ["Ada"]}), "word")


def test_save_csv_backs_up_old_data_and_round_trips_new_data(
    tmp_path: Path,
) -> None:
    """Saving over a file preserves its old contents in a timestamped backup."""
    csv_path = tmp_path / "contacts.csv"
    old_dataframe = pd.DataFrame({"id": [1], "name": ["Old name"]})
    new_dataframe = pd.DataFrame({"id": [2, 3], "name": ["New one", "New two"]})
    old_dataframe.to_csv(csv_path, index=False)

    save_csv(new_dataframe, csv_path)

    backup_paths = list(tmp_path.glob("contacts.csv.*.bak"))
    assert len(backup_paths) == 1
    pd.testing.assert_frame_equal(pd.read_csv(backup_paths[0]), old_dataframe)
    pd.testing.assert_frame_equal(pd.read_csv(csv_path), new_dataframe)


def test_get_dataset_summary_counts_rows_missing_cells_and_duplicate_rows() -> None:
    """The summary combines useful dataset counts without changing its input."""
    dataframe = pd.DataFrame(
        {
            "id": [1, 1, 2],
            "name": ["Ada", "Ada", "   "],
        }
    )
    original = dataframe.copy(deep=True)

    summary = get_dataset_summary(dataframe)

    assert summary == {
        "row_count": 3,
        "columns": ["id", "name"],
        "missing_count": 1,
        "duplicate_count": 1,
    }
    pd.testing.assert_frame_equal(dataframe, original)