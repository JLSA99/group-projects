"""analysis.py - Release 2: pandas analysis of a transactions CSV file.

Pipeline (each step is one small function, so each can be tested alone):

    load_csv            file  -> DataFrame of TEXT values (nothing converted yet)
    check_columns       are the six schema columns there?
    split_valid_invalid DataFrame -> (valid rows, invalid rows + reason)
    prepare             valid rows -> typed columns (cents, year_month...)
    filter_view         optional year-month and/or category filter
    overview / monthly_summary / category_ranking   the reports

Rules that this module follows:
  * The original file is only READ, never written.
  * Nothing is silently corrected: a bad value makes the row invalid and
    the reason is reported. Invalid rows are excluded from the analysis.
  * Money is summed in whole cents (integers), so 0.10 + 0.20 is exactly 0.30.
  * Different currencies are never added together: every total and every
    percentage is calculated separately for each currency.

This module never prints. The command line (cli.py) does the printing.
"""

import csv
import os

import pandas as pd

from budget_manager import validation
from budget_manager.models import FIELDS

# One check function per column. They are the SAME rules as Release 1
# (validation.py), so the CLI "add" and the pandas analysis agree.
COLUMN_CHECKS = {
    "id": validation.check_id,
    "date": validation.check_date,
    "kind": validation.check_kind,
    "category": validation.check_category,
    "amount": validation.check_amount,
    "currency": validation.check_currency,
}

NOT_AVAILABLE = "N/A"


class AnalysisError(Exception):
    """A problem the user can fix: missing file, empty file, wrong columns."""

    pass


# ----------------------------------------------------------------------
# 1. Loading and checking the structure
# ----------------------------------------------------------------------
def find_long_rows(path):
    """Return the row numbers that have MORE fields than the header.

    pandas would silently use the extra field as an index or drop data,
    so we look for those rows first with the csv module.
    """
    long_rows = []
    with open(path, "r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.reader(csv_file)
        header = next(reader, [])
        for row in reader:
            if len(row) > len(header):
                long_rows.append(reader.line_num)
    return long_rows


def load_csv(path):
    """Read the CSV file into a DataFrame where every value is TEXT.

    - dtype=str and keep_default_na=False: pandas must not convert anything
      ("abc" stays "abc", an empty cell stays ""), so validation can explain
      exactly what was in the file.
    - A column "row" is added with the line number in the file (row 1 is
      the header), so messages can point to the right line.
    Raises AnalysisError for a missing file, an empty file or a broken row.
    """
    if not os.path.exists(path):
        raise AnalysisError(
            "file not found: '" + path + "'. Check the path or use --file."
        )
    if os.path.isdir(path):
        raise AnalysisError("'" + path + "' is a folder, not a CSV file")

    try:
        long_rows = find_long_rows(path)
        if long_rows:
            numbers = ", ".join(str(n) for n in long_rows)
            raise AnalysisError(
                "row(s) " + numbers + " have more fields than the header. "
                "The file structure is broken (maybe a comma inside a value); "
                "fix those rows before the analysis."
            )
        data = pd.read_csv(
            path, dtype=str, keep_default_na=False, index_col=False,
            encoding="utf-8-sig",
        )
    except pd.errors.EmptyDataError:
        raise AnalysisError(
            "the file '" + path + "' is empty: it does not even have a header row"
        )
    except UnicodeDecodeError:
        raise AnalysisError("the file '" + path + "' is not a UTF-8 text file")

    data.insert(0, "row", data.index + 2)
    return data


def check_columns(data):
    """Return (missing, extra) column names compared with the schema."""
    columns = [c for c in data.columns if c != "row"]
    missing = [c for c in FIELDS if c not in columns]
    extra = [c for c in columns if c not in FIELDS]
    return missing, extra


# ----------------------------------------------------------------------
# 2. Row validation
# ----------------------------------------------------------------------
def check_value(column, value):
    """Run the rule of one column on one value. None means 'valid'."""
    if value == "":
        return "missing value for '" + column + "'"
    return COLUMN_CHECKS[column](value)


def duplicate_id_messages(data):
    """One message for every row whose id appears more than once.

    Policy: ALL copies of a duplicated id are invalid. We cannot know which
    copy is the right one, so we do not keep "the first" one silently.
    """
    ids = data["id"]
    is_duplicate = ids.duplicated(keep=False) & (ids != "")
    messages = pd.Series(None, index=data.index, dtype=object)
    if not is_duplicate.any():
        return messages

    rows_per_id = data[is_duplicate].groupby("id")["row"].apply(
        lambda rows: ", ".join(str(r) for r in rows)
    )
    for index in data.index[is_duplicate]:
        transaction_id = data.at[index, "id"]
        messages[index] = (
            "duplicate id " + transaction_id + " (rows " + rows_per_id[transaction_id]
            + "); all copies excluded"
        )
    return messages


def split_valid_invalid(data):
    """Split the rows into (valid, invalid).

    `invalid` has the original text values plus a column "reason" with every
    problem of that row, separated by "; ". Both results are copies: the
    caller's DataFrame (and, of course, the file) is not modified.
    """
    messages = pd.DataFrame(index=data.index)
    for column in FIELDS:
        messages[column] = data[column].map(
            lambda value, column=column: check_value(column, value)
        )
    messages["duplicate"] = duplicate_id_messages(data)

    def join_messages(row):
        found = [m for m in row if isinstance(m, str)]
        return "; ".join(found)

    if len(data) == 0:
        reasons = pd.Series([], dtype=object)
    else:
        reasons = messages.apply(join_messages, axis=1)

    is_valid = reasons == ""
    valid = data[is_valid].copy()
    invalid = data[~is_valid].copy()
    invalid["reason"] = reasons[~is_valid]
    return valid, invalid


# ----------------------------------------------------------------------
# 3. Typed columns for the analysis
# ----------------------------------------------------------------------
def prepare(valid):
    """Add typed columns to VALID rows (text -> numbers and dates).

    amount_cents   the amount in whole cents (int)
    income_cents   amount_cents if kind is income, else 0
    expense_cents  amount_cents if kind is expense, else 0
    year_month     "2026-10"
    """
    result = valid.copy()
    result["date"] = pd.to_datetime(result["date"], format="%Y-%m-%d")
    result["year_month"] = result["date"].dt.strftime("%Y-%m")
    # round() before astype(int): 18.5 * 100 could be 1849.9999...
    result["amount_cents"] = (
        result["amount"].astype(float).mul(100).round().astype("int64")
    )
    is_income = result["kind"] == "income"
    result["income_cents"] = result["amount_cents"].where(is_income, 0)
    result["expense_cents"] = result["amount_cents"].where(~is_income, 0)
    return result


def filter_view(prepared, month=None, category=None):
    """Keep the rows of one year-month and/or one category (None = no filter)."""
    mask = pd.Series(True, index=prepared.index)
    if month is not None:
        mask = mask & (prepared["year_month"] == month)
    if category is not None:
        mask = mask & (prepared["category"] == category)
    return prepared[mask]


def to_money(cents):
    """Whole cents (int or Series) -> euros/dollars with 2 decimals."""
    return (cents / 100).round(2)


# ----------------------------------------------------------------------
# 4. Reports (one row per currency: currencies are never mixed)
# ----------------------------------------------------------------------
def overview(prepared):
    """Number of transactions, income, expenses and balance per currency."""
    grouped = prepared.groupby("currency")
    cents = grouped[["income_cents", "expense_cents"]].sum()
    result = pd.DataFrame({
        "currency": cents.index,
        "transactions": grouped.size().values,
        "total_income": to_money(cents["income_cents"]).values,
        "total_expenses": to_money(cents["expense_cents"]).values,
        "balance": to_money(cents["income_cents"] - cents["expense_cents"]).values,
    })
    return result.reset_index(drop=True)


def monthly_summary(prepared):
    """Income, expenses and balance for each year-month and currency."""
    columns = ["year_month", "currency", "transactions", "income", "expenses", "balance"]
    if len(prepared) == 0:
        return pd.DataFrame(columns=columns)
    grouped = prepared.groupby(["year_month", "currency"])
    cents = grouped[["income_cents", "expense_cents"]].sum()
    cents["transactions"] = grouped.size()
    cents = cents.reset_index().sort_values(["year_month", "currency"])
    cents["income"] = to_money(cents["income_cents"])
    cents["expenses"] = to_money(cents["expense_cents"])
    cents["balance"] = to_money(cents["income_cents"] - cents["expense_cents"])
    return cents[columns].reset_index(drop=True)


def category_ranking(prepared):
    """Spending per category, highest first, with each category's share.

    Denominator of the percentage: the TOTAL EXPENSES OF THE SAME CURRENCY
    in the analysed rows (after filters). Income is not part of it.
    Only categories with spending are ranked. If a currency has no expenses
    at all (e.g. a filter that selects only salary) the share would be
    x / 0: its categories are listed with 0.00 and the share "N/A".
    """
    columns = ["currency", "rank", "category", "total_expenses",
               "currency_total_expenses", "share_of_expenses_pct"]
    if len(prepared) == 0:
        return pd.DataFrame(columns=columns)

    table = (
        prepared.groupby(["currency", "category"])["expense_cents"]
        .sum()
        .reset_index()
    )
    table["denominator_cents"] = table.groupby("currency")["expense_cents"].transform("sum")
    # Keep categories with spending. Categories with 0.00 are only kept for a
    # currency with no expenses at all, so the user sees the N/A share.
    table = table[(table["expense_cents"] > 0) | (table["denominator_cents"] == 0)]
    table = table.sort_values(
        ["currency", "expense_cents", "category"], ascending=[True, False, True]
    )
    table["rank"] = table.groupby("currency").cumcount() + 1

    share = (table["expense_cents"] / table["denominator_cents"] * 100).round(2)
    table["share_of_expenses_pct"] = share.astype(object).where(
        table["denominator_cents"] > 0, NOT_AVAILABLE
    )
    table["total_expenses"] = to_money(table["expense_cents"])
    table["currency_total_expenses"] = to_money(table["denominator_cents"])
    return table[columns].reset_index(drop=True)


# ----------------------------------------------------------------------
# 5. Everything together, and the CSV export
# ----------------------------------------------------------------------
def analyse_file(path, month=None, category=None):
    """Load, check and analyse a file. Returns a dictionary of DataFrames.

    Raises AnalysisError when there is nothing that can be analysed:
    missing file, empty file, missing columns or no transactions.
    Invalid rows do NOT stop the analysis: they are returned in "invalid".
    """
    data = load_csv(path)
    missing, extra = check_columns(data)
    if missing:
        raise AnalysisError(
            "missing column(s): " + ", ".join(missing) + ". The file must have "
            "these columns: " + ", ".join(FIELDS)
        )
    if len(data) == 0:
        raise AnalysisError(
            "the file '" + path + "' has a header but no transactions (empty dataset)"
        )

    valid, invalid = split_valid_invalid(data)
    prepared = prepare(valid)
    selected = filter_view(prepared, month, category)
    return {
        "rows_read": len(data),
        "extra_columns": extra,
        "valid": prepared,
        "invalid": invalid,
        "selected": selected,
        "overview": overview(selected),
        "monthly": monthly_summary(selected),
        "ranking": category_ranking(selected),
    }


def same_file(path_a, path_b):
    """True if both paths point to the same file on disk."""
    if os.path.exists(path_a) and os.path.exists(path_b):
        return os.path.samefile(path_a, path_b)
    return os.path.normcase(os.path.abspath(path_a)) == os.path.normcase(
        os.path.abspath(path_b)
    )


def export_reports(results, out_folder, source_path):
    """Write the reports as CSV files in out_folder. Returns the paths.

    Files: monthly_summary.csv, category_ranking.csv and invalid_rows.csv.
    Refuses to write over the original transaction file.
    """
    os.makedirs(out_folder, exist_ok=True)
    ranking = results["ranking"].copy()
    # The share column mixes numbers and "N/A": write numbers with 2 decimals.
    ranking["share_of_expenses_pct"] = ranking["share_of_expenses_pct"].map(
        lambda value: value if isinstance(value, str) else "%.2f" % value
    )
    outputs = {
        "monthly_summary.csv": results["monthly"],
        "category_ranking.csv": ranking,
        "invalid_rows.csv": results["invalid"],
    }
    targets = []
    for name in outputs:
        target = os.path.join(out_folder, name)
        if same_file(target, source_path):
            raise AnalysisError(
                "refusing to export to '" + target + "': it is the original "
                "transaction file. Choose another --out folder."
            )
        targets.append(target)

    for target, table in zip(targets, outputs.values()):
        table.to_csv(target, index=False, float_format="%.2f")
    return targets
