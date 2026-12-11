"""Release 2: the analysis with pandas. No printing, no input, no reading of files here.

The rows come from storage.load, which already checked them with the rules in
validation.py. So pandas only ever sees valid transactions, and every total is
calculated per currency: amounts in different currencies are never added together.
"""

from dataclasses import asdict
from pathlib import Path

import pandas as pd

from budget_manager.models import CATEGORIES, FIELDS, Transaction
from budget_manager.validation import check_choice, check_month

NO_EXPENSES = "N/A"  # shown as the share when a currency has no expenses (no dividing by 0)


def to_frame(transactions: list[Transaction]) -> pd.DataFrame:
    """One row per valid transaction, plus a derived column: the month (YYYY-MM)."""
    frame = pd.DataFrame([asdict(t) for t in transactions], columns=list(FIELDS))
    frame["amount"] = frame["amount"].astype(float)
    frame["month"] = frame["date"].str[:7]  # "2026-10-03" -> "2026-10"
    return frame


def filter_transactions(
    frame: pd.DataFrame, month: str | None = None, category: str | None = None
) -> pd.DataFrame:
    """Only the rows of that month (YYYY-MM) and/or that category."""
    result = frame
    if month is not None:
        check_month(month)
        result = result[result["month"] == month]
    if category is not None:
        check_choice("category", category, CATEGORIES)
        result = result[result["category"] == category]
    return result


def overview(frame: pd.DataFrame) -> pd.DataFrame:
    """Per currency: number of transactions, total income, total expenses, balance."""
    rows = []
    for currency, group in frame.groupby("currency"):
        income = group.loc[group["kind"] == "income", "amount"].sum()
        expenses = group.loc[group["kind"] == "expense", "amount"].sum()
        row = {"currency": currency, "transactions": len(group)}
        row["income"] = round(income, 2)
        row["expenses"] = round(expenses, 2)
        row["balance"] = round(income - expenses, 2)
        rows.append(row)
    return pd.DataFrame(rows, columns=["currency", "transactions", "income", "expenses", "balance"])


def monthly_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Per currency and month: income, expenses and balance."""
    columns = ["currency", "month", "income", "expenses", "balance"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    table = frame.pivot_table(
        index=["currency", "month"], columns="kind", values="amount", aggfunc="sum", fill_value=0.0
    )
    # a month with only expenses has no "income" column yet, and the other way round
    table = table.reindex(columns=["income", "expense"], fill_value=0.0)
    table = table.rename(columns={"expense": "expenses"})
    table["balance"] = table["income"] - table["expenses"]
    return table.round(2).reset_index()[columns]


def expense_ranking(frame: pd.DataFrame) -> pd.DataFrame:
    """Per currency: total spent in each category, highest first."""
    expenses = frame[frame["kind"] == "expense"]
    ranking = expenses.groupby(["currency", "category"], as_index=False)["amount"].sum()
    ranking = ranking.rename(columns={"amount": "total_expenses"})
    ranking = ranking.sort_values(["currency", "total_expenses"], ascending=[True, False])
    return ranking.round(2).reset_index(drop=True)


def category_percentages(frame: pd.DataFrame) -> pd.DataFrame:
    """The expense ranking plus each category's share of the expenses.

    Denominator: the total expenses of the same currency in the same view (all
    months, or the filtered month/category). A currency that has no expenses in
    the view gets one row with the share N/A, because there is nothing to divide by.
    """
    ranking = expense_ranking(frame)
    totals = ranking.groupby("currency")["total_expenses"].transform("sum")
    ranking["share_of_expenses_pct"] = (ranking["total_expenses"] / totals * 100).round(1)
    no_expenses = sorted(set(frame["currency"]) - set(ranking["currency"]))
    extra = pd.DataFrame(
        {
            "currency": no_expenses,
            "category": "all categories",
            "total_expenses": 0.0,
            "share_of_expenses_pct": NO_EXPENSES,
        }
    )
    if extra.empty:
        return ranking
    result = pd.concat([ranking.astype({"share_of_expenses_pct": object}), extra])
    return result.sort_values("currency", kind="stable").reset_index(drop=True)


def export_reports(frame: pd.DataFrame, out_dir: Path, source: Path) -> list[Path]:
    """Write the monthly summary and the category ranking as CSV files in out_dir.

    Raises ValueError instead of writing over the original transaction file.
    """
    reports = {
        "monthly_summary.csv": monthly_summary(frame),
        "category_ranking.csv": category_percentages(frame),
    }
    targets = [out_dir / name for name in reports]
    for target in targets:
        if target.resolve() == source.resolve():
            raise ValueError(f"refusing to overwrite the transaction file {source}")
    out_dir.mkdir(parents=True, exist_ok=True)
    for target, table in zip(targets, reports.values()):
        table.to_csv(target, index=False, float_format="%.2f")  # money always with 2 decimals
    return targets
