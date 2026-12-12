"""Run with: uv run pytest -v"""

from pathlib import Path

import pytest

from budget_manager import cli, services, storage
from budget_manager.validation import check_amount, check_date, check_id

SAMPLE = Path(__file__).parent.parent / "data" / "sample_transactions.csv"
HEADER = "id,date,kind,category,amount,currency\n"


def write_csv(path: Path, *rows: str) -> Path:
    """A CSV file with the normal header and these rows."""
    path.write_text(HEADER + "".join(row + "\n" for row in rows), encoding="utf-8")
    return path


def run(*args: str) -> int:
    """Run the command line like `uv run budget ...` and return the exit code."""
    try:
        cli.main(list(args))
    except SystemExit as stop:
        return stop.code
    return 0


# Normal case and boundaries


def test_summary_normal_case():
    ts = services.add([], "1000", "income", "salary", "2026-09-01")
    ts = services.add(ts, "18.50", "expense", "food", "2026-09-02")
    ts = services.add(ts, "1.50", "expense", "food", "2026-09-03")
    assert services.summarize(ts) == {
        "EUR": {
            "income": 1000.0,
            "expenses": 20.0,
            "balance": 980.0,
            "by_category": {"food": 20.0},
        }
    }


@pytest.mark.parametrize("text", ["0", "-5", "abc", "1.005", "inf", "nan", ""])
def test_bad_amounts_are_rejected(text):
    with pytest.raises(ValueError):
        check_amount(text)


@pytest.mark.parametrize("text", [" 18.50", "18.50 ", "1_000", "1e3", "+5", "18."])
def test_ambiguous_amounts_are_rejected_not_fixed(text):
    # float() would quietly accept every one of these and save a different text
    with pytest.raises(ValueError, match="amount must be a plain number like 18.50"):
        check_amount(text)


def test_empty_cell_is_reported_as_missing(tmp_path):
    path = write_csv(
        tmp_path / "t.csv",
        "T001,2026-09-01,expense,food,,EUR",  # line 2: the amount cell is empty
        "T002,2026-09-02,expense,,4.00,EUR",  # line 3: the category cell is empty
    )
    good, errors, left_out = storage.load(path)
    assert good == []
    assert errors == ["Row 2: missing value for amount", "Row 3: missing value for category"]
    assert len(left_out) == 2  # still written back on the next save


def test_smallest_amount_is_accepted():
    assert check_amount("0.01") == 0.01


def test_unknown_category_is_rejected():
    with pytest.raises(ValueError, match="category must be one of"):
        services.add([], "10", "expense", "shopping", "2026-09-01")


def test_unknown_kind_is_rejected():
    with pytest.raises(ValueError, match="kind must be one of"):
        services.add([], "10", "spending", "food", "2026-09-01")


@pytest.mark.parametrize(
    "text", ["2026-09-31", "2026-02-29", "20260904", "2026-W36-5", "04/09/2026", ""]
)
def test_bad_dates_are_rejected(text):
    with pytest.raises(ValueError, match="date must be"):
        check_date(text)


def test_leap_day_is_accepted():
    assert check_date("2028-02-29") == "2028-02-29"


@pytest.mark.parametrize("text", ["", "T", "T1", "X001", "001", "T00a"])
def test_bad_ids_are_rejected(text):
    with pytest.raises(ValueError, match="id must look like T001"):
        check_id(text)


# Saving and loading


def test_save_and_load_give_back_the_same(tmp_path):
    ts = services.add([], "18.50", "expense", "food", "2026-09-04")
    path = tmp_path / "t.csv"
    storage.save(path, ts)
    assert storage.load(path) == (ts, [], [])


def test_undo_is_saved_to_the_file(tmp_path):
    path = tmp_path / "t.csv"
    ts = services.add([], "5", "expense", "food", "2026-09-04")
    ts = services.add(ts, "7", "expense", "food", "2026-09-05")
    ts, removed = services.undo_last(ts)
    storage.save(path, ts)
    assert removed.id == "T002"
    assert storage.load(path)[0] == ts


def test_undo_with_nothing_left_fails():
    with pytest.raises(ValueError, match="nothing to undo"):
        services.undo_last([])


def test_sample_data_reports_each_bad_row():
    good, errors, left_out = storage.load(SAMPLE)
    assert [t.id for t in good] == ["T001", "T002", "T003", "T005"]
    # rows 10 and 11 both use T009 with different values, so both are left out
    assert [e.split(":")[0] for e in errors] == [
        "Row 5",
        "Row 7",
        "Row 8",
        "Row 9",
        "Row 10",
        "Row 11",
        "Row 12",
        "Row 13",
        "Row 14",
    ]
    assert len(left_out) == len(errors)


# Malformed files


def test_short_and_long_rows_are_reported_not_crashing(tmp_path):
    path = write_csv(
        tmp_path / "t.csv",
        "T001,2026-09-01,expense,food",  # line 2: two values missing
        "T002",  # line 3: only an id
        "T003,2026-09-03,expense,food,4.00,EUR,extra",  # line 4: one value too many
        "T004,2026-09-04,expense,food,4.00,EUR",  # line 5: fine
    )
    good, errors, _ = storage.load(path)
    assert [t.id for t in good] == ["T004"]
    assert errors == [
        "Row 2: missing value for amount, currency",
        "Row 3: missing value for date, kind, category, amount, currency",
        "Row 4: too many values, expected 6: id, date, kind, category, amount, currency",
    ]


def test_exact_copy_is_counted_once(tmp_path):
    path = write_csv(
        tmp_path / "t.csv",
        "T001,2026-09-01,expense,food,4.00,EUR",
        "T001,2026-09-01,expense,food,4.0,EUR",  # the same values (4.0 is 4.00)
    )
    good, errors, left_out = storage.load(path)
    assert [t.id for t in good] == ["T001"]
    assert errors == ["Row 3: exact copy of row 2 (id T001), counted once"]
    assert left_out == [["T001", "2026-09-01", "expense", "food", "4.0", "EUR"]]


def test_same_id_with_different_values_is_left_out(tmp_path):
    path = write_csv(
        tmp_path / "t.csv",
        "T001,2026-09-01,expense,food,4.00,EUR",
        "T001,2026-09-02,expense,food,5.00,EUR",
        "T002,2026-09-03,expense,food,6.00,EUR",
    )
    good, errors, _ = storage.load(path)
    assert [t.id for t in good] == ["T002"]
    assert errors == [
        "Row 2: id T001 is on rows 2, 3 with different values",
        "Row 3: id T001 is on rows 2, 3 with different values",
    ]


def test_row_number_is_the_line_in_the_file(tmp_path):
    path = write_csv(
        tmp_path / "t.csv",
        "T001,2026-09-01,expense,food,4.00,EUR",
        "",
        "T002,2026-09-02,expense,food,-1,EUR",
    )
    assert storage.load(path)[1] == ["Row 4: amount must be > 0, got -1"]


def test_wrong_header_stops_with_a_clear_error(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("ID,Date,Kind,Category,Amount,Currency\n", encoding="utf-8")
    with pytest.raises(ValueError, match="first line must be id,date,kind"):
        storage.load(path)


def test_file_that_is_not_utf8_gives_a_clear_error(tmp_path):
    path = tmp_path / "t.csv"
    row = "T001,2026-09-01,expense,café,4.00,EUR\n"
    path.write_bytes(HEADER.encode("utf-8") + row.encode("latin-1"))
    with pytest.raises(ValueError, match="not UTF-8"):
        storage.load(path)


def test_excel_csv_utf8_file_loads(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text(HEADER + "T001,2026-09-01,expense,food,4.00,EUR\n", encoding="utf-8-sig")
    assert len(storage.load(path)[0]) == 1


# The command line


def test_add_keeps_invalid_rows_in_the_file(tmp_path):
    path = tmp_path / "t.csv"
    path.write_bytes(SAMPLE.read_bytes())
    _, errors_before, left_out_before = storage.load(path)
    assert (
        run(
            "--file",
            str(path),
            "add",
            "5",
            "--category",
            "food",
            "--date",
            "2026-09-20",
        )
        == 0
    )
    good, errors_after, left_out_after = storage.load(path)
    assert good[-1].amount == 5.0  # the new transaction was saved
    assert len(errors_after) == len(errors_before) == 9  # still reported, nothing fixed
    assert left_out_after == left_out_before  # every invalid row is still in the file


def test_undo_keeps_invalid_rows_in_the_file(tmp_path):
    path = tmp_path / "t.csv"
    path.write_bytes(SAMPLE.read_bytes())
    _, _, left_out_before = storage.load(path)
    assert run("--file", str(path), "undo") == 0
    good, _, left_out_after = storage.load(path)
    # T005 was the last valid row, so undo removed it
    assert [t.id for t in good] == ["T001", "T002", "T003"]
    assert left_out_after == left_out_before


def test_new_id_does_not_reuse_an_id_that_was_left_out(tmp_path):
    path = write_csv(
        tmp_path / "t.csv",
        "T001,2026-09-01,expense,food,4.00,EUR",
        "T007,2026-09-02,expense,food,-1,EUR",  # invalid, left out, but still in the file
    )
    assert run("--file", str(path), "add", "5", "--category", "food") == 0
    good, _, _ = storage.load(path)
    assert good[-1].id == "T008"


def test_negative_amount_saves_nothing(tmp_path, capsys):
    path = tmp_path / "t.csv"
    assert run("--file", str(path), "add", "-5", "--category", "food") == 2
    assert "amount must be > 0" in capsys.readouterr().err
    assert not path.exists()


def test_list_with_unknown_category_is_an_error(tmp_path, capsys):
    path = write_csv(tmp_path / "t.csv", "T001,2026-09-01,expense,food,4.00,EUR")
    assert run("--file", str(path), "list", "--category", "shoping") == 2
    assert "category must be one of" in capsys.readouterr().err
