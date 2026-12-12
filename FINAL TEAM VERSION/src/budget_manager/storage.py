"""Reading and writing the CSV file. No transaction rules and no printing here."""

import csv
from pathlib import Path

from budget_manager.models import FIELDS, Transaction
from budget_manager.validation import (
    make_transaction,
    row_from_values,
    split_duplicates,
)


def load(path: Path) -> tuple[list[Transaction], list[str], list[list[str]]]:
    """Read every row of the file.

    Returns three lists:
    - the valid transactions,
    - one message per row that was left out ("Row N: why"),
    - those left-out rows exactly as they are in the file, so save() can write them back.

    Raises ValueError when the whole file is unusable: a wrong header line,
    or a file that is not UTF-8 text.
    """
    if not path.exists():
        return [], [], []
    checked: list[tuple[int, Transaction]] = []
    problems: list[tuple[int, str]] = []
    raw_rows: dict[int, list[str]] = {}
    try:
        # utf-8-sig also reads the invisible mark Excel puts at the start of "CSV UTF-8" files
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header is None:  # an empty file
                return [], [], []
            if tuple(header) != FIELDS:
                missing = [name for name in FIELDS if name not in header]
                problem = f"missing column(s): {', '.join(missing)}; " if missing else ""
                raise ValueError(
                    f"{path}: {problem}the first line must be {','.join(FIELDS)}, "
                    f"got {','.join(header)}"
                )
            for values in reader:
                if not values:  # a blank line is not a transaction
                    continue
                # line_num is the line in the file, so a blank line does not shift the numbers
                line = reader.line_num
                raw_rows[line] = values
                try:
                    checked.append((line, make_transaction(row_from_values(values))))
                except ValueError as error:
                    problems.append((line, str(error)))
    except UnicodeDecodeError:
        raise ValueError(f"{path} is not UTF-8 text; save it as 'CSV UTF-8'") from None
    except csv.Error as error:
        raise ValueError(f"{path} is not a readable CSV file: {error}") from None

    kept, duplicate_problems = split_duplicates(checked)
    problems = sorted(problems + duplicate_problems)  # in the order of the file
    transactions = [t for _, t in kept]
    errors = [f"Row {line}: {message}" for line, message in problems]
    left_out = [raw_rows[line] for line, _ in problems]
    return transactions, errors, left_out


def save(
    path: Path, transactions: list[Transaction], left_out: list[list[str]] | None = None
) -> None:
    """Write the valid transactions, then the left-out rows unchanged.

    Writing the left-out rows back means a save never deletes a row from the file,
    even one that is invalid (Practice I feedback). A temporary file is written
    first, so a crash never leaves half a file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with open(temporary, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        for t in transactions:
            writer.writerow([t.id, t.date, t.kind, t.category, f"{t.amount:.2f}", t.currency])
        for values in left_out or []:
            writer.writerow(values)
    temporary.replace(path)
