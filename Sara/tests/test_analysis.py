"""
test_analysis.py - Tests for budget_manager/analysis.py (pandas version).

Each test checks one behavior of overview, monthly_summary,
category_ranking, currencies_without_expenses or filter_transactions,
following
Think -> Predict -> Test: the expected value is written in the assert
before running the code. Expected values come from tests/EXPECTED.md.

The data comes from load_raw + validate_rows, the same path as the program.
Money is compared with == because the functions already round it to 2
decimals, so 1894.29 is exactly the float 1894.29.

How to run (from the project folder):
    uv run pytest -q

Tools used:
- assert with exact expected values (manual 10.8).
- pathlib: .write_text(), .exists(), .unlink() (manual 7.2, same as test_core.py).
- df["column"].tolist() to compare a whole column with a list.
- df.loc[condition].iloc[0] to pick one row of a summary.
- abs() and .sum() to check that the shares add up to 100.
- round(..., 2) on a sum of amounts, because a float sum like
  45.50 + 62.30 + 54.20 + 28.00 can be a tiny bit off 190.00.
- pytest.raises to check that a bad filter raises an error.
"""

from pathlib import Path

import pandas as pd
import pytest

from budget_manager.analysis import (
    category_ranking,
    currencies_without_expenses,
    filter_transactions,
    monthly_summary,
    overview,
)
from budget_manager.loading import load_raw, validate_rows

VALID_SAMPLE = Path("data/sample_valid.csv")

# Temporary files only for these tests. Their names start with tmp_test_,
# so .gitignore already keeps them out of Git.
TMP_MONTH_BOUNDARY = Path("tests/tmp_test_month_boundary.csv")
TMP_INCOME_ONLY = Path("tests/tmp_test_income_only.csv")
TMP_RANKING_TIE = Path("tests/tmp_test_ranking_tie.csv")
TMP_TWO_CURRENCIES = Path("tests/tmp_test_two_currencies.csv")
TMP_THREE_CURRENCIES = Path("tests/tmp_test_three_currencies.csv")

HEADER = "id,date,kind,category,amount,currency\n"


def delete_if_exists(path: Path) -> None:
    """Delete a temporary file, so a leftover file never makes a test pass."""
    if path.exists():
        path.unlink()


def load_valid(path: Path) -> pd.DataFrame:
    """The valid rows of a CSV file, the same way the program gets them."""
    valid, _ = validate_rows(load_raw(path))
    return valid


def row_of(summary: pd.DataFrame, currency: str, year_month: str = "") -> pd.Series:
    """The row of a summary for one currency (and one month, if given)."""
    condition = summary["currency"] == currency
    if year_month != "":
        condition = condition & (summary["year_month"] == year_month)
    return summary.loc[condition].iloc[0]


def test_overview_eur() -> None:
    # From tests/EXPECTED.md, overview per currency.
    eur = row_of(overview(load_valid(VALID_SAMPLE)), "EUR")
    assert eur["transactions"] == 20
    assert eur["income"] == 3720.00
    assert eur["expenses"] == 1894.29
    assert eur["balance"] == 1825.71


def test_overview_usd() -> None:
    # USD has income only: expenses must be 0, not missing.
    usd = row_of(overview(load_valid(VALID_SAMPLE)), "USD")
    assert usd["transactions"] == 2
    assert usd["income"] == 700.00
    assert usd["expenses"] == 0.0
    assert usd["balance"] == 700.00


def test_monthly_summary_rows_and_order() -> None:
    # 4 rows, sorted by currency and then by month.
    summary = monthly_summary(load_valid(VALID_SAMPLE))
    assert len(summary) == 4
    assert summary["currency"].tolist() == ["EUR", "EUR", "USD", "USD"]
    assert summary["year_month"].tolist() == ["2026-09", "2026-10", "2026-09", "2026-10"]


def test_monthly_summary_eur() -> None:
    # From tests/EXPECTED.md, monthly summary.
    summary = monthly_summary(load_valid(VALID_SAMPLE))
    september = row_of(summary, "EUR", "2026-09")
    assert september["income"] == 1800.00
    assert september["expenses"] == 913.90
    assert september["balance"] == 886.10
    october = row_of(summary, "EUR", "2026-10")
    assert october["income"] == 1920.00
    assert october["expenses"] == 980.39
    assert october["balance"] == 939.61


def test_month_boundary() -> None:
    # The last day of September and the first day of October go to
    # different months.
    delete_if_exists(TMP_MONTH_BOUNDARY)
    TMP_MONTH_BOUNDARY.write_text(
        HEADER
        + "T001,2026-09-30,expense,food,10.00,EUR\n"
        + "T002,2026-10-01,expense,food,20.00,EUR\n",
        encoding="utf-8",
    )
    summary = monthly_summary(load_valid(TMP_MONTH_BOUNDARY))
    assert row_of(summary, "EUR", "2026-09")["expenses"] == 10.00
    assert row_of(summary, "EUR", "2026-10")["expenses"] == 20.00


def test_income_only_does_not_crash() -> None:
    # No expense at all: the expenses column must still exist, with 0.
    delete_if_exists(TMP_INCOME_ONLY)
    TMP_INCOME_ONLY.write_text(
        HEADER + "T001,2026-09-01,income,salary,50.00,EUR\n", encoding="utf-8"
    )
    eur = row_of(overview(load_valid(TMP_INCOME_ONLY)), "EUR")
    assert eur["expenses"] == 0.0
    assert eur["balance"] == 50.00


def test_input_is_not_changed() -> None:
    # monthly_summary adds year_month to a copy, never to valid itself.
    valid = load_valid(VALID_SAMPLE)
    columns_before = valid.columns.tolist()
    overview(valid)
    monthly_summary(valid)
    assert valid.columns.tolist() == columns_before


def eur_ranking() -> pd.DataFrame:
    """The EUR rows of the category ranking of sample_valid.csv."""
    ranking = category_ranking(load_valid(VALID_SAMPLE))
    return ranking.loc[ranking["currency"] == "EUR"]


def test_ranking_eur_order() -> None:
    # From tests/EXPECTED.md: biggest expense first.
    assert eur_ranking()["category"].tolist() == [
        "home", "food", "shopping", "leisure", "transport", "health",
    ]


def test_ranking_eur_totals() -> None:
    # From tests/EXPECTED.md, in the same order as the categories.
    assert eur_ranking()["total_expenses"].tolist() == [
        1300.00, 327.50, 89.99, 77.00, 55.50, 44.30,
    ]


def test_ranking_eur_shares() -> None:
    # From tests/EXPECTED.md: share of the EUR expenses (1894.29).
    assert eur_ranking()["share_of_currency_expenses_pct"].tolist() == [
        68.63, 17.29, 4.75, 4.06, 2.93, 2.34,
    ]


def test_ranking_eur_shares_add_up_to_100() -> None:
    # Each share is rounded, so the sum can be a little off 100.
    total = eur_ranking()["share_of_currency_expenses_pct"].sum()
    assert abs(total - 100) <= 0.05


def test_currency_without_expenses() -> None:
    # USD has income only: no ranking rows, no division by zero.
    valid = load_valid(VALID_SAMPLE)
    ranking = category_ranking(valid)
    assert len(ranking.loc[ranking["currency"] == "USD"]) == 0
    assert currencies_without_expenses(valid) == ["USD"]


def test_ranking_tie_with_floats() -> None:
    # food is 0.10 + 0.20 and leisure is 0.30: both total 0.30, so the tie
    # is broken by category A to Z and food comes first.
    delete_if_exists(TMP_RANKING_TIE)
    TMP_RANKING_TIE.write_text(
        HEADER
        + "T001,2026-09-01,expense,leisure,0.30,EUR\n"
        + "T002,2026-09-02,expense,food,0.10,EUR\n"
        + "T003,2026-09-03,expense,food,0.20,EUR\n",
        encoding="utf-8",
    )
    ranking = category_ranking(load_valid(TMP_RANKING_TIE))
    assert ranking["category"].tolist() == ["food", "leisure"]
    assert ranking["total_expenses"].tolist() == [0.30, 0.30]


def test_ranking_currencies_are_separate() -> None:
    # One expense in each currency: each one is 100% of its OWN currency,
    # never 75% and 25% of a mixed total.
    delete_if_exists(TMP_TWO_CURRENCIES)
    TMP_TWO_CURRENCIES.write_text(
        HEADER
        + "T001,2026-09-01,expense,food,30.00,EUR\n"
        + "T002,2026-09-02,expense,food,10.00,USD\n",
        encoding="utf-8",
    )
    ranking = category_ranking(load_valid(TMP_TWO_CURRENCIES))
    assert ranking["share_of_currency_expenses_pct"].tolist() == [100.0, 100.0]


def test_all_three_currencies_stay_separate() -> None:
    # GBP is accepted by validation.py but no sample file uses it, so
    # nothing proved that a third currency is handled like the other two.
    # The amounts are chosen so that mixing them would be obvious: every
    # currency has exactly 100 of income, but a different expense.
    delete_if_exists(TMP_THREE_CURRENCIES)
    TMP_THREE_CURRENCIES.write_text(
        HEADER
        + "T001,2026-09-01,income,salary,100.00,EUR\n"
        + "T002,2026-09-02,income,salary,100.00,USD\n"
        + "T003,2026-09-03,income,salary,100.00,GBP\n"
        + "T004,2026-09-04,expense,food,10.00,EUR\n"
        + "T005,2026-09-05,expense,food,20.00,USD\n"
        + "T006,2026-09-06,expense,food,30.00,GBP\n"
        + "T007,2026-09-07,expense,home,30.00,GBP\n",
        encoding="utf-8",
    )
    valid = load_valid(TMP_THREE_CURRENCIES)

    # One overview row per currency, each with its own balance. A single
    # mixed total would be income 300 and expenses 90.
    result = overview(valid)
    assert result["currency"].tolist() == ["EUR", "GBP", "USD"]
    assert row_of(result, "EUR")["balance"] == 90.00
    assert row_of(result, "USD")["balance"] == 80.00
    assert row_of(result, "GBP")["balance"] == 40.00

    # GBP has two expenses of 30.00, so each is half of GBP spending, not
    # 30/90 of everything. food is 100% of EUR and of USD spending.
    ranking = category_ranking(valid)
    shares = dict(
        zip(
            zip(ranking["currency"], ranking["category"]),
            ranking["share_of_currency_expenses_pct"],
        )
    )
    assert shares[("EUR", "food")] == 100.0
    assert shares[("USD", "food")] == 100.0
    assert shares[("GBP", "food")] == 50.0
    assert shares[("GBP", "home")] == 50.0


def test_ranking_input_is_not_changed() -> None:
    # category_ranking filters and groups, it never adds columns to valid.
    valid = load_valid(VALID_SAMPLE)
    columns_before = valid.columns.tolist()
    category_ranking(valid)
    currencies_without_expenses(valid)
    assert valid.columns.tolist() == columns_before


def test_filter_by_month() -> None:
    # September 2026: T001 to T009, and the USD income T020.
    result = filter_transactions(load_valid(VALID_SAMPLE), year_month="2026-09")
    assert len(result) == 10
    assert result["id"].tolist() == [
        "T001", "T002", "T003", "T004", "T005",
        "T006", "T007", "T008", "T009", "T020",
    ]


def test_filter_by_category() -> None:
    # Every food expense, in both months.
    result = filter_transactions(load_valid(VALID_SAMPLE), category="food")
    assert len(result) == 7


def test_filter_by_month_and_category_september() -> None:
    # From tests/EXPECTED.md, filters.
    result = filter_transactions(
        load_valid(VALID_SAMPLE), year_month="2026-09", category="food"
    )
    assert result["id"].tolist() == ["T003", "T005", "T008", "T009"]
    assert round(result["amount"].sum(), 2) == 190.00


def test_filter_by_month_and_category_october() -> None:
    # From tests/EXPECTED.md, filters.
    result = filter_transactions(
        load_valid(VALID_SAMPLE), year_month="2026-10", category="food"
    )
    assert result["id"].tolist() == ["T010", "T014", "T016"]
    assert round(result["amount"].sum(), 2) == 137.50


def test_filter_without_filters_returns_everything() -> None:
    # No filter given: every row.
    result = filter_transactions(load_valid(VALID_SAMPLE))
    assert len(result) == 22


def test_filter_with_no_match_is_empty() -> None:
    # A correct month with no transactions: empty, not an error.
    result = filter_transactions(load_valid(VALID_SAMPLE), year_month="2026-11")
    assert len(result) == 0


def test_filter_month_boundary() -> None:
    # T010 is 2026-10-01: in October, not in September.
    valid = load_valid(VALID_SAMPLE)
    september = filter_transactions(valid, year_month="2026-09")
    october = filter_transactions(valid, year_month="2026-10")
    assert "T010" not in september["id"].tolist()
    assert "T010" in october["id"].tolist()


def test_filter_category_in_capitals() -> None:
    # "FOOD" is cleaned to "food", like in validate_rows.
    valid = load_valid(VALID_SAMPLE)
    capitals = filter_transactions(valid, category="FOOD")
    lower = filter_transactions(valid, category="food")
    assert capitals["id"].tolist() == lower["id"].tolist()
    assert len(capitals) == 7


def test_filter_by_currency() -> None:
    # "usd" is cleaned to "USD": the two USD incomes.
    result = filter_transactions(load_valid(VALID_SAMPLE), currency="usd")
    assert result["id"].tolist() == ["T020", "T021"]


def test_filter_bad_month_is_reported() -> None:
    # "2026-5" is not YYYY-MM: an error, not an empty result.
    with pytest.raises(ValueError) as error:
        filter_transactions(load_valid(VALID_SAMPLE), year_month="2026-5")
    assert "YYYY-MM" in str(error.value)


def test_filter_input_is_not_changed() -> None:
    # The filter returns a copy: valid keeps its columns and its rows.
    valid = load_valid(VALID_SAMPLE)
    columns_before = valid.columns.tolist()
    rows_before = len(valid)
    filter_transactions(valid, year_month="2026-09", category="food")
    assert valid.columns.tolist() == columns_before
    assert len(valid) == rows_before


def test_overview_income_is_float_when_there_is_no_income() -> None:
    # September food has expenses only: income is 0.0 as a float (so it
    # prints "0.00"), not the integer 0 that reindex fills in.
    valid = load_valid(VALID_SAMPLE)
    result = overview(filter_transactions(valid, year_month="2026-09", category="food"))
    eur = row_of(result, "EUR")
    assert eur["income"] == 0.0
    assert result["income"].dtype == float
