"""services.py - the budget rules: add, undo, filter and summarize.

This module never reads files, never prints and never asks the user
anything. It only works on a list of transactions. That makes it easy
to test on its own.
"""

from budget_manager.models import make_id, make_transaction
from budget_manager.validation import check_transaction


def next_id(transactions):
    """Return the next free id: one more than the biggest number used."""
    biggest = 0
    for transaction in transactions:
        number = int(transaction["id"][1:])
        if number > biggest:
            biggest = number
    return make_id(biggest + 1)


def add_transaction(transactions, date, kind, category, amount, currency):
    """Validate the values and, if all is fine, add the transaction.

    All values are text (as typed by the user). Returns a pair
    (new_transaction, errors). If errors is not empty nothing was added.
    """
    new_id = next_id(transactions)
    row = {
        "id": new_id,
        "date": date,
        "kind": kind,
        "category": category,
        "amount": amount,
        "currency": currency,
    }
    errors = check_transaction(row)
    if errors:
        return None, errors

    transaction = make_transaction(
        new_id, date, kind, category, float(amount), currency
    )
    transactions.append(transaction)
    return transaction, []


def undo_last(transactions):
    """Remove the last transaction and return it (None if the list is empty)."""
    if len(transactions) == 0:
        return None
    return transactions.pop()


def filter_transactions(transactions, month=None, category=None, kind=None,
                        currency=None):
    """Return the transactions that match every filter that was given."""
    result = []
    for transaction in transactions:
        if month is not None and transaction["date"][0:7] != month:
            continue
        if category is not None and transaction["category"] != category:
            continue
        if kind is not None and transaction["kind"] != kind:
            continue
        if currency is not None and transaction["currency"] != currency:
            continue
        result.append(transaction)
    return result


def currencies_in(transactions):
    """The currencies used in the transactions, sorted (e.g. ['EUR', 'USD'])."""
    found = set()
    for transaction in transactions:
        found.add(transaction["currency"])
    return sorted(found)


def summarize(transactions):
    """Calculate income, expenses, balance and expenses per category."""
    income = 0.0
    expenses = 0.0
    by_category = {}
    for transaction in transactions:
        amount = transaction["amount"]
        if transaction["kind"] == "income":
            income = round(income + amount, 2)
        else:
            expenses = round(expenses + amount, 2)
            category = transaction["category"]
            by_category[category] = round(by_category.get(category, 0.0) + amount, 2)
    return {
        "count": len(transactions),
        "income": income,
        "expenses": expenses,
        "balance": round(income - expenses, 2),
        "expenses_by_category": by_category,
    }
