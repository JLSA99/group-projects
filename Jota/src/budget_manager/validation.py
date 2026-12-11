# validation.py
# JOB: decide if a transaction is valid. ALL the checks live here, nowhere else.
# If something is wrong we raise ValueError with a message that says WHAT is wrong.

from datetime import date  # used to check that a date really exists

from budget_manager.models import CATEGORIES, CURRENCY, FIELDS, KINDS


def validate_transaction(raw, row=None):
    """Check one transaction (a dict of text values) and return a clean dict.

    'row' is the line number in the file (or None when typed in the terminal).
    It is added to the error message so the user knows where the problem is.
    """
    # If we know the row, messages start with "Row 7: ", otherwise with nothing.
    where = f"Row {row}: " if row else ""

    # Take every field as text and remove spaces around it.
    # raw.get(name) gives None if the field is missing, so "or ''" turns None into "".
    clean = {name: str(raw.get(name) or "").strip() for name in FIELDS}

    # --- id: must not be empty ---
    if clean["id"] == "":
        raise ValueError(f"{where}id is required.")

    # --- date: must be a real date like 2026-09-04 ---
    try:
        date.fromisoformat(clean["date"])  # fails for "2026-09-31" or "hello"
    except ValueError:
        raise ValueError(f"{where}date must be a real date like 2026-09-04.")

    # --- kind: lower case, then must be in the allowed list ---
    clean["kind"] = clean["kind"].lower()
    if clean["kind"] not in KINDS:
        raise ValueError(f"{where}kind must be one of: {', '.join(KINDS)}.")

    # --- category: lower case, then must be in the allowed list ---
    clean["category"] = clean["category"].lower()
    if clean["category"] not in CATEGORIES:
        raise ValueError(
            f"{where}category '{clean['category']}' is not allowed. "
            f"Use one of: {', '.join(CATEGORIES)}."
        )

    # --- amount: must be a number AND greater than 0 ---
    try:
        amount = float(clean["amount"])  # fails for "abc"
    except ValueError:
        raise ValueError(f"{where}amount must be a number.")
    if not amount > 0:  # "not > 0" also catches the special value nan
        raise ValueError(f"{where}amount must be > 0.")
    clean["amount"] = round(amount, 2)  # store it as a number with 2 decimals
    if clean["amount"] <= 0:
        raise ValueError(f"{where}amount {amount} rounds to {clean['amount']:.2f}, which is not greater than 0.")
#Professor feedback correction from Practice I

    # --- currency: upper case, then must be EUR ---
    clean["currency"] = clean["currency"].upper()
    if clean["currency"] != CURRENCY:
        raise ValueError(f"{where}currency must be {CURRENCY}.")

    return clean  # everything is fine: give back the cleaned transaction