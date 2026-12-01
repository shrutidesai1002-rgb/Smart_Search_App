"""Load, validate, and prepare CSV datasets without changing their source."""

import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import IO, Sequence

import pandas as pd

from search_algorithms import is_sorted, normalize_key


CONTACT_COLUMNS = ("id", "name", "phone", "email")
DICTIONARY_COLUMNS = ("id", "word", "meaning")
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def load_csv(
    source: str | Path | IO[bytes] | IO[str],
    required_columns: Sequence[str],
) -> pd.DataFrame:
    """Read a CSV path or uploaded file and check its required columns.

    A missing path raises FileNotFoundError. Empty CSVs and missing columns
    raise ValueError with a message that describes what needs fixing.
    """
    if isinstance(source, (str, Path)):
        source_path = Path(source)
        if not source_path.is_file():
            raise FileNotFoundError(f"CSV file not found: {source_path}")
        source_label = str(source_path)
    else:
        source_label = str(getattr(source, "name", "uploaded CSV file"))

    try:
        dataframe = pd.read_csv(source)
    except pd.errors.EmptyDataError as error:
        raise ValueError(f"CSV file is empty: {source_label}") from error

    if dataframe.empty:
        raise ValueError(f"CSV file has no data rows: {source_label}")

    missing_columns = [
        column for column in required_columns if column not in dataframe.columns
    ]
    if missing_columns:
        missing_text = ", ".join(missing_columns)
        raise ValueError(f"CSV is missing required column(s): {missing_text}")

    return dataframe


def detect_missing(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Count null values and blank strings in each DataFrame column."""
    records: list[dict[str, object]] = []

    for column in dataframe.columns:
        null_count = int(dataframe[column].isna().sum())
        blank_count = int(
            dataframe[column]
            .map(lambda value: isinstance(value, str) and not value.strip())
            .sum()
        )
        records.append(
            {
                "column": column,
                "null_count": null_count,
                "blank_count": blank_count,
                "missing_count": null_count + blank_count,
            }
        )

    return pd.DataFrame(
        records,
        columns=("column", "null_count", "blank_count", "missing_count"),
    )


def _is_missing_or_blank(value: object) -> bool:
    """Return whether one cell is null or contains only whitespace."""
    try:
        if bool(pd.isna(value)):
            return True
    except (TypeError, ValueError):
        # A non-scalar cell cannot be reduced to one missing-value answer.
        pass

    return isinstance(value, str) and not value.strip()


def _validation_report(
    dataframe: pd.DataFrame,
    required_columns: Sequence[str],
    text_column: str,
    dataset_name: str,
    check_email: bool = False,
) -> dict[str, object]:
    """Build a readable validation report for one known CSV table."""
    issues: list[str] = []
    missing_columns = [
        column for column in required_columns if column not in dataframe.columns
    ]
    if missing_columns:
        issues.append(f"Missing required columns: {', '.join(missing_columns)}.")

    if text_column in dataframe.columns:
        blank_rows = [
            str(index + 2)
            for index, value in enumerate(dataframe[text_column].tolist())
            if _is_missing_or_blank(value)
        ]
        if blank_rows:
            issues.append(
                f"Blank {text_column} value(s) in CSV row(s): "
                f"{', '.join(blank_rows)}."
            )

    if "id" in dataframe.columns:
        duplicate_count = int(dataframe["id"].duplicated().sum())
        if duplicate_count:
            issues.append(
                f"Duplicate id value(s) found in {duplicate_count} additional row(s)."
            )

    if check_email and "email" in dataframe.columns:
        bad_email_rows = [
            str(index + 2)
            for index, value in enumerate(dataframe["email"].tolist())
            if _is_missing_or_blank(value)
            or EMAIL_PATTERN.fullmatch(str(value).strip()) is None
        ]
        if bad_email_rows:
            issues.append(
                "Badly formatted or blank email value(s) in CSV row(s): "
                f"{', '.join(bad_email_rows)}."
            )

    return {
        "dataset": dataset_name,
        "valid": not issues,
        "issue_count": len(issues),
        "issues": issues,
    }


def validate_contacts(dataframe: pd.DataFrame) -> dict[str, object]:
    """Report missing contact fields, blank names, duplicate ids, and bad emails."""
    return _validation_report(
        dataframe,
        CONTACT_COLUMNS,
        text_column="name",
        dataset_name="contacts",
        check_email=True,
    )


def validate_dictionary(dataframe: pd.DataFrame) -> dict[str, object]:
    """Report missing dictionary fields, blank words, and duplicate ids."""
    return _validation_report(
        dataframe,
        DICTIONARY_COLUMNS,
        text_column="word",
        dataset_name="dictionary",
    )


def _normalized_search_key(value: object) -> str:
    """Normalize a cell and treat Pandas null markers as blank search keys."""
    if _is_missing_or_blank(value):
        return ""
    return normalize_key(value)


def prepare_for_search(
    dataframe: pd.DataFrame, column: str
) -> tuple[pd.DataFrame, list[str]]:
    """Return a sorted copy and its normalized keys for manual binary search.

    Rows with blank search keys are dropped from the returned copy only. The
    original DataFrame is not changed. Sorting here is data preparation, not
    searching; binary search itself remains implemented by search_algorithms.
    """
    if column not in dataframe.columns:
        raise ValueError(f"Search column does not exist: {column}")

    prepared = dataframe.copy(deep=True)
    prepared["search_key"] = prepared[column].map(_normalized_search_key)
    prepared = prepared.loc[prepared["search_key"].ne("")].copy()

    # Pandas sorting is allowed for preparation; the search is still manual.
    sort_columns = ["search_key"]
    if "id" in prepared.columns:
        sort_columns.append("id")
    prepared = prepared.sort_values(by=sort_columns, kind="mergesort")
    prepared = prepared.reset_index(drop=True)

    keys: list[str] = prepared["search_key"].tolist()
    if not is_sorted(keys):
        raise ValueError("Prepared search keys are not in normalized sorted order.")

    return prepared, keys


def _unique_backup_path(path: Path) -> Path:
    """Create a timestamped backup name without replacing an earlier backup."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = path.with_name(f"{path.name}.{timestamp}.bak")
    suffix = 1

    while backup_path.exists():
        backup_path = path.with_name(f"{path.name}.{timestamp}_{suffix}.bak")
        suffix += 1

    return backup_path


def save_csv(dataframe: pd.DataFrame, path: str | Path) -> None:
    """Save a DataFrame, first backing up the destination if it already exists."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if output_path.is_file():
        backup_path = _unique_backup_path(output_path)
        shutil.copy2(output_path, backup_path)

    # Saving writes a new CSV; the input DataFrame is never edited in place.
    dataframe.to_csv(output_path, index=False)


def get_dataset_summary(dataframe: pd.DataFrame) -> dict[str, object]:
    """Summarize row count, columns, missing cells, and fully duplicate rows."""
    missing_report = detect_missing(dataframe)
    missing_count = int(missing_report["missing_count"].sum())

    return {
        "row_count": int(len(dataframe)),
        "columns": list(dataframe.columns),
        "missing_count": missing_count,
        "duplicate_count": int(dataframe.duplicated().sum()),
    }