"""
loading.py - Reading the transactions CSV into a pandas DataFrame.

This is the first step of the pandas version: it only reads the file and
checks its SHAPE (the file exists, it is not empty, it has rows, and it
has the required columns). It does not check the values: that is the next
step's job.

It never prints and never asks for input: when something is wrong it raises
BudgetDataError with a message, and cli.py decides how to show it.

Every value is loaded as text, exactly as it is written in the file. pandas
does not turn "1800.00" into a number or an empty cell into NaN, so nothing
is corrected silently: the validation step sees the original value and can
report it.

What is inside:
- REQUIRED_COLUMNS: the six columns the file must have.
- BudgetDataError: the error for a problem with the input file.
- scan_lines(path): reads the file with the csv module and returns the
  header as it is really written, plus the real line number and the number
  of values of every data record.
- load_raw(path): reads the file and returns a DataFrame of text, plus a
  row_number column with the line number in the file.
- validate_rows(raw): checks every value with the same rules as
  validation.py and splits the rows into (valid, invalid).
- add_problem(problems, mask, message): internal helper of validate_rows.

Tools used:
- pathlib.Path, .exists() and .is_file().
- A custom exception class that inherits from Exception.
- raise and try / except with specific errors only.
- csv.reader and its .line_num, to count the values of every line.
- pd.read_csv with dtype=str and keep_default_na=False.
- A list comprehension to build REQUIRED_COLUMNS from FIELDS.
- set difference and sorted() to find the missing columns.
- Adding a column computed from df.index.
- Boolean masks combined with & | ~ instead of a for loop over rows.
- .str.strip(), .str.lower(), .str.upper(), .str.fullmatch() on a column.
- .isin(), pd.to_datetime(errors="coerce"), .isna(), .astype(float).
- .duplicated(keep="first") and groupby(...).transform("first").
"""

import csv
from pathlib import Path

import pandas as pd

from budget_manager.models import FIELDS
from budget_manager.validation import (
    CURRENCIES,
    EXPENSE_CATEGORIES,
    INCOME_CATEGORIES,
    KINDS,
    MAX_AMOUNT,
)

# The six columns the file must have: the same names and order as
# models.FIELDS, without subcategory, which is optional in this version.
# Reusing FIELDS keeps the column names in ONE place.
REQUIRED_COLUMNS: list[str] = [field for field in FIELDS if field != "subcategory"]


class BudgetDataError(Exception):
    """A problem with the input file that the user can fix (missing, empty, wrong columns)."""


def scan_lines(path: Path) -> tuple[list[str], list[int], list[int]]:
    """Return (header, line_numbers, field_counts) of a CSV file.

    The csv module is used instead of pandas on purpose: it gives the REAL
    line number of each record (.line_num), and how many values that line
    really has. pandas cannot answer either question once it has fitted the
    values into columns.

    Blank lines are skipped, because pandas skips them too: without that,
    the two would disagree about which line a row came from.

    The header is returned on its own, as it is really written in the file.
    pandas cannot be asked for it: when a name appears twice it renames the
    second one (`amount` and `amount.1`), so by then the repeat is invisible.
    The two lists hold one item per data record, the header excluded.
    """
    header: list[str] = []
    line_numbers: list[int] = []
    field_counts: list[int] = []
    # newline="": the csv module handles the line endings itself (manual 7.3).
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        for number, values in enumerate(reader):
            if number == 0:
                header = values
                continue
            if values == []:
                continue
            # .line_num is the last physical line of the record, which is
            # the line a person sees in their editor.
            line_numbers.append(reader.line_num)
            field_counts.append(len(values))
    return header, line_numbers, field_counts


def load_raw(path: str | Path) -> pd.DataFrame:
    """Read the CSV at path as text and add row_number (raise BudgetDataError if it cannot be used)."""
    path = Path(path)

    # 1. The file must exist. Checking first gives a clearer message than
    #    the FileNotFoundError that pandas would raise.
    if not path.exists():
        raise BudgetDataError(
            f"File not found: {path.name}. Check the path, or create the file "
            f"with the header {','.join(REQUIRED_COLUMNS)}."
        )

    # 2. A folder also "exists", so `analyze data/` would reach pandas and
    #    crash with IsADirectoryError. Name the real problem instead.
    if not path.is_file():
        raise BudgetDataError(
            f"{path} is a folder, not a CSV file. Give the path of the file "
            f"itself, for example {path}/sample_valid.csv."
        )

    # 3. dtype=str: every column is read as text, so "1800.00" stays "1800.00"
    #    and "T001" or "2026-09-01" are never guessed as another type.
    #    keep_default_na=False: empty cells stay "" instead of becoming NaN,
    #    and words like "NA" or "null" stay as written. Validation decides.
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError:
        # 4. A 0 byte file has not even a header line.
        raise BudgetDataError(
            f"The file {path.name} is empty. Its first line must be the header "
            f"{','.join(REQUIRED_COLUMNS)}."
        )
    except UnicodeDecodeError:
        # 5. A file saved in another encoding (for example Excel's Latin-1).
        #    Python's own message talks about bytes and positions, which
        #    says nothing to the person who has to fix the file.
        raise BudgetDataError(
            f"The file {path.name} is not UTF-8 text, so it cannot be read. "
            f"Save it again as CSV UTF-8 and try once more."
        )
    except pd.errors.ParserError as problem:
        # 6. A file that is not a table at all (for example a .xlsx renamed
        #    to .csv), where even the columns cannot be found.
        raise BudgetDataError(
            f"The file {path.name} is not a readable CSV file: {problem}"
        )
    except OSError as problem:
        # 7. No permission to read it, a broken link, a disk error.
        raise BudgetDataError(f"The file {path.name} could not be read: {problem}")

    # 8. A header but no rows below it.
    if len(df) == 0:
        raise BudgetDataError(
            f"The file {path.name} has no transactions: it only has the header line."
        )

    # 9. Every required column must be there. The set difference finds ALL
    #    the missing ones at once, so the user fixes the header in one go.
    #    Extra columns (like subcategory) are allowed.
    missing = set(REQUIRED_COLUMNS) - set(df.columns)
    if missing:
        raise BudgetDataError(
            f"The file {path.name} is missing these columns: "
            f"{', '.join(sorted(missing))}. The first line must be the six names "
            f"separated by commas: {','.join(REQUIRED_COLUMNS)}."
        )

    # 10. Every line must have as many values as the header has names.
    #     A line with MORE values makes pandas quietly use the first value as
    #     the row label instead of as the id, so every value of that line
    #     lands in the wrong column; a line with FEWER values leaves the last
    #     columns empty, and the program would blame the wrong column. In
    #     both cases pandas cannot know which value belongs to which column,
    #     so the file is refused as a whole instead of guessing (DESIGN.md).
    header, line_numbers, field_counts = scan_lines(path)

    # 10a. A name must not appear twice in the header. pandas does not
    #      complain: it renames the second one to "amount.1" and every rule
    #      then silently reads the first, so one of the two columns is
    #      dropped without a word. Which one was meant is ambiguous, and
    #      ambiguous data is reported, never guessed (DESIGN.md).
    seen: set[str] = set()
    repeated_names: set[str] = set()
    for name in header:
        if name in seen:
            repeated_names.add(name)
        seen.add(name)
    repeated = sorted(repeated_names)
    if repeated:
        raise BudgetDataError(
            f"The file {path.name} has the same column name twice: "
            f"{', '.join(repeated)}. Give every column its own name, so it is "
            f"clear which one holds the value."
        )

    # 10b. Two names are added by the program itself: row_number (the line a
    #      row came from) and reason (why a row was rejected). A file that
    #      already uses them would have its own values quietly overwritten.
    reserved = sorted(set(header) & {"row_number", "reason"})
    if reserved:
        raise BudgetDataError(
            f"The file {path.name} uses a column name the program needs for "
            f"itself: {', '.join(reserved)}. Rename it, for example to "
            f"'{reserved[0]}_original', so your own values are not overwritten."
        )

    expected = len(header)
    wrong = [
        (line, count)
        for line, count in zip(line_numbers, field_counts)
        if count != expected
    ]
    if wrong:
        # Only the first three, so a badly broken file does not print
        # hundreds of lines; the count says how many there are in total.
        shown = "; ".join(
            f"line {line} has {count} value(s)" for line, count in wrong[:3]
        )
        more = "" if len(wrong) <= 3 else f" (and {len(wrong) - 3} more)"
        raise BudgetDataError(
            f"The file {path.name} has {len(wrong)} line(s) with the wrong number "
            f"of values: {shown}{more}. Every line must have exactly {expected} "
            f"value(s), like the header. A comma inside a value must be quoted, "
            f'for example "Rent, July".'
        )

    # 11. The line number in the file, for error messages. scan_lines gives
    #     the real one, so a blank line in the middle of the file does not
    #     shift every number after it.
    if len(line_numbers) == len(df):
        df["row_number"] = line_numbers
    else:
        # A record spread over several lines by a quoted newline: fall back
        # to counting rows. Row 1 is the header, so the first row is 0 + 2.
        df["row_number"] = df.index + 2

    # 12. The checked DataFrame, every value still as text.
    return df


def add_problem(problems: pd.Series, mask: pd.Series, message: str | pd.Series) -> None:
    """Add message to the rows where mask is True, after any problem they already have."""
    # A row that already has a problem gets "; " first, so two problems
    # read "kind ...; currency ..." and both are listed.
    problems.loc[mask & (problems != "")] += "; "
    # message can be one text for every row, or a Series with one text per
    # row (for example with the value that was received).
    problems.loc[mask] += message


def validate_rows(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Check every row of raw (from load_raw) and return (valid, invalid).

    The rules are the same as validation.py (Practice 1) and use its
    constants, so both practices share one set of rules. There is no for
    loop over the rows: each rule is a boolean mask, one True or False per
    row, computed on a whole column at once.

    Steps:
    1. Work on a copy and clean only what is unambiguous: spaces around
       every value, kind and category in lower case, id and currency in
       upper case.
    2. problems is a Series with one text per row, "" at the start. Each
       rule builds a mask and adds its message where the mask is True, so
       a row with two problems lists both.
    3. Duplicate ids, with the same policy as Practice 1: only rows with no
       other problem count as "seen". The first copy of an id stays valid,
       and every later copy is invalid with "duplicate id T001 (first seen
       on row 2)". keep="first" marks only the later copies; keep=False
       would mark the first one too and lose a correct transaction just
       because a later row repeats its id. A row that is already invalid
       does not count, because it will not be loaded, so it cannot take an
       id away from a correct row further down.
    4. Split: valid = the cleaned rows with problems == "", invalid = the
       ORIGINAL text of the rows with a problem, plus a reason column.
    5. Only then convert the valid date to a real date and amount to a
       float: every valid value is known to convert without an error.

    It never prints: the caller decides how to show the invalid rows.
    """
    # 1. A copy, so raw (and the original text for invalid) is never changed.
    clean = raw.copy()

    # Cleaning, not correcting: " Food " and "food" or "eur" and "EUR" can
    # only mean one thing, so changing them hides nothing. Values that could
    # mean two things (like "18,50" or a negative amount) are never changed:
    # they are reported below. Same rule as validation.py.
    text_columns = [column for column in clean.columns if column != "row_number"]
    for column in text_columns:
        clean[column] = clean[column].str.strip()
    # Upper case id, so "t001" is accepted as "T001", like validation.validate_id.
    clean["id"] = clean["id"].str.upper()
    clean["kind"] = clean["kind"].str.lower()
    clean["category"] = clean["category"].str.lower()
    clean["currency"] = clean["currency"].str.upper()

    # 2. One text per row, "" means "no problem yet". Same index as clean,
    #    so each mask lines up with the right row.
    problems = pd.Series("", index=clean.index)

    # An empty value gets one clear message ("kind is required") and is not
    # checked by the other rules of its column.
    is_empty = {column: clean[column] == "" for column in REQUIRED_COLUMNS}
    for column in REQUIRED_COLUMNS:
        add_problem(problems, is_empty[column], f"{column} is required")

    # id: T plus 3 digits, same pattern as validation.validate_id.
    # [0-9] instead of \d, so digits of other alphabets are rejected.
    bad_id = ~is_empty["id"] & ~clean["id"].str.fullmatch(r"T[0-9]{3}")
    add_problem(problems, bad_id, "id must look like T001, got '" + clean["id"] + "'")

    # kind: expense or income.
    kind_ok = clean["kind"].isin(KINDS)
    bad_kind = ~is_empty["kind"] & ~kind_ok
    add_problem(
        problems, bad_kind, "kind must be expense or income, got '" + clean["kind"] + "'"
    )

    # category: allowed for ITS kind, so "income + food" is rejected.
    # list(...) of a dictionary gives its keys, the category names.
    # It is only checked when the kind is valid: with an unknown kind we
    # cannot know which list applies (the kind already has its message).
    allowed_category = (
        (clean["kind"] == "expense") & clean["category"].isin(list(EXPENSE_CATEGORIES))
    ) | (
        (clean["kind"] == "income") & clean["category"].isin(list(INCOME_CATEGORIES))
    )
    bad_category = ~is_empty["category"] & kind_ok & ~allowed_category
    add_problem(
        problems,
        bad_category,
        "category '" + clean["category"] + "' is not valid for " + clean["kind"],
    )

    # currency: EUR, USD or GBP.
    bad_currency = ~is_empty["currency"] & ~clean["currency"].isin(CURRENCIES)
    add_problem(
        problems,
        bad_currency,
        "currency must be one of "
        + ", ".join(sorted(CURRENCIES))
        + ", got '"
        + clean["currency"]
        + "'",
    )

    # date: two checks, like validation.validate_date.
    # - The shape YYYY-MM-DD: pd.to_datetime alone accepts "2026-9-1",
    #   which Practice 1 rejects.
    # - The date exists: errors="coerce" gives NaT (Not a Time) instead of
    #   an error when it does not, for example 2026-02-30.
    date_shape_ok = clean["date"].str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
    dates = pd.to_datetime(clean["date"], format="%Y-%m-%d", errors="coerce")
    bad_date = ~is_empty["date"] & (~date_shape_ok | dates.isna())
    add_problem(
        problems,
        bad_date,
        "date must be a real date as YYYY-MM-DD, got '" + clean["date"] + "'",
    )

    # amount: same checks and order as validation.validate_amount, and only
    # the first one that fails is reported. amount_pending is "not reported
    # yet": it gets smaller after each check, so one row never gets two
    # amount messages. Every message starts with "amount".
    amount = clean["amount"]
    amount_pending = ~is_empty["amount"]

    # A comma is never changed into a dot: "1,500" could be 1.5 or 1500.
    has_comma = amount_pending & amount.str.contains(",", regex=False)
    add_problem(
        problems,
        has_comma,
        "amount must use a dot for decimals and no commas, like 18.50, got '" + amount + "'",
    )
    amount_pending = amount_pending & ~has_comma

    # The shape of a plain number. It rejects "abc", "1e3", "nan", "inf".
    bad_shape = amount_pending & ~amount.str.fullmatch(r"-?[0-9]+(\.[0-9]+)?")
    add_problem(problems, bad_shape, "amount must be a number like 18.50, got '" + amount + "'")
    amount_pending = amount_pending & ~bad_shape

    # Only the rows still pending are turned into numbers; the others
    # become NaN with .where, so .astype(float) never fails.
    numbers = amount.where(amount_pending).astype(float)

    # Negative amounts are rejected, never made positive.
    not_positive = amount_pending & (numbers <= 0)
    add_problem(problems, not_positive, "amount must be > 0, got " + amount)
    amount_pending = amount_pending & ~not_positive

    too_big = amount_pending & (numbers > MAX_AMOUNT)
    add_problem(problems, too_big, f"amount must be at most {MAX_AMOUNT}, got " + amount)
    amount_pending = amount_pending & ~too_big

    # At most 2 decimals: rejected, never rounded.
    too_many_decimals = amount_pending & ~amount.str.fullmatch(r"-?[0-9]+(\.[0-9]{1,2})?")
    add_problem(problems, too_many_decimals, "amount can have at most 2 decimals, got " + amount)

    # 3. Duplicate ids, only among the rows with no other problem.
    #    The rows keep their file order, so "first" is the first in the file.
    candidates = clean.loc[problems == ""]
    is_duplicate = candidates["id"].duplicated(keep="first")
    # For every row, the row_number of the first row with the same id.
    first_seen = candidates.groupby("id")["row_number"].transform("first")
    duplicates = candidates.loc[is_duplicate]
    # These rows had no problem, so the message is set, not added.
    problems.loc[duplicates.index] = (
        "duplicate id "
        + duplicates["id"]
        + " (first seen on row "
        + first_seen.loc[duplicates.index].astype(str)
        + ")"
    )

    # 4. Split. .copy() makes two independent DataFrames, so adding a
    #    column to one never changes raw or clean.
    valid = clean.loc[problems == ""].copy()
    invalid = raw.loc[problems != ""].copy()
    invalid["reason"] = problems.loc[problems != ""]

    # 5. Real types, only for the valid rows.
    valid["date"] = pd.to_datetime(valid["date"], format="%Y-%m-%d")
    valid["amount"] = valid["amount"].astype(float)

    return valid, invalid
