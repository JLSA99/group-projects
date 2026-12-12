"""Tests for the budget manager.  Run from the project folder with:

    python -m unittest discover -s tests -v

Each test says what we EXPECT first (Think -> Predict -> Test).
Only the standard library is used: nothing to install.
"""

import contextlib
import io
import os
import sys
import tempfile
import unittest

# Tell Python where the code lives (the src folder).
TESTS_FOLDER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(TESTS_FOLDER), "src"))

from budget_manager import cli, services, storage, validation  # noqa: E402


def run_cli(arguments):
    """Run the CLI and return (exit_code, stdout_text, stderr_text)."""
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(arguments)
    return code, out.getvalue(), err.getvalue()


class TestWithTempFolder(unittest.TestCase):
    """Base class: gives every test its own empty folder and data file."""

    def setUp(self):
        self.folder_object = tempfile.TemporaryDirectory()
        self.folder = self.folder_object.name
        self.path = os.path.join(self.folder, "transactions.csv")

    def tearDown(self):
        self.folder_object.cleanup()

    def write_file(self, text):
        with open(self.path, "w", newline="") as file:
            file.write(text)

    def add(self, amount, category="food", kind="expense", date="2026-10-01"):
        return run_cli(["--file", self.path, "add", amount, "--category", category,
                        "--kind", kind, "--date", date])


# ----------------------------------------------------------------------
# The three tests the brief asks for: 1 normal + 2 boundary
# ----------------------------------------------------------------------
class TestDefinitionOfDone(TestWithTempFolder):
    def test_normal_add_then_summary(self):
        # Expect: income 100.00 and expense 18.50 -> balance 81.50.
        self.add("100", category="salary", kind="income")
        code, out, err = self.add("18.50")
        self.assertEqual(code, 0)
        code, out, err = run_cli(["--file", self.path, "summary"])
        self.assertEqual(code, 0)
        self.assertIn("Income:   100.00 EUR", out)
        self.assertIn("Expenses: 18.50 EUR", out)
        self.assertIn("Balance:  81.50 EUR", out)
        self.assertEqual(err, "")

    def test_boundary_amount_zero_is_rejected_and_smallest_is_accepted(self):
        # Expect: 0 rejected (exit 2, nothing saved); 0.01 accepted.
        code, out, err = self.add("0")
        self.assertEqual(code, 2)
        self.assertIn("amount must be > 0", err)
        self.assertFalse(os.path.exists(self.path))
        code, out, err = self.add("0.01")
        self.assertEqual(code, 0)

    def test_boundary_negative_and_text_amounts_are_rejected(self):
        for bad in ["-5", "abc", "nan", "inf", "18.505", ""]:
            code, out, err = self.add(bad)
            self.assertEqual(code, 2, "amount '" + bad + "' should be rejected")
            self.assertIn("amount", err)
        self.assertFalse(os.path.exists(self.path))


# ----------------------------------------------------------------------
# Validation (pure functions, no files)
# ----------------------------------------------------------------------
class TestValidation(unittest.TestCase):
    def test_dates(self):
        self.assertIsNone(validation.check_date("2026-10-01"))
        self.assertIsNone(validation.check_date("2028-02-29"))   # leap year
        self.assertIsNotNone(validation.check_date("2026-02-30"))  # no such day
        self.assertIsNotNone(validation.check_date("2026-9-4"))    # wrong shape
        self.assertIsNotNone(validation.check_date("20261001"))    # wrong shape
        self.assertIsNotNone(validation.check_date("01-10-2026"))  # wrong order

    def test_unknown_category_is_rejected_with_the_allowed_list(self):
        message = validation.check_category("gambling")
        self.assertIn("unknown category 'gambling'", message)
        self.assertIn("food", message)
        self.assertIsNotNone(validation.check_category("Food"))  # case matters

    def test_kind_and_currency(self):
        self.assertIsNone(validation.check_kind("income"))
        self.assertIsNotNone(validation.check_kind("refund"))
        self.assertIsNone(validation.check_currency("EUR"))
        self.assertIsNone(validation.check_currency("USD"))      # Release 2
        self.assertIsNotNone(validation.check_currency("JPY"))
        self.assertIsNotNone(validation.check_currency("eur"))   # case matters

    def test_month_filter(self):
        self.assertIsNone(validation.check_month("2026-10"))
        self.assertIsNotNone(validation.check_month("2026-13"))
        self.assertIsNotNone(validation.check_month("2026-1"))


# ----------------------------------------------------------------------
# Services (pure logic, no files)
# ----------------------------------------------------------------------
class TestServices(unittest.TestCase):
    def test_ids_increase(self):
        transactions = []
        first, errors = services.add_transaction(
            transactions, "2026-10-01", "expense", "food", "5", "EUR")
        second, errors = services.add_transaction(
            transactions, "2026-10-02", "expense", "food", "6", "EUR")
        self.assertEqual(first["id"], "T001")
        self.assertEqual(second["id"], "T002")

    def test_invalid_add_changes_nothing(self):
        transactions = []
        result, errors = services.add_transaction(
            transactions, "2026-10-01", "expense", "gambling", "-1", "EUR")
        self.assertIsNone(result)
        self.assertEqual(len(errors), 2)   # both problems are reported
        self.assertEqual(transactions, [])

    def test_summary_with_no_transactions(self):
        result = services.summarize([])
        self.assertEqual(result["balance"], 0.0)
        self.assertEqual(result["expenses_by_category"], {})

    def test_summary_cents_are_exact(self):
        # 0.1 + 0.2 is 0.30000000000000004 in plain float maths.
        transactions = []
        services.add_transaction(transactions, "2026-10-01", "expense", "food", "0.10", "EUR")
        services.add_transaction(transactions, "2026-10-01", "expense", "food", "0.20", "EUR")
        self.assertEqual(services.summarize(transactions)["expenses"], 0.3)

    def test_filter_by_month_category_kind(self):
        transactions = []
        services.add_transaction(transactions, "2026-10-31", "expense", "food", "5", "EUR")
        services.add_transaction(transactions, "2026-11-01", "expense", "food", "6", "EUR")
        services.add_transaction(transactions, "2026-11-02", "income", "salary", "7", "EUR")
        self.assertEqual(len(services.filter_transactions(transactions, month="2026-11")), 2)
        self.assertEqual(len(services.filter_transactions(transactions, category="food")), 2)
        self.assertEqual(len(services.filter_transactions(transactions, kind="income")), 1)


# ----------------------------------------------------------------------
# Storage and persistence
# ----------------------------------------------------------------------
class TestStorage(TestWithTempFolder):
    def test_missing_file_means_no_transactions(self):
        transactions, errors = storage.load_transactions(self.path)
        self.assertEqual((transactions, errors), ([], []))

    def test_save_then_load_round_trip(self):
        transactions = []
        services.add_transaction(transactions, "2026-10-01", "expense", "food", "18.5", "EUR")
        storage.save_transactions(self.path, transactions)
        loaded, errors = storage.load_transactions(self.path)
        self.assertEqual(errors, [])
        self.assertEqual(loaded, transactions)

    def test_error_messages_name_the_row(self):
        self.write_file(
            "id,date,kind,category,amount,currency\n"
            "T001,2026-10-01,expense,food,5.00,EUR\n"
            "T002,2026-10-02,expense,food,-3.00,EUR\n"
        )
        transactions, errors = storage.load_transactions(self.path)
        self.assertEqual(len(transactions), 1)
        self.assertEqual(errors, ["Row 3: amount must be > 0 (got '-3.00')"])

    def test_duplicate_id_and_short_row(self):
        self.write_file(
            "id,date,kind,category,amount,currency\n"
            "T001,2026-10-01,expense,food,5.00,EUR\n"
            "T001,2026-10-02,expense,food,6.00,EUR\n"
            "T003,2026-10-03,expense\n"
        )
        transactions, errors = storage.load_transactions(self.path)
        self.assertEqual(errors[0], "Row 3: id T001 was already used in row 2")
        self.assertEqual(errors[1], "Row 4: too few columns")

    def test_wrong_header_is_reported(self):
        self.write_file("date,amount\n2026-10-01,5\n")
        transactions, errors = storage.load_transactions(self.path)
        self.assertEqual(transactions, [])
        self.assertIn("header must be exactly", errors[0])

    def test_sample_files(self):
        data_folder = os.path.join(os.path.dirname(TESTS_FOLDER), "data")
        good, errors = storage.load_transactions(
            os.path.join(data_folder, "sample_valid_transactions.csv"))
        self.assertEqual((len(good), errors), (8, []))
        mixed, errors = storage.load_transactions(
            os.path.join(data_folder, "sample_transactions.csv"))
        # Release 2 accepts USD, so row 10 (T009, USD) is now valid.
        self.assertEqual(len(mixed), 4)    # 4 valid rows ...
        self.assertEqual(len(errors), 8)   # ... and 8 problems


class TestBrokenFileIsNeverOverwritten(TestWithTempFolder):
    def test_add_refuses_to_touch_a_file_with_bad_rows(self):
        text = ("id,date,kind,category,amount,currency\n"
                "T001,2026-10-01,expense,food,abc,EUR\n")
        self.write_file(text)
        code, out, err = self.add("5")
        self.assertEqual(code, 1)
        self.assertIn("Row 2: amount must be a number", err)
        with open(self.path) as file:
            self.assertEqual(file.read(), text)   # file is untouched

    def test_validate_reports_every_problem(self):
        self.write_file("id,date,kind,category,amount,currency\n"
                        "T001,2026-13-01,expense,gambling,5,EUR\n")
        code, out, err = run_cli(["--file", self.path, "validate"])
        self.assertEqual(code, 1)
        self.assertIn("Row 2: date", err)
        self.assertIn("Row 2: unknown category", err)


# ----------------------------------------------------------------------
# Undo (stretch challenge)
# ----------------------------------------------------------------------
class TestUndo(TestWithTempFolder):
    def test_undo_changes_the_file_on_disk(self):
        self.add("5.00", date="2026-10-01")
        self.add("6.00", date="2026-10-02")
        code, out, err = run_cli(["--file", self.path, "undo"])
        self.assertEqual(code, 0)
        self.assertIn("Removed T002", out)
        # Read the file straight from disk: only T001 must remain.
        loaded, errors = storage.load_transactions(self.path)
        self.assertEqual([t["id"] for t in loaded], ["T001"])

    def test_undo_survives_a_restart(self):
        # Every CLI call starts from the file, like a program restarted
        # after a crash. Undo twice must remove the last two, in order.
        self.add("5.00")
        self.add("6.00")
        self.add("7.00")
        run_cli(["--file", self.path, "undo"])
        run_cli(["--file", self.path, "undo"])
        loaded, errors = storage.load_transactions(self.path)
        self.assertEqual([t["id"] for t in loaded], ["T001"])

    def test_undo_with_nothing_to_undo(self):
        code, out, err = run_cli(["--file", self.path, "undo"])
        self.assertEqual(code, 1)
        self.assertIn("nothing to undo", err)

    def test_leftover_temp_file_does_not_hurt(self):
        # A crash while saving leaves transactions.csv.tmp behind.
        # The real file must still load, and the next save must work.
        self.add("5.00")
        with open(self.path + ".tmp", "w") as file:
            file.write("half-written garbage")
        loaded, errors = storage.load_transactions(self.path)
        self.assertEqual((len(loaded), errors), (1, []))
        code, out, err = self.add("6.00")
        self.assertEqual(code, 0)


# ----------------------------------------------------------------------
# Backup and lock file
# ----------------------------------------------------------------------
class TestBackupAndLock(TestWithTempFolder):
    def test_backup_is_a_verified_timestamped_copy(self):
        self.add("5.00")
        backups = os.path.join(self.folder, "backups")
        path = storage.make_backup(self.path, backups, "20261124-101500", 5)
        self.assertEqual(os.path.basename(path), "transactions-20261124-101500.csv")
        self.assertGreater(os.path.getsize(path), 0)
        self.assertEqual(storage.read_bytes(path), storage.read_bytes(self.path))

    def test_backup_never_overwrites(self):
        self.add("5.00")
        backups = os.path.join(self.folder, "backups")
        storage.make_backup(self.path, backups, "20261124-101500", 5)
        with self.assertRaises(storage.StorageError):
            storage.make_backup(self.path, backups, "20261124-101500", 5)

    def test_backup_keeps_only_the_newest(self):
        self.add("5.00")
        backups = os.path.join(self.folder, "backups")
        for stamp in ["20261124-100000", "20261124-100001", "20261124-100002"]:
            storage.make_backup(self.path, backups, stamp, 2)
        names = sorted(os.listdir(backups))
        self.assertEqual(names, ["transactions-20261124-100001.csv",
                                 "transactions-20261124-100002.csv"])

    def test_backup_of_missing_file_fails_cleanly(self):
        code, out, err = run_cli(["--file", self.path, "backup"])
        self.assertEqual(code, 1)
        self.assertIn("there is no data file", err)

    def test_backup_command_prints_json(self):
        self.add("5.00")
        code, out, err = run_cli(["--file", self.path, "backup", "--format", "json"])
        self.assertEqual(code, 0)
        self.assertIn('"transactions": 1', out)

    def test_lock_held_blocks_a_second_run(self):
        self.add("5.00")
        lock_path = storage.acquire_lock(self.path)   # pretend another run is active
        try:
            code, out, err = self.add("6.00")
            self.assertEqual(code, 1)
            self.assertIn("lock file", err)
            code, out, err = run_cli(["--file", self.path, "backup"])
            self.assertEqual(code, 1)
        finally:
            storage.release_lock(lock_path)
        code, out, err = self.add("6.00")   # after release it works again
        self.assertEqual(code, 0)

    def test_lock_is_released_after_an_error(self):
        self.add("0")                        # fails validation
        self.assertFalse(os.path.exists(self.path + ".lock"))


# ----------------------------------------------------------------------
# CLI contract: exit codes, stdout vs stderr, JSON
# ----------------------------------------------------------------------
class TestCliContract(TestWithTempFolder):
    def test_unknown_category_on_the_command_line_exits_2(self):
        code, out, err = self.add("5", category="gambling")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("invalid choice", err)

    def test_bad_month_exits_2(self):
        code, out, err = run_cli(["--file", self.path, "list", "--month", "2026-13"])
        self.assertEqual(code, 2)

    def test_no_command_exits_2(self):
        code, out, err = run_cli([])
        self.assertEqual(code, 2)

    def test_list_json_is_valid_json_on_stdout(self):
        import json
        self.add("5.00")
        code, out, err = run_cli(["--file", self.path, "list", "--format", "json"])
        data = json.loads(out)
        self.assertEqual(data[0]["id"], "T001")
        self.assertEqual(data[0]["amount"], 5.0)

    def test_empty_list_message(self):
        code, out, err = run_cli(["--file", self.path, "list"])
        self.assertEqual(code, 0)
        self.assertIn("No transactions found.", out)

    def test_summary_by_month(self):
        self.add("10", date="2026-10-31")
        self.add("20", date="2026-11-01")
        code, out, err = run_cli(["--file", self.path, "summary", "--month", "2026-11"])
        self.assertIn("Expenses: 20.00 EUR", out)

    def test_summary_never_adds_currencies_together(self):
        # Release 2: 10 EUR + 20 USD must NOT give "30.00".
        run_cli(["--file", self.path, "add", "10", "--category", "food"])
        run_cli(["--file", self.path, "add", "20", "--category", "food",
                 "--currency", "USD"])
        code, out, err = run_cli(["--file", self.path, "summary"])
        self.assertEqual(code, 0)
        self.assertIn("Expenses: 10.00 EUR", out)
        self.assertIn("Expenses: 20.00 USD", out)
        self.assertNotIn("30.00", out)


if __name__ == "__main__":
    unittest.main()
