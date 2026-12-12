"""models.py - the transaction schema.

Every transaction is a dictionary with EXACTLY these six keys.
All other modules depend on this contract, so it lives in one place.
"""

# The columns of the CSV file, in order. Every transaction has all of them.
FIELDS = ["id", "date", "kind", "category", "amount", "currency"]

# Allowed values (a "controlled vocabulary").
KINDS = ["expense", "income"]
CATEGORIES = [
    "food",
    "housing",
    "transport",
    "utilities",
    "entertainment",
    "health",
    "salary",
    "other",
]
# Release 2 accepts three currencies. Amounts in different currencies are
# never added together: every total is calculated per currency.
CURRENCIES = ["EUR", "USD", "GBP"]
DEFAULT_CURRENCY = "EUR"


def make_id(number):
    """Turn 1 into 'T001', 12 into 'T012'."""
    return "T" + str(number).zfill(3)


def make_transaction(transaction_id, date, kind, category, amount, currency):
    """Build one transaction. The amount must already be a float."""
    return {
        "id": transaction_id,
        "date": date,
        "kind": kind,
        "category": category,
        "amount": amount,
        "currency": currency,
    }
