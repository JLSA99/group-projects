"""
exporting.py - Writing the reports to CSV files (pandas version).

This file writes two reports built by analysis.py: the monthly summary and
the expense ranking per category. It never prints and never asks for
input: it returns the paths of the files it wrote, and cli.py says where
they went.

What is inside:
- RANKING_COLUMNS, MONTHLY_COLUMNS: the columns of each report, in order.
- NO_EXPENSES_CATEGORY: the text in the category column for a currency
  that has no expenses.
- format_money(values): numbers -> text with 2 decimals.
- prepare_out_dir(out_dir): creates the output folder, or says why it cannot.
- check_not_input(output, input_path): refuses to write over the input.
- export_reports(valid, input_path, ...): builds and writes both reports.

The N/A decision: inside the program the shares stay numbers, so they can
be sorted and compared, and a currency with no expenses simply has no
ranking rows. The CSV is for people to read, so here, and only here, that
currency gets one row with share "N/A": nothing is divided by zero, and the
reader can see the currency was not forgotten.

The input is never overwritten: if an output path is the input file, the
export stops with ValueError before writing anything. A report written
over the transactions would destroy the data it was calculated from.

Tools used:
- pathlib: Path(), .resolve(), .is_dir(), .mkdir(parents=True, exist_ok=True),
  the / operator.
- storage._atomic_write_csv, reused for both files.
- df.to_dict("records") and list(df.columns) to give it rows and columns.
- .map("{:.2f}".format) to write every number with 2 decimals.
- pd.concat to add the "(no expenses)" rows to the ranking.
- sort_values(..., kind="stable") to keep the ranking order per currency.
"""

from pathlib import Path

import pandas as pd

from budget_manager.analysis import (
    category_ranking,
    currencies_without_expenses,
    monthly_summary,
)
from budget_manager.storage import _atomic_write_csv

MONTHLY_COLUMNS: list[str] = ["currency", "year_month", "income", "expenses", "balance"]
RANKING_COLUMNS: list[str] = [
    "currency",
    "category",
    "total_expenses",
    "share_of_currency_expenses_pct",
]
NO_EXPENSES_CATEGORY: str = "(no expenses)"


def format_money(values: pd.Series) -> pd.Series:
    """Return the numbers as text with 2 decimals: 1800.0 -> "1800.00"."""
    # str(1800.0) would write "1800.0"; the format spec :.2f always gives
    # 2 decimals, like f"{amount:.2f}" in models.to_dict.
    return values.map("{:.2f}".format)


def prepare_out_dir(out_dir: Path) -> None:
    """Create the output folder if needed, or raise ValueError saying why it cannot be used."""
    # A path that is already a FILE (for example --out-dir README.md) would
    # make mkdir raise FileExistsError, and a path with a folder that does
    # not exist yet (for example --out-dir reports/2026) would make it raise
    # FileNotFoundError. Both reached the user as a raw traceback.
    if out_dir.exists() and not out_dir.is_dir():
        raise ValueError(
            f"Cannot write the reports into {out_dir}: it is a file, not a folder. "
            f"Choose a folder name, for example --out-dir exports."
        )
    try:
        # parents=True also creates the folders above it, so a path like
        # reports/2026 works in one step.
        # exist_ok=True: "no error if the folder is already there".
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as problem:
        raise ValueError(f"Cannot create the folder {out_dir}: {problem}")


def check_not_input(output: Path, input_path: Path) -> None:
    """Raise ValueError if output is the same file as input_path."""
    # resolve() turns a path into its full, real form. Without it,
    # "data/x.csv" and "./data/../data/x.csv" look different but are the
    # same file, and the check would let the input be overwritten.
    if output.resolve() == input_path.resolve():
        raise ValueError(
            f"Refusing to write the report to {output}: it is the input file. "
            f"Choose another folder or file name."
        )


def export_reports(
    valid: pd.DataFrame,
    input_path: str | Path,
    out_dir: str | Path = "exports",
    monthly_name: str = "monthly_summary.csv",
    ranking_name: str = "category_ranking.csv",
) -> tuple[Path, Path]:
    """Write the monthly summary and the category ranking; return their two paths."""
    out_dir = Path(out_dir)
    input_path = Path(input_path)
    monthly_path = out_dir / monthly_name
    ranking_path = out_dir / ranking_name

    # Every check BEFORE writing anything, so a bad second path never
    # leaves the first report written on its own.
    check_not_input(monthly_path, input_path)
    check_not_input(ranking_path, input_path)
    prepare_out_dir(out_dir)

    # Monthly report: the numbers as text with 2 decimals.
    # .copy(): the columns are changed below, so this is a new table, not a
    # view of the old one.
    monthly = monthly_summary(valid)[MONTHLY_COLUMNS].copy()
    for column in ["income", "expenses", "balance"]:
        monthly[column] = format_money(monthly[column])

    # Ranking report: the numbers as text with 2 decimals.
    # .copy(): the same reason, the columns are changed below.
    ranking = category_ranking(valid)[RANKING_COLUMNS].copy()
    for column in ["total_expenses", "share_of_currency_expenses_pct"]:
        ranking[column] = format_money(ranking[column])

    # One row per currency without expenses. "N/A" is written only here:
    # the CSV is for people to read, while inside the program the shares
    # stay numbers (see the module docstring).
    no_expenses = pd.DataFrame(
        {
            "currency": currencies_without_expenses(valid),
            "category": NO_EXPENSES_CATEGORY,
            "total_expenses": "0.00",
            "share_of_currency_expenses_pct": "N/A",
        },
        columns=RANKING_COLUMNS,
    )
    if len(no_expenses) > 0:
        ranking = pd.concat([ranking, no_expenses], ignore_index=True)
        # Sorted by currency again, so the "(no expenses)" row sits with its
        # currency. kind="stable" keeps the order of rows with the same
        # currency, so the ranking inside each currency is not shuffled.
        ranking = ranking.sort_values("currency", kind="stable", ignore_index=True)

    # The same atomic helper as storage.py, reused on purpose: each file is
    # written to a temporary file and swapped in at the end, so a crash
    # halfway never leaves a broken report.
    _atomic_write_csv(monthly_path, list(monthly.columns), monthly.to_dict("records"))
    _atomic_write_csv(ranking_path, list(ranking.columns), ranking.to_dict("records"))

    return monthly_path, ranking_path
