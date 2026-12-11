# analysis.py
# Load a CSV into a pandas DataFrame, check quality, and prepare data for summaries.

import pandas as pd
from pathlib import Path

from budget_manager.models import FIELDS
from budget_manager.validation import validate_transaction


def load_and_validate_csv(path):
    """Load a CSV file into a DataFrame and validate every row.

    Returns two DataFrames:
    - valid: only the rows that passed all checks
    - invalid: the rows that failed, with an extra column explaining why

    Also returns a list of duplicate-ID messages.
    """
    path = Path(path)

    # Handle a missing file with a clear message.
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    # Load the CSV. We ask pandas to keep everything as text for now
    # so we can run our own validation rules.
    try:
        df = pd.read_csv(path, dtype=str)
    except pd.errors.EmptyDataError:
        raise ValueError(f"{path} is empty (no transactions).")

    # Handle an empty file (including a header with no rows).
    if df.empty:
        raise ValueError(f"{path} is empty (no transactions).")

    # Check that all six required columns exist.
    missing = [col for col in FIELDS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")

    # Validate every row and collect the results.
    valid_rows = []
    invalid_rows = []

    for index, row in df.iterrows():
        # Turn the pandas row into a plain dictionary.
        raw = row.to_dict()
        try:
            # Re-use the same validation function from Practice 1.
            clean = validate_transaction(raw, row=index + 2)  # +2 because CSV row 1 is the header
            valid_rows.append(clean)
        except ValueError as error:
            # Keep the original row and add the reason it failed.
            bad = raw.copy()
            bad["reason"] = str(error)
            invalid_rows.append(bad)

    # Turn the lists back into DataFrames.
    valid = pd.DataFrame(valid_rows) if valid_rows else pd.DataFrame(columns=FIELDS)
    invalid = pd.DataFrame(invalid_rows) if invalid_rows else pd.DataFrame()

    # Duplicate IDs: keep the first valid row with that id and move later
    # ones to the invalid table. The original file is not changed.
    duplicate_messages = []
    if not valid.empty:
        later = valid["id"].duplicated()
        if later.any():
            extras = valid[later].copy()
            extras["reason"] = extras["id"].map(
                lambda value: f"Duplicate ID '{value}' (first occurrence kept)"
            )
            invalid = pd.concat([invalid, extras], ignore_index=True)
            valid = valid[~later].reset_index(drop=True)
            for value in extras["id"].unique():
                duplicate_messages.append(
                    f"Duplicate ID '{value}' (first occurrence kept)"
                )

    return valid, invalid, duplicate_messages

def overview(valid):
    """Return number of transactions, total income, total expenses and balance.
    All monetary totals are calculated separately per currency.
    """
    if valid.empty:
        return {"transactions": 0, "by_currency": {}}

    # Make sure amount is numeric.
    valid = valid.copy()
    valid["amount"] = pd.to_numeric(valid["amount"])

    result = {"transactions": len(valid), "by_currency": {}}

    for currency, group in valid.groupby("currency"):
        income = group.loc[group["kind"] == "income", "amount"].sum()
        expenses = group.loc[group["kind"] == "expense", "amount"].sum()
        result["by_currency"][currency] = {
            "income": round(income, 2),
            "expenses": round(expenses, 2),
            "balance": round(income - expenses, 2),
        }
    return result


def monthly_summary(valid):
    """Return income, expenses and balance for each year-month, per currency.
    """
    if valid.empty:
        return pd.DataFrame()

    valid = valid.copy()
    valid["amount"] = pd.to_numeric(valid["amount"])
    # Create a year-month column (e.g. 2026-09).
    valid["year_month"] = valid["date"].str.slice(0, 7)

    rows = []
    for (currency, year_month), group in valid.groupby(["currency", "year_month"]):
        income = group.loc[group["kind"] == "income", "amount"].sum()
        expenses = group.loc[group["kind"] == "expense", "amount"].sum()
        rows.append({
            "currency": currency,
            "year_month": year_month,
            "income": round(income, 2),
            "expenses": round(expenses, 2),
            "balance": round(income - expenses, 2),
        })
    return pd.DataFrame(rows).sort_values(["currency", "year_month"])


def expense_ranking(valid):
    """Return total spending by category, sorted from highest to lowest.
    Calculated separately per currency.
    """
    if valid.empty:
        return pd.DataFrame()

    expenses = valid[valid["kind"] == "expense"].copy()
    if expenses.empty:
        return pd.DataFrame()

    expenses["amount"] = pd.to_numeric(expenses["amount"])

    ranking = (
        expenses.groupby(["currency", "category"])["amount"]
        .sum()
        .reset_index()
        .rename(columns={"amount": "total"})
        .sort_values(["currency", "total"], ascending=[True, False])
    )
    ranking["total"] = ranking["total"].round(2)
    return ranking


def category_percentages(valid):
    """Return each category's share of total expenses.
    The denominator is the sum of all expenses in the same currency.
    If total expenses are zero, the percentage is N/A.
    """
    ranking = expense_ranking(valid)
    if ranking.empty:
        return pd.DataFrame()

    result_rows = []
    for currency, group in ranking.groupby("currency"):
        total_expenses = group["total"].sum()
        for _, row in group.iterrows():
            if total_expenses == 0:
                pct = "N/A"
            else:
                pct = round(100 * row["total"] / total_expenses, 2)
            result_rows.append({
                "currency": currency,
                "category": row["category"],
                "total": row["total"],
                "percentage": pct,
            })
    return pd.DataFrame(result_rows)

def filter_transactions(valid, year_month=None, category=None):
    """Return only the rows that match the given year-month and/or category.
    Both filters are optional. If both are None, the original DataFrame is returned.
    """
    if valid.empty:
        return valid

    result = valid.copy()

    # Filter by year-month (ex "2026-09") if the user asked for it.
    if year_month:
        result = result[result["date"].str.slice(0, 7) == year_month]

    # Filter by category if the user asked for it.
    if category:
        result = result[result["category"] == category.lower()]

    return result