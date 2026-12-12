"""validation.py - all the rules for what a valid transaction is.

Each check_... function returns None when the value is fine, or a
clear error message when it is not. Nothing here is silently corrected:
a bad value is reported, never fixed behind the user's back.
"""

import datetime
import math

from budget_manager.models import CATEGORIES, CURRENCIES, FIELDS, KINDS


def only_digits(text):
    """True if text is not empty and has only the characters 0-9."""
    if text == "":
        return False
    for character in text:
        if character not in "0123456789":
            return False
    return True


def check_id(value):
    # Expected shape: the letter T followed by at least 3 digits (T001).
    if len(value) < 4 or value[0] != "T" or not only_digits(value[1:]):
        return "id must look like T001 (got '" + value + "')"
    return None


def check_date(value):
    # We insist on the exact shape YYYY-MM-DD first.
    shape_ok = (
        len(value) == 10
        and value[4] == "-"
        and value[7] == "-"
        and only_digits(value[0:4])
        and only_digits(value[5:7])
        and only_digits(value[8:10])
    )
    if not shape_ok:
        return "date must be YYYY-MM-DD (got '" + value + "')"
    # Then we ask Python whether that day really exists (no 2026-02-30).
    try:
        datetime.date(int(value[0:4]), int(value[5:7]), int(value[8:10]))
    except ValueError:
        return "date '" + value + "' is not a real calendar day"
    return None


def check_kind(value):
    if value not in KINDS:
        return "kind must be one of " + ", ".join(KINDS) + " (got '" + value + "')"
    return None


def check_category(value):
    if value not in CATEGORIES:
        return (
            "unknown category '" + value + "'; allowed: " + ", ".join(CATEGORIES)
        )
    return None


def check_amount(value):
    try:
        number = float(value)
    except ValueError:
        return "amount must be a number (got '" + value + "')"
    if math.isnan(number) or math.isinf(number):
        return "amount must be a normal number (got '" + value + "')"
    if number <= 0:
        return "amount must be > 0 (got '" + value + "')"
    if round(number, 2) != number:
        return "amount can have at most 2 decimals (got '" + value + "')"
    return None


def check_currency(value):
    if value not in CURRENCIES:
        return (
            "currency must be one of " + ", ".join(CURRENCIES) + " (got '" + value + "')"
        )
    return None


def check_month(value):
    """Check a month filter such as 2026-10. Returns None or a message."""
    shape_ok = (
        len(value) == 7 and value[4] == "-" and only_digits(value[0:4])
        and only_digits(value[5:7])
    )
    if not shape_ok:
        return "month must be YYYY-MM (got '" + value + "')"
    month_number = int(value[5:7])
    if month_number < 1 or month_number > 12:
        return "month must be between 01 and 12 (got '" + value + "')"
    return None


def check_transaction(row):
    """Check a whole transaction given as a dictionary of TEXT values.

    Returns a list with one message per problem (empty list = valid).
    """
    errors = []
    for field in FIELDS:
        if field not in row:
            errors.append("missing field '" + field + "'")
    if errors:
        return errors

    checks = [
        check_id(row["id"]),
        check_date(row["date"]),
        check_kind(row["kind"]),
        check_category(row["category"]),
        check_amount(row["amount"]),
        check_currency(row["currency"]),
    ]
    for message in checks:
        if message is not None:
            errors.append(message)
    return errors
