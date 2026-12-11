"""
storage.py - Reading and writing the CSV files (transactions and limits).

This file is the only place that touches the disk. It does not ask the user
anything and does not print anything: it loads rows, turns them into
Transaction objects, and saves them back.
(Brief: "Storage - persistence and file I/O", its own layer.)

What is inside:
- load_transactions(path): reads the CSV and returns three lists:
    - accepted: the valid Transaction objects.
    - rejected: the invalid rows, as messages with the row number,
      for example "Row 6: amount must be > 0, got -5".
    - rejected_rows: the same invalid rows as dictionaries, with the row
      number, the original 7 values and the reason, so they can be saved.
  One bad row never stops the rest of the file from loading.
- save_transactions(path, transactions): writes all transactions to the CSV,
  replacing the old content, so the file always matches the program.
- _atomic_write_csv(path, fieldnames, rows): the internal helper that
  save_transactions and save_limits use to replace a file safely.
- rejected_path(path): the quarantine file next to path, for example
  data/transactions.csv -> data/transactions.rejected.csv.
- save_rejected_rows(path, rejected_rows): adds the invalid rows of path
  to the end of its quarantine file.
- load_limits(path): reads the monthly spending limits from a CSV file and
  returns (limits, rejected), validated like the transactions.
- save_limits(path, limits): writes the limits to the CSV file.

Tools used:
- with open(...) so the file is always closed (manual 7.1).
- csv.DictReader / csv.DictWriter with newline="" (manual 7.3).
- pathlib.Path for paths, .exists() and .mkdir(exist_ok=True) (manual 7.2).
  .parent (the folder of a file) and .stem (the file name without ".csv")
  are not in the manual (see AI_DISCLOSURE.md).
- Not in the manual either (see AI_DISCLOSURE.md), for the atomic write:
  os.replace (swap two files in one step), os.fsync (force the data to the
  disk), path.with_name (the same folder, another file name) and .unlink()
  (delete a file).
- try / except / else inside the loop: the validation loop pattern (manual 7.5).
- enumerate(..., start=2) for spreadsheet-style row numbers (manual 6.2).
- A set to detect repeated ids (manual 5.4).
- Returning several values as a tuple (manual 5.3).
- Only CSV files, as the course asked: transactions and limits are both
  flat tables (manual 7.3).

Rules followed:
- If the file does not exist yet, the program starts with an empty list.
- Saving never damages the old file. save_transactions and save_limits write
  a temporary file next to the real one (transactions.csv.tmp) and then swap
  it in with os.replace in one step. If the save fails halfway, the old file
  is kept exactly as it was and the temporary file is deleted.
- Duplicate ids are rejected: the first one is kept, the next ones are reported.
- A file without the 7 columns (for example separated by ";") raises ONE
  ValueError for the whole file, instead of one error per row.
- Invalid rows are never deleted. save_transactions only writes valid
  transactions, so when the working file is saved, its invalid rows go to
  the quarantine file next to it (transactions.csv -> transactions.rejected.csv)
  with the columns row_number, the original 7 columns, and reason. The
  quarantine file is appended to, never rewritten, so the rows of earlier
  sessions are kept. Each invalid row is written once: after the first save
  it is no longer in the main file, so it is not loaded again.
- Rows of an imported file are not quarantined: that file is only read,
  never rewritten, so its rows are never lost.
"""

import csv
import os
from pathlib import Path

from budget_manager.models import FIELDS, Transaction
from budget_manager.validation import validate_amount, validate_limit_category

# The 2 columns of the limits file, in order (like FIELDS for transactions).
LIMIT_FIELDS: list[str] = ["category", "limit"]

# The columns of the quarantine file: the row number, the 7 original
# columns, and the reason it was rejected.
REJECTED_FIELDS: list[str] = ["row_number"] + FIELDS + ["reason"]


def load_transactions(
    path: str | Path,
) -> tuple[list[Transaction], list[str], list[dict[str, str]]]:
    """Read a CSV file and return (accepted, rejected messages, rejected rows).

    rejected_rows has one dictionary per invalid row, with the keys
    row_number, the 7 original columns and reason, ready to be saved
    with save_rejected_rows.
    """
    # Path() turns the text "data/sample.csv" into a path object (manual 7.2).
    path = Path(path)

    # The three lists we will return.
    accepted: list[Transaction] = []
    rejected: list[str] = []
    rejected_rows: list[dict[str, str]] = []

    # If the file does not exist (first time using the program),
    # we return three empty lists instead of crashing.
    if not path.exists():
        return accepted, rejected, rejected_rows

    # A set to remember the ids we have already accepted.
    # A set is used because we only ask "have I seen this id?" (manual 5.4).
    seen_ids: set[str] = set()

    # "with" closes the file automatically when the block ends.
    # newline="" lets the csv module control line endings (manual 7.3).
    # encoding="utf-8" avoids problems with accents or symbols like €.
    with open(path, newline="", encoding="utf-8") as file:
        # DictReader turns each row into a dictionary using the header,
        # for example {"id": "T001", "amount": "18.50", ...}.
        # All values arrive as strings.
        reader = csv.DictReader(file)

        # enumerate(..., start=2): row 1 is the header,
        # so the first data row is row 2, like in Excel.
        for row_number, row in enumerate(reader, start=2):
            # The whole file is wrong if a column is missing, for example a CSV
            # exported from Spanish Excel, which uses ";" instead of ",". Then
            # every row would say "id is required", which does not help, so we
            # stop with ONE clear message instead (list comprehension, manual 6.1;
            # "in" on a dictionary checks its keys, manual 5.5).
            missing = [field for field in FIELDS if field not in row]
            if missing:
                raise ValueError(
                    f"file '{path}' has no column(s) {', '.join(missing)}. "
                    f"The first line must be: {','.join(FIELDS)} (separated by commas)"
                )

            try:
                # from_dict validates every field (see models.py).
                # If something is wrong, it raises ValueError.
                transaction = Transaction.from_dict(row)

                # Uniqueness can only be checked here, because only the loader
                # sees all the rows together.
                if transaction.id in seen_ids:
                    raise ValueError(f"id {transaction.id} is repeated")

            except ValueError as error:
                # We add the row number so the user can find and fix the row.
                # (Brief: "Row 4: amount must be > 0." - specific and locatable.)
                rejected.append(f"Row {row_number}: {error}")

                # Keep the original row too, exactly as it was in the file,
                # so it can be saved and never lost.
                raw_row = {"row_number": str(row_number)}
                for field in FIELDS:
                    raw_row[field] = row[field]
                raw_row["reason"] = str(error)
                rejected_rows.append(raw_row)

            else:
                # "else" runs only when there was no error (manual 3.2).
                accepted.append(transaction)
                seen_ids.add(transaction.id)

    # Three values returned together as a tuple; the caller unpacks them:
    # accepted, rejected, rejected_rows = load_transactions(...)
    return accepted, rejected, rejected_rows


def _atomic_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    """Internal helper: replace the CSV file at path with rows, all or nothing.

    If anything fails, the old file is left exactly as it was.
    """
    # Creates the folder (for example "data/") if it does not exist yet.
    # path.parent is the folder that contains the file;
    # exist_ok=True means "no error if it already exists" (manual 7.2).
    path.parent.mkdir(exist_ok=True)

    # Opening the real file in "w" mode would erase it at once: if writing
    # then failed halfway, the old data would be lost. So we write a
    # temporary file first, for example transactions.csv.tmp.
    # It must be in the SAME folder: os.replace is only atomic inside one
    # filesystem, and another folder could be on another disk.
    temporary = path.with_name(path.name + ".tmp")

    try:
        with open(temporary, "w", newline="", encoding="utf-8") as file:
            # DictWriter writes dictionaries as rows, using fieldnames as the columns.
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            # The first line of the file, for example id,date,kind,...
            # (Manual 7.3 trap: forgetting writeheader() on a new CSV.)
            writer.writeheader()
            writer.writerows(rows)

            # flush() sends Python's buffer to the operating system, and
            # os.fsync() asks the system to really write it to the disk,
            # so the temporary file is complete before it takes the old one's place.
            file.flush()
            os.fsync(file.fileno())

        # os.replace swaps the files in one step: anyone reading the file sees
        # the whole old file or the whole new one, never half of each.
        os.replace(temporary, path)

    except Exception:
        # Something failed: the real file was never touched. Delete the
        # half-written temporary file, then raise the same error again
        # ("raise" alone re-raises it), so the caller still sees it.
        if temporary.exists():
            temporary.unlink()
        raise


def save_transactions(path: str | Path, transactions: list[Transaction]) -> None:
    """Write all transactions to the CSV file, replacing its content safely."""
    # One dictionary per transaction. to_dict() gives the dictionary
    # that DictWriter needs (see models.py). List comprehension (manual 6.1).
    rows = [transaction.to_dict() for transaction in transactions]

    # We always write ALL the transactions, so the file is a full copy
    # of what the program has in memory (this is what makes undo safe).
    # The write is atomic: if it fails, the old file is kept as it was.
    _atomic_write_csv(Path(path), FIELDS, rows)


def rejected_path(path: str | Path) -> Path:
    """The quarantine file next to path: transactions.csv -> transactions.rejected.csv."""
    path = Path(path)
    # .stem is the file name without ".csv", for example "transactions".
    return path.parent / (path.stem + ".rejected.csv")


def save_rejected_rows(path: str | Path, rejected_rows: list[dict[str, str]]) -> None:
    """Add the invalid rows of path to the end of its quarantine file.

    The file is appended to, never rewritten, so the rows saved in earlier
    sessions are kept. The header is written only when the file is new.
    """
    quarantine = rejected_path(path)
    quarantine.parent.mkdir(exist_ok=True)   # same as in save_transactions

    # Check BEFORE opening: "a" mode creates the file if it is missing,
    # so after open() it would always exist.
    is_new_file = not quarantine.exists()

    # "a" mode adds to the end of the file and keeps what is already there.
    with open(quarantine, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=REJECTED_FIELDS)
        # Only a new file needs the header, or it would appear in the middle.
        if is_new_file:
            writer.writeheader()
        for row in rejected_rows:
            writer.writerow(row)


def load_limits(path: str | Path) -> tuple[dict[str, float], list[str]]:
    """Read the limits CSV file and return (valid limits, rejected messages).

    The file looks like:
        category,limit
        food,300.00
        home,650.00
    """
    path = Path(path)
    limits: dict[str, float] = {}
    rejected: list[str] = []

    # No file yet: no limits, not an error.
    if not path.exists():
        return limits, rejected

    # Same pattern as load_transactions: DictReader, row numbers, and
    # try / except / else so one bad limit never stops the others (manual 7.5).
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row_number, row in enumerate(reader, start=2):
            # A file without the 2 columns (for example edited by hand with
            # ";") is reported once, and the program still starts.
            missing = [field for field in LIMIT_FIELDS if field not in row]
            if missing:
                rejected.append(f"{path}: the first line must be: {','.join(LIMIT_FIELDS)}")
                return limits, rejected

            # Each limit is validated with the SAME rules as a transaction:
            # an existing expense category and a valid amount.
            try:
                category = validate_limit_category(row.get("category", ""))
                amount = validate_amount(row.get("limit", ""))
                # One limit per category: the first is kept, like repeated ids.
                if category in limits:
                    raise ValueError(f"category {category} is repeated")
            except ValueError as error:
                rejected.append(f"{path}: Row {row_number}: {error}")
            else:
                limits[category] = amount

    return limits, rejected


def save_limits(path: str | Path, limits: dict[str, float]) -> None:
    """Write the limits to the CSV file, replacing its content safely."""
    # .items() gives (category, amount) pairs (manual 5.5).
    rows = [
        {"category": category, "limit": f"{amount:.2f}"}
        for category, amount in limits.items()
    ]
    # Same atomic write as save_transactions.
    _atomic_write_csv(Path(path), LIMIT_FIELDS, rows)
