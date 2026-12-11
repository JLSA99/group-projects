"""Release 2 tests (pandas analysis). Run with: uv run pytest -v"""

from pathlib import Path

import pandas as pd
import pytest

from budget_manager import analysis

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def valid():
    good, bad = analysis.check_rows(analysis.load_raw(DATA / "release2_valid.csv"))
    assert bad.empty
    return good


def write(tmp_path, text):
    path = tmp_path / "t.csv"
    path.write_text(text, encoding="utf-8")
    return path


# 1. Normal summary: totals per currency, worked out by hand from the sample file.
def test_overview_normal_case(valid):
    table = analysis.overview(valid).set_index("currency")
    assert table.loc["EUR"].to_dict() == {
        "transactions": 21, "income": 4350.0, "expenses": 2013.08, "balance": 2336.92}
    assert table.loc["USD", "balance"] == -3.25  # never added to EUR


def test_monthly_summary_keeps_year_and_currency(valid):
    table = analysis.monthly_summary(valid)
    assert table[["currency", "month"]].values.tolist() == [
        ["EUR", "2026-10"], ["EUR", "2026-11"], ["USD", "2026-11"]]
    assert table.loc[0, "expenses"] == 974.59


def test_ranking_is_sorted_and_shares_add_up(valid):
    eur = analysis.expense_ranking(valid).query("currency == 'EUR'")
    assert eur["category"].tolist() == ["housing", "food", "entertainment", "transport", "other"]
    assert eur.iloc[0]["share_of_expenses_pct"] == 71.53  # 1440 / 2013.08
    assert sum(eur["share_of_expenses_pct"]) == pytest.approx(100, abs=0.05)


# 2. Filter
def test_filter_by_month_and_category(valid):
    rows = analysis.filter_view(valid, month="2026-11", category="food")
    assert rows["id"].tolist() == ["T014", "T016", "T018", "T021", "T023"]


def test_filter_rejects_a_bad_month(valid):
    with pytest.raises(ValueError, match="month must be YYYY-MM"):
        analysis.filter_view(valid, month="2026-13")


# 3. Boundary cases
def test_share_is_na_when_total_is_zero():
    assert analysis.share(0, 0) == "N/A"
    assert analysis.share(25, 100) == 25.0


def test_income_only_file_has_no_ranking_and_zero_expenses(tmp_path):
    path = write(tmp_path, "id,date,kind,category,amount,currency\nT001,2026-10-01,income,salary,0.01,EUR\n")
    good, _ = analysis.check_rows(analysis.load_raw(path))
    assert analysis.overview(good).loc[0, "expenses"] == 0.0
    assert analysis.expense_ranking(good).empty


def test_empty_file_gives_no_valid_rows(tmp_path):
    path = write(tmp_path, "id,date,kind,category,amount,currency\n")
    good, bad = analysis.check_rows(analysis.load_raw(path))
    assert good.empty and bad.empty


# 4. Invalid data
def test_invalid_sample_reports_each_problem():
    good, bad = analysis.check_rows(analysis.load_raw(DATA / "release2_invalid.csv"))
    assert good["id"].tolist() == ["T001", "T002"]
    assert bad["row"].tolist() == [4, 5, 6, 7, 8, 9, 10, 11]
    assert bad.loc[0, "reason"] == "duplicate id T003 (appears 2 times)"
    assert bad.loc[3, "reason"] == "amount must be > 0, got -8.75"


def test_bad_id_is_reported(tmp_path):
    path = write(tmp_path, "id,date,kind,category,amount,currency\n,2026-10-01,income,salary,5,EUR\n")
    _, bad = analysis.check_rows(analysis.load_raw(path))
    assert bad.loc[0, "reason"] == "id must look like T001, got ''"


def test_missing_column_is_reported(tmp_path):
    path = write(tmp_path, "id,date,kind,amount,currency\n")
    with pytest.raises(ValueError, match="missing column\\(s\\): category"):
        analysis.load_raw(path)


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="file not found"):
        analysis.load_raw(tmp_path / "nope.csv")


def test_checking_never_changes_the_file():
    path = DATA / "release2_invalid.csv"
    before = path.read_bytes()
    analysis.check_rows(analysis.load_raw(path))
    assert path.read_bytes() == before


# 5. Export and read back
def test_export_and_read_back(valid, tmp_path):
    table = analysis.monthly_summary(valid)
    out = analysis.export(table, tmp_path / "monthly.csv", DATA / "release2_valid.csv")
    back = pd.read_csv(out)
    assert back.columns.tolist() == ["currency", "month", "income", "expenses", "balance"]
    assert back.loc[1, "balance"] == 1061.51


def test_export_refuses_to_overwrite_the_source(valid):
    source = DATA / "release2_valid.csv"
    with pytest.raises(ValueError, match="refusing to overwrite"):
        analysis.export(analysis.overview(valid), source, source)
