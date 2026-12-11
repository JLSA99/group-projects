"""All the rules in one place. Every check raises ValueError with a clear message."""

import math
import re
from datetime import date

from budget_manager.models import CATEGORIES, CURRENCIES, FIELDS, KINDS, Transaction

# digits, optionally a dot and more digits; the minus is allowed here so that
# -5 gets the clearer message "amount must be > 0"
AMOUNT_PATTERN = re.compile(r"-?[0-9]+(\.[0-9]+)?")


def check_fields(row: dict) -> None:
    """A record needs a text value for every field, and nothing extra.

    A CSV row with too few values gets None for the missing fields, and a row with
    too many values keeps the extra ones under one more key. An empty cell
    (T001,2026-09-01,expense,food,,EUR) is a missing value too.
    """
    missing = [
        name for name in FIELDS if not isinstance(row.get(name), str) or not row[name].strip()
    ]
    if missing:
        raise ValueError(f"missing value for {', '.join(missing)}")
    if len(row) > len(FIELDS):
        raise ValueError(f"too many values, expected {len(FIELDS)}: {', '.join(FIELDS)}")


def row_from_values(values: list[str]) -> dict[str, str]:
    """Pair the values of one CSV line with the field names.

    A short line simply gives fewer pairs; check_fields then names what is missing.
    """
    if len(values) > len(FIELDS):
        raise ValueError(f"too many values, expected {len(FIELDS)}: {', '.join(FIELDS)}")
    return dict(zip(FIELDS, values))


def split_duplicates(
    rows: list[tuple[int, Transaction]],
) -> tuple[list[tuple[int, Transaction]], list[tuple[int, str]]]:
    """The rule for an id that appears on more than one row (see DESIGN.md).

    - Exact copies (all six values the same): keep the first row, report the others.
    - Same id but different values: we cannot tell which row is right, so all of
      them are left out and reported. Nothing is guessed.

    rows holds (line in the file, transaction). Returns the rows that are kept and
    one (line, message) for every row that is left out.
    """
    lines_per_id: dict[str, list[int]] = {}
    for line, t in rows:
        lines_per_id.setdefault(t.id, []).append(line)

    kept, problems = [], []
    for line, t in rows:
        lines = lines_per_id[t.id]
        copies = [other for _, other in rows if other.id == t.id]
        if len(lines) == 1:
            kept.append((line, t))  # the id is used once: nothing to decide
        elif any(other != t for other in copies):
            where = ", ".join(str(n) for n in lines)
            problems.append((line, f"id {t.id} is on rows {where} with different values"))
        elif line == lines[0]:
            kept.append((line, t))  # the first of identical copies
        else:
            problems.append((line, f"exact copy of row {lines[0]} (id {t.id}), counted once"))
    return kept, problems


def check_id(text: str, used_ids: set[str] | None = None) -> str:
    """An id is T followed by at least 3 digits (T001), and no two transactions share one."""
    digits = text[1:]
    if not (text.startswith("T") and len(digits) >= 3 and digits.isascii() and digits.isdigit()):
        raise ValueError(f"id must look like T001, got {text!r}")
    if used_ids and text in used_ids:
        raise ValueError(f"id {text} is used twice")
    return text


def check_amount(text: str) -> float:
    """Turn the text into an amount, which must be a number greater than 0.

    Only plain numbers like 18.50 are accepted. float() alone would also accept
    " 18.50", "1_000" and "1e3" and quietly turn them into another value.
    """
    if not AMOUNT_PATTERN.fullmatch(text):
        raise ValueError(f"amount must be a plain number like 18.50, got {text!r}")
    amount = float(text)
    if not math.isfinite(amount):  # a number with hundreds of digits becomes inf
        raise ValueError(f"amount must be a real number like 18.50, got {text!r}")
    if amount <= 0:
        raise ValueError(f"amount must be > 0, got {text}")
    if round(amount, 2) != amount:
        raise ValueError(f"amount can have at most 2 decimals, got {text}")
    return amount


def check_choice(name: str, value: str, allowed: tuple[str, ...]) -> str:
    """Policy: unknown values are rejected, never guessed or silently fixed."""
    if value not in allowed:
        raise ValueError(f"{name} must be one of {', '.join(allowed)}, got {value!r}")
    return value


def check_date(text: str) -> str:
    """The date must be a real day written exactly as YYYY-MM-DD.

    date.fromisoformat also accepts 20260904 and 2026-W36-5, so the date is
    written back out and must match the text exactly.
    """
    try:
        day = date.fromisoformat(text)
    except ValueError:
        day = None
    if day is None or day.isoformat() != text:
        raise ValueError(f"date must be a real day written as YYYY-MM-DD, got {text!r}")
    return text


def check_month(text: str) -> str:
    """A month for the filter, written as YYYY-MM (for example 2026-10)."""
    try:
        date.fromisoformat(f"{text}-01")
    except ValueError:
        raise ValueError(f"month must be written as YYYY-MM, got {text!r}") from None
    if len(text) != 7:
        raise ValueError(f"month must be written as YYYY-MM, got {text!r}")
    return text


def make_transaction(row: dict[str, str], used_ids: set[str] | None = None) -> Transaction:
    """Build a Transaction from text fields (a CSV row or typed input), checking each one.

    used_ids are the ids that already exist, so a duplicate id is refused.
    """
    check_fields(row)
    return Transaction(
        id=check_id(row["id"], used_ids),
        date=check_date(row["date"]),
        kind=check_choice("kind", row["kind"], KINDS),
        category=check_choice("category", row["category"], CATEGORIES),
        amount=check_amount(row["amount"]),
        currency=check_choice("currency", row["currency"], CURRENCIES),
    )
