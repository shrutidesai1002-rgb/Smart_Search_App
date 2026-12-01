"""Pure search and contact-management operations for the Contact Finder."""

import re
from collections.abc import Sequence

import pandas as pd

from data_loader import CONTACT_COLUMNS, prepare_for_search
from search_algorithms import (
    binary_search_all,
    binary_search_first,
    binary_search,
    is_sorted,
    linear_search,
    normalize_key,
)


PHONE_PATTERN = re.compile(r"^[0-9+\- ]+$")
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _clean_contact_frame(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Return a deep copy without the temporary search key column."""
    return dataframe.drop(columns=["search_key"], errors="ignore").copy(deep=True)


def _sort_contacts(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Sort a contact copy by the same normalized name key used in search."""
    clean_frame = _clean_contact_frame(dataframe)
    prepared, _ = prepare_for_search(clean_frame, "name")
    return prepared.drop(columns=["search_key"]).copy(deep=True)


def _contact_errors(name: str, phone: str, email: str) -> list[str]:
    """Return plain-language field validation messages for one contact."""
    errors: list[str] = []
    if not name.strip():
        errors.append("Name is required.")
    if not phone.strip() or PHONE_PATTERN.fullmatch(phone.strip()) is None:
        errors.append("Phone may contain only digits, plus signs, hyphens, and spaces.")
    if EMAIL_PATTERN.fullmatch(email.strip()) is None:
        errors.append("Enter an email address in a format such as name@example.com.")
    return errors


def _required_column_errors(dataframe: pd.DataFrame) -> list[str]:
    """Check that a contact table has the columns needed by its services."""
    missing_columns = [column for column in CONTACT_COLUMNS if column not in dataframe]
    if missing_columns:
        return [f"Contact data is missing required columns: {', '.join(missing_columns)}."]
    return []


def _find_contact_position(dataframe: pd.DataFrame, contact_id: int | str) -> int:
    """Find an ID by checking each row, without using a DataFrame search filter."""
    requested_id = str(contact_id).strip()
    for position, existing_id in enumerate(dataframe["id"].tolist()):
        if str(existing_id).strip() == requested_id:
            return position
    return -1


def _has_duplicate_contact(
    dataframe: pd.DataFrame,
    name: str,
    phone: str,
    skip_position: int = -1,
) -> bool:
    """Check for the same normalized name and phone in another contact row."""
    wanted_name = normalize_key(name)
    wanted_phone = phone.strip()
    for position, row in enumerate(dataframe.to_dict(orient="records")):
        if position == skip_position:
            continue
        if (
            normalize_key(row.get("name")) == wanted_name
            and str(row.get("phone", "")).strip() == wanted_phone
        ):
            return True
    return False


def search_contacts(
    df_sorted: pd.DataFrame, keys: Sequence[str], query: str
) -> dict[str, object]:
    """Search sorted contacts and report matches and both comparison counts."""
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
        raise ValueError("Contact keys must match the rows and be sorted before searching.")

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
    """Find the first insertion position for a prefix in sorted normalized keys."""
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
    """Return up to limit distinct contact names beginning with a prefix.

    A binary search locates the start in O(log n), then a short forward scan
    collects k matching keys, for O(log n + k) work. If the prefix is not an
    exact key, its lower-bound insertion point is used instead.
    """
    del df_sorted  # The aligned frame is accepted for a shared service interface.
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("limit must be a non-negative integer.")
    normalized_prefix = normalize_key(prefix)
    if not normalized_prefix or limit == 0:
        return []
    if not is_sorted(keys):
        raise ValueError("Contact keys must be sorted before suggesting prefixes.")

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


def add_contact(
    df: pd.DataFrame, name: str, phone: str, email: str
) -> tuple[pd.DataFrame, list[str]]:
    """Validate and add a contact, returning a sorted copy and any errors."""
    original_copy = _clean_contact_frame(df)
    errors = _required_column_errors(df) + _contact_errors(name, phone, email)
    if errors:
        return original_copy, errors
    if _has_duplicate_contact(df, name, phone):
        return original_copy, ["A contact with the same name and phone already exists."]

    numeric_ids = pd.to_numeric(df["id"], errors="coerce")
    if numeric_ids.isna().any():
        return original_copy, ["Contact IDs must be numeric before adding a contact."]
    next_id = int(numeric_ids.max()) + 1 if not numeric_ids.empty else 1
    while _find_contact_position(df, next_id) >= 0:
        next_id += 1

    new_row = pd.DataFrame(
        [{"id": next_id, "name": name.strip(), "phone": phone.strip(), "email": email.strip()}]
    )
    updated = pd.concat([original_copy, new_row], ignore_index=True)
    return _sort_contacts(updated), []


def edit_contact(
    df: pd.DataFrame,
    contact_id: int | str,
    name: str,
    phone: str,
    email: str,
) -> tuple[pd.DataFrame, list[str]]:
    """Edit one contact by ID and return a sorted copy without changing df."""
    original_copy = _clean_contact_frame(df)
    errors = _required_column_errors(df) + _contact_errors(name, phone, email)
    if errors:
        return original_copy, errors

    position = _find_contact_position(df, contact_id)
    if position < 0:
        return original_copy, [f"No contact with ID {contact_id} was found."]
    if _has_duplicate_contact(df, name, phone, skip_position=position):
        return original_copy, ["Another contact already has the same name and phone."]

    updated = original_copy.copy(deep=True)
    row_index = updated.index[position]
    updated.loc[row_index, ["name", "phone", "email"]] = [
        name.strip(),
        phone.strip(),
        email.strip(),
    ]
    return _sort_contacts(updated), []


def delete_contact(
    df: pd.DataFrame, contact_id: int | str
) -> tuple[pd.DataFrame, list[str]]:
    """Delete one contact by ID and return a sorted copy without changing df."""
    original_copy = _clean_contact_frame(df)
    column_errors = _required_column_errors(df)
    if column_errors:
        return original_copy, column_errors

    position = _find_contact_position(df, contact_id)
    if position < 0:
        return original_copy, [f"No contact with ID {contact_id} was found."]

    remaining = original_copy.iloc[
        [row_position for row_position in range(len(original_copy)) if row_position != position]
    ].copy(deep=True)
    return _sort_contacts(remaining), []