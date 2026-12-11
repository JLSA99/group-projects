# Personal Budget Manager (Release 2)

A command-line budget manager. Release 1 records income and expenses in a CSV file,
checks every value before it is saved, and shows a summary per category.
Release 2 (Practice 2) adds a pandas analysis: it checks a transaction file, reports
bad rows, and gives an overview, a monthly summary, an expense ranking with each
category's share, a filtered view, and CSV exports. Every total is per currency.

Assessed version: commit `586e8ae` (see "Submission" at the end).

## Setup
Needs uv (https://docs.astral.sh/uv/).

    git clone https://github.com/tmllo/budget-manager.git
    cd budget-manager
    uv sync

## Run (Release 1: record transactions)
    uv run budget --help
    uv run budget add 1500 --kind income --category salary --date 2026-09-01
    uv run budget add 18.50 --category food --date 2026-09-04
    uv run budget list
    uv run budget list --category food
    uv run budget summary
    uv run budget undo

`uv run main.py ...` works the same as `uv run budget ...`.
Data is saved in data/transactions.csv (created on the first add).

## Run (Release 2: analyse a file with pandas)
These commands only read the file. They never change it.

    uv run budget --file data/release2_valid.csv check
    uv run budget --file data/release2_valid.csv analyse
    uv run budget --file data/release2_valid.csv filter --month 2026-11
    uv run budget --file data/release2_valid.csv filter --category food
    uv run budget --file data/release2_valid.csv filter --month 2026-11 --category food
    uv run budget --file data/release2_valid.csv export --out-dir reports

`export` writes `reports/monthly_summary.csv` and `reports/expense_ranking.csv`
(examples of both are in the repo). It refuses to write over the transaction file.

Part of the `analyse` output:

    Overview (per currency)
    currency  transactions  income  expenses  balance
         EUR            21  4350.0   2013.08  2336.92
         USD             3    60.0     63.25    -3.25

The share in the expense ranking is: category expenses / total expenses in the same
currency x 100. Income is not in the denominator. If total expenses are 0, it shows N/A.

Bad rows are listed with their row number and reason, and left out of the analysis:

    $ uv run budget --file data/release2_invalid.csv check
    8 invalid row(s) left out of the analysis (the file is not changed):
      Row 4: duplicate id T003 (appears 2 times)
      Row 5: duplicate id T003 (appears 2 times)
      Row 6: date must be YYYY-MM-DD, got '2026-11-31'
      Row 7: amount must be > 0, got -8.75
      ...

A missing file, a missing column or an empty file each get a clear message (exit code 2 for errors).

## Example (Release 1)
    $ uv run budget add -5 --category food
    error: amount must be > 0, got -5          (exit code 2, nothing saved)

## Sample data
- `data/release2_valid.csv`: 24 valid transactions, October and November 2026,
  income and expenses, 5 categories, EUR and USD.
- `data/release2_invalid.csv`: a duplicate id, an impossible date (31 November),
  a negative amount, a text amount, `nan`, an unknown category and an unknown currency.
- `data/sample_transactions.csv`: the Release 1 sample, unchanged.

Release 1 sample:
data/sample_transactions.csv has 5 valid rows and 4 invalid ones
(negative amount, unknown category, 31 November, amount 0):

    uv run budget --file data/sample_transactions.csv summary

Each invalid row is reported as "Row N: ..." and skipped.
Commands that would change a file with invalid rows (add, undo) are refused, so bad rows are never deleted silently.

## Test
    uv run pytest -v

## Known limitations
- Currencies allowed: EUR, USD, GBP. Amounts are never converted between currencies.
- Release 1 `summary` refuses files with more than one currency; use `analyse` for those.
- A duplicated id makes every copy invalid; the user must decide which one is right.
- Amounts are floats rounded to 2 decimals; a real money app would use Decimal.
- Undo removes only the last transaction; there is no redo.
- No editing of an existing transaction.

## Interpretation of the sample data
- Housing is 71.53% of EUR spending (1,440.00 of 2,013.08), so rent is by far the biggest cost.
- EUR expenses went up from 974.59 in October to 1,038.49 in November (+6.6%),
  so the monthly balance fell from 1,275.41 to 1,061.51.
- Limitation: the data is a small made-up sample of one person over two months, and
  the USD part has only 3 transactions, so none of this shows a real trend.

## Submission
Assessed commit: `586e8ae`. Before submitting I ran `uv run pytest -v`
and every command in this README.
