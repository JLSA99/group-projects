# test_budget.py
import sys
import unittest
from pathlib import Path

# Make "src" importable.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from budget_manager.analysis import (
    load_and_validate_csv,
    overview,
    filter_transactions,
)
from budget_manager.cli import export_reports, main as cli_main
from budget_manager.validation import validate_transaction


class BudgetTests(unittest.TestCase):

    def setUp(self):
        # Load the valid sample once for the tests that need it.
        self.valid, self.invalid, self.dups = load_and_validate_csv(
            ROOT / "data" / "sample_transactions.csv"
        )

    # 1. Normal summary
    def test_overview_normal(self):
        result = overview(self.valid)
        self.assertEqual(result["transactions"], 20)
        eur = result["by_currency"]["EUR"]
        self.assertAlmostEqual(eur["income"], 5250.0)
        self.assertAlmostEqual(eur["expenses"], 2019.6)
        self.assertAlmostEqual(eur["balance"], 3230.4)

    # 2. Filter
    def test_filter_by_year_month(self):
        filtered = filter_transactions(self.valid, year_month="2026-09")
        self.assertEqual(len(filtered), 11)
        self.assertTrue(all(filtered["date"].str.startswith("2026-09")))

    # 3. Boundary case (empty after filter)
    def test_filter_no_matches(self):
        filtered = filter_transactions(self.valid, year_month="2025-01")
        self.assertEqual(len(filtered), 0)

    # 4. Invalid data
    def test_invalid_sample_is_detected(self):
        valid, invalid, dups = load_and_validate_csv(
            ROOT / "data" / "sample_invalid.csv"
        )
        reasons = list(invalid["reason"].astype(str))
        # Invalid date 2026-13-05 is kept on the invalid row with a date reason.
        self.assertIn("2026-13-05", set(invalid["date"].astype(str)))
        self.assertTrue(any("date must be a real date" in text for text in reasons))
        # Invalid amount -10.00
        self.assertTrue(any("-10" in str(value) for value in invalid["amount"]))
        self.assertTrue(any("amount must be > 0" in text for text in reasons))
        # Later T100 is rejected; the first T100 is kept.
        self.assertTrue(
            any("Duplicate ID 'T100' (first occurrence kept)" in text for text in reasons)
        )
        self.assertEqual(len(valid), 1)
        self.assertEqual(valid.iloc[0]["id"], "T100")
        self.assertTrue(any("Duplicate ID 'T100'" in msg for msg in dups))

    # 5. Export / read-back
    def test_export_read_back(self):
        import tempfile
        import pandas as pd

        source = ROOT / "data" / "sample_transactions.csv"
        original = source.read_bytes()

        with tempfile.TemporaryDirectory() as tmp:
            paths = export_reports(self.valid, source, tmp)
            monthly_path, ranking_path = paths
            self.assertEqual(monthly_path.name, "monthly_summary.csv")
            self.assertEqual(ranking_path.name, "category_ranking.csv")

            monthly_back = pd.read_csv(monthly_path)
            self.assertEqual(
                list(monthly_back.columns),
                ["currency", "year_month", "income", "expenses", "balance"],
            )
            september = monthly_back[monthly_back["year_month"] == "2026-09"].iloc[0]
            self.assertAlmostEqual(september["balance"], 1606.05)

            ranking_back = pd.read_csv(ranking_path)
            self.assertEqual(
                list(ranking_back.columns),
                ["currency", "category", "total", "percentage"],
            )

        self.assertEqual(source.read_bytes(), original)

    def test_cli_analyse_and_missing_file(self):
        import io
        from contextlib import redirect_stdout

        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli_main([str(ROOT / "data" / "sample_transactions.csv"), "analyse"])
        output = buffer.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("79.22", output)
        self.assertIn("1606.05", output)

        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli_main([str(ROOT / "data" / "nope.csv"), "analyse"])
        self.assertEqual(code, 1)
        self.assertIn("File not found", buffer.getvalue())

    # Keep the original boundary test for amounts
    def test_negative_and_zero_amount_rejected(self):
        for bad_amount in ["-5", "0"]:
            raw = {"id": "T001", "date": "2026-09-04", "kind": "expense",
                   "category": "food", "amount": bad_amount, "currency": "EUR"}
            with self.assertRaises(ValueError) as problem:
                validate_transaction(raw)
            self.assertIn("amount must be > 0", str(problem.exception))


if __name__ == "__main__":
    unittest.main()