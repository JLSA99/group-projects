"""The budget logic: add, filter, summarize, undo. Data in, data out: no input(), no files."""

from budget_manager.models import CATEGORIES, KINDS, Transaction
from budget_manager.validation import check_choice, make_transaction


def next_id(ids: list[str]) -> str:
    """T001, T002, ... one more than the highest id so far."""
    numbers = [int(i[1:]) for i in ids if i[1:].isdigit()]
    return f"T{max(numbers, default=0) + 1:03d}"


def add(
    transactions: list[Transaction],
    amount: str,
    kind: str,
    category: str,
    day: str,
    currency: str = "EUR",
    taken_ids: list[str] | None = None,
) -> list[Transaction]:
    """Return a new list with the new transaction at the end. Raises ValueError if invalid.

    taken_ids are ids of rows that were left out of the file but are still in it,
    so the new id never clashes with one of them.
    """
    used_ids = {t.id for t in transactions} | set(taken_ids or [])
    row = {
        "id": next_id(list(used_ids)),
        "date": day,
        "kind": kind,
        "category": category,
        "amount": amount,
        "currency": currency,
    }
    return [*transactions, make_transaction(row, used_ids)]


def filter_by(
    transactions: list[Transaction], kind: str | None = None, category: str | None = None
) -> list[Transaction]:
    """Only the transactions that match the given kind and/or category.

    Raises ValueError for an unknown kind or category, so a typo is not shown as "no results".
    """
    if kind is not None:
        check_choice("kind", kind, KINDS)
    if category is not None:
        check_choice("category", category, CATEGORIES)
    return [
        t
        for t in transactions
        if (kind is None or t.kind == kind) and (category is None or t.category == category)
    ]


def summarize(transactions: list[Transaction]) -> dict[str, dict]:
    """Totals per currency: income, expenses, balance, and expenses per category
    (largest first). Different currencies are never added together."""
    result = {}
    for currency in sorted({t.currency for t in transactions}):
        same = [t for t in transactions if t.currency == currency]
        income = sum(t.amount for t in same if t.kind == "income")
        expenses = sum(t.amount for t in same if t.kind == "expense")
        by_category: dict[str, float] = {}
        for t in same:
            if t.kind == "expense":
                by_category[t.category] = by_category.get(t.category, 0) + t.amount
        ordered = dict(sorted(by_category.items(), key=lambda item: item[1], reverse=True))
        result[currency] = {
            "income": round(income, 2),
            "expenses": round(expenses, 2),
            "balance": round(income - expenses, 2),
            "by_category": {c: round(v, 2) for c, v in ordered.items()},
        }
    return result


def undo_last(transactions: list[Transaction]) -> tuple[list[Transaction], Transaction]:
    """Remove the last transaction. Raises ValueError when there is nothing to undo."""
    if not transactions:
        raise ValueError("nothing to undo: there are no transactions")
    return transactions[:-1], transactions[-1]
