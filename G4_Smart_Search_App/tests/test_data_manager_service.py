"""Tests for pure Data Manager loading, analysis, preparation, and cleanup."""

from io import BytesIO

import pandas as pd
import pytest

from search_algorithms import is_sorted
from services.data_manager_service import (
    analyze_dataset,
    clean_dataset,
    dataset_to_csv_bytes,
    load_bundled_dataset,
    load_uploaded_file,
    preparation_steps,
    prepare_dataset_for_export,
    search_dataset,
)


def _upload(data: bytes, name: str = "sample.csv") -> BytesIO:
    """Return a named in-memory upload object like Streamlit's UploadedFile."""
    upload = BytesIO(data)
    upload.name = name
    return upload


def test_load_uploaded_file_accepts_valid_contact_and_dictionary_csv() -> None:
    """Valid uploaded CSVs return dataframes and successful statuses."""
    contacts = load_uploaded_file(
        _upload(b"id,name,phone,email\n1,Ada,000-555-0100,ada@example.com\n"),
        "contacts",
    )
    dictionary = load_uploaded_file(
        _upload(b"id,word,meaning\n1,binary,split a sorted list\n"),
        "dictionary",
    )

    assert contacts["status"] == "success"
    assert contacts["dataframe"].loc[0, "name"] == "Ada"
    assert dictionary["status"] == "success"
    assert dictionary["dataframe"].loc[0, "word"] == "binary"


@pytest.mark.parametrize("data", [b"", b"id,name,phone,email\n"])
def test_load_uploaded_file_reports_empty_and_header_only_files(data: bytes) -> None:
    """Empty content and a header with no records have clear user errors."""
    result = load_uploaded_file(_upload(data), "contacts")

    assert result["status"] == "error"
    assert result["dataframe"] is None
    assert result["errors"]


def test_load_uploaded_file_reports_missing_columns() -> None:
    """A wrong schema is rejected without raising to the caller."""
    result = load_uploaded_file(_upload(b"id,word\n1,binary\n"), "contacts")

    assert result["status"] == "error"
    assert any("missing required" in message.casefold() for message in result["errors"])


def test_load_uploaded_file_reports_non_utf8_bytes() -> None:
    """Invalid UTF-8 is converted to a plain-language upload error."""
    result = load_uploaded_file(
        _upload(b"id,name,phone,email\n1,\xff,000-555-0100,a@example.com\n"),
        "contacts",
    )

    assert result["status"] == "error"
    assert any("utf-8" in message.casefold() for message in result["errors"])


def test_load_uploaded_file_rejects_files_over_five_megabytes() -> None:
    """Oversized uploads are rejected before Pandas parses them."""
    result = load_uploaded_file(_upload(b"x" * (5 * 1024 * 1024 + 1)), "contacts")

    assert result["status"] == "error"
    assert any("5 mb" in message.casefold() for message in result["errors"])


def test_load_uploaded_file_rejects_more_than_200000_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    """The row limit is checked after parsing and before returning the dataframe."""
    oversized_rows = pd.DataFrame(
        {
            "id": range(200_001),
            "word": ["word"] * 200_001,
            "meaning": ["meaning"] * 200_001,
        }
    )
    monkeypatch.setattr(
        "services.data_manager_service.load_csv",
        lambda source, columns: oversized_rows,
    )

    result = load_uploaded_file(_upload(b"id,word,meaning\n"), "dictionary")

    assert result["status"] == "error"
    assert any("200,000" in message for message in result["errors"])


def test_load_uploaded_file_rejects_unknown_kind() -> None:
    """Only contact and dictionary CSV schemas are supported."""
    result = load_uploaded_file(_upload(b"a\n1\n"), "other")

    assert result["status"] == "error"
    assert result["dataframe"] is None


def test_analyze_dataset_reports_missing_duplicate_and_bad_email_values() -> None:
    """Analysis combines the shared summary, missing-value, and validation helpers."""
    contacts = pd.DataFrame(
        {
            "id": [1, 1, 2],
            "name": ["Ada", "Ada", "  "],
            "phone": ["000-555-0100", "000-555-0100", "000-555-0102"],
            "email": ["bad-email", "bad-email", "two@example.com"],
        }
    )

    report = analyze_dataset(contacts, "contacts")

    assert report["summary"]["row_count"] == 3
    assert report["summary"]["missing_count"] >= 1
    assert report["summary"]["duplicate_count"] == 1
    assert report["validation"]["valid"] is False
    issue_text = " ".join(report["validation"]["issues"]).casefold()
    assert "duplicate id" in issue_text
    assert "email" in issue_text


def test_preparation_steps_counts_blank_removal_normalization_and_sortedness() -> None:
    """Pipeline stages report consistent row counts and a verified final key order."""
    contacts = pd.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "name": ["Zoe", "  ", "ada", "Ada"],
            "phone": ["000-555-0100"] * 4,
            "email": ["z@example.com", "blank@example.com", "a@example.com", "a2@example.com"],
        }
    )

    steps = preparation_steps(contacts, "contacts")

    assert [step["rows"] for step in steps] == [4, 3, 3, 3, 3]
    assert steps[1]["removed_rows"] == 1
    assert steps[-1]["is_sorted"] is True
    assert steps[-1]["sample"]


def test_preparation_steps_all_blank_keys_end_with_zero_prepared_rows() -> None:
    """Rows with only blank search keys are removed and verify as an empty list."""
    dictionary = pd.DataFrame({"id": [1, 2], "word": [" ", ""], "meaning": ["x", "y"]})

    steps = preparation_steps(dictionary, "dictionary")

    assert steps[0]["rows"] == 2
    assert steps[1]["rows"] == 0
    assert steps[-1]["rows"] == 0
    assert steps[-1]["is_sorted"] is True


def test_clean_dataset_removes_blank_keys_and_exact_duplicates_without_mutation() -> None:
    """Cleaning removes only blank-key and exact duplicate rows from a new copy."""
    source = pd.DataFrame(
        {
            "id": [1, 2, 2, 3],
            "word": ["binary", "search", "search", "  "],
            "meaning": ["split", "look", "look", "blank key"],
        }
    )
    original = source.copy(deep=True)

    cleaned, actions = clean_dataset(source, "dictionary")

    assert len(cleaned) == 2
    assert cleaned["word"].tolist() == ["binary", "search"]
    assert any("blank-key" in action for action in actions)
    assert any("duplicate" in action for action in actions)
    pd.testing.assert_frame_equal(source, original)


def test_prepare_dataset_for_export_is_sorted_and_drops_temporary_key() -> None:
    """Export preparation returns real sorted rows without its internal key column."""
    source = pd.DataFrame(
        {"id": [2, 1], "word": ["search", "binary"], "meaning": ["find", "split"]}
    )

    prepared = prepare_dataset_for_export(source, "dictionary")

    assert prepared["word"].tolist() == ["binary", "search"]
    assert "search_key" not in prepared.columns
    assert source["word"].tolist() == ["search", "binary"]


def test_search_dataset_uses_manual_binary_search_on_prepared_upload() -> None:
    """The upload search reports matching rows, comparisons, and empty-query status."""
    dictionary = pd.DataFrame(
        {"id": [2, 1], "word": ["search", "binary"], "meaning": ["find", "split"]}
    )

    found = search_dataset(dictionary, "dictionary", " BINARY ")
    empty = search_dataset(dictionary, "dictionary", "   ")

    assert found["status"] == "found"
    assert found["matches"][0]["word"] == "binary"
    assert found["comparisons"] > 0
    assert empty["status"] == "empty_query"


def test_dataset_to_csv_bytes_round_trips() -> None:
    """Prepared data can be exported and read back with Pandas."""
    source = pd.DataFrame({"id": [1], "word": ["binary"], "meaning": ["split"]})

    restored = pd.read_csv(BytesIO(dataset_to_csv_bytes(source)))

    pd.testing.assert_frame_equal(restored, source)


def test_load_bundled_dataset_reads_only_the_requested_project_csv() -> None:
    """Bundled loading uses the correct real project CSV without writing to it."""
    contacts = load_bundled_dataset("contacts")
    dictionary = load_bundled_dataset("dictionary")

    assert contacts["status"] == "success"
    assert len(contacts["dataframe"]) == 30
    assert dictionary["status"] == "success"
    assert len(dictionary["dataframe"]) == 50