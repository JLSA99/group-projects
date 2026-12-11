"""Practice 2 tests: pandas analysis, data quality and exports. Run with: uv run pytest -v"""

import math
import sys
from pathlib import Path

import pandas as pd
import pytest

from budget_manager import analysis, cli, storage
from budget_manager.validation import make_transaction

HEADER = "id,date,kind,category,amount,currency\n"


def table_from(rows: list[str]) -> pd.DataFrame:
    """Build the analysis table from CSV-style lines such as 'T001,2026-09-01,income,salary,1000.00,EUR'."""
    transactions = []
    for line in rows:
        fields = line.split(",")
        row = dict(zip(["id", "date", "kind", "category", "amount", "currency"], fields))
        transactions.append(make_transaction(row))
    return analysis.to_frame(transactions)


# 1. Normal summary ------------------------------------------------------------------------------


def test_overview_and_monthly_summary_per_currency():
    table = table_from(
        [
            "T001,2026-09-01,income,salary,1000.00,EUR",
            "T002,2026-09-02,expense,food,18.50,EUR",
            "T003,2026-10-03,expense,food,1.50,EUR",
            "T004,2026-10-03,income,other,5.00,USD",
        ]
    )
    # By hand: EUR income 1000, expenses 18.50 + 1.50 = 20, balance 980. USD is kept apart.
    assert analysis.overview(table).to_dict("records") == [
        {"currency": "EUR", "transactions": 3, "income": 1000.0, "expenses": 20.0, "balance": 980.0},
        {"currency": "USD", "transactions": 1, "income": 5.0, "expenses": 0.0, "balance": 5.0},
    ]
    assert analysis.monthly_summary(table).to_dict("records") == [
        {"currency": "EUR", "year_month": "2026-09", "income": 1000.0, "expenses": 18.5, "balance": 981.5},
        {"currency": "EUR", "year_month": "2026-10", "income": 0.0, "expenses": 1.5, "balance": -1.5},
        {"currency": "USD", "year_month": "2026-10", "income": 5.0, "expenses": 0.0, "balance": 5.0},
    ]


def test_category_ranking_is_sorted_and_shares_use_the_same_currency_total():
    table = table_from(
        [
            "T001,2026-09-01,expense,food,20.00,EUR",
            "T002,2026-09-02,expense,housing,80.00,EUR",
            "T003,2026-09-03,expense,food,30.00,USD",
        ]
    )
    # EUR total is 100, so housing is 80% and food 20%. USD has its own total of 30, so food is 100%.
    assert analysis.category_ranking(table).to_dict("records") == [
        {"currency": "EUR", "category": "housing", "total_expenses": 80.0, "share_of_expenses_pct": 80.0},
        {"currency": "EUR", "category": "food", "total_expenses": 20.0, "share_of_expenses_pct": 20.0},
        {"currency": "USD", "category": "food", "total_expenses": 30.0, "share_of_expenses_pct": 100.0},
    ]


# 2. Filter --------------------------------------------------------------------------------------


def test_filter_by_month_and_category():
    table = table_from(
        [
            "T001,2026-09-03,expense,food,10.00,EUR",
            "T002,2026-09-20,expense,transport,5.00,EUR",
            "T003,2026-10-02,expense,food,7.00,EUR",
            "T004,2026-09-25,expense,food,3.00,EUR",
        ]
    )
    assert list(analysis.filter_frame(table, month="2026-09", category="food")["id"]) == ["T001", "T004"]
    assert list(analysis.filter_frame(table, month="2026-10")["id"]) == ["T003"]
    assert list(analysis.filter_frame(table)["id"]) == ["T001", "T002", "T003", "T004"]  # no filter: all rows


# 3. Boundaries ----------------------------------------------------------------------------------


def test_month_boundary_and_smallest_amount():
    table = table_from(
        [
            "T001,2026-09-30,expense,other,0.01,EUR",  # last day of September, smallest legal amount
            "T002,2026-10-01,expense,other,0.01,EUR",  # first day of October
        ]
    )
    assert analysis.monthly_summary(table)[["year_month", "expenses"]].to_dict("records") == [
        {"year_month": "2026-09", "expenses": 0.01},
        {"year_month": "2026-10", "expenses": 0.01},
    ]


def test_share_is_not_available_when_the_total_is_zero():
    assert analysis.share(25, 100) == 25.0
    assert math.isnan(analysis.share(0, 0))  # shown as N/A, no division by zero


# 4. Invalid data --------------------------------------------------------------------------------


def test_invalid_rows_are_reported_with_row_numbers():
    good, errors = storage.load(Path("data/sample_invalid.csv"))
    assert [t.id for t in good] == ["T001", "T002", "T010"]
    assert errors == [
        "Row 4: duplicate id T002 (already used in Row 3)",
        "Row 5: date must be a real day written as YYYY-MM-DD, got '2026-09-31'",
        "Row 6: amount must be > 0, got -12.00",
        "Row 7: category must be one of food, transport, entertainment, housing, salary, other, got 'shopping'",
        "Row 8: missing value for: amount, currency",
        "Row 9: id must look like T001, got 'X008'",
        "Row 10: currency must be one of EUR, USD, GBP, got 'JPY'",
    ]


# 5. Export and read-back ------------------------------------------------------------------------


def test_export_can_be_read_back(tmp_path, monkeypatch):
    source = tmp_path / "t.csv"
    source.write_text(
        HEADER
        + "T001,2026-09-01,income,salary,1000.00,EUR\n"
        + "T002,2026-09-02,expense,food,20.00,EUR\n"
        + "T003,2026-09-03,expense,housing,80.00,EUR\n"
        + "T004,2026-09-04,income,other,50.00,GBP\n"
    )
    before = source.read_text()
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["budget", "--file", str(source), "export", "--out-dir", str(out)])
    cli.main()

    monthly = pd.read_csv(out / "monthly_summary.csv", dtype=str)
    assert list(monthly.columns) == ["currency", "year_month", "income", "expenses", "balance"]
    assert monthly.to_dict("records") == [
        {"currency": "EUR", "year_month": "2026-09", "income": "1000.00", "expenses": "100.00", "balance": "900.00"},
        {"currency": "GBP", "year_month": "2026-09", "income": "50.00", "expenses": "0.00", "balance": "50.00"},
    ]
    ranking = pd.read_csv(out / "category_ranking.csv", dtype=str, keep_default_na=False)
    assert ranking.to_dict("records") == [
        {"currency": "EUR", "category": "housing", "total_expenses": "80.00", "share_of_expenses_pct": "80.00"},
        {"currency": "EUR", "category": "food", "total_expenses": "20.00", "share_of_expenses_pct": "20.00"},
    ]
    assert source.read_text() == before  # the original file is untouched


# Extra tests ------------------------------------------------------------------------------------


def test_valid_sample_has_no_problems_and_known_totals():
    good, errors = storage.load(Path("data/sample_valid.csv"))
    assert len(good) == 24 and errors == []
    eur = analysis.overview(analysis.to_frame(good)).set_index("currency").loc["EUR"]
    # Added up separately with Decimal, outside pandas: 20 EUR rows, income 3180.00, expenses 1667.51
    assert (eur["transactions"], eur["income"], eur["expenses"], eur["balance"]) == (20, 3180.0, 1667.51, 1512.49)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("", "is empty: it has no header row"),
        ("id,date,kind,category,amount\nT001,2026-09-01,expense,food,5.00\n", "is missing columns: currency"),
        ("id,date,kind,category,amount,currency\nT001,2026-09-01,expense,food,5.00,EUR,x\n", "Row 2 has 7 fields but the header has 6"),
    ],
)
def test_unreadable_files_give_a_clear_message(tmp_path, text, expected):
    path = tmp_path / "t.csv"
    path.write_text(text)
    with pytest.raises(storage.FileProblem, match=expected):
        storage.load(path)


def test_missing_file_and_empty_dataset_have_clear_messages(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["budget", "--file", str(tmp_path / "nope.csv"), "analyze"])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 2
    assert f"error: file not found: {tmp_path / 'nope.csv'}" in capsys.readouterr().err

    header_only = tmp_path / "header.csv"
    header_only.write_text(HEADER)
    monkeypatch.setattr(sys, "argv", ["budget", "--file", str(header_only), "analyze"])
    cli.main()
    assert capsys.readouterr().out == f"No valid transactions in {header_only}.\n"


def test_export_refuses_to_overwrite_the_transaction_file(tmp_path, monkeypatch, capsys):
    source = tmp_path / "monthly_summary.csv"  # same name and folder as a report
    source.write_text(HEADER + "T001,2026-09-01,expense,food,5.00,EUR\n")
    before = source.read_text()
    monkeypatch.setattr(sys, "argv", ["budget", "--file", str(source), "export", "--out-dir", str(tmp_path)])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 2
    assert "refusing to overwrite the transaction file" in capsys.readouterr().err
    assert source.read_text() == before
    assert not (tmp_path / "category_ranking.csv").exists()  # nothing was written