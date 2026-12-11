"""The command line: read the arguments, call storage, services and analysis, print. No rules here."""

import argparse
import sys
from datetime import date
from pathlib import Path

from budget_manager import analysis, services, storage
from budget_manager.models import CATEGORIES, KINDS

DEFAULT_FILE = Path("data/transactions.csv")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="budget", description="Personal budget manager.")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="the CSV file to use")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="record one transaction")
    add.add_argument("amount", help="a number greater than 0, for example 18.50")
    add.add_argument("--kind", default="expense", help=f"one of: {', '.join(KINDS)}")
    add.add_argument("--category", required=True, help=f"one of: {', '.join(CATEGORIES)}")
    add.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD (default: today)")

    show = commands.add_parser("list", help="show transactions")
    show.add_argument("--kind")
    show.add_argument("--category")

    commands.add_parser("summary", help="income, expenses, balance and spending per category")
    commands.add_parser("undo", help="remove the last transaction from the file")

    # Release 2: pandas analysis. These commands only read the file.
    commands.add_parser("check", help="report invalid rows and duplicate ids, with the reason")
    commands.add_parser("analyse", help="overview, monthly summary and expense ranking per currency")
    view = commands.add_parser("filter", help="transactions of one month and/or category")
    view.add_argument("--month", help="YYYY-MM, for example 2026-10")
    view.add_argument("--category", help=f"one of: {', '.join(CATEGORIES)}")
    out = commands.add_parser("export", help="save the monthly summary and the ranking as CSV")
    out.add_argument("--out-dir", type=Path, default=Path("reports"), help="folder for the CSV files")
    return parser


def print_frame(title: str, table) -> None:
    print(f"\n{title}")
    print(table.to_string(index=False) if not table.empty else "  (nothing to show)")


def run_analysis(args) -> None:
    """The Release 2 commands: load with pandas, report bad rows, then analyse the valid ones."""
    raw = analysis.load_raw(args.file)
    valid, invalid = analysis.check_rows(raw)
    if not invalid.empty:
        print(f"{len(invalid)} invalid row(s) left out of the analysis (the file is not changed):", file=sys.stderr)
        for row in invalid.itertuples():
            print(f"  Row {row.row}: {row.reason}", file=sys.stderr)
    if args.command == "check":
        print(f"{len(valid)} valid row(s), {len(invalid)} invalid row(s)")
        return
    if valid.empty:
        print(f"No valid transactions in {args.file}: nothing to analyse.")
        return
    if args.command == "analyse":
        print_frame("Overview (per currency)", analysis.overview(valid))
        print_frame("Monthly summary", analysis.monthly_summary(valid))
        ranking = analysis.expense_ranking(valid)
        print_frame("Expense ranking (share = category / total expenses in the same currency)", ranking)
        for currency in sorted(set(valid["currency"]) - set(ranking["currency"])):
            print(f"  {currency}: share N/A, total expenses are 0")
    elif args.command == "filter":
        print_frame("Filtered transactions", analysis.filter_view(valid, args.month, args.category))
    elif args.command == "export":
        for name, table in (("monthly_summary.csv", analysis.monthly_summary(valid)),
                            ("expense_ranking.csv", analysis.expense_ranking(valid))):
            path = analysis.export(table, args.out_dir / name, args.file)
            print(f"Wrote {path}")


def print_table(transactions) -> None:
    for t in transactions:
        print(f"{t.id}  {t.date}  {t.kind:<7}  {t.category:<13} {t.amount:>9.2f} {t.currency}")


def print_summary(result: dict) -> None:
    print(f"Income    {result['income']:>10.2f}")
    print(f"Expenses  {result['expenses']:>10.2f}")
    print(f"Balance   {result['balance']:>10.2f}")
    for category, total in result["by_category"].items():
        print(f"  {category:<13} {total:>10.2f}")


def main() -> None:
    args = make_parser().parse_args()
    if args.command in ("check", "analyse", "filter", "export"):
        try:
            run_analysis(args)
        except (FileNotFoundError, ValueError) as error:
            print(f"error: {error}", file=sys.stderr)
            sys.exit(2)
        return

    transactions, errors = storage.load(args.file)
    for message in errors:
        print(f"warning: {args.file}: {message} (row skipped)", file=sys.stderr)

    # Saving writes only the valid rows, so with bad rows in the file it would
    # silently delete them. Refuse to change a file that has errors.
    if errors and args.command in ("add", "undo"):
        print(f"error: {args.file} has invalid rows; fix them before changing the file", file=sys.stderr)
        sys.exit(2)

    try:
        if args.command == "add":
            transactions = services.add(
                transactions, args.amount, args.kind, args.category, args.date
            )
            storage.save(args.file, transactions)
            print(f"Added {transactions[-1].id}")
        elif args.command == "list":
            print_table(services.filter_by(transactions, args.kind, args.category))
        elif args.command == "summary":
            print_summary(services.summarize(transactions))
        elif args.command == "undo":
            transactions, removed = services.undo_last(transactions)
            storage.save(args.file, transactions)
            print(f"Removed {removed.id}")
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
