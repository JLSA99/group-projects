"""cli.py - the command line: reads arguments, prints results, sets exit codes.

There are NO business rules here. This module only:
  1. understands what the user typed (argparse),
  2. calls storage.py and services.py,
  3. prints the result.

Exit codes:
  0 = success
  1 = a problem with the data or files (invalid rows, lock held, nothing to undo,
      missing/empty file or missing columns in the analysis commands)
  2 = invalid input from the user (bad amount, unknown category, bad usage)

Normal results go to stdout. Errors and warnings go to stderr.
"""

import argparse
import datetime
import json
import logging
import os
import sys

from budget_manager import analysis, services, storage, validation
from budget_manager.models import CATEGORIES, CURRENCIES, DEFAULT_CURRENCY, KINDS

EXIT_OK = 0
EXIT_DATA_ERROR = 1
EXIT_INPUT_ERROR = 2

DEFAULT_FILE = os.path.join("data", "transactions.csv")

logger = logging.getLogger("budget_manager")


# ----------------------------------------------------------------------
# Small helpers for printing
# ----------------------------------------------------------------------
def print_error(message):
    """Errors always go to stderr, never to stdout."""
    print("error: " + message, file=sys.stderr)


def print_json(data):
    print(json.dumps(data, indent=2))


def load_or_report(path):
    """Load the file. If it has invalid rows, report them and return None."""
    transactions, errors = storage.load_transactions(path)
    if errors:
        for message in errors:
            print_error(message)
        print_error(
            str(len(errors)) + " problem(s) found in '" + path
            + "'. Nothing was changed. Fix the file and try again."
        )
        return None
    return transactions


def print_transaction_table(transactions):
    print("ID    Date        Kind     Category       Amount Cur")
    for t in transactions:
        line = (
            t["id"].ljust(6)
            + t["date"].ljust(12)
            + t["kind"].ljust(9)
            + t["category"].ljust(14)
            + storage.format_amount(t["amount"]).rjust(9)
            + " "
            + t["currency"]
        )
        print(line)


# ----------------------------------------------------------------------
# One function per command. Each returns an exit code.
# ----------------------------------------------------------------------
def command_add(args):
    lock_path = storage.acquire_lock(args.file)
    try:
        transactions = load_or_report(args.file)
        if transactions is None:
            return EXIT_DATA_ERROR

        transaction, errors = services.add_transaction(
            transactions, args.date, args.kind, args.category, args.amount,
            args.currency,
        )
        if errors:
            for message in errors:
                print_error(message)
            return EXIT_INPUT_ERROR

        storage.save_transactions(args.file, transactions)
        logger.info("added %s", transaction["id"])
        print(
            "Added " + transaction["id"] + ": " + transaction["kind"] + " "
            + storage.format_amount(transaction["amount"]) + " "
            + transaction["currency"] + " (" + transaction["category"] + ") on "
            + transaction["date"]
        )
        return EXIT_OK
    finally:
        storage.release_lock(lock_path)


def command_list(args):
    transactions = load_or_report(args.file)
    if transactions is None:
        return EXIT_DATA_ERROR

    selected = services.filter_transactions(
        transactions, args.month, args.category, args.kind
    )
    if args.format == "json":
        print_json(selected)
    elif len(selected) == 0:
        print("No transactions found.")
    else:
        print_transaction_table(selected)
    return EXIT_OK


def command_summary(args):
    transactions = load_or_report(args.file)
    if transactions is None:
        return EXIT_DATA_ERROR

    selected = services.filter_transactions(transactions, args.month)
    # Release 2: one summary per currency (currencies are never added up).
    currencies = services.currencies_in(selected)
    if len(currencies) == 0:
        currencies = [DEFAULT_CURRENCY]
    results = {}
    for currency in currencies:
        results[currency] = services.summarize(
            services.filter_transactions(selected, currency=currency)
        )
    if args.format == "json":
        print_json(results)
        return EXIT_OK

    for number, currency in enumerate(currencies):
        result = results[currency]
        if number > 0:
            print("")
        print("[" + currency + "] Transactions: " + str(result["count"]))
        print("Income:   " + storage.format_amount(result["income"]) + " " + currency)
        print("Expenses: " + storage.format_amount(result["expenses"]) + " " + currency)
        print("Balance:  " + storage.format_amount(result["balance"]) + " " + currency)
        print("Expenses by category:")
        if len(result["expenses_by_category"]) == 0:
            print("  (none)")
        for category in sorted(result["expenses_by_category"]):
            total = result["expenses_by_category"][category]
            print("  " + category + ": " + storage.format_amount(total) + " " + currency)
    return EXIT_OK


def command_undo(args):
    lock_path = storage.acquire_lock(args.file)
    try:
        transactions = load_or_report(args.file)
        if transactions is None:
            return EXIT_DATA_ERROR

        removed = services.undo_last(transactions)
        if removed is None:
            print_error("nothing to undo: there are no transactions")
            return EXIT_DATA_ERROR

        # The file is rewritten right away, so the disk always shows the truth.
        storage.save_transactions(args.file, transactions)
        logger.info("undid %s", removed["id"])
        print(
            "Removed " + removed["id"] + ": " + removed["kind"] + " "
            + storage.format_amount(removed["amount"]) + " " + removed["currency"]
            + " (" + removed["category"] + ")"
        )
        return EXIT_OK
    finally:
        storage.release_lock(lock_path)


def command_backup(args):
    folder = args.folder
    if folder is None:
        data_folder = os.path.dirname(os.path.abspath(args.file))
        folder = os.path.join(data_folder, "backups")

    lock_path = storage.acquire_lock(args.file)
    try:
        # Never back up a file that is already broken.
        transactions = load_or_report(args.file)
        if transactions is None:
            return EXIT_DATA_ERROR

        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = storage.make_backup(args.file, folder, stamp, args.keep)
        logger.info("backup created: %s", backup_path)
        if args.format == "json":
            print_json({"backup": backup_path, "transactions": len(transactions)})
        else:
            print("Backup created and verified: " + backup_path)
        return EXIT_OK
    finally:
        storage.release_lock(lock_path)


def command_validate(args):
    transactions, errors = storage.load_transactions(args.file)
    for message in errors:
        print_error(message)
    print(str(len(transactions)) + " valid transaction(s), "
          + str(len(errors)) + " problem(s)")
    if errors:
        return EXIT_DATA_ERROR
    return EXIT_OK


# ----------------------------------------------------------------------
# Release 2: pandas analysis commands (analyse, filter, export)
# ----------------------------------------------------------------------
MONEY_COLUMNS = ["total_income", "total_expenses", "balance", "income", "expenses",
                 "currency_total_expenses"]


def print_table(title, table):
    """Print a DataFrame with a title. Money is shown with 2 decimals."""
    print("")
    print("== " + title + " ==")
    if len(table) == 0:
        print("(no rows)")
        return
    shown = table.copy()
    for column in MONEY_COLUMNS:
        if column in shown.columns:
            shown[column] = shown[column].map(lambda value: "%.2f" % value)
    if "share_of_expenses_pct" in shown.columns:
        shown["share_of_expenses_pct"] = shown["share_of_expenses_pct"].map(
            lambda value: value if isinstance(value, str) else "%.2f" % value
        )
    print(shown.to_string(index=False))


def describe_filters(args):
    parts = []
    if args.month is not None:
        parts.append("month " + args.month)
    if args.category is not None:
        parts.append("category " + args.category)
    if len(parts) == 0:
        return "all valid transactions"
    return " and ".join(parts)


def run_analysis(args):
    """Run the pandas analysis and print the data-quality part.

    Returns the results dictionary, or None if nothing could be analysed
    (the reason has already been printed on stderr).
    """
    try:
        results = analysis.analyse_file(args.file, args.month, args.category)
    except analysis.AnalysisError as error:
        print_error(str(error))
        return None

    invalid = results["invalid"]
    print("File: " + args.file)
    print("Rows read: " + str(results["rows_read"]) + " | valid: "
          + str(len(results["valid"])) + " | invalid (excluded): " + str(len(invalid)))
    if results["extra_columns"]:
        print_error("ignoring extra column(s): " + ", ".join(results["extra_columns"]))
    if len(invalid) > 0:
        print_error(str(len(invalid)) + " invalid row(s) were excluded from the "
                    "analysis. The original file was NOT changed:")
        for _, row in invalid.iterrows():
            print_error("Row " + str(row["row"]) + ": " + row["reason"])

    if len(results["valid"]) == 0:
        print_error("there are no valid transactions to analyse")
        return None
    print("Selection: " + describe_filters(args) + " (" + str(len(results["selected"]))
          + " transaction(s))")
    if len(results["selected"]) == 0:
        print("No transactions match this selection.")
    return results


def command_analyse(args):
    results = run_analysis(args)
    if results is None:
        return EXIT_DATA_ERROR
    print_table("Overview (per currency)", results["overview"])
    print_table("Monthly summary", results["monthly"])
    print_table("Expense ranking by category (share = category expenses / "
                "total expenses of the same currency)", results["ranking"])
    return EXIT_OK


def command_filter(args):
    if args.month is None and args.category is None:
        print_error("give --month YYYY-MM and/or --category NAME")
        return EXIT_INPUT_ERROR
    results = run_analysis(args)
    if results is None:
        return EXIT_DATA_ERROR
    rows = results["selected"].copy()
    if len(rows) > 0:
        rows["date"] = rows["date"].dt.strftime("%Y-%m-%d")
        rows["amount"] = rows["amount_cents"].map(lambda cents: "%.2f" % (cents / 100))
        print_table("Transactions", rows[["row", "id", "date", "kind", "category",
                                          "amount", "currency"]])
    print_table("Totals of the selection (per currency)", results["overview"])
    print_table("Expense ranking of the selection", results["ranking"])
    return EXIT_OK


def command_export(args):
    results = run_analysis(args)
    if results is None:
        return EXIT_DATA_ERROR
    try:
        paths = analysis.export_reports(results, args.out, args.file)
    except analysis.AnalysisError as error:
        print_error(str(error))
        return EXIT_INPUT_ERROR
    for path in paths:
        print("Exported: " + path)
    return EXIT_OK


# ----------------------------------------------------------------------
# Argument definitions
# ----------------------------------------------------------------------
def month_type(text):
    """argparse calls this to check --month. A message here = exit code 2."""
    message = validation.check_month(text)
    if message is not None:
        raise argparse.ArgumentTypeError(message)
    return text


def positive_int(text):
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError("must be a whole number >= 1 (got '" + text + "')")
    return int(text)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="budget",
        description="Personal budget manager (Release 2: pandas analysis).",
    )
    parser.add_argument(
        "--file", default=DEFAULT_FILE,
        help="CSV data file (default: " + DEFAULT_FILE + ")",
    )
    parser.add_argument(
        "--verbose", action="store_true",
        help="also show INFO log messages on stderr",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="add a transaction")
    add.add_argument("amount", help="positive number, at most 2 decimals, e.g. 18.50")
    add.add_argument("--kind", choices=KINDS, default="expense")
    add.add_argument("--category", required=True, choices=CATEGORIES)
    add.add_argument("--date", default=datetime.date.today().isoformat(),
                     help="YYYY-MM-DD (default: today)")
    add.add_argument("--currency", default=DEFAULT_CURRENCY, choices=CURRENCIES)

    show = commands.add_parser("list", help="list transactions")
    show.add_argument("--month", type=month_type, help="only this month, YYYY-MM")
    show.add_argument("--category", choices=CATEGORIES)
    show.add_argument("--kind", choices=KINDS)
    show.add_argument("--format", choices=["text", "json"], default="text")

    summary = commands.add_parser("summary", help="income, expenses and balance")
    summary.add_argument("--month", type=month_type, help="only this month, YYYY-MM")
    summary.add_argument("--format", choices=["text", "json"], default="text")

    commands.add_parser("undo", help="remove the last transaction (saved to disk)")

    backup = commands.add_parser("backup", help="make a verified, timestamped backup")
    backup.add_argument("--folder", help="where to put backups (default: <data folder>/backups)")
    backup.add_argument("--keep", type=positive_int, default=5,
                        help="how many backups to keep (default: 5)")
    backup.add_argument("--format", choices=["text", "json"], default="text")

    commands.add_parser("validate", help="check the data file and report every problem")

    # Release 2 (pandas). The three commands share the same filters.
    analyse = commands.add_parser(
        "analyse", help="pandas analysis: overview, monthly summary, category ranking")
    add_view_filters(analyse)

    filter_command = commands.add_parser(
        "filter", help="show the transactions of a year-month and/or category")
    add_view_filters(filter_command)

    export = commands.add_parser(
        "export", help="export the monthly summary and category ranking as CSV")
    add_view_filters(export)
    export.add_argument("--out", default="reports",
                        help="folder for the CSV reports (default: reports)")
    return parser


def add_view_filters(subparser):
    subparser.add_argument("--month", type=month_type, help="only this year-month, YYYY-MM")
    subparser.add_argument("--category", choices=CATEGORIES, help="only this category")


COMMANDS = {
    "add": command_add,
    "list": command_list,
    "summary": command_summary,
    "undo": command_undo,
    "backup": command_backup,
    "validate": command_validate,
    "analyse": command_analyse,
    "filter": command_filter,
    "export": command_export,
}


def main(argv=None):
    """Run the program and return the exit code (the caller exits with it)."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        # argparse exits by itself on bad usage (code 2) and on --help (code 0).
        return error.code

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
        stream=sys.stderr,
    )

    try:
        return COMMANDS[args.command](args)
    except (storage.StorageError, OSError) as error:
        logger.error("command '%s' failed: %s", args.command, error)
        print_error(str(error))
        return EXIT_DATA_ERROR
