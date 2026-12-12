"""Release 2 tests: the pandas analysis, the data checks and the exports. Run: uv run pytest -v"""

from pathlib import Path

import pandas as pd
import pytest

from budget_manager import analysis, cli, storage
from budget_manager.models import Transaction

DATA = Path(__file__).parent.parent / "data"


def make_frame(*rows):
    """A pandas table from (date, kind, category, amount, currency) rows; ids T001, T002, ..."""
    ts = [Transaction(f"T{n:03d}", *row) for n, row in enumerate(rows, start=1)]
    return analysis.to_frame(ts)


# A small table with numbers that are easy to check by hand
FRAME = make_frame(
    ("2026-10-01", "income", "salary", 1000.0, "EUR"),
    ("2026-10-02", "expense", "food", 30.0, "EUR"),
    ("2026-10-03", "expense", "transport", 10.0, "EUR"),
    ("2026-11-01", "expense", "food", 20.0, "EUR"),
    ("2026-10-05", "income", "other", 200.0, "USD"),
    ("2026-10-06", "expense", "other", 50.0, "USD"),
)


def run(*args: str) -> int:
    try:
        cli.main(list(args))
    except SystemExit as stop:
        return stop.code
    return 0


def test_to_frame_adds_the_month():
    assert list(FRAME["month"]) == [
        "2026-10",
        "2026-10",
        "2026-10",
        "2026-11",
        "2026-10",
        "2026-10",
    ]


def test_monthly_summary_keeps_currencies_apart():
    table = analysis.monthly_summary(FRAME)
    assert table.values.tolist() == [
        ["EUR", "2026-10", 1000.0, 40.0, 960.0],
        ["EUR", "2026-11", 0.0, 20.0, -20.0],  # a month with only expenses
        ["USD", "2026-10", 200.0, 50.0, 150.0],
    ]


def test_category_share_uses_the_total_of_the_same_currency():
    table = analysis.category_percentages(FRAME)
    assert table.values.tolist() == [
        ["EUR", "food", 50.0, 83.3],  # 50 of 60 EUR
        ["EUR", "transport", 10.0, 16.7],  # 10 of 60 EUR
        ["USD", "other", 50.0, 100.0],  # the only USD expense
    ]


def test_share_is_na_when_a_currency_has_no_expenses():
    only_income = make_frame(("2026-10-01", "income", "salary", 1000.0, "EUR"))
    table = analysis.category_percentages(only_income)
    assert table.values.tolist() == [["EUR", "all categories", 0.0, "N/A"]]


def test_invalid_sample_is_reported_and_left_out():
    good, errors, left_out = storage.load(DATA / "sample_invalid.csv")
    assert [t.id for t in good] == ["T001", "T002", "T003"]
    assert len(errors) == len(left_out) == 9
    messages = " | ".join(errors)
    assert "exact copy of row" in messages  # duplicate id, same values
    assert "with different values" in messages  # duplicate id, different values
    assert "date must be a real day" in messages  # invalid date
    assert "amount must be > 0" in messages  # invalid amount


def test_missing_column_is_named(tmp_path, capsys):
    path = tmp_path / "t.csv"
    path.write_text("id,date,kind,category,amount\nT001,2026-10-01,income,salary,10.00\n")
    assert run("--file", str(path), "analyse") == 2
    assert "missing column(s): currency" in capsys.readouterr().err


def test_missing_file_and_empty_file_give_clear_errors(tmp_path, capsys):
    assert run("--file", str(tmp_path / "nope.csv"), "analyse") == 2
    assert "does not exist" in capsys.readouterr().err
    (tmp_path / "empty.csv").write_text("")
    assert run("--file", str(tmp_path / "empty.csv"), "analyse") == 2
    assert "no valid transactions to analyse" in capsys.readouterr().err


def test_export_can_be_read_back(tmp_path):
    source = tmp_path / "transactions.csv"
    written = analysis.export_reports(FRAME, tmp_path / "reports", source)
    assert [p.name for p in written] == ["monthly_summary.csv", "category_ranking.csv"]
    monthly = pd.read_csv(written[0])
    assert list(monthly.columns) == ["currency", "month", "income", "expenses", "balance"]
    assert monthly["balance"].tolist() == [960.0, -20.0, 150.0]
    ranking = pd.read_csv(written[1])
    assert ranking["share_of_expenses_pct"].tolist() == [83.3, 16.7, 100.0]


def test_export_never_overwrites_the_transaction_file(tmp_path):
    source = tmp_path / "monthly_summary.csv"
    source.write_text("the original data")
    with pytest.raises(ValueError, match="refusing to overwrite"):
        analysis.export_reports(FRAME, tmp_path, source)
    assert source.read_text() == "the original data"


# The overview and the filter


def test_overview_normal_case():
    table = analysis.overview(FRAME)
    assert table.values.tolist() == [
        ["EUR", 4, 1000.0, 60.0, 940.0],  # expenses 30 + 10 + 20 = 60, balance 1000 - 60
        ["USD", 2, 200.0, 50.0, 150.0],
    ]


def test_filter_by_month_and_category():
    table = analysis.filter_transactions(FRAME, month="2026-10", category="food")
    assert table["id"].tolist() == ["T002"]  # T004 is food too, but in November
