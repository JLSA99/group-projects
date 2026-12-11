"""Reading and writing CSV files. No business rules and no printing here."""

import csv
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from budget_manager.models import FIELDS, Transaction
from budget_manager.validation import make_transaction


class FileProblem(Exception):
    """The file cannot be read safely. The message says what to fix."""


def check_row_lengths(path: Path) -> None:
    """Reject rows with MORE fields than the header.

    pandas would silently shift or drop values in such a row, so we stop before reading.
    """
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.reader(f)
        header = next(rows, None)
        if header is None:
            return
        too_long = [
            f"Row {number} has {len(row)} fields but the header has {len(header)}"
            for number, row in enumerate(rows, start=2)
            if len(row) > len(header)
        ]
    if too_long:
        raise FileProblem(f"{path} cannot be read safely. {'; '.join(too_long)}. Fix these rows first.")


def read_table(path: Path) -> pd.DataFrame:
    """Read the CSV file into a table of text. Raises FileNotFoundError or FileProblem."""
    check_row_lengths(path)
    try:
        table = pd.read_csv(
            path,
            dtype=str,  # keep every value as text, so we check it ourselves
            keep_default_na=False,  # an empty cell stays "" and is reported as missing
            skip_blank_lines=False,  # so the row numbers match the file
            encoding="utf-8-sig",
        )
    except pd.errors.EmptyDataError:
        raise FileProblem(f"{path} is empty: it has no header row") from None
    missing = [name for name in FIELDS if name not in table.columns]
    if missing:
        message = f"{path} is missing columns: {', '.join(missing)} (expected: {', '.join(FIELDS)})"
        if len(table.columns) == 1 and ";" in table.columns[0]:
            message += ". The file looks separated by ';' instead of ','"
        raise FileProblem(message)
    return table


def load(path: Path) -> tuple[list[Transaction], list[str]]:
    """Check every row. Returns the valid transactions and one error message per bad row."""
    table = read_table(path)
    transactions: list[Transaction] = []
    errors: list[str] = []
    first_row_of: dict[str, int] = {}
    # start=2: row 1 of the file is the header
    for number, row in enumerate(table.to_dict("records"), start=2):
        try:
            transaction = make_transaction(row)
        except ValueError as error:
            errors.append(f"Row {number}: {error}")
            continue
        if transaction.id in first_row_of:
            errors.append(
                f"Row {number}: duplicate id {transaction.id} "
                f"(already used in Row {first_row_of[transaction.id]})"
            )
            continue
        first_row_of[transaction.id] = number
        transactions.append(transaction)
    return transactions, errors


def save(path: Path, transactions: list[Transaction]) -> None:
    """Write all transactions. A temporary file first, so a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with open(temporary, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for t in transactions:
            row = asdict(t)
            row["amount"] = f"{t.amount:.2f}"  # always two decimals in the file
            writer.writerow(row)
    temporary.replace(path)


def write_report(table: pd.DataFrame, path: Path) -> None:
    """Write a report as CSV: two decimals, and N/A where a value does not exist."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    table.to_csv(temporary, index=False, float_format="%.2f", na_rep="N/A")
    temporary.replace(path)