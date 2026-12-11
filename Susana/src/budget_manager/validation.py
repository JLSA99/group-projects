"""All the rules in one place. Every check raises ValueError with a clear message."""

import math
import re
from datetime import date

from budget_manager.models import CATEGORIES, CURRENCIES, FIELDS, KINDS, Transaction


def check_complete(row: dict[str, str]) -> None:
    """Every one of the six columns must have a value."""
    missing = [name for name in FIELDS if not str(row.get(name, "")).strip()]
    if missing:
        raise ValueError(f"missing value for: {', '.join(missing)}")


def check_id(text: str) -> str:
    """An id looks like T001: the letter T and at least three digits."""
    if not re.fullmatch(r"T\d{3,}", text):
        raise ValueError(f"id must look like T001, got {text!r}")
    return text


def check_amount(text: str) -> float:
    """Turn the text into an amount, which must be a number greater than 0."""
    try:
        amount = float(text)
    except ValueError:
        raise ValueError(f"amount must be a number, got {text!r}") from None
    if not math.isfinite(amount):
        raise ValueError(f"amount must be a finite number, got {text!r}")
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
    """The date must be a real day written exactly as YYYY-MM-DD."""
    looks_right = re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) is not None
    if looks_right:
        try:
            date.fromisoformat(text)
        except ValueError:
            looks_right = False
    if not looks_right:
        raise ValueError(f"date must be a real day written as YYYY-MM-DD, got {text!r}")
    return text


def check_month(text: str) -> str:
    """A month filter is written as YYYY-MM, for example 2026-09."""
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise ValueError(f"month must be written as YYYY-MM, for example 2026-09, got {text!r}")
    return text


def make_transaction(row: dict[str, str]) -> Transaction:
    """Build a Transaction from text fields (a CSV row or typed input), checking each one."""
    check_complete(row)
    return Transaction(
        id=check_id(row["id"]),
        date=check_date(row["date"]),
        kind=check_choice("kind", row["kind"], KINDS),
        category=check_choice("category", row["category"], CATEGORIES),
        amount=check_amount(row["amount"]),
        currency=check_choice("currency", row["currency"], CURRENCIES),
    )