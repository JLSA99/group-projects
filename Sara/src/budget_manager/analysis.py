"""
analysis.py - Summaries of the valid transactions (pandas version).

This file turns the valid DataFrame from loading.validate_rows into small
summary tables: an overview per currency, a monthly summary and a ranking
of expense categories, and filters the transactions. It never prints and
never asks for input: every function receives a DataFrame and returns a
NEW DataFrame (or a list), and cli.py decides how to show it. The
DataFrame received is never changed.

Golden rule: different currencies are never added together. 10 EUR plus
10 USD is not 20 of anything, so every total is grouped by currency first.

What is inside:
- totals_by_kind(df, keys): internal helper, income and expenses per group.
- overview(valid): one row per currency with transactions, income,
  expenses and balance.
- monthly_summary(valid): one row per currency and month with income,
  expenses and balance.
- category_ranking(valid): expenses per currency and category, with the
  share of the currency's total expenses.
- currencies_without_expenses(valid): the currencies with no expense rows,
  so the CLI and the export can show N/A for them.
- filter_transactions(valid, year_month, category, currency): the rows
  that match every filter given, with the same columns as valid.

Tools used:
- groupby(...)["amount"].sum() and groupby(...).size().
- unstack(fill_value=0) to turn the kind values into columns.
- reindex(columns=..., fill_value=0) so both columns always exist.
- rename(columns=...), round(2), sort_values(), reset_index().
- .dt.strftime("%Y-%m") to get the month of a date.
- reset_index(name=...) to turn a Series of sums into a DataFrame.
- groupby(...).transform("sum") to put the group total on every row.
- sort_values with a list of columns and a list of ascending values.
- A boolean mask to keep the expense rows only.
- set difference and sorted() for the currencies without expenses.
- A mask that starts all True and is narrowed with & for each filter.
- Default parameter values (None) for optional filters.
- validate_month, validate_any_category, validate_currency from
  validation.py, so a wrong filter value raises ValueError.
"""

import pandas as pd

from budget_manager.validation import (
    validate_any_category,
    validate_currency,
    validate_month,
)

# The money columns, rounded at the end of each function.
MONEY_COLUMNS: list[str] = ["income", "expenses", "balance"]


def totals_by_kind(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Return income, expenses and balance for every group of keys (one row per group)."""
    # Sum of amount for every group AND kind, for example (EUR, income).
    sums = df.groupby(keys + ["kind"])["amount"].sum()

    # unstack moves kind from the rows to the columns: one row per group,
    # one column per kind. A group with no expenses gets 0 instead of NaN.
    totals = sums.unstack(fill_value=0)

    # unstack only creates the columns it has seen. If NO row in df is an
    # expense (or none is an income), for example a file with only income
    # rows or one month with only income, that column is missing and
    # totals["expense"] would crash with KeyError. reindex makes sure both
    # columns always exist, in a fixed order.
    totals = totals.reindex(columns=["income", "expense"], fill_value=0)

    # When there are no rows of one kind, reindex fills that column with the
    # integer 0, so it would print "0" instead of "0.00". Money is always float.
    totals = totals.astype(float)

    # unstack leaves the name "kind" on the column labels; it is not a
    # column of the summary, so it is removed.
    totals.columns.name = None

    # "expenses" in the summary tables, like in tests/EXPECTED.md.
    totals = totals.rename(columns={"expense": "expenses"})
    totals["balance"] = totals["income"] - totals["expenses"]
    return totals


def overview(valid: pd.DataFrame) -> pd.DataFrame:
    """Return one row per currency: currency, transactions, income, expenses, balance."""
    totals = totals_by_kind(valid, ["currency"])

    # Number of rows per currency. Both have currency as index, so the
    # values line up with the right currency.
    totals["transactions"] = valid.groupby("currency").size()

    # Fixed column order, money rounded only at the end, so no rounding
    # error is carried through the subtraction.
    # .copy(): a new table, not a view of the old one, so rounding below
    # changes only this table.
    totals = totals[["transactions"] + MONEY_COLUMNS].copy()
    totals[MONEY_COLUMNS] = totals[MONEY_COLUMNS].round(2)

    # reset_index: currency becomes a normal column instead of the index.
    return totals.reset_index().sort_values("currency", ignore_index=True)


def monthly_summary(valid: pd.DataFrame) -> pd.DataFrame:
    """Return one row per currency and month: currency, year_month, income, expenses, balance."""
    # A copy, so the new column is never added to the caller's DataFrame.
    df = valid.copy()

    # "2026-09", not only the month number: September 2026 and September
    # 2027 are different months and must not be added together.
    df["year_month"] = df["date"].dt.strftime("%Y-%m")

    totals = totals_by_kind(df, ["currency", "year_month"])
    totals[MONEY_COLUMNS] = totals[MONEY_COLUMNS].round(2)

    return totals.reset_index().sort_values(["currency", "year_month"], ignore_index=True)


def category_ranking(valid: pd.DataFrame) -> pd.DataFrame:
    """Return expenses per currency and category, biggest first, with their share.

    Columns: currency, category, total_expenses, share_of_currency_expenses_pct.
    The share is the category's part of the total expenses of ITS currency,
    so the shares of one currency add up to 100.

    A currency with no expenses simply has no rows: nothing is divided by
    zero, and no "N/A" is written here. The numbers stay numbers, so they
    can still be sorted and compared; "N/A" is only written when printing
    or exporting (see currencies_without_expenses).
    """
    # Expense rows only. A boolean mask selects them; valid is not changed.
    expenses = valid.loc[valid["kind"] == "expense"]

    # One row per currency and category. reset_index(name=...) turns the
    # Series of sums into a DataFrame and names the sum column.
    ranking = (
        expenses.groupby(["currency", "category"])["amount"]
        .sum()
        .reset_index(name="total_expenses")
    )

    # transform("sum") gives the currency total back on EVERY row, so it
    # lines up with total_expenses (sum alone would give one row per
    # currency). The denominator is the total expenses of the row's own
    # currency, which is why the column name says "currency_expenses".
    currency_total = ranking.groupby("currency")["total_expenses"].transform("sum")
    ranking["share_of_currency_expenses_pct"] = ranking["total_expenses"] / currency_total * 100

    # Rounded after the division, so no rounding error is carried into the
    # share, and BEFORE sorting: a float sum like 0.1 + 0.2 is
    # 0.30000000000000004, so without rounding it would not tie with 0.30.
    ranking[["total_expenses", "share_of_currency_expenses_pct"]] = ranking[
        ["total_expenses", "share_of_currency_expenses_pct"]
    ].round(2)

    # Currency A to Z, then the biggest expense first, then category A to Z.
    # The last key breaks ties: two categories with the same total always
    # come out in the same order, so the output never changes between runs.
    ranking = ranking.sort_values(
        ["currency", "total_expenses", "category"], ascending=[True, False, True]
    )
    return ranking.reset_index(drop=True)


def currencies_without_expenses(valid: pd.DataFrame) -> list[str]:
    """Return the currencies in valid that have no expense rows, sorted A to Z."""
    # Set difference: every currency, minus the ones that have an expense.
    all_currencies = set(valid["currency"])
    with_expenses = set(valid.loc[valid["kind"] == "expense", "currency"])
    return sorted(all_currencies - with_expenses)


def filter_transactions(
    valid: pd.DataFrame,
    year_month: str | None = None,
    category: str | None = None,
    currency: str | None = None,
) -> pd.DataFrame:
    """Return a copy of the rows of valid that match every filter given.

    A filter left as None is not used. A wrong filter value (for example
    month "2026-13" or category "pets") raises ValueError with a clear
    message. A correct filter with no matching rows returns an empty
    DataFrame, never an error: the CLI says "no transactions found".
    The result has exactly the same columns as valid.
    """
    # Check every given value BEFORE filtering. Without this, a typo like
    # "fod" would just match no rows, and the user would think they had no
    # food expenses. The validate_ functions also clean the value the same
    # way as validate_rows: "FOOD" -> "food", "usd" -> "USD".
    if year_month is not None:
        year_month = validate_month(year_month)
    if category is not None:
        category = validate_any_category(category)
    if currency is not None:
        currency = validate_currency(currency)

    # Start with True for every row and narrow it with & once for each
    # filter given. No chain of if/elif for every combination: month only,
    # category only, or month AND category all come out of the same code.
    mask = pd.Series(True, index=valid.index)
    if year_month is not None:
        # Year and month together, so September 2026 never matches
        # September 2027. Computed on the fly: no column is added.
        mask = mask & (valid["date"].dt.strftime("%Y-%m") == year_month)
    if category is not None:
        mask = mask & (valid["category"] == category)
    if currency is not None:
        mask = mask & (valid["currency"] == currency)

    # .copy(): the caller gets its own table, so changing it never changes valid.
    return valid.loc[mask].copy()
