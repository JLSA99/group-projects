# cli.py
# Terminal commands for the pandas analysis. The only file that prints
# and reads commands.

import argparse
from pathlib import Path

import pandas as pd

from budget_manager.analysis import (
    category_percentages,
    filter_transactions,
    load_and_validate_csv,
    monthly_summary,
    overview,
)


def build_parser():
    parser = argparse.ArgumentParser(
        description="Personal Budget Manager – pandas analysis"
    )
    parser.add_argument("csv_file", help="path to the transaction CSV")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("analyse", help="validate a CSV and show the analysis")

    flt = commands.add_parser(
        "filter", help="show valid transactions of a year-month and/or category"
    )
    flt.add_argument("--year-month", help="YYYY-MM, for example 2026-09")
    flt.add_argument("--category")

    commands.add_parser(
        "export", help="write monthly_summary.csv and category_ranking.csv"
    )
    return parser


def format_table(table):
    """Plain-text table with 2 decimal places for money columns."""
    return table.to_string(index=False, float_format=lambda value: f"{value:.2f}")


def print_quality(path, valid, invalid):
    print(f"File: {path}")
    print(f"Valid: {len(valid)}   Invalid: {len(invalid)}")
    if len(invalid):
        print("Invalid rows (left out of the analysis; the file itself was not changed):")
        for _, row in invalid.iterrows():
            print(f"  id '{row.get('id', '')}': {row.get('reason', '')}")


def print_overview(result):
    print(f"Transactions: {result['transactions']}")
    rows = []
    for currency, totals in result["by_currency"].items():
        rows.append({"currency": currency, **totals})
    if rows:
        print(format_table(pd.DataFrame(rows)))


def show_analysis(valid):
    print("\nOverview (per currency)")
    print_overview(overview(valid))

    print("\nMonthly summary (per currency)")
    monthly = monthly_summary(valid)
    print(format_table(monthly) if len(monthly) else "(none)")

    print("\nExpense ranking and category percentages")
    print(
        "percentage = category total / total expenses of the same currency "
        "x 100; N/A if that total is 0"
    )
    percentages = category_percentages(valid)
    print(format_table(percentages) if len(percentages) else "(none)")


def export_reports(valid, source_file, out_dir="reports"):
    """Write the two report CSVs into out_dir and return their paths.

    Refuses to write over the source transaction file.
    """
    out_dir = Path(out_dir)
    paths = [out_dir / "monthly_summary.csv", out_dir / "category_ranking.csv"]
    source = Path(source_file).resolve()
    for path in paths:
        if path.resolve() == source:
            raise ValueError(
                f"Refusing to overwrite the transaction file {source}."
            )
    out_dir.mkdir(parents=True, exist_ok=True)
    monthly_summary(valid).to_csv(paths[0], index=False)
    category_percentages(valid).to_csv(paths[1], index=False)
    return paths


def run(args):
    valid, invalid, _dups = load_and_validate_csv(args.csv_file)
    print_quality(args.csv_file, valid, invalid)

    if args.command == "analyse":
        show_analysis(valid)
        return 0

    if args.command == "filter":
        if not args.year_month and not args.category:
            raise ValueError(
                "Give --year-month YYYY-MM and/or --category to filter."
            )
        selected = filter_transactions(valid, args.year_month, args.category)
        if selected.empty:
            print("\nNo valid transactions match this filter.")
            return 0
        print(f"\nFiltered transactions ({len(selected)})")
        print(format_table(selected))
        return 0

    if args.command == "export":
        if valid.empty:
            print("No valid transactions to export.")
            return 1
        for path in export_reports(valid, args.csv_file):
            print(f"Wrote {path}")
        return 0

    return 1


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except (FileNotFoundError, ValueError, OSError, pd.errors.EmptyDataError) as error:
        print(f"Error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
