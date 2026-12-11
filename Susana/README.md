# Personal Budget Manager (Release 2: pandas analysis)

A command-line budget manager. It records income and expenses in a CSV file,
checks every row, and uses pandas to analyse the data: overview, monthly
summary, expense ranking by category, and CSV exports.

Release 1 (add, list, summary, undo) is tagged `practice-1`.

## Setup
Needs uv (https://docs.astral.sh/uv/).

    git clone https://github.com/susanapalauu/budget-manager.git
    cd budget-manager
    uv sync

Commit used for this release: `78d8ecb`

## Commands
All commands accept `--file PATH` before the command name. The default file is
`data/transactions.csv`. Amounts of different currencies are never added together.

    uv run budget --help
    uv run budget add 1500 --kind income --category salary --date 2026-09-01
    uv run budget add 18.50 --category food --date 2026-09-04 --currency USD
    uv run budget list
    uv run budget list --month 2026-09 --category food
    uv run budget summary
    uv run budget undo

New in Release 2:

    uv run budget --file data/sample_valid.csv check
    uv run budget --file data/sample_valid.csv analyze
    uv run budget --file data/sample_valid.csv list --month 2026-09 --category food
    uv run budget --file data/sample_valid.csv export
    uv run budget --file data/sample_valid.csv export --out-dir my_reports

- `check` reports every invalid or duplicate row and exits with code 2 if there is any.
- `analyze` prints the overview, the monthly summary and the expense ranking.
- `list` accepts `--month YYYY-MM`, `--category` and `--kind`, alone or together.
- `export` writes `monthly_summary.csv` and `category_ranking.csv` into
  `exports/` (or the folder given with `--out-dir`).

## Example output
`uv run budget --file data/sample_valid.csv analyze`

    Overview (each currency separately)
    currency  transactions  income  expenses  balance
         EUR            20 3180.00   1667.51  1512.49
         GBP             1   50.00      0.00    50.00
         USD             3  400.00     37.00   363.00

    Monthly summary
    currency year_month  income  expenses  balance
         EUR    2026-09 1620.00    824.36   795.64
         EUR    2026-10 1560.00    843.15   716.85
         GBP    2026-10   50.00      0.00    50.00
         USD    2026-09  400.00     25.00   375.00
         USD    2026-10    0.00     12.00   -12.00

    Expense ranking (share = category total / total expenses of the same currency)
    currency      category  total_expenses  share_of_expenses_pct
         EUR       housing         1300.00                  77.96
         EUR          food          179.00                  10.73
         EUR entertainment           81.50                   4.89
         EUR         other           80.01                   4.80
         EUR     transport           27.00                   1.62
         USD          food           25.00                  67.57
         USD     transport           12.00                  32.43

`uv run budget --file data/sample_invalid.csv check`

    data/sample_invalid.csv: 3 valid rows, 7 invalid rows
      Row 4: duplicate id T002 (already used in Row 3)
      Row 5: date must be a real day written as YYYY-MM-DD, got '2026-09-31'
      Row 6: amount must be > 0, got -12.00
      Row 7: category must be one of food, transport, entertainment, housing, salary, other, got 'shopping'
      Row 8: missing value for: amount, currency
      Row 9: id must look like T001, got 'X008'
      Row 10: currency must be one of EUR, USD, GBP, got 'JPY'

Row numbers are the line numbers in the file (row 1 is the header).

## Sample data
- `data/sample_valid.csv`: 24 valid transactions, September and October 2026,
  income and expenses, five categories, three currencies (EUR, USD, GBP).
- `data/sample_invalid.csv`: 10 data rows with a duplicate id, an impossible
  date, a negative amount, an unknown category, an incomplete row, a bad id
  and an unknown currency.
- `data/sample_transactions.csv`: the small sample from Release 1.

## File protection
- Your original file is never changed by `check`, `list`, `summary`, `analyze` or `export`.
- Invalid rows are reported with a reason. They are not fixed and not deleted.
- `add` and `undo` refuse to run (exit code 2) if the file has invalid rows,
  because saving would remove them. Fix the file first.
- Duplicate ids: the first row with an id is kept. Later rows with the same id
  are reported as invalid. Nothing is deleted from the file.
- A row with more fields than the header makes the whole file unreadable, with
  a clear message (see DESIGN.md for why).
- A missing file, an empty file, a file with missing columns and a file with
  no valid rows each give a clear message. Missing or empty files and missing
  columns exit with code 2.
- Saving is atomic: the new data is written to a `.tmp` file and then moved
  over the old file, so a crash cannot leave a half-written file.
- `export` writes into a separate folder and refuses to write onto the input file.
- `data/transactions.csv` (your own data) is ignored by git.

## Test
    uv run pytest -v

27 tests: 14 from Release 1 (`tests/test_budget.py`) and 13 for Release 2
(`tests/test_analysis.py`). The Release 2 tests use hand-calculated results
for: normal summary, filters, month boundary (2026-09-30 and 2026-10-01),
the smallest amount (0.01), the N/A percentage (a total of 0), every invalid-row message,
unreadable files, missing file, empty dataset, export and read-back, and the
export overwrite protection.

## Interpretation (from data/sample_valid.csv)
- Housing is 77.96% of EUR expenses (1300.00 of 1667.51), so it is the main
  driver of the budget.
- EUR expenses went up from 824.36 in September to 843.15 in October (+18.79),
  but the EUR balance went down from 795.64 to 716.85 because income also fell
  from 1620.00 to 1560.00.
- Limitation: the sample covers only two months, so these are not trends, and
  the USD and GBP data are too small (3 and 1 rows) to say anything about.
  Currencies are not converted, so there is no total across currencies.

## Known limitations
- Amounts are floats rounded to 2 decimals; a real money app would use Decimal.
- Percentages use unrounded totals and are rounded only at the end, so a
  column of percentages can add up to 99.99 or 100.01.
- No currency conversion.
- Undo removes only the last transaction; there is no redo and no editing.
- Dates must be written YYYY-MM-DD.