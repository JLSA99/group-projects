"""
cli.py - The menu the user sees.

This is the only file that uses input() and print(). It asks the user for
values, calls the Budget class (services.py) to do the work, and shows the
results. It does not calculate anything and does not touch the file itself.
(Brief: "CLI - input/output and user prompts", kept free of business logic.)

What is inside:
- DATA_FILE, SAMPLE_FILE: the two file paths the program uses.
- Display helpers: title(), section(), success(), error(), bar(), pause(),
  show_table() - they only decide how things look.
- Input helpers: ask_until_valid() and optional().
- One function per menu option: add, list, filter, report, limits,
  import, undo.
- run_menu(args): the Practice 1 menu loop, on the --file option.
- Practice 2 commands (pandas): load_valid(), show_money_table() and one
  handler per subcommand: run_analyze, run_filter, run_export.
- COMMANDS: a dictionary from subcommand name to its handler.
- build_parser() and main(argv): read the command line and run a command.

Commands:
    uv run budget                       the Practice 1 menu (same as "menu")
    uv run budget --file X              the menu on another file
    uv run budget menu                  the Practice 1 menu
    uv run budget analyze FILE          overview, monthly summary, ranking
    uv run budget filter FILE [--month YYYY-MM] [--category NAME] [--currency CODE]
                                        the matching transactions and their overview
    uv run budget export FILE [--out-dir DIR]
                                        writes the two CSV reports (default: exports/)

main returns 0 when everything went well and 1 on an error, so a script
that runs the program can check if it worked (the exit code).

Tools used:
- The menu loop: while True + input() + break (manual 2.3, 4.3).
- The validation loop: while True + try / except, ask again on error (manual 3.3).
- A dictionary that maps menu options to functions, instead of a long
  if / elif chain (manual 4.3: functions can be stored in a dict).
- lambda to adapt a validator that needs extra arguments (manual 6.3).
- f-string alignment and widths (:<10, :>12, :,.2f) and .center() for titles
  (manual 8.2; .center() itself is a display extra, see AI_DISCLOSURE.md).
- String repetition ("─" * 60) to draw lines and bars.
- argparse for the --file option and the subcommands (manual 9.3).
- if __name__ == "__main__": so importing the file does not start the menu.
- A dictionary that maps subcommands to handler functions, like the menu.
- try / except around the handler: one place turns BudgetDataError and
  ValueError into "error: ..." on sys.stderr, with no traceback (manual 3.2).
- print(..., file=sys.stderr) and sys.exit(main()) for the exit code.
- DataFrame.to_string(index=False, float_format=...) to print a table.

How to run:
    uv run budget
    uv run python -m budget_manager.cli --file data/other.csv
    uv run budget analyze data/sample_valid.csv

Rules followed:
- The program always saves to its own file (data/transactions.csv by default).
  The sample file is only read (imported), never written, so its invalid rows
  stay there for testing.
- Reports and filters can be for one month (YYYY-MM) or for all time.
  Limits are only compared with ONE month, because budgets are monthly.
- Every change is saved immediately by Budget, so closing the program at any
  moment (even with Ctrl+C) never loses data.
- Wrong input is never ignored: it is explained and asked again.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

# analysis.filter_transactions is imported as filter_valid, because this
# file already has a filter_transactions function for menu option 3.
from budget_manager.analysis import (
    category_ranking,
    currencies_without_expenses,
    monthly_summary,
    overview,
)
from budget_manager.analysis import filter_transactions as filter_valid
from budget_manager.exporting import export_reports
from budget_manager.loading import BudgetDataError, load_raw, validate_rows
from budget_manager.models import Transaction
from budget_manager.services import Budget
from budget_manager.validation import (
    CURRENCIES,
    KINDS,
    categories_for,
    validate_amount,
    validate_any_category,
    validate_category,
    validate_currency,
    validate_date,
    validate_kind,
    validate_limit_category,
    validate_month,
    validate_subcategory,
)

# The program always saves to its own file. The sample file is only read
# (imported), never written, so its invalid rows stay there for testing.
DATA_FILE = "data/transactions.csv"
SAMPLE_FILE = "data/sample_transactions.csv"

# Width of the screen "frame". One constant, so the whole look can be
# changed in one place.
WIDTH = 72

MENU_OPTIONS = [
    ("1", "Add a transaction"),
    ("2", "List all transactions"),
    ("3", "Filter transactions"),
    ("4", "Report"),
    ("5", "Monthly spending limits"),
    ("6", "Import a CSV file"),
    ("7", "Undo last transaction"),
    ("0", "Exit"),
]


# ---------------------------------------------------------------------------
# Display helpers: they only decide how things look
# ---------------------------------------------------------------------------

def title(text: str) -> None:
    """A big title between double lines."""
    # "═" * WIDTH repeats the character WIDTH times.
    # .center(WIDTH) adds spaces on both sides so the text is in the middle.
    print()
    print("═" * WIDTH)
    print(text.upper().center(WIDTH))
    print("═" * WIDTH)


def section(text: str) -> None:
    """A smaller heading, underlined to the length of the text."""
    print()
    print(f"  {text}")
    print("  " + "─" * len(text))


def success(text: str) -> None:
    """Print a message that went well, with a ✔."""
    print(f"  ✔ {text}")


def error(text: str) -> None:
    """Print a problem, with a ✖."""
    print(f"  ✖ {text}")


def bar(percent: float, width: int = 20) -> str:
    """A text bar like ████████░░░░ for a percentage (capped at 100%)."""
    # min(..., width): a category at 150% still draws a full bar, not a longer one.
    filled = min(round(percent / 100 * width), width)
    # String repetition: "█" * 3 -> "███".
    return "█" * filled + "░" * (width - filled)


def pause() -> None:
    """Wait for Enter, so the result stays on screen before the menu returns."""
    input("\n  Press Enter to return to the menu...")


def show_table(transactions: list[Transaction]) -> None:
    """Print transactions as a table with a header row."""
    # An empty table would print nothing, which looks like a bug. Say it clearly.
    if not transactions:
        print("  No transactions to show.")
        return

    # Header row. :<5 = left aligned in 5 characters, :>14 = right aligned.
    header = (
        f"  {'ID':<5} {'DATE':<10}  {'KIND':<7}  "
        f"{'CATEGORY / SUBCATEGORY':<29}{'AMOUNT':>14}"
    )
    print(header)
    print("  " + "─" * (len(header) - 2))

    for t in transactions:
        # Expenses show "-" and income "+", so the sign is visible at a glance.
        sign = "-" if t.kind == "expense" else "+"
        # :,.2f adds a thousands separator and 2 decimals: 1500 -> 1,500.00
        amount = f"{sign}{t.amount:,.2f} {t.currency}"
        place = f"{t.category} / {t.subcategory}"
        print(f"  {t.id:<5} {t.date:<10}  {t.kind:<7}  {place:<29}{amount:>14}")

    print("  " + "─" * (len(header) - 2))
    print(f"  {len(transactions)} transaction(s)")


# ---------------------------------------------------------------------------
# Input helpers
# ---------------------------------------------------------------------------

def ask_until_valid(prompt: str, check) -> object:
    """Ask again and again until check(answer) does not raise ValueError.

    This is the validation loop from manual 3.3. "check" is one of the
    validate_... functions: it returns the clean value or raises ValueError.
    (check has no type hint on purpose: describing "a function" as a type
    needs a tool we did not see in class.)
    """
    while True:
        answer = input(f"  {prompt}")
        try:
            return check(answer)
        except ValueError as problem:
            # Show the reason and ask again. The program never crashes here.
            error(f"{problem}. Try again.")


def optional(check):
    """Wrap a validator so that an empty answer means 'skip' (returns None).

    (No type hints here, for the same reason as in ask_until_valid.)
    """
    # This function RETURNS a new function (a lambda). Functions are values
    # in Python: they can be stored, passed and returned (manual 4.3).
    return lambda text: None if text.strip() == "" else check(text)


# ---------------------------------------------------------------------------
# One function per menu option
# ---------------------------------------------------------------------------

def add_transaction(budget: Budget) -> None:
    """Menu option 1: ask for each field (again until valid), then save it."""
    section("New transaction")

    # Each field is checked as soon as it is typed, so the user can fix it
    # right away instead of typing everything again.
    date = ask_until_valid("Date (YYYY-MM-DD): ", validate_date)
    kind = ask_until_valid(f"Kind ({' / '.join(sorted(KINDS))}): ", validate_kind)

    # Show only the categories that are valid for this kind.
    categories = categories_for(kind)
    print(f"    Options: {', '.join(categories)}")
    # lambda: validate_category needs the kind too, so we wrap it in a small
    # function that only receives the answer.
    category = ask_until_valid("Category: ", lambda text: validate_category(kind, text))

    print(f"    Options: {', '.join(categories[category])}")
    subcategory = ask_until_valid(
        "Subcategory: ", lambda text: validate_subcategory(kind, category, text)
    )

    amount = ask_until_valid("Amount (e.g. 18.50): ", validate_amount)
    currency = ask_until_valid(
        f"Currency ({', '.join(sorted(CURRENCIES))}): ", validate_currency
    )

    # Budget.add creates the Transaction (which checks everything again),
    # gives it an id, and saves the file. It can still fail if the file is
    # full (ids only go up to T999), so we show the reason instead of crashing.
    try:
        transaction = budget.add(date, kind, category, subcategory, amount, currency)
    except ValueError as problem:
        error(str(problem))
        return
    print()
    success(f"Saved as {transaction.id}")
    show_table([transaction])


def list_transactions(budget: Budget) -> None:
    """Menu option 2: show every transaction, sorted by date."""
    section("All transactions (by date)")
    show_table(budget.list_by_date())


def filter_transactions(budget: Budget) -> None:
    """Menu option 3: show only the transactions of a kind, category and/or month."""
    section("Filter transactions")
    print("    Press Enter to skip a filter.")

    # optional(...) accepts an empty answer as "no filter" (None), but still
    # rejects typos like "expence" instead of silently showing nothing.
    kind = ask_until_valid("Kind (expense / income): ", optional(validate_kind))

    # If a kind was chosen, the category must belong to it.
    # If not, any existing category is accepted.
    if kind is None:
        category = ask_until_valid("Category: ", optional(validate_any_category))
    else:
        category = ask_until_valid(
            "Category: ", optional(lambda text: validate_category(kind, text))
        )

    month = ask_until_valid("Month (YYYY-MM): ", optional(validate_month))

    print()
    show_table(budget.filter(kind=kind, category=category, month=month))


def show_report(budget: Budget) -> None:
    """Menu option 4: totals per currency, expenses by category, and limits for one month."""
    section("Report")
    currencies = budget.currencies()
    if not currencies:
        print("  No transactions yet, nothing to report.")
        return

    # Show the months that have data, so the user knows what to type.
    print(f"    Months with data: {', '.join(budget.months())}")
    month = ask_until_valid("Month (YYYY-MM, Enter for all time): ", optional(validate_month))
    period = month if month else "all time"

    # True once at least one currency had data in this period.
    shown = False

    # One report per currency, because euros and dollars cannot be added together.
    for currency in currencies:
        summary = budget.summary(currency, month)
        # Skip a currency with nothing in this month.
        if summary["income"] == 0 and summary["expenses"] == 0:
            continue
        shown = True

        section(f"{period} · {currency}")
        # :>14,.2f = right aligned in 14 characters, thousands separator, 2 decimals.
        print(f"  {'Income':<12}{summary['income']:>14,.2f}")
        print(f"  {'Expenses':<12}{summary['expenses']:>14,.2f}")
        print("  " + "─" * 26)
        print(f"  {'Balance':<12}{summary['balance']:>14,.2f}")

        totals = budget.totals_by_category(currency, month)
        # The percentages are calculated in services.py: the CLI only shows them.
        shares = budget.category_shares(currency, month)
        if totals:
            print()
            print("  Expenses by category")
            for category, total in totals.items():
                share = shares[category]
                print(f"  {category:<12}{total:>12,.2f}  {bar(share)} {share:>3.0f}%")

    if not shown:
        print(f"\n  No transactions in {period}.")

    # Limits are monthly and in EUR, so they are only shown for one month.
    if budget.limits:
        if month is None:
            print("\n    Choose a month to compare spending with your limits.")
        else:
            show_limits(budget, month)


def show_limits(budget: Budget, month: str) -> None:
    """Print spent vs. limit for each category that has a limit."""
    section(f"Limits for {month} · EUR")
    for row in budget.limit_status(month):
        # ✔ when under or exactly at the limit, ✖ when over it.
        if row["over"]:
            verdict = f"✖ over by {-row['remaining']:,.2f}"
        else:
            verdict = f"✔ {row['remaining']:,.2f} left"
        used = f"{row['spent']:,.2f} / {row['limit']:,.2f}"
        print(f"  {row['category']:<12}{used:>20}  {bar(row['percent'])} {row['percent']:>3}%  {verdict}")


def manage_limits(budget: Budget) -> None:
    """Menu option 5: show the limits, then set, change or remove one."""
    section("Monthly spending limits (EUR)")

    # Show the current limits first.
    if budget.limits:
        for category, limit in budget.limits.items():
            print(f"  {category:<12}{limit:>12,.2f}")
    else:
        print("  No limits set yet.")

    print(f"\n    Expense categories: {', '.join(categories_for('expense'))}")
    category = ask_until_valid("Category (Enter to go back): ", optional(validate_limit_category))
    if category is None:
        return

    # An empty amount removes the limit; anything else must be a valid amount.
    amount = ask_until_valid(
        "Monthly limit (Enter to remove it): ", optional(validate_amount)
    )
    if amount is None:
        if budget.remove_limit(category):
            success(f"Limit for {category} removed.")
        else:
            print(f"  {category} had no limit.")
    else:
        budget.set_limit(category, amount)
        success(f"Limit for {category} set to {amount:,.2f} EUR per month.")


def import_transactions(budget: Budget) -> None:
    """Menu option 6: import another CSV file and report every rejected row."""
    section("Import a CSV file")
    path = input(f"  File (Enter for {SAMPLE_FILE}): ").strip() or SAMPLE_FILE
    try:
        added, rejected = budget.import_file(path)
    except ValueError as problem:
        # For example, the file name was typed wrong.
        error(str(problem))
        return

    print()
    success(f"Imported {len(added)} transaction(s)")
    if rejected:
        # Never ignore bad rows silently: show every one with its reason.
        error(f"{len(rejected)} row(s) rejected:")
        for message in rejected:
            print(f"      {message}")


def undo_last(budget: Budget) -> None:
    """Menu option 7: show the last transaction added and remove it if the user confirms."""
    section("Undo last transaction")

    # last_transaction is a property of Budget, so the menu does not need to
    # know how the list is stored inside (encapsulation, manual 10.3).
    last = budget.last_transaction
    if last is None:
        print("  Nothing to undo.")
        return

    # Show what will be removed and ask before deleting.
    print("  Last transaction added:")
    show_table([last])
    answer = input("\n  Remove it? (y/n): ").strip().lower()
    if answer == "y":
        removed = budget.undo()
        if removed is None:
            error("Nothing to undo.")
            return
        success(f"Removed {removed.id}. The file was updated.")
    else:
        print("  Nothing was removed.")


# ---------------------------------------------------------------------------
# Main program
# ---------------------------------------------------------------------------

def show_menu(budget: Budget) -> None:
    """Print the title, the open file and the menu options."""
    title("Personal Budget Manager")
    # A status line so the user always knows which file is open.
    print(f"  File: {budget.path}   ·   {len(budget.transactions)} transaction(s)")
    print("─" * WIDTH)
    # Tuple unpacking in the for loop: each item is (number, text) (manual 5.3).
    for number, text in MENU_OPTIONS:
        print(f"   [{number}]  {text}")
    print("─" * WIDTH)


def run_menu(args: argparse.Namespace) -> int:
    """The Practice 1 menu: load the budget from --file and run the menu loop."""
    # Key design decision (DESIGN.md): the sample file is never written.
    # Working on it would save only its valid rows and silently delete the
    # invalid ones, so we refuse it. Comparing Path objects (not text) means
    # "data/sample_transactions.csv" and "./data/sample_transactions.csv" match.
    if Path(args.file) == Path(SAMPLE_FILE):
        error(f"{SAMPLE_FILE} is only for importing (option 6). Use another file.")
        return 1

    # A file that cannot be read at all (for example separated by ";") stops
    # the program with a clear message instead of a crash (manual 3.2).
    try:
        budget = Budget(args.file)
    except ValueError as problem:
        error(str(problem))
        return 1

    # If the working file has bad rows (for example, edited by hand), warn the user.
    if budget.rejected:
        error(f"{len(budget.rejected)} invalid row(s) or limit(s) were skipped:")
        for message in budget.rejected:
            print(f"      {message}")

    # A dictionary that links each menu option to its function.
    # This replaces a long chain of if / elif (manual 4.3).
    actions = {
        "1": add_transaction,
        "2": list_transactions,
        "3": filter_transactions,
        "4": show_report,
        "5": manage_limits,
        "6": import_transactions,
        "7": undo_last,
    }

    # The menu loop: repeat until the user chooses 0.
    try:
        while True:
            show_menu(budget)
            choice = input("  Choose an option: ").strip()
            if choice == "0":
                print("\n  Goodbye!\n")
                break
            if choice in actions:
                # actions[choice] is a function; (budget) calls it.
                actions[choice](budget)
                pause()
            else:
                error("Unknown option, please choose a number from the menu.")
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C or Ctrl+D: exit cleanly. Nothing is lost, because every
        # change was already saved to the file.
        print("\n\n  Goodbye! (all changes were already saved)\n")
    return 0


# ---------------------------------------------------------------------------
# Practice 2 commands (pandas): load, analyze, filter, export
# ---------------------------------------------------------------------------

def load_valid(path: str) -> pd.DataFrame:
    """Load and validate the file; print the invalid rows and return the valid ones."""
    # BudgetDataError (missing, empty, wrong columns) is not caught here:
    # main catches it once for every command.
    valid, invalid = validate_rows(load_raw(path))

    # Invalid rows are reported, never hidden, and the valid ones are used.
    if len(invalid) > 0:
        print(f"{len(invalid)} rows were invalid and excluded:")
        # zip pairs each row number with its reason.
        for row_number, reason in zip(invalid["row_number"], invalid["reason"]):
            print(f"  row {row_number}: {reason}")

    if len(valid) == 0:
        raise BudgetDataError(f"{path} has no valid transactions to analyze.")
    return valid


def show_money_table(df: pd.DataFrame) -> None:
    """Print a DataFrame as a table, money with 2 decimals, without the index."""
    # float_format: 3720.0 is shown as "3720.00", like in the reports.
    print(df.to_string(index=False, float_format="{:.2f}".format))


def show_ranking(valid: pd.DataFrame) -> None:
    """Print the category ranking and the currencies without expenses."""
    section("Category ranking")
    print("Share of total expenses in the same currency")
    ranking = category_ranking(valid)
    if len(ranking) > 0:
        show_money_table(ranking)
    # "N/A" is only written here, when printing: the numbers stay numbers.
    for currency in currencies_without_expenses(valid):
        print(f"{currency}: no expenses, shares N/A")


def run_analyze(args: argparse.Namespace) -> int:
    """Command analyze: overview, monthly summary and category ranking."""
    valid = load_valid(args.input_file)
    section("Overview per currency")
    show_money_table(overview(valid))
    section("Monthly summary")
    show_money_table(monthly_summary(valid))
    show_ranking(valid)
    return 0


def run_filter(args: argparse.Namespace) -> int:
    """Command filter: the matching transactions, then their overview."""
    valid = load_valid(args.input_file)
    # A wrong month, category or currency raises ValueError: main reports it.
    result = filter_valid(
        valid, year_month=args.month, category=args.category, currency=args.currency
    )

    # No match is not an error: say so and finish normally.
    if len(result) == 0:
        print(
            f"No transactions match month={args.month} "
            f"category={args.category} currency={args.currency}"
        )
        return 0

    section(f"Matching transactions ({len(result)})")
    # row_number is only for error messages, so it is not shown here.
    show_money_table(result.drop(columns="row_number"))
    section("Overview per currency")
    show_money_table(overview(result))
    return 0


def run_export(args: argparse.Namespace) -> int:
    """Command export: write the two CSV reports and print where they went."""
    valid = load_valid(args.input_file)
    # Writing over the input raises ValueError: main reports it.
    monthly_path, ranking_path = export_reports(
        valid, args.input_file, out_dir=args.out_dir
    )
    success(f"Monthly summary written to {monthly_path}")
    success(f"Category ranking written to {ranking_path}")
    return 0


# A dictionary from command name to its handler, like the menu's actions
# dictionary: no if / elif chain (manual 4.3).
COMMANDS = {
    "analyze": run_analyze,
    "filter": run_filter,
    "export": run_export,
    "menu": run_menu,
}


def build_parser() -> argparse.ArgumentParser:
    """The command line: the --file option and the four subcommands (manual 9.3)."""
    parser = argparse.ArgumentParser(description="Personal budget manager")
    # --file is for the menu, for example: uv run budget --file data/test.csv
    parser.add_argument(
        "--file", default=DATA_FILE, help=f"CSV file for the menu (default: {DATA_FILE})"
    )

    # dest="command": the name of the subcommand is saved in args.command.
    # Not required: with no subcommand, args.command is None and the menu runs.
    subparsers = parser.add_subparsers(dest="command")

    # The file argument is called input_file (shown as FILE in the help),
    # so it never mixes with the --file option of the menu.
    analyze = subparsers.add_parser(
        "analyze", help="overview, monthly summary and category ranking"
    )
    analyze.add_argument("input_file", metavar="FILE", help="CSV file to analyze")

    filter_parser = subparsers.add_parser(
        "filter", help="the matching transactions and their overview"
    )
    filter_parser.add_argument("input_file", metavar="FILE", help="CSV file to filter")
    filter_parser.add_argument("--month", help="a month as YYYY-MM, for example 2026-09")
    filter_parser.add_argument("--category", help="a category, for example food")
    filter_parser.add_argument("--currency", help="a currency, for example EUR")

    export = subparsers.add_parser("export", help="write the two CSV reports")
    export.add_argument("input_file", metavar="FILE", help="CSV file to export")
    export.add_argument(
        "--out-dir", default="exports", help="folder for the reports (default: exports)"
    )

    subparsers.add_parser("menu", help="the interactive menu (same as no command)")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Read the command line, run the command and return 0 (ok) or 1 (error)."""
    # argv=None means "read the real command line"; a test can pass a list
    # instead, for example main(["analyze", "data/sample_valid.csv"]).
    args = build_parser().parse_args(argv)

    # No subcommand: the Practice 1 menu, exactly as before.
    if args.command is None:
        return run_menu(args)

    # One place catches the errors of every command: a missing file, an
    # empty file, missing columns, a bad month or exporting over the input
    # print one clear line instead of a Python traceback.
    try:
        return COMMANDS[args.command](args)
    except (BudgetDataError, ValueError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1


# Runs main() only when this file is started directly,
# not when it is imported (for example, by the tests).
if __name__ == "__main__":
    # sys.exit gives main's 0 or 1 to the terminal as the exit code.
    sys.exit(main())