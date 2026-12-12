"""Tests for Release 2 (pandas analysis). Run from the project folder with:

    python -m unittest discover -s tests -v

Every test writes its EXPECTED result explicitly. The expected numbers for
the sample file were calculated by hand (see the comments), not copied
from the program's output.
"""

import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest

import pandas as pd

TESTS_FOLDER = os.path.dirname(os.path.abspath(__file__))
PROJECT_FOLDER = os.path.dirname(TESTS_FOLDER)
sys.path.insert(0, os.path.join(PROJECT_FOLDER, "src"))

from budget_manager import analysis, cli  # noqa: E402

SAMPLE = os.path.join(PROJECT_FOLDER, "data", "sample_p2_transactions.csv")
INVALID_SAMPLE = os.path.join(PROJECT_FOLDER, "data", "sample_p2_invalid.csv")
HEADER = "id,date,kind,category,amount,currency\n"


def run_cli(arguments):
    """Run the CLI and return (exit_code, stdout_text, stderr_text)."""
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(arguments)
    return code, out.getvalue(), err.getvalue()


class TempFolderTest(unittest.TestCase):
    def setUp(self):
        self.folder_object = tempfile.TemporaryDirectory()
        self.folder = self.folder_object.name
        self.path = os.path.join(self.folder, "transactions.csv")

    def tearDown(self):
        self.folder_object.cleanup()

    def write_file(self, text):
        with open(self.path, "w", newline="", encoding="utf-8") as file:
            file.write(text)

    def read_file(self):
        with open(self.path, "r", encoding="utf-8") as file:
            return file.read()


# ----------------------------------------------------------------------
# 1. Normal summary (the 24-row sample file)
# ----------------------------------------------------------------------
class TestNormalSummary(unittest.TestCase):
    def setUp(self):
        self.results = analysis.analyse_file(SAMPLE)

    def test_all_rows_are_valid(self):
        self.assertEqual(len(self.results["valid"]), 24)
        self.assertEqual(len(self.results["invalid"]), 0)

    def test_overview_per_currency(self):
        # EUR income: 3 x 2500 salary + 150 other = 7650.00
        # EUR expenses: housing 3 x 850 = 2550, food 65.40+92.30+110.25+87.75
        #   = 355.70, entertainment 32.50+64+120 = 216.50, utilities
        #   78.90+81.15 = 160.05, transport 45+38.60 = 83.60, health 40
        #   -> 3405.85, balance 7650 - 3405.85 = 4244.15
        # USD: income 300, expenses 42.80+25+60+18.20 = 146.00, balance 154.00
        view = self.results["overview"].set_index("currency")
        self.assertEqual(list(view.index), ["EUR", "USD"])
        self.assertEqual(view.loc["EUR", "transactions"], 19)
        self.assertEqual(view.loc["EUR", "total_income"], 7650.00)
        self.assertEqual(view.loc["EUR", "total_expenses"], 3405.85)
        self.assertEqual(view.loc["EUR", "balance"], 4244.15)
        self.assertEqual(view.loc["USD", "transactions"], 5)
        self.assertEqual(view.loc["USD", "total_expenses"], 146.00)
        self.assertEqual(view.loc["USD", "balance"], 154.00)

    def test_monthly_summary(self):
        # October EUR: expenses 850+65.40+45+32.50+78.90+92.30 = 1164.10
        # December USD: only expenses 60 + 18.20 -> balance -78.20
        monthly = self.results["monthly"]
        self.assertEqual(len(monthly), 5)   # Oct EUR, Nov EUR+USD, Dec EUR+USD
        october = monthly[(monthly["year_month"] == "2026-10")
                          & (monthly["currency"] == "EUR")].iloc[0]
        self.assertEqual(october["income"], 2500.00)
        self.assertEqual(october["expenses"], 1164.10)
        self.assertEqual(october["balance"], 1335.90)
        december_usd = monthly[(monthly["year_month"] == "2026-12")
                               & (monthly["currency"] == "USD")].iloc[0]
        self.assertEqual(december_usd["balance"], -78.20)

    def test_category_ranking_and_percentage(self):
        # Denominator = EUR total expenses 3405.85.
        # housing 2550 / 3405.85 = 74.87 %, food 355.70 / 3405.85 = 10.44 %
        ranking = self.results["ranking"]
        eur = ranking[ranking["currency"] == "EUR"]
        self.assertEqual(list(eur["category"]),
                         ["housing", "food", "entertainment", "utilities",
                          "transport", "health"])
        self.assertEqual(list(eur["rank"]), [1, 2, 3, 4, 5, 6])
        self.assertEqual(eur.iloc[0]["share_of_expenses_pct"], 74.87)
        self.assertEqual(eur.iloc[1]["share_of_expenses_pct"], 10.44)
        self.assertTrue((eur["currency_total_expenses"] == 3405.85).all())
        # The shares of one currency add up to ~100 % (rounding to 2 decimals).
        self.assertAlmostEqual(sum(eur["share_of_expenses_pct"]), 100.0, delta=0.05)

    def test_currencies_are_never_added_together(self):
        # A wrong program would show 3405.85 + 146.00 = 3551.85 somewhere.
        overview = self.results["overview"]
        self.assertNotIn(3551.85, list(overview["total_expenses"]))
        usd = self.results["ranking"][self.results["ranking"]["currency"] == "USD"]
        self.assertTrue((usd["currency_total_expenses"] == 146.00).all())


# ----------------------------------------------------------------------
# 2. Filters
# ----------------------------------------------------------------------
class TestFilter(unittest.TestCase):
    def test_month_and_category_filter(self):
        # November + food: T010 110.25 EUR and T014 42.80 USD.
        results = analysis.analyse_file(SAMPLE, month="2026-11", category="food")
        self.assertEqual(sorted(results["selected"]["id"]), ["T010", "T014"])
        view = results["overview"].set_index("currency")
        self.assertEqual(view.loc["EUR", "total_expenses"], 110.25)
        self.assertEqual(view.loc["USD", "total_expenses"], 42.80)

    def test_month_only_filter(self):
        # December has T019-T024: 6 rows.
        results = analysis.analyse_file(SAMPLE, month="2026-12")
        self.assertEqual(len(results["selected"]), 6)
        self.assertEqual(list(results["monthly"]["year_month"].unique()), ["2026-12"])

    def test_filter_command_requires_a_filter(self):
        code, out, err = run_cli(["--file", SAMPLE, "filter"])
        self.assertEqual(code, 2)
        self.assertIn("--month", err)

    def test_filter_command_prints_the_rows(self):
        code, out, err = run_cli(["--file", SAMPLE, "filter", "--category", "health"])
        self.assertEqual(code, 0)
        self.assertIn("T011", out)
        self.assertNotIn("T010", out)


# ----------------------------------------------------------------------
# 3. Boundary cases
# ----------------------------------------------------------------------
class TestBoundaries(TempFolderTest):
    def test_zero_expenses_gives_na_not_division_by_zero(self):
        # Only salary rows -> total expenses 0 -> share must be "N/A".
        results = analysis.analyse_file(SAMPLE, category="salary")
        ranking = results["ranking"]
        self.assertEqual(len(ranking), 1)
        self.assertEqual(ranking.iloc[0]["currency_total_expenses"], 0.0)
        self.assertEqual(ranking.iloc[0]["share_of_expenses_pct"], "N/A")

    def test_filter_with_no_match_gives_empty_reports(self):
        results = analysis.analyse_file(SAMPLE, month="2025-01")
        self.assertEqual(len(results["selected"]), 0)
        self.assertEqual(len(results["monthly"]), 0)
        self.assertEqual(len(results["ranking"]), 0)

    def test_cents_are_exact(self):
        # 0.10 + 0.20 is 0.30000000000000004 with floats; we sum cents.
        self.write_file(HEADER + "T001,2026-10-01,expense,food,0.10,EUR\n"
                        "T002,2026-10-02,expense,food,0.20,EUR\n")
        results = analysis.analyse_file(self.path)
        self.assertEqual(results["overview"].iloc[0]["total_expenses"], 0.30)

    def test_smallest_amount_and_month_edges(self):
        # 0.01 is valid; 31 Oct and 1 Nov fall in different months.
        self.write_file(HEADER + "T001,2026-10-31,expense,food,0.01,EUR\n"
                        "T002,2026-11-01,expense,food,0.02,EUR\n")
        monthly = analysis.analyse_file(self.path)["monthly"]
        self.assertEqual(list(monthly["year_month"]), ["2026-10", "2026-11"])
        self.assertEqual(list(monthly["expenses"]), [0.01, 0.02])

    def test_missing_file(self):
        code, out, err = run_cli(["--file", self.path, "analyse"])
        self.assertEqual(code, 1)
        self.assertIn("file not found", err)

    def test_completely_empty_file(self):
        self.write_file("")
        code, out, err = run_cli(["--file", self.path, "analyse"])
        self.assertEqual(code, 1)
        self.assertIn("is empty", err)

    def test_header_only_is_an_empty_dataset(self):
        self.write_file(HEADER)
        code, out, err = run_cli(["--file", self.path, "analyse"])
        self.assertEqual(code, 1)
        self.assertIn("empty dataset", err)


# ----------------------------------------------------------------------
# 4. Invalid data
# ----------------------------------------------------------------------
class TestInvalidData(TempFolderTest):
    def test_invalid_sample_reasons(self):
        results = analysis.analyse_file(INVALID_SAMPLE)
        invalid = results["invalid"].set_index("row")
        # 18 rows: 3 valid (T001, T002, T018), 15 invalid.
        self.assertEqual(sorted(results["valid"]["id"]), ["T001", "T002", "T018"])
        self.assertEqual(len(invalid), 15)
        self.assertEqual(invalid.loc[4, "reason"],
                         "duplicate id T003 (rows 4, 5); all copies excluded")
        self.assertEqual(invalid.loc[5, "reason"],
                         "duplicate id T003 (rows 4, 5); all copies excluded")
        self.assertEqual(invalid.loc[6, "reason"],
                         "date '2026-02-30' is not a real calendar day")
        self.assertEqual(invalid.loc[8, "reason"], "amount must be a number (got 'abc')")
        self.assertEqual(invalid.loc[13, "reason"], "missing value for 'amount'")

    def test_valid_rows_still_analysed_and_bad_amount_not_counted(self):
        # Valid: 2500 income, 850 + 5 expenses -> balance 1645.00
        overview = analysis.analyse_file(INVALID_SAMPLE)["overview"]
        self.assertEqual(overview.iloc[0]["total_expenses"], 855.00)
        self.assertEqual(overview.iloc[0]["balance"], 1645.00)

    def test_row_with_several_problems_lists_all(self):
        self.write_file(HEADER + "T001,2026-13-01,expense,gambling,-5,EUR\n")
        results = analysis.analyse_file(self.path)
        reason = results["invalid"].iloc[0]["reason"]
        self.assertIn("date", reason)
        self.assertIn("unknown category", reason)
        self.assertIn("amount must be > 0", reason)

    def test_missing_columns_are_named(self):
        self.write_file("id,date,amount\nT001,2026-10-01,5.00\n")
        with self.assertRaises(analysis.AnalysisError) as context:
            analysis.analyse_file(self.path)
        self.assertIn("missing column(s): kind, category, currency", str(context.exception))

    def test_row_with_too_many_fields_is_refused(self):
        self.write_file(HEADER + "T001,2026-10-01,expense,food,5.00,EUR,extra\n")
        code, out, err = run_cli(["--file", self.path, "analyse"])
        self.assertEqual(code, 1)
        self.assertIn("row(s) 2 have more fields", err)

    def test_nothing_valid_exits_1(self):
        self.write_file(HEADER + "T001,2026-10-01,expense,food,abc,EUR\n")
        code, out, err = run_cli(["--file", self.path, "analyse"])
        self.assertEqual(code, 1)
        self.assertIn("no valid transactions", err)

    def test_original_file_is_not_modified(self):
        shutil.copy(INVALID_SAMPLE, self.path)
        before = self.read_file()
        run_cli(["--file", self.path, "analyse"])
        run_cli(["--file", self.path, "export", "--out", os.path.join(self.folder, "out")])
        self.assertEqual(self.read_file(), before)


# ----------------------------------------------------------------------
# 5. Export and read-back
# ----------------------------------------------------------------------
class TestExport(TempFolderTest):
    def test_export_then_read_back(self):
        out_folder = os.path.join(self.folder, "reports")
        code, out, err = run_cli(["--file", SAMPLE, "export", "--out", out_folder])
        self.assertEqual(code, 0)

        monthly = pd.read_csv(os.path.join(out_folder, "monthly_summary.csv"))
        self.assertEqual(list(monthly.columns),
                         ["year_month", "currency", "transactions", "income",
                          "expenses", "balance"])
        self.assertEqual(len(monthly), 5)
        self.assertEqual(monthly.iloc[0]["expenses"], 1164.10)

        ranking = pd.read_csv(os.path.join(out_folder, "category_ranking.csv"))
        self.assertEqual(list(ranking.columns),
                         ["currency", "rank", "category", "total_expenses",
                          "currency_total_expenses", "share_of_expenses_pct"])
        self.assertEqual(ranking.iloc[0]["category"], "housing")
        self.assertEqual(ranking.iloc[0]["share_of_expenses_pct"], 74.87)

    def test_export_writes_na_as_text(self):
        out_folder = os.path.join(self.folder, "reports")
        run_cli(["--file", SAMPLE, "export", "--category", "salary", "--out", out_folder])
        ranking = pd.read_csv(os.path.join(out_folder, "category_ranking.csv"),
                              keep_default_na=False)
        self.assertEqual(ranking.iloc[0]["share_of_expenses_pct"], "N/A")

    def test_export_refuses_to_overwrite_the_original_file(self):
        # The data file is called like a report and lives in the --out folder.
        source = os.path.join(self.folder, "monthly_summary.csv")
        shutil.copy(SAMPLE, source)
        with open(source, encoding="utf-8") as file:
            before = file.read()
        code, out, err = run_cli(["--file", source, "export", "--out", self.folder])
        self.assertEqual(code, 2)
        self.assertIn("refusing to export", err)
        with open(source, encoding="utf-8") as file:
            self.assertEqual(file.read(), before)


if __name__ == "__main__":
    unittest.main()
