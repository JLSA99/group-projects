"""The pandas analysis. Tables in, tables out: no files and no printing.

Every total is calculated per currency. Different currencies are never added together.
"""

from dataclasses import asdict

import pandas as pd

from budget_manager.models import FIELDS, Transaction


def to_frame(transactions: list[Transaction]) -> pd.DataFrame:
    """A table of valid transactions, with a real date, a float amount and a year_month column."""
    table = pd.DataFrame([asdict(t) for t in transactions], columns=list(FIELDS))
    table["date"] = pd.to_datetime(table["date"])
    table["amount"] = table["amount"].astype(float)
    table["year_month"] = table["date"].dt.to_period("M").astype(str)  # for example "2026-09"
    return table


def filter_frame(table, month=None, category=None, kind=None):
    """Keep only the rows that match every filter that was given."""
    if month:
        table = table.loc[table["year_month"] == month]
    if category:
        table = table.loc[table["category"] == category]
    if kind:
        table = table.loc[table["kind"] == kind]
    return table


def _totals(table, keys):
    """Transactions, income, expenses and balance for each group of the given keys."""
    table = table.copy()
    table["income"] = table["amount"].where(table["kind"] == "income", 0.0)  # amount if income, else 0
    table["expenses"] = table["amount"].where(table["kind"] == "expense", 0.0)
    result = table.groupby(keys, as_index=False).agg(
        transactions=("id", "count"),
        income=("income", "sum"),
        expenses=("expenses", "sum"),
    )
    result["balance"] = result["income"] - result["expenses"]
    return result.round(2)


def overview(table):
    """Number of transactions, income, expenses and balance, one row per currency."""
    return _totals(table, ["currency"])


def monthly_summary(table):
    """Income, expenses and balance for each currency and year-month."""
    return _totals(table, ["currency", "year_month"]).drop(columns="transactions")


def share(part, whole):
    """part as a percentage of whole. If whole is 0 there is no answer: NaN, shown as N/A."""
    if whole == 0:
        return float("nan")
    return part / whole * 100


def category_ranking(table):
    """Expenses per category, largest first, with each category's share of the total.

    Denominator: the total expenses of the SAME currency.
    """
    expenses = table.loc[table["kind"] == "expense"]
    ranking = expenses.groupby(["currency", "category"], as_index=False).agg(total_expenses=("amount", "sum"))
    currency_total = ranking.groupby("currency")["total_expenses"].transform("sum")
    ranking["share_of_expenses_pct"] = [
        share(part, whole) for part, whole in zip(ranking["total_expenses"], currency_total)
    ]
    ranking = ranking.sort_values(
        ["currency", "total_expenses", "category"], ascending=[True, False, True]
    ).reset_index(drop=True)
    return ranking.round(2)