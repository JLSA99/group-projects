"""
test_exporting.py - Tests for budget_manager/exporting.py (pandas version).

Each test checks one behavior of export_reports, following
Think -> Predict -> Test: the expected value is written in the assert
before running the code. Expected values come from tests/EXPECTED.md.

The data comes from load_raw + validate_rows, the same path as the program.
The reports are written into tests/tmp_test_exports/, never into data/,
so a test can never damage the sample files.

The reports are read back as text (dtype=str, keep_default_na=False, like
load_raw): that way the test sees exactly what a person sees in the file,
"913.90" with 2 decimals and "N/A" as text (by default pandas would read
"N/A" as a missing value).

How to run (from the project folder):
    uv run pytest -q

Tools used:
- assert with exact expected values (manual 10.8).
- pathlib: .write_text(), .exists(), .unlink() (manual 7.2, same as test_core.py).
- pathlib: .read_bytes() and .write_bytes() to copy a file and compare it.
- pathlib: .glob("*.tmp") to find leftover temporary files, .rmdir().
- pd.read_csv with dtype=str and keep_default_na=False to read a report.
- pytest.raises to check that an error is raised.
"""

from pathlib import Path

import pandas as pd
import pytest

from budget_manager.exporting import export_reports
from budget_manager.loading import load_raw, validate_rows

VALID_SAMPLE = Path("data/sample_valid.csv")

# Temporary files and folders only for these tests. Their names start with
# tmp_test_, so .gitignore already keeps them out of Git.
EXPORT_DIR = Path("tests/tmp_test_exports")
MONTHLY_REPORT = EXPORT_DIR / "monthly_summary.csv"
RANKING_REPORT = EXPORT_DIR / "category_ranking.csv"
TMP_INPUT_COPY = Path("tests/tmp_test_export_input.csv")
NEW_FOLDER = Path("tests/tmp_test_new_folder")
# Its own top folder, not inside NEW_FOLDER: test_out_folder_is_created
# calls .rmdir() on NEW_FOLDER, which only works on an empty folder.
NESTED_FOLDER = Path("tests/tmp_test_nested/2026/reports")
TMP_NOT_A_FOLDER = Path("tests/tmp_test_not_a_folder.csv")


def delete_if_exists(path: Path) -> None:
    """Delete a temporary file, so a leftover file never makes a test pass."""
    if path.exists():
        path.unlink()


def delete_reports() -> None:
    """Delete the two reports, so every test starts without them."""
    delete_if_exists(MONTHLY_REPORT)
    delete_if_exists(RANKING_REPORT)


def load_valid(path: Path) -> pd.DataFrame:
    """The valid rows of a CSV file, the same way the program gets them."""
    valid, _ = validate_rows(load_raw(path))
    return valid


def read_report(path: Path) -> pd.DataFrame:
    """A report read back as text, exactly as it is written in the file."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def test_monthly_report_content() -> None:
    # From tests/EXPECTED.md, monthly summary.
    delete_reports()
    export_reports(load_valid(VALID_SAMPLE), VALID_SAMPLE, out_dir=EXPORT_DIR)
    monthly = read_report(MONTHLY_REPORT)
    assert monthly.columns.tolist() == [
        "currency", "year_month", "income", "expenses", "balance",
    ]
    assert len(monthly) == 4
    eur_september = monthly.loc[
        (monthly["currency"] == "EUR") & (monthly["year_month"] == "2026-09")
    ].iloc[0]
    # Text with 2 decimals: "913.90", not "913.9".
    assert eur_september["expenses"] == "913.90"
    assert eur_september["balance"] == "886.10"


def test_ranking_report_content() -> None:
    # From tests/EXPECTED.md: 6 EUR categories and one row for USD.
    delete_reports()
    export_reports(load_valid(VALID_SAMPLE), VALID_SAMPLE, out_dir=EXPORT_DIR)
    ranking = read_report(RANKING_REPORT)
    assert ranking.columns.tolist() == [
        "currency", "category", "total_expenses", "share_of_currency_expenses_pct",
    ]
    assert len(ranking) == 7
    first = ranking.iloc[0]
    assert first["currency"] == "EUR"
    assert first["category"] == "home"
    assert first["total_expenses"] == "1300.00"
    assert first["share_of_currency_expenses_pct"] == "68.63"
    # USD has no expenses: one row that says so, with N/A as the share.
    usd = ranking.loc[ranking["currency"] == "USD"].iloc[0]
    assert usd["category"] == "(no expenses)"
    assert usd["share_of_currency_expenses_pct"] == "N/A"


def test_input_file_is_not_changed() -> None:
    # Exporting reads the data, it never writes to the input file.
    delete_reports()
    before = VALID_SAMPLE.read_bytes()
    export_reports(load_valid(VALID_SAMPLE), VALID_SAMPLE, out_dir=EXPORT_DIR)
    assert VALID_SAMPLE.read_bytes() == before


def test_report_never_overwrites_the_input() -> None:
    # A copy of the sample is the input, and the monthly report is asked to
    # go to the SAME file: it must refuse, and the copy must stay the same.
    # A copy is used so a failing test can never damage data/.
    delete_reports()
    delete_if_exists(TMP_INPUT_COPY)
    TMP_INPUT_COPY.write_bytes(VALID_SAMPLE.read_bytes())
    before = TMP_INPUT_COPY.read_bytes()
    with pytest.raises(ValueError):
        export_reports(
            load_valid(TMP_INPUT_COPY),
            TMP_INPUT_COPY,
            out_dir="tests",
            monthly_name="tmp_test_export_input.csv",
        )
    assert TMP_INPUT_COPY.read_bytes() == before


def test_no_temporary_files_are_left() -> None:
    # The atomic write uses .tmp files; none may stay after a good export.
    delete_reports()
    export_reports(load_valid(VALID_SAMPLE), VALID_SAMPLE, out_dir=EXPORT_DIR)
    assert list(EXPORT_DIR.glob("*.tmp")) == []


def test_out_folder_is_created() -> None:
    # The folder does not exist before the export: it is created.
    delete_if_exists(NEW_FOLDER / "monthly_summary.csv")
    delete_if_exists(NEW_FOLDER / "category_ranking.csv")
    if NEW_FOLDER.exists():
        NEW_FOLDER.rmdir()
    monthly_path, ranking_path = export_reports(
        load_valid(VALID_SAMPLE), VALID_SAMPLE, out_dir=NEW_FOLDER
    )
    assert monthly_path.exists()
    assert ranking_path.exists()


def test_nested_out_folder_is_created() -> None:
    # --out-dir reports/2026 has a folder above it that does not exist yet.
    # mkdir without parents=True raised FileNotFoundError as a traceback.
    delete_if_exists(NESTED_FOLDER / "monthly_summary.csv")
    delete_if_exists(NESTED_FOLDER / "category_ranking.csv")
    monthly_path, ranking_path = export_reports(
        load_valid(VALID_SAMPLE), VALID_SAMPLE, out_dir=NESTED_FOLDER
    )
    assert monthly_path.exists()
    assert ranking_path.exists()


def test_out_dir_that_is_a_file_is_reported() -> None:
    # --out-dir pointing at an existing FILE used to raise FileExistsError
    # as a traceback. It must be a ValueError with a readable message, and
    # the file must not be touched.
    delete_if_exists(TMP_NOT_A_FOLDER)
    TMP_NOT_A_FOLDER.write_text("not a folder\n", encoding="utf-8")
    before = TMP_NOT_A_FOLDER.read_bytes()
    with pytest.raises(ValueError) as error:
        export_reports(
            load_valid(VALID_SAMPLE), VALID_SAMPLE, out_dir=TMP_NOT_A_FOLDER
        )
    assert "not a folder" in str(error.value)
    assert TMP_NOT_A_FOLDER.read_bytes() == before
