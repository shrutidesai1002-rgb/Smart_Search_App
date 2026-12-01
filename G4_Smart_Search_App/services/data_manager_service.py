"""Pure CSV management, validation, preparation, and search helpers."""

from collections.abc import Mapping
from pathlib import Path
from typing import IO

import pandas as pd

from data_loader import (
    CONTACT_COLUMNS,
    DICTIONARY_COLUMNS,
    detect_missing,
    get_dataset_summary,
    load_csv,
    prepare_for_search,
    validate_contacts,
    validate_dictionary,
)
from search_algorithms import binary_search_all, is_sorted, normalize_key


MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_UPLOAD_ROWS = 200_000
PROJECT_DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _dataset_config(kind: str) -> tuple[tuple[str, ...], str, str]:
    """Return required columns, key column, and filename for a supported dataset."""
    normalized_kind = kind.strip().casefold()
    if normalized_kind == "contacts":
        return CONTACT_COLUMNS, "name", "contacts.csv"
    if normalized_kind == "dictionary":
        return DICTIONARY_COLUMNS, "word", "dictionary.csv"
    raise ValueError("Choose Contacts or Dictionary as the dataset type.")


def _error_result(message: str) -> dict[str, object]:
    """Build the standard non-throwing load error response."""
    return {"status": "error", "dataframe": None, "errors": [message]}


def _is_blank_key(value: object) -> bool:
    """Recognize null, whitespace-only, and normalized-empty search keys."""
    try:
        if bool(pd.isna(value)):
            return True
    except (TypeError, ValueError):
        pass
    return not normalize_key(value)


def _sample_records(dataframe: pd.DataFrame) -> list[dict[str, object]]:
    """Return a small, plain-Python sample for a pipeline explanation."""
    return dataframe.head(5).to_dict(orient="records")


def load_uploaded_file(file_obj: IO[bytes], kind: str) -> dict[str, object]:
    """Load a supported uploaded CSV, returning friendly errors instead of raising.

    Files larger than 5 MB are rejected to limit parsing memory. More than
    200,000 data rows are rejected to keep validation and browser tables usable.
    """
    try:
        required_columns, _, _ = _dataset_config(kind)
    except ValueError as error:
        return _error_result(str(error))

    try:
        if hasattr(file_obj, "getbuffer"):
            uploaded_size = file_obj.getbuffer().nbytes  # type: ignore[attr-defined]
        else:
            current_position = file_obj.tell()
            file_obj.seek(0, 2)
            uploaded_size = file_obj.tell()
            file_obj.seek(current_position)
        if uploaded_size > MAX_UPLOAD_BYTES:
            return _error_result("This CSV is over 5 MB. Use a smaller file to avoid excess memory use.")

        file_obj.seek(0)
        dataframe = load_csv(file_obj, required_columns)
        if len(dataframe) > MAX_UPLOAD_ROWS:
            return _error_result(
                "This CSV has more than 200,000 rows. Use a smaller dataset for responsive analysis."
            )
        return {"status": "success", "dataframe": dataframe, "errors": []}
    except UnicodeDecodeError:
        return _error_result("This file is not valid UTF-8 text. Save it as a UTF-8 CSV and try again.")
    except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
        return _error_result(str(error))
    except Exception as error:
        return _error_result(f"The CSV could not be read: {error}")
    finally:
        try:
            file_obj.seek(0)
        except (AttributeError, OSError, ValueError):
            pass


def load_bundled_dataset(kind: str) -> dict[str, object]:
    """Read the selected bundled CSV without writing to either project dataset."""
    try:
        required_columns, _, filename = _dataset_config(kind)
        dataframe = load_csv(PROJECT_DATA_DIR / filename, required_columns)
        return {"status": "success", "dataframe": dataframe, "errors": []}
    except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
        return _error_result(str(error))


def analyze_dataset(dataframe: pd.DataFrame, kind: str) -> dict[str, object]:
    """Combine the shared summary, missing-value counts, and schema validation."""
    _dataset_config(kind)
    validator = validate_contacts if kind.strip().casefold() == "contacts" else validate_dictionary
    return {
        "summary": get_dataset_summary(dataframe),
        "missing_values": detect_missing(dataframe),
        "validation": validator(dataframe),
    }


def preparation_steps(dataframe: pd.DataFrame, kind: str) -> list[dict[str, object]]:
    """Describe raw, blank-removal, normalization, sorting, and verification stages."""
    _, key_column, _ = _dataset_config(kind)
    if key_column not in dataframe.columns:
        raise ValueError(f"This dataset is missing its search column: {key_column}.")

    raw_copy = dataframe.copy(deep=True)
    blank_mask = dataframe[key_column].map(_is_blank_key)
    nonblank = dataframe.loc[~blank_mask].copy(deep=True)
    normalized = nonblank.copy(deep=True)
    normalized["search_key"] = normalized[key_column].map(normalize_key)
    sorted_frame, keys = prepare_for_search(dataframe, key_column)
    verified = is_sorted(keys)

    return [
        {
            "stage": "raw",
            "title": "Raw rows",
            "rows": len(raw_copy),
            "sample": _sample_records(raw_copy),
        },
        {
            "stage": "blank_keys_removed",
            "title": "Blank search keys removed",
            "rows": len(nonblank),
            "removed_rows": len(raw_copy) - len(nonblank),
            "sample": _sample_records(nonblank),
        },
        {
            "stage": "normalized",
            "title": "Keys normalized",
            "rows": len(normalized),
            "sample": _sample_records(normalized),
        },
        {
            "stage": "sorted",
            "title": "Rows sorted by search key",
            "rows": len(sorted_frame),
            "sample": _sample_records(sorted_frame),
        },
        {
            "stage": "verified",
            "title": "Sortedness verified",
            "rows": len(keys),
            "is_sorted": verified,
            "sample_keys": keys[:5],
            "sample": _sample_records(sorted_frame),
        },
    ]


def clean_dataset(dataframe: pd.DataFrame, kind: str) -> tuple[pd.DataFrame, list[str]]:
    """Return a copy without blank search keys or exact duplicate rows."""
    _, key_column, _ = _dataset_config(kind)
    if key_column not in dataframe.columns:
        raise ValueError(f"This dataset is missing its search column: {key_column}.")

    nonblank_mask = ~dataframe[key_column].map(_is_blank_key)
    nonblank = dataframe.loc[nonblank_mask].copy(deep=True)
    removed_blank = len(dataframe) - len(nonblank)
    cleaned = nonblank.drop_duplicates(keep="first").copy(deep=True)
    removed_duplicates = len(nonblank) - len(cleaned)
    actions: list[str] = []
    if removed_blank:
        actions.append(
            f"Removed {removed_blank} row(s) with blank-key {key_column} values."
        )
    if removed_duplicates:
        actions.append(f"Removed {removed_duplicates} exact duplicate row(s).")
    if not actions:
        actions.append("No blank-key or exact duplicate rows needed removal.")
    return cleaned, actions


def prepare_dataset_for_export(dataframe: pd.DataFrame, kind: str) -> pd.DataFrame:
    """Return sorted, nonblank data without the internal search_key column."""
    _, key_column, _ = _dataset_config(kind)
    prepared, keys = prepare_for_search(dataframe, key_column)
    if not is_sorted(keys):
        raise ValueError("Prepared search keys are not sorted.")
    return prepared.drop(columns=["search_key"], errors="ignore").copy(deep=True)


def search_dataset(dataframe: pd.DataFrame, kind: str, query: str) -> dict[str, object]:
    """Search a prepared dataset with manual binary search and return matched rows."""
    _, key_column, _ = _dataset_config(kind)
    normalized_query = normalize_key(query)
    if not normalized_query:
        return {"status": "empty_query", "matches": [], "comparisons": 0}

    prepared, keys = prepare_for_search(dataframe, key_column)
    if not is_sorted(keys):
        raise ValueError("Prepared search keys are not sorted.")
    indices, comparisons = binary_search_all(keys, normalized_query)
    visible_frame = prepared.drop(columns=["search_key"], errors="ignore")
    matches = visible_frame.iloc[indices].to_dict(orient="records")
    return {
        "status": "found" if matches else "not_found",
        "matches": matches,
        "comparisons": comparisons,
    }


def dataset_to_csv_bytes(dataframe: pd.DataFrame) -> bytes:
    """Encode a DataFrame as a UTF-8 CSV download without changing it."""
    return dataframe.to_csv(index=False).encode("utf-8")