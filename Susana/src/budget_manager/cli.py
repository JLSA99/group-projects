"""The command line: read the arguments, call storage, services and analysis, print. No rules here."""

import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from budget_manager import analysis, services, storage
from budget_manager.models import CATEGORIES, CURRENCIES, KINDS
from budget_manager.validation import check_month

DEFAULT_FILE = Path("data/transactions.csv")


def month_type(text: str) -> str:
    """argparse type for --month: YYYY-MM or a clear error."""
    try:
        return check_month(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="budget", description="Personal budget manager.")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="the CSV file to use")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="record one transaction")
    add.add_argument("amount", help="a number greater than 0, for example 18.50")
    add.add_argument("--kind", default="expense", help=f"one of: {', '.join(KINDS)}")
    add.add_argument("--category", required=True, help=f"one of: {', '.join(CATEGORIES)}")
    add.add_argument("--currency", default="EUR", help=f"one of: {', '.join(CURRENCIES)}")
    add.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD (default: today)")

    show = commands.add_parser("list", help="show transactions, optionally filtered")
    show.add_argument("--month", type=month_type, help="only this month, written YYYY-MM")
    show.add_argument("--category", help="only this category")
    show.add_argument("--kind", help="only income or only expense")

    commands.add_parser("summary", help="income, expenses and balance, per currency")
    commands.add_parser("analyze", help="overview, monthly summary and expense ranking (pandas)")
    commands.add_parser("check", help="report invalid and duplicate rows")
    export = commands.add_parser("export", help="write the monthly summary and ranking as CSV files")
    export.add_argument("--out-dir", type=Path, default=Path("exports"), help="folder for the reports")
    commands.add_parser("undo", help="remove the last transaction from the file")
    return parser


def fail(message: str) -> None:
    """Print an error on stderr and stop with exit code 2."""
    print(f"error: {message}", file=sys.stderr)
    sys.exit(2)


def show_table(title: str, table: pd.DataFrame) -> None:
    print(title)
    if table.empty:
        print("(nothing to show)")
        print()
        return
    print(table.to_string(index=False, float_format="{:.2f}".format, na_rep="N/A"))
    print()


def print_summary(currency: str, result: dict) -> None:
    print(f"[{currency}]")
    print(f"Income    {result['income']:>10.2f}")
    print(f"Expenses  {result['expenses']:>10.2f}")
    print(f"Balance   {result['balance']:>10.2f}")
    for category, total in result["by_category"].items():
        print(f"  {category:<13} {total:>10.2f}")


def read_input(args: argparse.Namespace):
    """Load the file, or stop with a clear message."""
    if not args.file.exists():
        if args.command == "add":
            return [], []  # the first add creates the file
        fail(f"file not found: {args.file}")
    try:
        return storage.load(args.file)
    except storage.FileProblem as error:
        fail(str(error))


def run_export(args: argparse.Namespace, table: pd.DataFrame) -> None:
    reports = {
        "monthly_summary.csv": analysis.monthly_summary(table),
        "category_ranking.csv": analysis.category_ranking(table),
    }
    for name in reports:  # check everything first, then write
        if (args.out_dir / name).resolve() == args.file.resolve():
            fail(f"refusing to overwrite the transaction file {args.file}. Choose another --out-dir.")
    for name, report in reports.items():
        storage.write_report(report, args.out_dir / name)
        print(f"Wrote {args.out_dir / name}")


def main() -> None:
    args = make_parser().parse_args()
    transactions, errors = read_input(args)

    if args.command == "check":
        print(f"{args.file}: {len(transactions)} valid rows, {len(errors)} invalid rows")
        for message in errors:
            print(f"  {message}")
        sys.exit(2 if errors else 0)

    for message in errors:
        print(f"warning: {args.file}: {message} (row skipped)", file=sys.stderr)
    if errors and args.command in ("add", "undo"):
        # saving now would delete the bad rows from the file for good
        print("error: the file has invalid rows, so nothing was changed. Fix them first.", file=sys.stderr)
        sys.exit(2)

    if not transactions and args.command in ("list", "summary", "analyze", "export"):
        print(f"No valid transactions in {args.file}.")
        return

    try:
        if args.command == "add":
            transactions = services.add(
                transactions, args.amount, args.kind, args.category, args.date, args.currency
            )
            storage.save(args.file, transactions)
            print(f"Added {transactions[-1].id}")
        elif args.command == "list":
            table = analysis.filter_frame(analysis.to_frame(transactions), args.month, args.category, args.kind)
            if table.empty:
                print("No transactions match these filters.")
            else:
                show_table("Transactions", table.drop(columns="year_month"))
                show_table("Totals of this selection", analysis.overview(table))
        elif args.command == "summary":
            for currency, group in services.by_currency(transactions).items():
                print_summary(currency, services.summarize(group))
        elif args.command == "analyze":
            table = analysis.to_frame(transactions)
            show_table("Overview (each currency separately)", analysis.overview(table))
            show_table("Monthly summary", analysis.monthly_summary(table))
            show_table(
                "Expense ranking (share = category total / total expenses of the same currency)",
                analysis.category_ranking(table),
            )
        elif args.command == "export":
            run_export(args, analysis.to_frame(transactions))
        elif args.command == "undo":
            transactions, removed = services.undo_last(transactions)
            storage.save(args.file, transactions)
            print(f"Removed {removed.id}")
    except ValueError as error:
        fail(str(error))


if __name__ == "__main__":
    main()