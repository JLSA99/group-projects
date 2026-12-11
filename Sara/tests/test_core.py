"""
test_core.py - Tests for the budget manager, written with assert.

Each test function checks one behavior, following Think -> Predict -> Test:
the expected value is written in the assert BEFORE running the code.
assert is silent when the condition is True and stops with AssertionError
when it is False (manual 3.3).

The tests never use input() or print() from the program: they call the
functions and classes directly. This is only possible because the CLI is
separated from the logic (brief: "functions that prompt the user, calculate
balances, and write files simultaneously cannot be tested independently").

How to run (from the project folder):
    uv run python tests/test_core.py

What is inside (brief: normal case + boundary cases + malformed input +
persistence round-trips):
1. Normal case: a valid transaction is accepted and cleaned.
2. Boundary cases: amount, date, category and subcategory limits.
3. Malformed input: loading the sample file gives the expected rejected rows.
4. Persistence: save and load give back the same transactions (round trip).
5. Report: totals match numbers calculated by hand.
6. Undo (stretch challenge): saved to the file and survives a restart.
7. Import: a missing file gives a clear error, the sample file never changes.
8. Monthly report: totals for one month only.
9. Monthly limits: under, exactly at, and over the limit; saved to CSV;
   invalid limits rejected.

Tools used:
- assert with exact expected values (manual 3.3).
- lambda to delay a call until error_message() runs it (manual 6.3).
- try / except / return to capture an error message (manual 3.2).
- pathlib: .read_text(), .write_text() (manual 7.2).
- A list of functions run in a for loop (functions are values, manual 4.3).
"""

from pathlib import Path

from budget_manager.models import Transaction
from budget_manager.services import Budget
from budget_manager.storage import load_transactions, save_limits, save_transactions
from budget_manager.validation import (
    validate_amount,
    validate_any_category,
    validate_category,
    validate_date,
    validate_limit_category,
    validate_month,
    validate_subcategory,
)

SAMPLE_FILE = Path("data/sample_transactions.csv")

# A temporary file only for the tests. It is emptied before and after each
# test, so tests never touch the real data/transactions.csv.
TEST_FILE = Path("tests/tmp_test_transactions.csv")
TEST_LIMITS = Path("tests/tmp_test_limits.csv")
# The quarantine file for test 10: original file name + ".rejected.csv".
TEST_REJECTED = Path("tests/tmp_test_transactions.rejected.csv")

# A file that is never created, to check what happens the first time.
MISSING_FILE = Path("tests/this_file_is_never_created.csv")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def error_message(action) -> str:
    """Run action (a lambda) and return its ValueError message, failing if it succeeds.

    (action has no type hint: describing "a function" as a type needs a tool
    we did not see in class.)
    """
    try:
        action()
    except ValueError as error:
        return str(error)
    raise AssertionError("action did not raise ValueError")


def clean_test_file() -> None:
    """Empty the temporary test files, so every test starts from zero."""
    # Saving an empty list / dictionary rewrites each file from zero ("w" mode),
    # so nothing from a previous test is left inside.
    save_transactions(TEST_FILE, [])
    save_limits(TEST_LIMITS, {})
    # Delete the quarantine file, so a leftover file never makes a test pass.
    if TEST_REJECTED.exists():
        TEST_REJECTED.unlink()


def new_budget() -> Budget:
    """A fresh budget that only uses the temporary test files."""
    clean_test_file()
    return Budget(TEST_FILE, TEST_LIMITS)


# ---------------------------------------------------------------------------
# 1. Normal case
# ---------------------------------------------------------------------------

def test_valid_transaction_is_cleaned() -> None:
    # Messy input: lowercase id, spaces, capitals, lowercase currency.
    t = Transaction("t001", " 2026-09-04 ", "Expense", " Food ", "Supermarket", "18.50", "eur")

    # Expected: every value comes out clean.
    assert t.id == "T001"
    assert t.date == "2026-09-04"
    assert t.kind == "expense"
    assert t.category == "food"
    assert t.subcategory == "supermarket"
    assert t.amount == 18.5
    assert t.currency == "EUR"

    # The property gives the amount with a sign.
    assert t.signed_amount == -18.5


# ---------------------------------------------------------------------------
# 2. Boundary cases
# ---------------------------------------------------------------------------

def test_amount_boundaries() -> None:
    # Just inside the limits: accepted.
    assert validate_amount("0.01") == 0.01
    assert validate_amount("1000000") == 1000000

    # Just outside the limits: rejected with the exact message.
    assert error_message(lambda: validate_amount("0")) == "amount must be > 0, got 0"
    assert error_message(lambda: validate_amount("-5")) == "amount must be > 0, got -5"
    assert error_message(lambda: validate_amount("1000000.01")) == (
        "amount must be at most 1000000, got 1000000.01"
    )
    assert error_message(lambda: validate_amount("18.555")) == (
        "amount can have at most 2 decimals, got 18.555"
    )

    # Values that float() accepts but are not real amounts.
    # These boundaries changed the design: "nan" passed the first version,
    # and float() also accepts "1e3", "1_000" and digits of other alphabets.
    for text in ["nan", "inf", "1e3", "1_000", "+5", "١٢"]:
        assert error_message(lambda: validate_amount(text)) == (
            f"amount must be a number like 18.50, got '{text}'"
        )

    # A Spanish decimal comma: rejected with a message that says what to type,
    # never changed into a dot ("1,500" could mean 1.5 or 1500).
    assert error_message(lambda: validate_amount("18,50")) == (
        "amount must use a dot for decimals and no commas, like 18.50, got '18,50'"
    )

    # Not a number and empty.
    assert error_message(lambda: validate_amount("abc")) == "amount must be a number like 18.50, got 'abc'"
    assert error_message(lambda: validate_amount("   ")) == "amount is required"


def test_date_boundaries() -> None:
    # 2024 is a leap year, so 29 February exists.
    assert validate_date("2024-02-29") == "2024-02-29"

    # 2025 is not a leap year, so 29 February does not exist.
    assert error_message(lambda: validate_date("2025-02-29")) == "date '2025-02-29' does not exist"
    assert error_message(lambda: validate_date("2026-13-40")) == "date '2026-13-40' does not exist"

    # Wrong format.
    assert error_message(lambda: validate_date("04/09/2026")) == (
        "date must be YYYY-MM-DD, got '04/09/2026'"
    )


def test_category_and_subcategory_rules() -> None:
    # Unknown category: rejected, not mapped to "other".
    assert "category 'gym' is not valid for expense" in error_message(
        lambda: validate_category("expense", "gym")
    )
    # A real category, but for the wrong kind.
    assert "category 'food' is not valid for income" in error_message(
        lambda: validate_category("income", "food")
    )
    # A real subcategory, but of another category.
    assert "subcategory 'cinema' is not valid for food" in error_message(
        lambda: validate_subcategory("expense", "food", "cinema")
    )
    # The filter accepts any existing category, and still rejects typos.
    assert validate_any_category(" Salary ") == "salary"
    assert "category 'fod' does not exist" in error_message(
        lambda: validate_any_category("fod")
    )


# ---------------------------------------------------------------------------
# 3. Malformed input: loading the sample file
# ---------------------------------------------------------------------------

def test_load_sample_file() -> None:
    accepted, rejected, _ = load_transactions(SAMPLE_FILE)

    # The sample has 18 rows: 7 valid (6 EUR, 1 USD) and 11 invalid on purpose.
    assert len(accepted) == 7
    assert len(rejected) == 11

    # Each rejected message has the row number and the reason.
    assert rejected[0] == "Row 6: amount must be > 0, got -5"
    assert "Row 14: currency must be one of EUR, GBP, USD, got 'JPY'" in rejected
    assert "Row 15: id T003 is repeated" in rejected
    assert "Row 16: subcategory is required" in rejected

    # Row 5 had " Food " and "eur": accepted and cleaned.
    assert accepted[3].category == "food"
    assert accepted[3].currency == "EUR"


def test_missing_working_file_starts_empty() -> None:
    assert not MISSING_FILE.exists()
    accepted, rejected, _ = load_transactions(MISSING_FILE)
    assert accepted == []
    assert rejected == []


# ---------------------------------------------------------------------------
# 4. Persistence: save and load again (round trip)
# ---------------------------------------------------------------------------

def test_save_and_load_round_trip() -> None:
    clean_test_file()
    original, _, _ = load_transactions(SAMPLE_FILE)

    save_transactions(TEST_FILE, original)
    loaded, rejected, _ = load_transactions(TEST_FILE)

    # Same transactions, same values, nothing rejected.
    assert rejected == []
    assert [t.to_dict() for t in loaded] == [t.to_dict() for t in original]
    clean_test_file()


# ---------------------------------------------------------------------------
# 5. Report
# ---------------------------------------------------------------------------

def test_report_totals() -> None:
    clean_test_file()
    budget = Budget(TEST_FILE, TEST_LIMITS)
    budget.import_file(SAMPLE_FILE)
    budget.add("2026-09-20", "expense", "food", "delivery", "5", "USD")

    # Calculated by hand from the 6 valid EUR sample rows:
    # income   = 1500 + 25 = 1525
    # expenses = 650 + 18.50 + 24.90 + 35 = 728.40
    # balance  = 1525 - 728.40 = 796.60
    assert budget.summary("EUR") == {
        "currency": "EUR", "income": 1525.0, "expenses": 728.4, "balance": 796.6,
    }
    # The USD expenses (45.99 from the sample + 5 added) are reported apart,
    # never added to the euros: 45.99 + 5 = 50.99
    assert budget.summary("USD")["expenses"] == 50.99
    assert budget.currencies() == ["EUR", "USD"]

    # Biggest category first.
    assert budget.totals_by_category("EUR") == {"home": 650.0, "food": 43.4, "leisure": 35.0}
    # Share of the 728.40 of expenses: 650 / 728.40 * 100 = 89.2%, and so on.
    assert budget.category_shares("EUR") == {"home": 89.2, "food": 6.0, "leisure": 4.8}

    # Filters.
    assert [t.id for t in budget.filter(kind="income")] == ["T001", "T005"]
    assert len(budget.filter(category="food")) == 3
    clean_test_file()


# ---------------------------------------------------------------------------
# 6. Undo (stretch challenge)
# ---------------------------------------------------------------------------

def test_undo_is_saved_and_survives_restart() -> None:
    clean_test_file()
    budget = Budget(TEST_FILE, TEST_LIMITS)
    budget.add("2026-09-10", "expense", "food", "supermarket", "20", "EUR")
    # The second one has an EARLIER date, but it is the last one ADDED.
    budget.add("2026-09-01", "expense", "home", "rent", "650", "EUR")

    # Simulate closing and opening the program: a new Budget reads the file.
    # (Brief: "what happens if the user undoes after a crash and reload?")
    restarted = Budget(TEST_FILE, TEST_LIMITS)
    last = restarted.last_transaction
    assert last is not None
    assert last.id == "T002"
    removed = restarted.undo()

    # Undo removes the last added (T002), not the latest date.
    assert removed is not None
    assert removed.id == "T002"

    # Open again: the file must show the undo too.
    after = Budget(TEST_FILE, TEST_LIMITS)
    assert [t.id for t in after.transactions] == ["T001"]

    # The next id is T002 again, so there are no gaps or repeats.
    assert after.next_id() == "T002"
    clean_test_file()


def test_undo_on_empty_budget() -> None:
    clean_test_file()
    budget = Budget(TEST_FILE, TEST_LIMITS)
    # Nothing to undo: returns None instead of crashing.
    assert budget.last_transaction is None
    assert budget.undo() is None


def test_failed_add_changes_nothing() -> None:
    clean_test_file()
    budget = Budget(TEST_FILE, TEST_LIMITS)
    message = error_message(
        lambda: budget.add("2026-09-10", "expense", "food", "supermarket", "-1", "EUR")
    )
    assert message == "amount must be > 0, got -1"
    # Nothing was added, in memory or in the file.
    assert budget.transactions == []
    assert load_transactions(TEST_FILE) == ([], [], [])


def test_transactions_cannot_be_changed_from_outside() -> None:
    clean_test_file()
    budget = Budget(TEST_FILE, TEST_LIMITS)
    budget.add("2026-09-10", "expense", "food", "supermarket", "20", "EUR")

    # The property returns a copy: changing it does not change the budget.
    copy = budget.transactions
    copy.clear()
    assert len(budget.transactions) == 1
    clean_test_file()


# ---------------------------------------------------------------------------
# 7. Import
# ---------------------------------------------------------------------------

def test_import_missing_file() -> None:
    clean_test_file()
    budget = Budget(TEST_FILE, TEST_LIMITS)
    assert error_message(lambda: budget.import_file("nope.csv")) == "file 'nope.csv' was not found"
    # A folder is not a file: clear message instead of IsADirectoryError.
    assert error_message(lambda: budget.import_file("data")) == "file 'data' was not found"


def test_importing_twice_does_not_count_twice() -> None:
    budget = new_budget()
    budget.import_file(SAMPLE_FILE)
    added, rejected = budget.import_file(SAMPLE_FILE)

    # Second import: nothing new, and the 7 repeated rows are reported
    # (plus the same 11 invalid rows as the first time).
    assert added == []
    assert len(rejected) == 11 + 7
    assert "id T001 (2026-09-01, salary, 1500.00 EUR): already in your budget, not imported again" in rejected
    # The totals did not double: still the numbers calculated by hand.
    assert budget.summary("EUR")["expenses"] == 728.4
    clean_test_file()


def test_semicolon_file_gives_one_clear_error() -> None:
    clean_test_file()
    # A CSV exported from Spanish Excel uses ";" instead of ",".
    TEST_FILE.write_text(
        "id;date;kind;category;subcategory;amount;currency\n"
        "T001;2026-09-01;income;salary;payroll;1500.00;EUR\n",
        encoding="utf-8",
    )
    message = error_message(lambda: load_transactions(TEST_FILE))
    assert message.startswith(f"file '{TEST_FILE}' has no column(s) id, date")
    clean_test_file()


def test_ids_stop_at_T999() -> None:
    clean_test_file()
    # Boundary: T999 is the last id. Instead of adding 998 transactions, we
    # save a file whose only transaction is T998 and open it.
    # The next one gets T999 (accepted), and one more must fail.
    save_transactions(
        TEST_FILE, [Transaction("T998", "2026-09-01", "expense", "food", "general", "1", "EUR")]
    )
    budget = Budget(TEST_FILE, TEST_LIMITS)
    assert budget.add("2026-09-01", "expense", "food", "general", "1", "EUR").id == "T999"

    assert error_message(
        lambda: budget.add("2026-09-01", "expense", "food", "general", "1", "EUR")
    ) == "the file is full: ids only go up to T999"
    # An import that does not fit adds nothing (not half of the file).
    assert "not enough space for 7" in error_message(lambda: budget.import_file(SAMPLE_FILE))
    assert len(budget.transactions) == 2
    clean_test_file()


def test_import_never_changes_sample_file() -> None:
    clean_test_file()
    before = SAMPLE_FILE.read_text(encoding="utf-8")

    budget = Budget(TEST_FILE, TEST_LIMITS)
    budget.import_file(SAMPLE_FILE)
    budget.undo()

    after = SAMPLE_FILE.read_text(encoding="utf-8")
    assert before == after
    clean_test_file()


# ---------------------------------------------------------------------------
# 8. Monthly report
# ---------------------------------------------------------------------------

def test_month_rules() -> None:
    assert validate_month(" 2026-09 ") == "2026-09"
    assert error_message(lambda: validate_month("2026-13")) == "month '2026-13' does not exist"
    assert error_message(lambda: validate_month("2026-00")) == "month '2026-00' does not exist"
    assert error_message(lambda: validate_month("09/2026")) == "month must be YYYY-MM, got '09/2026'"
    # Full-width digits look like numbers but would never match a date.
    assert error_message(lambda: validate_month("２０２６-０９")) == (
        "month must be YYYY-MM, got '２０２６-０９'"
    )


def test_monthly_report() -> None:
    budget = new_budget()
    budget.import_file(SAMPLE_FILE)
    budget.add("2026-10-02", "expense", "food", "supermarket", "60", "EUR")

    assert budget.months() == ["2026-09", "2026-10"]

    # September only: the October expense is NOT counted.
    assert budget.summary("EUR", "2026-09")["expenses"] == 728.4
    # October only: just the new expense.
    assert budget.summary("EUR", "2026-10") == {
        "currency": "EUR", "income": 0, "expenses": 60.0, "balance": -60.0,
    }
    # All time (month=None): both months together. 728.40 + 60 = 788.40
    assert budget.summary("EUR")["expenses"] == 788.4

    assert budget.totals_by_category("EUR", "2026-10") == {"food": 60.0}
    assert [t.id for t in budget.filter(month="2026-10")] == ["T008"]
    clean_test_file()


# ---------------------------------------------------------------------------
# 9. Monthly limits
# ---------------------------------------------------------------------------

def test_limit_status_under_at_and_over() -> None:
    budget = new_budget()
    budget.import_file(SAMPLE_FILE)
    # September spending: food 43.40, home 650.00, leisure 35.00
    budget.set_limit("food", "40")      # over
    budget.set_limit("home", "650")     # exactly at the limit
    budget.set_limit("leisure", "100")  # under
    budget.set_limit("health", "50")    # a limit with no spending

    # A list of dicts turned into a dict by category, to check each one.
    status = {row["category"]: row for row in budget.limit_status("2026-09")}

    assert status["food"]["over"] is True
    assert status["food"]["remaining"] == -3.4

    # Boundary: exactly at the limit is NOT over.
    assert status["home"]["over"] is False
    assert status["home"]["remaining"] == 0
    assert status["home"]["percent"] == 100

    assert status["leisure"]["remaining"] == 65.0
    assert status["health"]["spent"] == 0

    # Sorted by how much of the limit is used: the problem comes first.
    assert budget.limit_status("2026-09")[0]["category"] == "food"
    clean_test_file()


def test_limits_are_saved_and_validated() -> None:
    budget = new_budget()
    budget.set_limit(" Food ", "300")

    # Saved to the CSV file and loaded again after a restart.
    restarted = Budget(TEST_FILE, TEST_LIMITS)
    assert restarted.limits == {"food": 300.0}

    # Same rules as transactions: expense categories only, valid amounts.
    assert "not valid for expense" in error_message(lambda: budget.set_limit("salary", "100"))
    assert error_message(lambda: budget.set_limit("food", "0")) == "amount must be > 0, got 0"
    assert "not valid for expense" in error_message(lambda: validate_limit_category("gym"))

    # Removing a limit.
    assert restarted.remove_limit("food") is True
    assert restarted.remove_limit("food") is False
    assert Budget(TEST_FILE, TEST_LIMITS).limits == {}
    clean_test_file()


def test_invalid_limits_file_is_reported() -> None:
    clean_test_file()
    # A file edited by hand: one good limit, three bad ones.
    TEST_LIMITS.write_text(
        "category,limit\nfood,300\ngym,50\nhome,-10\nfood,200\n", encoding="utf-8"
    )
    budget = Budget(TEST_FILE, TEST_LIMITS)

    # The good limit loads; each bad row is reported with its row number.
    assert budget.limits == {"food": 300.0}
    assert len(budget.rejected) == 3
    assert budget.rejected[1] == f"{TEST_LIMITS}: Row 4: amount must be > 0, got -10"
    assert budget.rejected[2] == f"{TEST_LIMITS}: Row 5: category food is repeated"

    # A file with the wrong first line does not crash the program.
    TEST_LIMITS.write_text("categoria;limite\nfood;300\n", encoding="utf-8")
    budget = Budget(TEST_FILE, TEST_LIMITS)
    assert budget.limits == {}
    assert budget.rejected == [f"{TEST_LIMITS}: the first line must be: category,limit"]
    clean_test_file()

# ---------------------------------------------------------------------------
# 10.keep rejected rows: Rejected rows are never deleted: before the main file is rewritten,
# they are saved with their reason in a separate file called transactions.rejected.csv
# ---------------------------------------------------------------------------
def test_invalid_rows_are_kept_after_save() -> None:
    clean_test_file()

    # my test file: 2 good rows and 1 bad row (the -5 is not allowed)
    text = "id,date,kind,category,subcategory,amount,currency\n"
    text = text + "T001,2026-09-01,income,salary,payroll,1500.00,EUR\n"
    text = text + "T002,2026-09-02,expense,food,supermarket,18.50,EUR\n"
    text = text + "T003,2026-09-03,expense,food,supermarket,-5,EUR\n"
    TEST_FILE.write_text(text, encoding="utf-8")

    # open the budget and add one transaction (this saves the file)
    budget = Budget(TEST_FILE, TEST_LIMITS)
    budget.add("2026-09-10", "expense", "food", "supermarket", "20", "EUR")

    # the main file should have 3 good rows now
    result = load_transactions(TEST_FILE)
    accepted = result[0]
    assert len(accepted) == 3

    # the rejected file should exist
    assert TEST_REJECTED.exists()

    # it should have the header + 1 rejected row = 2 lines
    lines = TEST_REJECTED.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2

    # the rejected row is T003, and it says why it was rejected
    # (the message is "amount must be > 0, got -5")
    assert "T003" in lines[1]
    assert "amount" in lines[1]
    clean_test_file()


def test_quarantine_keeps_older_rows() -> None:
    clean_test_file()

    # my test file: 1 good row and 1 bad row (the -5 is not allowed)
    text = "id,date,kind,category,subcategory,amount,currency\n"
    text = text + "T001,2026-09-01,income,salary,payroll,1500.00,EUR\n"
    text = text + "T003,2026-09-03,expense,food,supermarket,-5,EUR\n"
    TEST_FILE.write_text(text, encoding="utf-8")

    # open the budget and add one transaction (this saves both files)
    budget = Budget(TEST_FILE, TEST_LIMITS)
    budget.add("2026-09-10", "expense", "food", "supermarket", "20", "EUR")

    # add a new bad row (the -7 is not allowed) at the end of the main file,
    # like a user editing the file by hand ("a" mode adds to the end)
    with open(TEST_FILE, "a", newline="", encoding="utf-8") as file:
        file.write("T010,2026-09-12,expense,food,supermarket,-7,EUR\n")

    # open the budget again and add one more transaction
    budget = Budget(TEST_FILE, TEST_LIMITS)
    budget.add("2026-09-15", "expense", "food", "supermarket", "30", "EUR")

    # the quarantine file should keep the old bad row AND the new one:
    # header + T003 + T010 = 3 lines
    lines = TEST_REJECTED.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    assert "T003" in lines[1]
    assert "T010" in lines[2]

    # saving again must not write the same rows twice: still 3 lines
    budget.save()
    lines = TEST_REJECTED.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    clean_test_file()


# ---------------------------------------------------------------------------
# 11. Safe saving: a save that fails halfway never damages the original file
# ---------------------------------------------------------------------------

def test_failed_save_keeps_the_original_file() -> None:
    clean_test_file()

    # The file before the save: a header and 1 valid row.
    before = "id,date,kind,category,subcategory,amount,currency\n"
    before = before + "T001,2026-09-01,income,salary,payroll,1500.00,EUR\n"
    TEST_FILE.write_text(before, encoding="utf-8")

    # A fake transaction that breaks when it is written.
    class BrokenTransaction:
        def to_dict(self) -> dict[str, str]:
            raise ValueError("broken on purpose")

    # The first transaction is written, then the second one breaks.
    # (T002 is different from the row in the file, so a half-written file
    # can never look the same as the original by accident.)
    good = Transaction("T002", "2026-09-02", "expense", "food", "supermarket", "18.50", "EUR")
    try:
        save_transactions(TEST_FILE, [good, BrokenTransaction()])
    except ValueError:
        pass

    # The original file is exactly the same, and no temporary file is left.
    assert TEST_FILE.read_text(encoding="utf-8") == before
    assert list(Path("tests").glob("*.tmp")) == []
    clean_test_file()


def test_failed_limits_save_keeps_the_original_file() -> None:
    clean_test_file()

    # The limits file before the save.
    before = "category,limit\nfood,300.00\n"
    TEST_LIMITS.write_text(before, encoding="utf-8")

    # "not a number" is not a number, so f"{amount:.2f}" raises ValueError.
    try:
        save_limits(TEST_LIMITS, {"food": "not a number"})
    except ValueError:
        pass

    # The original file is exactly the same, and no temporary file is left.
    assert TEST_LIMITS.read_text(encoding="utf-8") == before
    assert list(Path("tests").glob("*.tmp")) == []
    clean_test_file()


def test_failed_write_leaves_no_temporary_file() -> None:
    # This test calls a private helper (the name starts with "_") on purpose:
    # only a failure INSIDE the write, after the temporary file was opened,
    # reaches the code that deletes the temporary file.
    from budget_manager.storage import _atomic_write_csv

    clean_test_file()

    # The file before the write.
    before = "id\nT999\n"
    TEST_FILE.write_text(before, encoding="utf-8")

    # DictWriter writes T001, then raises ValueError on the second row,
    # because "extra" is not one of the columns. At that moment the
    # temporary file already exists.
    failed = False
    try:
        _atomic_write_csv(TEST_FILE, ["id"], [{"id": "T001"}, {"id": "T002", "extra": "x"}])  # type: ignore
    except ValueError:
        failed = True

    # The write really failed, the original file is the same,
    # and the temporary file was deleted.
    assert failed
    assert TEST_FILE.read_text(encoding="utf-8") == before
    assert list(Path("tests").glob("*.tmp")) == []
    clean_test_file()


# ---------------------------------------------------------------------------
# Run all tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # A list of functions: functions are values, so they can be stored in a
    # list and called later in a loop (manual 4.3).
    tests = [
        test_valid_transaction_is_cleaned,
        test_amount_boundaries,
        test_date_boundaries,
        test_category_and_subcategory_rules,
        test_load_sample_file,
        test_missing_working_file_starts_empty,
        test_save_and_load_round_trip,
        test_report_totals,
        test_undo_is_saved_and_survives_restart,
        test_undo_on_empty_budget,
        test_failed_add_changes_nothing,
        test_transactions_cannot_be_changed_from_outside,
        test_import_missing_file,
        test_importing_twice_does_not_count_twice,
        test_semicolon_file_gives_one_clear_error,
        test_ids_stop_at_T999,
        test_import_never_changes_sample_file,
        test_month_rules,
        test_monthly_report,
        test_limit_status_under_at_and_over,
        test_limits_are_saved_and_validated,
        test_invalid_limits_file_is_reported,
        test_invalid_rows_are_kept_after_save,
        test_quarantine_keeps_older_rows,
        test_failed_save_keeps_the_original_file,
        test_failed_limits_save_keeps_the_original_file,
        test_failed_write_leaves_no_temporary_file,
    ]
    print()
    for test in tests:
        test()
        # test.__name__ is the name of the function, e.g. "test_date_boundaries".
        print(f"  ✔ {test.__name__}")
    print(f"\n  All {len(tests)} tests passed.\n")
