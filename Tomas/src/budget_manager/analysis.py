"""Release 2: check and analyse a transaction file with pandas.

Data in, data out: these functions never print and never change the original file.
Every money total is calculated separately for each currency.
"""

import re
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from budget_manager.models import FIELDS
from budget_manager.validation import make_transaction

# ---------- 1. Load and check ----------


def load_raw(path: Path) -> pd.DataFrame:
    """Read the CSV exactly as text, so nothing is converted or "fixed" on the way in."""
    if not path.exists():
        raise FileNotFoundError(f"file not found: {path}")
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = [column for column in FIELDS if column not in raw.columns]
    if missing:
        raise ValueError(f"{path} is missing column(s): {', '.join(missing)}")
    return raw


def check_rows(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split the rows into valid transactions and a table of invalid rows with the reason.

    Every row goes through make_transaction, so Release 2 uses the same rules as Release 1.
    A duplicated id is ambiguous (we can't know which copy is the right one), so every copy
    is reported as invalid and left out of the analysis. The file itself is never changed.
    """
    times_seen = raw["id"].value_counts()
    good, bad = [], []
    for number, record in enumerate(raw.to_dict("records"), start=2):  # row 1 is the header
        if times_seen[record["id"]] > 1:
            reason = f"duplicate id {record['id']} (appears {times_seen[record['id']]} times)"
            bad.append({"row": number, "id": record["id"], "reason": reason})
            continue
        try:
            transaction = make_transaction(record)
        except ValueError as error:
            bad.append({"row": number, "id": record["id"], "reason": str(error)})
        else:
            good.append(asdict(transaction))

    valid = pd.DataFrame(good, columns=list(FIELDS))
    invalid = pd.DataFrame(bad, columns=["row", "id", "reason"])
    return add_month(valid), invalid


def add_month(valid: pd.DataFrame) -> pd.DataFrame:
    """Derived columns: a real date, a year-month label, and the amount as a number."""
    valid = valid.copy()
    valid["amount"] = valid["amount"].astype(float)
    valid["date"] = pd.to_datetime(valid["date"], format="%Y-%m-%d")
    valid["month"] = valid["date"].dt.strftime("%Y-%m")
    return valid


# ---------- 2. Analysis ----------


def money_by_kind(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Income, expenses and balance for each group (a group with no income gets 0, not NaN)."""
    income = df[df["kind"] == "income"].groupby(keys)["amount"].sum()
    expenses = df[df["kind"] == "expense"].groupby(keys)["amount"].sum()
    table = pd.DataFrame({"income": income, "expenses": expenses}).fillna(0.0)
    table["balance"] = table["income"] - table["expenses"]
    return table.round(2).reset_index()


def overview(df: pd.DataFrame) -> pd.DataFrame:
    """Per currency: number of transactions, total income, total expenses and balance."""
    counts = df.groupby("currency").size().rename("transactions").reset_index()
    return counts.merge(money_by_kind(df, ["currency"]), on="currency")


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Per currency and year-month: income, expenses and balance, oldest month first."""
    return money_by_kind(df, ["currency", "month"]).sort_values(["currency", "month"], ignore_index=True)


def share(part: float, total: float) -> float | str:
    """part as a % of total, or "N/A" when the total is zero (no division by zero)."""
    if total == 0:
        return "N/A"
    return round(part / total * 100, 2)


def expense_ranking(df: pd.DataFrame) -> pd.DataFrame:
    """Spending per category, highest first, with each category's share of expenses.

    Denominator: total expenses in the same currency (income is not included).
    """
    expenses = df[df["kind"] == "expense"]
    ranking = expenses.groupby(["currency", "category"])["amount"].sum().round(2).reset_index()
    ranking = ranking.rename(columns={"amount": "expenses"})
    totals = ranking.groupby("currency")["expenses"].transform("sum")
    ranking["share_of_expenses_pct"] = [share(p, t) for p, t in zip(ranking["expenses"], totals)]
    return ranking.sort_values(["currency", "expenses"], ascending=[True, False], ignore_index=True)


def filter_view(df: pd.DataFrame, month: str | None = None, category: str | None = None) -> pd.DataFrame:
    """Only the transactions of one year-month (YYYY-MM) and/or one category."""
    if month is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError(f"month must be YYYY-MM, got {month!r}")
    mask = pd.Series(True, index=df.index)
    if month is not None:
        mask &= df["month"] == month
    if category is not None:
        mask &= df["category"] == category
    return df.loc[mask, ["id", "date", "kind", "category", "amount", "currency"]]


# ---------- 3. Export ----------


def export(table: pd.DataFrame, path: Path, source: Path) -> Path:
    """Write a report as CSV. Refuses to overwrite the original transaction file."""
    if path.resolve() == source.resolve():
        raise ValueError(f"refusing to overwrite the original file {source}")
    path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(path, index=False)
    return path
