"""
test_loading.py - Tests for budget_manager/loading.py (pandas version).

Each test checks one behavior of load_raw(path) or validate_rows(raw),
following Think -> Predict -> Test: the expected value is written in the
assert BEFORE the function exists.

load_raw(path) must:
- raise BudgetDataError with a clear message when the file is missing,
  empty, has only the header, or lacks some of the six REQUIRED_COLUMNS;
- otherwise return a DataFrame where every value is text, plus a
  row_number column (the first data row is row 2, the header is row 1).

validate_rows(raw) takes the DataFrame from load_raw and returns
(valid, invalid):
- valid: the rows with no problem, amount as a float, date as a real date;
- invalid: the original text of each bad row, its row_number and a
  reason column. Expected values come from tests/EXPECTED.md.

How to run (from the project folder):
    uv run pytest -q

Tools used:
- assert with exact expected values (manual 10.8).
- pytest.raises to check that an error is raised (asked for in this task).
- pathlib: .write_text(), .exists(), .unlink() (manual 7.2, same as test_core.py).
- len(df), df.iloc[0][...] to read the first row by position (manual 2.3).
- df["column"].tolist() to compare a whole column with a list.
- df.loc[condition, "column"] to pick the row with a given row_number.
- pathlib: .read_bytes() to compare a file before and after.
- .year and .month of a date.
"""

from pathlib import Path

import pandas as pd
import pytest

from budget_manager.loading import BudgetDataError, load_raw, validate_rows
from budget_manager.validation import (
    validate_amount,
    validate_currency,
    validate_date,
    validate_id,
)

VALID_SAMPLE = Path("data/sample_valid.csv")
INVALID_SAMPLE = Path("data/sample_invalid.csv")

# Temporary files only for these tests. Their names start with tmp_test_,
# so .gitignore already keeps them out of Git.
TMP_EMPTY = Path("tests/tmp_test_empty.csv")
TMP_HEADER_ONLY = Path("tests/tmp_test_header_only.csv")
TMP_MISSING_COLUMNS = Path("tests/tmp_test_missing_columns.csv")
TMP_ALL_BAD = Path("tests/tmp_test_all_bad.csv")
TMP_NEEDS_CLEANING = Path("tests/tmp_test_needs_cleaning.csv")
TMP_TOO_MANY = Path("tests/tmp_test_too_many_values.csv")
TMP_TOO_FEW = Path("tests/tmp_test_too_few_values.csv")
TMP_NOT_UTF8 = Path("tests/tmp_test_not_utf8.csv")
TMP_BLANK_LINE = Path("tests/tmp_test_blank_line.csv")
TMP_QUOTED_COMMA = Path("tests/tmp_test_quoted_comma.csv")
TMP_REPEATED_COLUMN = Path("tests/tmp_test_repeated_column.csv")
TMP_CRLF = Path("tests/tmp_test_crlf.csv")

HEADER = "id,date,kind,category,amount,currency\n"


def delete_if_exists(path: Path) -> None:
    """Delete a temporary file, so a leftover file never makes a test pass."""
    if path.exists():
        path.unlink()


def test_missing_file_is_reported() -> None:
    # A file that does not exist: the message must name it.
    with pytest.raises(BudgetDataError) as error:
        load_raw("tests/does_not_exist.csv")
    assert "does_not_exist.csv" in str(error.value)


def test_empty_file_is_reported() -> None:
    # A 0 byte file: not even a header line.
    delete_if_exists(TMP_EMPTY)
    TMP_EMPTY.write_text("", encoding="utf-8")
    with pytest.raises(BudgetDataError) as error:
        load_raw(TMP_EMPTY)
    assert "empty" in str(error.value)


def test_header_only_file_is_reported() -> None:
    # Only the header line: the columns are fine but there are no rows.
    delete_if_exists(TMP_HEADER_ONLY)
    TMP_HEADER_ONLY.write_text(
        "id,date,kind,category,amount,currency\n", encoding="utf-8"
    )
    with pytest.raises(BudgetDataError) as error:
        load_raw(TMP_HEADER_ONLY)
    assert "no transactions" in str(error.value)


def test_missing_columns_are_all_listed() -> None:
    # amount and currency are missing: BOTH must be named, not only the first.
    delete_if_exists(TMP_MISSING_COLUMNS)
    TMP_MISSING_COLUMNS.write_text(
        "id,date,kind,category\nT001,2026-09-01,income,salary\n", encoding="utf-8"
    )
    with pytest.raises(BudgetDataError) as error:
        load_raw(TMP_MISSING_COLUMNS)
    message = str(error.value)
    assert "amount" in message
    assert "currency" in message


def test_valid_sample_loads() -> None:
    # 22 rows, from tests/EXPECTED.md.
    df = load_raw(VALID_SAMPLE)
    assert len(df) == 22
    # Every value stays text: "1800.00", not the number 1800.0.
    assert df.iloc[0]["amount"] == "1800.00"
    # The header is row 1, so the first data row is row 2.
    assert df.iloc[0]["row_number"] == 2


def reason_of(invalid: pd.DataFrame, row_number: int) -> str:
    """The reason of the invalid row with this row_number, in lowercase."""
    # .iloc[0]: the filter gives a column with one value; take that value.
    return invalid.loc[invalid["row_number"] == row_number, "reason"].iloc[0].lower()


def test_valid_sample_has_no_invalid_rows() -> None:
    # From tests/EXPECTED.md: 22 valid rows, 0 invalid rows.
    valid, invalid = validate_rows(load_raw(VALID_SAMPLE))
    assert len(valid) == 22
    assert len(invalid) == 0


def test_invalid_sample_is_split() -> None:
    # From tests/EXPECTED.md: T001 (row 2) and T002 (row 3) are valid,
    # rows 4 to 10 are invalid.
    valid, invalid = validate_rows(load_raw(INVALID_SAMPLE))
    assert valid["id"].tolist() == ["T001", "T002"]
    assert len(invalid) == 7
    assert invalid["row_number"].tolist() == [4, 5, 6, 7, 8, 9, 10]


def test_each_invalid_row_has_its_reason() -> None:
    # The "reason should mention" column of tests/EXPECTED.md.
    _, invalid = validate_rows(load_raw(INVALID_SAMPLE))
    # Row 4 repeats id T001, first seen on row 2.
    assert "duplicate" in reason_of(invalid, 4)
    assert "row 2" in reason_of(invalid, 4)
    # Row 5: 2026-02-30 does not exist.
    assert "date" in reason_of(invalid, 5)
    # Row 6 is negative, row 7 is "abc".
    assert "amount" in reason_of(invalid, 6)
    assert "amount" in reason_of(invalid, 7)
    # Row 8 is "pets", row 10 is empty.
    assert "category" in reason_of(invalid, 8)
    assert "category" in reason_of(invalid, 10)
    # Row 9 is JPY.
    assert "currency" in reason_of(invalid, 9)


def test_invalid_row_keeps_original_text() -> None:
    # Row 7 has amount "abc": invalid keeps the text exactly as in the file.
    _, invalid = validate_rows(load_raw(INVALID_SAMPLE))
    assert invalid.loc[invalid["row_number"] == 7, "amount"].iloc[0] == "abc"


def test_valid_rows_have_real_types() -> None:
    # Valid rows are converted: amount is a number, date is a real date.
    valid, _ = validate_rows(load_raw(VALID_SAMPLE))
    assert valid.loc[valid["id"] == "T001", "amount"].iloc[0] == 1800.0
    # T009 is 2026-09-30: month 9 of 2026.
    t009_date = valid.loc[valid["id"] == "T009", "date"].iloc[0]
    assert t009_date.year == 2026
    assert t009_date.month == 9


def test_input_file_is_not_changed() -> None:
    # Loading and validating only read the file, they never write it.
    before = INVALID_SAMPLE.read_bytes()
    validate_rows(load_raw(INVALID_SAMPLE))
    after = INVALID_SAMPLE.read_bytes()
    assert before == after


def test_file_with_only_bad_rows() -> None:
    # A negative amount and an unknown currency: nothing is valid.
    delete_if_exists(TMP_ALL_BAD)
    TMP_ALL_BAD.write_text(
        "id,date,kind,category,amount,currency\n"
        "T001,2026-09-01,expense,food,-10.00,EUR\n"
        "T002,2026-09-02,expense,food,10.00,JPY\n",
        encoding="utf-8",
    )
    valid, invalid = validate_rows(load_raw(TMP_ALL_BAD))
    assert len(valid) == 0
    assert len(invalid) == 2


# The same rules are written twice: once value by value in validation.py,
# for the menu, and once as boolean masks in loading.py, for pandas. Two
# copies of a rule can drift apart, so these tests check that they still
# agree on the values that are easy to get wrong. The lists hold every
# tricky case I could think of, valid and invalid.
TRICKY_AMOUNTS = [
    "18.50", "18.5", "007",            # valid
    "1000000", "1000000.00",           # exactly the maximum: valid
    "1000000.01",                      # one cent over the maximum
    "0", "0.00", "-0.00", "-20.00",    # not greater than zero
    "0.001", "1.005",                  # more than 2 decimals
    "+18.50", ".50", "5.",             # not a plain number
    "1e3", "1_000", "nan", "inf",      # float() accepts these, we must not
    "  18.50  ",                       # spaces: cleaned, so valid
]
TRICKY_DATES = [
    "2026-09-01", "2028-02-29",        # valid (2028 is a leap year)
    "2025-02-29", "2026-02-30",        # days that do not exist
    "2026-13-01",                      # month 13
    "2026-9-1", "2026-09-1", "26-09-01",  # right day, wrong shape
]
TRICKY_IDS = ["T001", "t001", " T001 ", "T1", "T0001", "X001", "T00A"]
TRICKY_CURRENCIES = ["EUR", "eur", " usd ", "GBP", "JPY", "EU"]


def scalar_accepts(check, value: str) -> bool:
    """True if validation.py accepts the value (it raises ValueError if not)."""
    try:
        check(value)
        return True
    except ValueError:
        return False


def vector_accepts(tmp_path: Path, column: str, value: str) -> bool:
    """True if loading.validate_rows accepts a row whose column holds value.

    One row is written to a file with value in the column under test and
    known good values everywhere else, so the only thing that can make the
    row invalid is the value being tested.
    """
    row = {
        "id": "T001", "date": "2026-09-01", "kind": "expense",
        "category": "food", "amount": "10.00", "currency": "EUR",
    }
    row[column] = value
    path = tmp_path / "one_row.csv"
    path.write_text(
        HEADER + ",".join(row[name] for name in row) + "\n", encoding="utf-8"
    )
    valid, _ = validate_rows(load_raw(path))
    return len(valid) == 1


@pytest.mark.parametrize("value", TRICKY_AMOUNTS)
def test_amount_rules_agree(tmp_path: Path, value: str) -> None:
    assert scalar_accepts(validate_amount, value) == vector_accepts(
        tmp_path, "amount", value
    ), f"validation.py and loading.py disagree about amount {value!r}"


@pytest.mark.parametrize("value", TRICKY_DATES)
def test_date_rules_agree(tmp_path: Path, value: str) -> None:
    assert scalar_accepts(validate_date, value) == vector_accepts(
        tmp_path, "date", value
    ), f"validation.py and loading.py disagree about date {value!r}"


@pytest.mark.parametrize("value", TRICKY_IDS)
def test_id_rules_agree(tmp_path: Path, value: str) -> None:
    assert scalar_accepts(validate_id, value) == vector_accepts(
        tmp_path, "id", value
    ), f"validation.py and loading.py disagree about id {value!r}"


@pytest.mark.parametrize("value", TRICKY_CURRENCIES)
def test_currency_rules_agree(tmp_path: Path, value: str) -> None:
    assert scalar_accepts(validate_currency, value) == vector_accepts(
        tmp_path, "currency", value
    ), f"validation.py and loading.py disagree about currency {value!r}"


def test_the_maximum_amount_is_a_boundary(tmp_path: Path) -> None:
    # Exactly MAX_AMOUNT is accepted and one cent more is not. Written out
    # as well as parametrised above, because this is the boundary the whole
    # rule exists for.
    assert vector_accepts(tmp_path, "amount", "1000000.00") is True
    assert vector_accepts(tmp_path, "amount", "1000000.01") is False


def test_a_folder_is_not_a_file() -> None:
    # "analyze data/" must say what is wrong, not crash with IsADirectoryError.
    with pytest.raises(BudgetDataError) as error:
        load_raw("data")
    assert "folder" in str(error.value)


def test_line_with_too_many_values_is_refused() -> None:
    # 7 values under a 6 name header. pandas would quietly use "T001" as the
    # row label and shift every value one column to the left, so the file is
    # refused instead, naming the line.
    delete_if_exists(TMP_TOO_MANY)
    TMP_TOO_MANY.write_text(
        HEADER + "T001,2026-09-01,expense,food,10.00,EUR,extra\n", encoding="utf-8"
    )
    with pytest.raises(BudgetDataError) as error:
        load_raw(TMP_TOO_MANY)
    message = str(error.value)
    assert "line 2 has 7 value(s)" in message
    assert "exactly 6" in message


def test_line_with_too_few_values_is_refused() -> None:
    # 4 values under a 6 name header: the file is refused, because nothing
    # says the two missing values are the last two columns.
    delete_if_exists(TMP_TOO_FEW)
    TMP_TOO_FEW.write_text(HEADER + "T001,2026-09-01,expense,food\n", encoding="utf-8")
    with pytest.raises(BudgetDataError) as error:
        load_raw(TMP_TOO_FEW)
    assert "line 2 has 4 value(s)" in str(error.value)


def test_repeated_column_name_is_refused() -> None:
    # Two columns called amount. pandas does not complain: it renames the
    # second to "amount.1", so every rule reads the first and 99.00 is
    # dropped without a word. Which one was meant is ambiguous, so the file
    # is refused instead of guessed.
    delete_if_exists(TMP_REPEATED_COLUMN)
    TMP_REPEATED_COLUMN.write_text(
        "id,date,kind,category,amount,amount,currency\n"
        "T001,2026-09-01,expense,food,10.00,99.00,EUR\n",
        encoding="utf-8",
    )
    with pytest.raises(BudgetDataError) as error:
        load_raw(TMP_REPEATED_COLUMN)
    assert "twice" in str(error.value)
    assert "amount" in str(error.value)


@pytest.mark.parametrize("reserved", ["row_number", "reason"])
def test_reserved_column_name_is_refused(reserved: str) -> None:
    # row_number and reason are added by the program. A file that already
    # has a column with that name would have its own values overwritten
    # without being told, so it is refused with a message that says so.
    path = Path(f"tests/tmp_test_reserved_{reserved}.csv")
    delete_if_exists(path)
    path.write_text(
        f"id,date,kind,category,amount,currency,{reserved}\n"
        "T001,2026-09-01,expense,food,10.00,EUR,mine\n",
        encoding="utf-8",
    )
    with pytest.raises(BudgetDataError) as error:
        load_raw(path)
    assert reserved in str(error.value)


def test_windows_line_endings_are_read() -> None:
    # A file saved on Windows or exported by Excel ends its lines with
    # \r\n. The \r must not end up inside the currency value.
    delete_if_exists(TMP_CRLF)
    TMP_CRLF.write_bytes(
        (HEADER + "T001,2026-09-01,expense,food,10.00,EUR\n")
        .replace("\n", "\r\n")
        .encode("utf-8")
    )
    valid, invalid = validate_rows(load_raw(TMP_CRLF))
    assert len(invalid) == 0
    assert valid.iloc[0]["currency"] == "EUR"
    assert valid.iloc[0]["amount"] == 10.00


def test_quoted_comma_is_one_value() -> None:
    # A quoted comma is part of the value, so this line has 6 values and the
    # length check must not refuse it. The amount is then invalid (a comma),
    # which is the validation step's job, not the loading step's.
    delete_if_exists(TMP_QUOTED_COMMA)
    TMP_QUOTED_COMMA.write_text(
        HEADER + 'T001,2026-09-01,expense,food,"1,500",EUR\n', encoding="utf-8"
    )
    valid, invalid = validate_rows(load_raw(TMP_QUOTED_COMMA))
    assert len(valid) == 0
    assert "comma" in invalid.iloc[0]["reason"]


def test_file_in_another_encoding_is_reported() -> None:
    # A file saved by Excel as Latin-1: the message must say what to do,
    # not talk about bytes and positions like Python's own error.
    delete_if_exists(TMP_NOT_UTF8)
    TMP_NOT_UTF8.write_bytes(
        (HEADER + "T001,2026-09-01,expense,caf\xe9,10.00,EUR\n").encode("latin-1")
    )
    with pytest.raises(BudgetDataError) as error:
        load_raw(TMP_NOT_UTF8)
    assert "UTF-8" in str(error.value)


def test_blank_line_does_not_shift_row_numbers() -> None:
    # With a blank line on line 3, the second transaction is on line 4.
    # Counting rows instead of lines would call it row 3 and send the user
    # to the wrong line of their file.
    delete_if_exists(TMP_BLANK_LINE)
    TMP_BLANK_LINE.write_text(
        HEADER
        + "T001,2026-09-01,expense,food,10.00,EUR\n"
        + "\n"
        + "T002,2026-09-02,expense,food,-1.00,EUR\n",
        encoding="utf-8",
    )
    df = load_raw(TMP_BLANK_LINE)
    assert df["row_number"].tolist() == [2, 4]
    _, invalid = validate_rows(df)
    assert invalid["row_number"].tolist() == [4]


def test_unambiguous_values_are_cleaned() -> None:
    # Lower case id, spaces around the category, lower case currency:
    # each can only mean one thing, so the row is cleaned and stays valid.
    delete_if_exists(TMP_NEEDS_CLEANING)
    TMP_NEEDS_CLEANING.write_text(
        "id,date,kind,category,amount,currency\n"
        "t001,2026-09-01,expense, Food ,10.00,eur\n",
        encoding="utf-8",
    )
    valid, _ = validate_rows(load_raw(TMP_NEEDS_CLEANING))
    assert len(valid) == 1
    assert valid.iloc[0]["id"] == "T001"
    assert valid.iloc[0]["category"] == "food"
    assert valid.iloc[0]["currency"] == "EUR"
