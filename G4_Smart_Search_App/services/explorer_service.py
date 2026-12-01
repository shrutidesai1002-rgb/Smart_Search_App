"""Pure parsing and trace helpers for the Algorithm Explorer."""

import math
import random
from collections.abc import Mapping, Sequence
from typing import TypeAlias

from search_algorithms import binary_search_steps, is_sorted, linear_search, normalize_key


MAX_EXPLORER_ITEMS = 40
WORD_BANK = (
    "algorithm", "array", "binary", "branch", "cache", "casefold", "complexity",
    "compare", "comparison", "contact", "data", "dataset", "dictionary", "divide",
    "duplicate", "empty", "email", "equality", "even", "example", "index", "input",
    "iterative", "key", "linear", "list", "loop", "low", "meaning", "median",
    "memory", "middle", "normalize", "order", "output", "phone", "pivot", "record",
    "result", "search", "sort", "sorted", "space", "step", "target", "time", "trace",
    "unsorted", "value", "word",
)

ExplorerItem: TypeAlias = int | str


def _validate_mode(mode: str) -> str:
    """Return a supported lower-case mode or raise a clear argument error."""
    normalized_mode = mode.strip().casefold()
    if normalized_mode not in {"numbers", "words"}:
        raise ValueError("Choose either Numbers or Words mode.")
    return normalized_mode


def _as_integer(value: object, label: str = "value") -> int:
    """Convert one integer-like value or explain why it is not valid."""
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a whole number.")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError as error:
            raise ValueError(f"{label} must be a whole number.") from error
    raise ValueError(f"{label} must be a whole number.")


def _numeric_search_keys(values: Sequence[object]) -> tuple[list[str], list[int]]:
    """Encode integers as sortable strings for the existing text-key search."""
    numbers = [_as_integer(value, "Every item") for value in values]
    if not numbers:
        return [], numbers

    # A shared offset and fixed width preserve numeric order in string comparisons.
    offset = max(0, -min(numbers))
    shifted = [number + offset for number in numbers]
    width = max(1, max(len(str(number)) for number in shifted))
    return [f"{number:0{width}d}" for number in shifted], numbers


def _comparison_keys(
    items: Sequence[ExplorerItem], mode: str
) -> tuple[list[str], list[int] | None]:
    """Create comparison keys aligned to items without changing their display values."""
    normalized_mode = _validate_mode(mode)
    if normalized_mode == "numbers":
        keys, numeric_items = _numeric_search_keys(items)
        return keys, numeric_items
    return [normalize_key(item) for item in items], None


def parse_custom_input(
    text: str, mode: str
) -> tuple[list[ExplorerItem], list[str]]:
    """Parse comma-separated integers or words and return any readable errors."""
    try:
        normalized_mode = _validate_mode(mode)
    except ValueError as error:
        return [], [str(error)]

    if not text.strip():
        return [], ["Enter at least one value, separated by commas."]

    raw_items = text.split(",")
    if len(raw_items) > MAX_EXPLORER_ITEMS:
        return [], [f"Use no more than {MAX_EXPLORER_ITEMS} items so the display stays readable."]

    trimmed_items = [item.strip() for item in raw_items]
    if any(not item for item in trimmed_items):
        return [], ["Remove blank items; place one value between each comma."]

    if normalized_mode == "words":
        return trimmed_items, []

    numbers: list[int] = []
    for item_number, item in enumerate(trimmed_items, start=1):
        try:
            numbers.append(int(item))
        except ValueError:
            return [], [f"Item {item_number} ({item!r}) is not a whole number."]
    return numbers, []


def make_demo_list(kind: str, size: int, seed: int = 42) -> list[ExplorerItem]:
    """Create a seeded, sorted list of unique integers or beginner-friendly words."""
    normalized_kind = kind.strip().casefold()
    if normalized_kind not in {"numbers", "words"}:
        raise ValueError("Choose either Numbers or Words for the demo list.")
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        raise ValueError("List size must be a non-negative whole number.")

    generator = random.Random(seed)
    if normalized_kind == "numbers":
        if size > 2001:
            raise ValueError("Number demo lists can contain at most 2,001 values.")
        return sorted(generator.sample(range(-1000, 1001), size))

    if size > len(WORD_BANK):
        raise ValueError(f"Word demo lists can contain at most {len(WORD_BANK)} words.")
    return sorted(generator.sample(WORD_BANK, size), key=normalize_key)


def prepare_explorer_data(items: Sequence[ExplorerItem], mode: str) -> dict[str, object]:
    """Report sortedness and a sorted copy without changing the original input."""
    normalized_mode = _validate_mode(mode)
    original_items = list(items)
    comparison_keys, numeric_items = _comparison_keys(original_items, normalized_mode)
    already_sorted = is_sorted(comparison_keys)

    if normalized_mode == "numbers":
        if numeric_items is None:
            raise ValueError("Number mode needs whole-number items.")
        sorted_items: list[ExplorerItem] = sorted(numeric_items)
    else:
        sorted_items = sorted(original_items, key=lambda item: normalize_key(item))

    warning = (
        None
        if already_sorted
        else "Binary Search needs sorted data. Choose 'Sort it for me' before searching."
    )
    return {
        "items": original_items,
        "already_sorted": already_sorted,
        "sorted_items": sorted_items,
        "warning": warning,
    }


def build_trace(
    items: Sequence[ExplorerItem], target: ExplorerItem, mode: str
) -> dict[str, object]:
    """Run the existing step tracer and return its result plus display metadata."""
    normalized_mode = _validate_mode(mode)
    item_list = list(items)
    comparison_keys, numeric_items = _comparison_keys(item_list, normalized_mode)
    if not is_sorted(comparison_keys):
        raise ValueError("Binary Search needs a sorted list. Sort the list before tracing.")

    if normalized_mode == "numbers":
        search_values = [*item_list, target]
        encoded_values, numeric_values = _numeric_search_keys(search_values)
        encoded_items = encoded_values[:-1]
        encoded_target = encoded_values[-1]
        original_numbers = numeric_values[:-1]
        result_index, steps = binary_search_steps(encoded_items, encoded_target)
        _, linear_comparisons = linear_search(encoded_items, encoded_target)
        # Show original integers while preserving the trace's correct numeric ordering.
        for step in steps:
            step["mid_value"] = original_numbers[int(step["mid"])]
    else:
        result_index, steps = binary_search_steps(item_list, target)
        _, linear_comparisons = linear_search(item_list, target)

    count = len(steps)
    theoretical_maximum = math.floor(math.log2(len(item_list))) + 1 if item_list else 0
    terminal_state: dict[str, object] | None = None

    if result_index == -1:
        if steps:
            last_step = steps[-1]
            final_low = int(last_step["low"])
            final_high = int(last_step["high"])
            middle = int(last_step["mid"])
            if last_step["comparison"] == "less":
                final_high = middle - 1
            else:
                final_low = middle + 1
        else:
            final_low = 0
            final_high = -1
        terminal_state = {
            "low": final_low,
            "high": final_high,
            "mid": None,
            "mid_value": None,
            "comparison": "not_found",
            "eliminated_half": "all remaining indices",
            "remaining_range_size": 0,
            "terminal": True,
        }

    return {
        "steps": steps,
        "final_result": result_index,
        "found": result_index >= 0,
        "comparisons": count,
        "linear_comparisons": linear_comparisons,
        "theoretical_maximum": theoretical_maximum,
        "dataset_size": len(item_list),
        "terminal_state": terminal_state,
    }


def count_target_matches(
    items: Sequence[ExplorerItem], target: ExplorerItem, mode: str
) -> int:
    """Count normalized values equal to the target for a duplicate-result notice."""
    normalized_mode = _validate_mode(mode)
    if normalized_mode == "numbers":
        encoded_values, _ = _numeric_search_keys([*items, target])
        target_key = encoded_values[-1]
        return sum(1 for key in encoded_values[:-1] if key == target_key)

    normalized_target = normalize_key(target)
    return sum(1 for item in items if normalize_key(item) == normalized_target)


def describe_step(step: Mapping[str, object], target: ExplorerItem) -> str:
    """Explain one comparison or the final exhausted range in plain language."""
    if step.get("comparison") == "not_found" or step.get("terminal") is True:
        low = step.get("low", 0)
        high = step.get("high", -1)
        return (
            f"The search range is empty: low is {low} and high is {high}. "
            "Low is greater than high, so the target is not in the list."
        )

    middle_value = step.get("mid_value")
    middle_index = int(step["mid"])
    low = int(step["low"])
    high = int(step["high"])
    comparison = step.get("comparison")

    if comparison == "equal":
        return f"Middle element is {middle_value}. It equals target {target}, so the target is found at index {middle_index}."
    if comparison == "less":
        return (
            f"Middle element is {middle_value}. The target {target} is less than it, "
            f"so we keep the left half and discard indices {middle_index + 1} to {high}."
        )
    if comparison == "greater":
        return (
            f"Middle element is {middle_value}. It is less than target {target}, "
            f"so we keep the right half and discard indices {low} to {middle_index}."
        )
    return "This search step has no recognized comparison."


def cell_states(n: int, step: Mapping[str, object]) -> list[str]:
    """Label each array position as active, eliminated, mid, or found."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("Array length must be a non-negative whole number.")

    low = int(step.get("low", 0))
    high = int(step.get("high", -1))
    middle_value = step.get("mid")
    comparison = step.get("comparison")
    states = [
        "active" if low <= index <= high else "eliminated"
        for index in range(n)
    ]

    if isinstance(middle_value, int) and not isinstance(middle_value, bool):
        if 0 <= middle_value < n:
            states[middle_value] = "found" if comparison == "equal" else "mid"

    return states


def remaining_sizes(trace: Mapping[str, object]) -> list[int]:
    """Return the starting and after-step sizes for the shrinking search range."""
    dataset_size = int(trace.get("dataset_size", 0))
    steps = trace.get("steps", [])
    if not isinstance(steps, list):
        raise ValueError("Trace steps must be a list.")

    sizes = [dataset_size]
    for step in steps:
        if not isinstance(step, Mapping):
            raise ValueError("Every trace step must be a mapping of step details.")
        sizes.append(max(0, int(step["remaining_range_size"])))
    return sizes