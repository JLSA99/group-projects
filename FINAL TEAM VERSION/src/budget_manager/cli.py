"""The command line: read the arguments, call storage and services, print. No rules here."""

import argparse
import sys
from datetime import date
from pathlib import Path

from budget_manager import analysis, services, storage
from budget_manager.models import CATEGORIES, CURRENCIES, KINDS

DEFAULT_FILE = Path("data/transactions.csv")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="budget", description="Personal budget manager.")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="the CSV file to use")
    # no command at all starts the interactive menu, the same as `budget menu`
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("menu", help="interactive menu with the same actions (the default)")

    add = commands.add_parser("add", help="record one transaction")
    add.add_argument("amount", help="a number greater than 0, for example 18.50")
    add.add_argument("--kind", default="expense", help=f"one of: {', '.join(KINDS)}")
    add.add_argument("--category", required=True, help=f"one of: {', '.join(CATEGORIES)}")
    add.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD (default: today)")
    add.add_argument("--currency", default="EUR", help=f"one of: {', '.join(CURRENCIES)}")

    show = commands.add_parser("list", help="show transactions")
    show.add_argument("--kind")
    show.add_argument("--category")

    commands.add_parser("summary", help="income, expenses, balance and spending per category")
    commands.add_parser("undo", help="remove the last transaction from the file")

    analyse = commands.add_parser("analyse", help="data quality and pandas analysis per currency")
    add_filter_options(analyse)
    export = commands.add_parser("export", help="write the monthly summary and category ranking")
    add_filter_options(export)
    export.add_argument(
        "--out", type=Path, default=Path("reports"), help="folder for the CSV files"
    )
    return parser


def add_filter_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--month", help="only this month, written as YYYY-MM")
    parser.add_argument("--category", help=f"only this category: {', '.join(CATEGORIES)}")


def print_table(transactions) -> None:
    if not transactions:
        print("No transactions.")
    for t in transactions:
        print(f"{t.id}  {t.date}  {t.kind:<7}  {t.category:<13} {t.amount:>9.2f} {t.currency}")


def print_summary(result: dict) -> None:
    if not result:
        print("No transactions.")
    for currency, totals in result.items():
        print(currency)
        print(f"  Income    {totals['income']:>10.2f}")
        print(f"  Expenses  {totals['expenses']:>10.2f}")
        print(f"  Balance   {totals['balance']:>10.2f}")
        for category, total in totals["by_category"].items():
            print(f"    {category:<13} {total:>10.2f}")


def show(title: str, table) -> None:
    """Print one pandas table under a title: amounts with 2 decimals, shares with 1."""
    share = {"share_of_expenses_pct": lambda v: v if isinstance(v, str) else f"{v:.1f}"}
    print(f"\n{title}")
    print(table.to_string(index=False, float_format=lambda v: f"{v:.2f}", formatters=share))


def analysis_view(args, transactions, errors):
    """The valid transactions as a pandas table, filtered as asked. Prints the quality line."""
    if not args.file.exists():
        raise ValueError(f"{args.file} does not exist")
    left_out = f", {len(errors)} row(s) left out (see the warnings above)" if errors else ""
    print(f"Data quality: {len(transactions)} valid transaction(s){left_out}")
    if not transactions:
        raise ValueError(f"{args.file} has no valid transactions to analyse")
    frame = analysis.filter_transactions(analysis.to_frame(transactions), args.month, args.category)
    view = [f"month {args.month}" if args.month else "all months"]
    view.append(f"category {args.category}" if args.category else "all categories")
    print(f"View: {', '.join(view)}")
    return frame


def run_command(args: argparse.Namespace) -> None:
    """Run one command. Raises ValueError or OSError with a message for the user."""
    transactions, errors, left_out = storage.load(args.file)
    for message in errors:
        print(f"warning: {args.file}: {message} (left out, kept in the file)", file=sys.stderr)
    if not args.file.exists() and args.command in ("list", "summary", "undo"):
        print(f"note: {args.file} does not exist yet", file=sys.stderr)

    if args.command == "add":
        taken_ids = [values[0] for values in left_out]
        transactions = services.add(
            transactions,
            args.amount,
            args.kind,
            args.category,
            args.date,
            args.currency,
            taken_ids=taken_ids,
        )
        storage.save(args.file, transactions, left_out)
        print(f"Added {transactions[-1].id}")
    elif args.command == "list":
        print_table(services.filter_by(transactions, args.kind, args.category))
    elif args.command == "summary":
        print_summary(services.summarize(transactions))
    elif args.command == "undo":
        transactions, removed = services.undo_last(transactions)
        storage.save(args.file, transactions, left_out)
        print(f"Removed {removed.id}")
    elif args.command == "analyse":
        frame = analysis_view(args, transactions, errors)
        if frame.empty:
            print("No transactions match this filter.")
            return
        show("Overview per currency", analysis.overview(frame))
        show("Monthly summary per currency", analysis.monthly_summary(frame))
        show(
            "Expenses per category, highest first "
            "(share = % of all expenses in that currency in this view)",
            analysis.category_percentages(frame),
        )
    elif args.command == "export":
        frame = analysis_view(args, transactions, errors)
        if frame.empty:
            raise ValueError("nothing to export: no transactions match this filter")
        for path in analysis.export_reports(frame, args.out, args.file):
            print(f"Wrote {path}")


MENU = """
What would you like to do?
  1) Add a transaction
  2) List transactions
  3) Summary (Release 1)
  4) Undo the last transaction
  5) Analyse (Release 2, optional month and category filter)
  6) Export the monthly summary and category ranking
  7) Quit"""


def ask(read, prompt: str, default: str = "") -> str:
    """Ask for one value. An empty answer gives the default."""
    shown = f" [{default}]" if default else ""
    return read(f"{prompt}{shown}: ").strip() or default


def menu_command(choice: str, read) -> list[str] | None:
    """Turn a menu choice and the answers into the same words as a terminal command.

    So the menu runs exactly the same code, rules and messages as the commands.
    Returns None for an unknown choice.
    """
    if choice == "1":
        words = ["add", ask(read, "Amount, for example 18.50")]
        words += ["--kind", ask(read, f"Kind ({', '.join(KINDS)})", "expense")]
        words += ["--category", ask(read, f"Category ({', '.join(CATEGORIES)})")]
        words += ["--date", ask(read, "Date YYYY-MM-DD", date.today().isoformat())]
        words += ["--currency", ask(read, f"Currency ({', '.join(CURRENCIES)})", "EUR")]
        return words
    if choice == "2":
        category = ask(read, "Only one category? (empty = all)")
        return ["list"] + (["--category", category] if category else [])
    if choice in ("3", "4"):
        return ["summary" if choice == "3" else "undo"]
    if choice in ("5", "6"):
        words = ["analyse" if choice == "5" else "export"]
        month = ask(read, "Month YYYY-MM (empty = all months)")
        category = ask(read, "Category (empty = all categories)")
        words += ["--month", month] if month else []
        words += ["--category", category] if category else []
        if choice == "6":
            words += ["--out", ask(read, "Folder for the CSV files", "reports")]
        return words
    return None


def run_menu(file: Path, read=input) -> None:
    """The interactive menu. A wrong answer prints the error and the menu comes back;
    every change is saved to the file straight away, like the commands."""
    print(f"Personal budget manager (file: {file})")
    while True:
        print(MENU)
        try:
            choice = ask(read, "Choose 1-7")
            if choice in ("7", "q", "quit"):
                print("Goodbye.")
                return
            words = menu_command(choice, read)
        except EOFError:  # Ctrl-D, or the end of piped input
            print("\nGoodbye.")
            return
        if words is None:
            print("Please choose a number from 1 to 7.")
            continue
        try:
            run_command(make_parser().parse_args(["--file", str(file), *words]))
        except (ValueError, OSError) as error:
            print(f"error: {error}")
        except SystemExit:  # argparse already printed what was wrong with the answer
            pass


def main(argv: list[str] | None = None) -> None:
    """argv is for the tests; normally argparse reads what was typed in the terminal."""
    args = make_parser().parse_args(argv)
    if args.command in (None, "menu"):
        run_menu(args.file)
        return
    try:
        run_command(args)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
