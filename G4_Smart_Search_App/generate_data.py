"""Create the fictional contact and dictionary CSV files for G4 SearchLab."""

import csv
import shutil
from datetime import datetime
from pathlib import Path
from typing import Sequence


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"

CONTACT_NAMES = [
    "Mina Patel",
    "Zoe Carter",
    "Alex Morgan",
    "Jordan Lee",
    "Riley Chen",
    "Sam Rivera",
    "Talia Brooks",
    "Noah Kim",
    "Avery Quinn",
    " alex morgan ",
    "Emil Park",
    "Nina Wells",
    "Omar Fields",
    "Casey Rowan",
    "Sana Reed",
    "Theo Brooks",
    "Morgan Vale",
    "RILEY CHEN",
    "Priya Stone",
    "Drew Ellis",
    "Harper Moon",
    "Ira Cole",
    "Lena Frost",
    "Micah Lane",
    "Rory Blake",
    "June Park",
    "Kai Mercer",
    "Ari Bell",
    "Quinn Hayes",
    "Eden Shaw",
]

DICTIONARY_ENTRIES = [
    ("algorithm", "A clear set of steps for solving a problem."),
    ("array", "An ordered collection of values."),
    ("binary", "A system that uses two possible values, often 0 and 1."),
    ("branch", "A choice in a program based on a condition."),
    ("cache", "Fast temporary storage for recently used information."),
    ("casefold", "A way to compare text without caring about letter case."),
    ("complexity", "How an algorithm's work grows as its input grows."),
    ("compare", "To check how two values relate."),
    ("comparison", "One check between two values."),
    ("contact", "Saved information about a person."),
    ("data", "Information that a program can use."),
    ("dataset", "A collection of related information."),
    ("dictionary", "A collection of words and their explanations."),
    ("divide", "To split something into smaller parts."),
    ("duplicate", "A value that appears more than once."),
    ("empty", "Containing no items or information."),
    ("email", "An address used to send messages online."),
    ("equality", "The state of two values being the same."),
    ("even", "A whole number divisible by two."),
    ("example", "A sample that helps explain an idea."),
    ("index", "The position of an item in a list."),
    ("input", "Information given to a program."),
    ("iterative", "Repeated step by step using a loop."),
    ("key", "A value used to find or order information."),
    ("linear", "Following items one by one in a sequence."),
    ("list", "An ordered collection of items."),
    ("loop", "Code that runs repeatedly."),
    ("low", "The starting position of a search range."),
    ("meaning", "An explanation of what a word represents."),
    ("median", "The middle value after values are ordered."),
    ("memory", "Computer space used to hold information."),
    ("middle", "The center position of a range."),
    ("normalize", "To put values into a consistent form."),
    ("order", "The arrangement of items."),
    ("output", "A result produced by a program."),
    ("phone", "A number used to call someone."),
    ("pivot", "A chosen value used to divide a range."),
    ("record", "One complete row of related data."),
    ("result", "The answer returned by an operation."),
    ("search", "The process of looking for a target value."),
    ("sort", "To arrange values in a chosen order."),
    ("sorted", "Arranged according to a consistent order."),
    ("space", "The memory an algorithm needs while running."),
    ("step", "One part of a larger process."),
    ("target", "The value a search is trying to find."),
    ("time", "How long an operation takes to run."),
    ("trace", "A record of the steps an algorithm took."),
    ("unsorted", "Not arranged according to an order."),
    ("value", "One piece of information."),
    ("word", "A set of letters with a meaning."),
]


def _unique_backup_path(path: Path) -> Path:
    """Choose a timestamped backup filename that does not replace an older one."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = path.with_name(f"{path.name}.{timestamp}.bak")
    suffix = 1

    while backup_path.exists():
        backup_path = path.with_name(f"{path.name}.{timestamp}_{suffix}.bak")
        suffix += 1

    return backup_path


def _confirm_overwrite(paths: Sequence[Path]) -> bool:
    """Ask before replacing existing CSV files and back them up if approved."""
    existing_paths = [path for path in paths if path.exists()]

    for path in existing_paths:
        answer = input(f"{path.name} already exists. Replace it? (y/N): ")
        if answer.strip().casefold() not in ("y", "yes"):
            print("No CSV files were changed.")
            return False

    # Keep a copy of every approved existing file before writing any new data.
    for path in existing_paths:
        backup_path = _unique_backup_path(path)
        shutil.copy2(path, backup_path)
        print(f"Backup created: {backup_path.name}")

    return True


def _write_csv(
    path: Path, columns: Sequence[str], rows: Sequence[Sequence[str]]
) -> None:
    """Write column names and data rows to one UTF-8 CSV file."""
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(columns)
        writer.writerows(rows)


def main() -> None:
    """Create both project datasets after checking for existing files."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    contacts_path = DATA_DIR / "contacts.csv"
    dictionary_path = DATA_DIR / "dictionary.csv"

    contact_rows = [
        (
            str(index + 1),
            name,
            f"000-555-{100 + index:04d}",
            f"contact{index + 1:02d}@example.com",
        )
        for index, name in enumerate(CONTACT_NAMES)
    ]
    dictionary_rows = [
        (str(index + 1), word, meaning)
        for index, (word, meaning) in enumerate(DICTIONARY_ENTRIES)
    ]

    output_paths = (contacts_path, dictionary_path)
    if not _confirm_overwrite(output_paths):
        return

    _write_csv(
        contacts_path,
        ("id", "name", "phone", "email"),
        contact_rows,
    )
    _write_csv(
        dictionary_path,
        ("id", "word", "meaning"),
        dictionary_rows,
    )
    print(f"Created {len(contact_rows)} fictional contacts: {contacts_path}")
    print(f"Created {len(dictionary_rows)} dictionary entries: {dictionary_path}")


if __name__ == "__main__":
    main()