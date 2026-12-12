# Personal Budget Manager: final team version (Practice 2)

This is the version our group (Jota, Sara, Susana, Tomas, Blas, Emile) chose as the
final version of Practice 2, after reviewing every member's submission in this
repository. It is Emile's submitted Practice 2 code, unchanged. The design
choices behind it are in DESIGN.md and are explained in our presentation (slides and speaker script in `presentation/`).

A command-line budget manager. Release 1 records income and expenses in a CSV
file and checks every value before it is saved. Release 2 adds an analysis with
pandas: it checks the quality of a transaction file, calculates summaries per
month and per category, and exports the reports as CSV files. Amounts in
different currencies are never added together.

## Setup
Needs uv (https://docs.astral.sh/uv/).

    git clone https://github.com/JLSA99/group-projects.git
    cd "group-projects/FINAL TEAM VERSION"
    uv sync

`uv sync` installs pandas and pytest from `uv.lock`.

## Data
Every file uses the Practice 1 schema, with this exact first line:

    id,date,kind,category,amount,currency

| Field | Rule |
|---|---|
| id | `T` plus at least 3 digits, like `T001` (duplicates: see below) |
| date | a real day written as YYYY-MM-DD |
| kind | `expense` or `income` |
| category | `food`, `transport`, `entertainment`, `housing`, `salary`, `other` |
| amount | a plain number greater than 0 with at most 2 decimals, like `18.50`; `kind` gives the direction |
| currency | `EUR`, `USD` or `GBP` |

Unknown values are rejected, never guessed or corrected: `Food`, ` 18.50` (with a
space), `1_000` and `1e3` are reported, not turned into another value. An empty
cell is reported as a missing value. Empty lines are skipped.

| Sample file | What is in it |
|---|---|
| `data/sample_valid.csv` | 24 valid transactions: October and November 2026, EUR and USD, income and expenses, all 6 categories |
| `data/sample_invalid.csv` | 3 valid rows and 9 invalid ones: an exact copy, two rows that share id T004 with different values, 31 November, a negative amount, the amount `abc`, an unknown category, missing values, the currency JPY |
| `data/sample_transactions.csv` | the Release 1 sample, used by the Release 1 tests |

## Release 2: analyse and export

Analyse a supplied file:

    uv run budget --file data/sample_valid.csv analyse

Filter by month and/or category:

    uv run budget --file data/sample_valid.csv analyse --month 2026-10
    uv run budget --file data/sample_valid.csv analyse --category food
    uv run budget --file data/sample_valid.csv analyse --month 2026-10 --category food

Export the monthly summary and the category ranking:

    uv run budget --file data/sample_valid.csv export
    uv run budget --file data/sample_valid.csv export --month 2026-10 --out reports/october

`export` writes `monthly_summary.csv` and `category_ranking.csv` into `reports/`
(or the `--out` folder). It never writes over the transaction file. The exports
made from `data/sample_valid.csv` are in `reports/`.

For every currency separately, `analyse` shows:
- an overview: number of transactions, total income, total expenses and balance;
- a monthly summary: income, expenses and balance for each year-month;
- an expense ranking: total spending per category, highest first, with each
  category's share of the expenses. **Denominator:** the total expenses of the
  same currency in the current view (all data, or the chosen month/category).
  When a currency has no expenses in the view, the share is `N/A`.

### Example

    $ uv run budget --file data/sample_valid.csv analyse
    Data quality: 24 valid transaction(s)
    View: all months, all categories

    Overview per currency
    currency  transactions  income  expenses  balance
         EUR            17 2400.00   1806.13   593.87
         USD             7  550.00     89.38   460.62

    Monthly summary per currency
    currency   month  income  expenses  balance
         EUR 2026-10 1200.00    909.54   290.46
         EUR 2026-11 1200.00    896.59   303.41
         USD 2026-10  300.00     35.49   264.51
         USD 2026-11  250.00     53.89   196.11

    Expenses per category, highest first (share = % of all expenses in that currency in this view)
    currency      category  total_expenses share_of_expenses_pct
         EUR       housing         1440.00                  79.7
         EUR          food          207.15                  11.5
         EUR entertainment           69.00                   3.8
         EUR         other           49.98                   2.8
         EUR     transport           40.00                   2.2
         USD         other           40.00                  44.8
         USD entertainment           30.98                  34.7
         USD          food           18.40                  20.6

    $ uv run budget --file data/sample_valid.csv analyse --month 2026-10 --category food
    ...
    Overview per currency
    currency  transactions  income  expenses  balance
         EUR             3    0.00     97.55   -97.55

### Data quality and messages
- Missing file: `error: data/x.csv does not exist` (exit code 2).
- Empty file, or a file without valid rows: `error: ... has no valid transactions to analyse`.
- Missing column: `error: ...: missing column(s): currency; the first line must be id,date,kind,category,amount,currency, ...`.
- An invalid row is reported with its line number and the reason, and left out of
  the analysis:

      $ uv run budget --file data/sample_invalid.csv analyse
      warning: data/sample_invalid.csv: Row 7: exact copy of row 4 (id T003), counted once (left out, kept in the file)
      warning: data/sample_invalid.csv: Row 8: id T004 is on rows 8, 9 with different values (left out, kept in the file)
      warning: data/sample_invalid.csv: Row 11: date must be a real day written as YYYY-MM-DD, got '2026-11-31' (left out, kept in the file)
      ...
      Data quality: 3 valid transaction(s), 9 row(s) left out (see the warnings above)

- Duplicate ids: an exact copy of a row (all six values the same) is counted once
  and the copy is reported. Rows that share an id but have different values are
  all left out, because there is no way to tell which one is right.
- `analyse` and `export` never change the transaction file.

## Interactive menu (optional, in addition to the commands)

    uv run budget --file data/sample_valid.csv

Running `budget` without a command (or `budget menu`) shows a numbered menu:
add, list, summary, undo, analyse (with an optional month and category) and
export. Each choice asks for its values and then runs the same command as above,
so the rules, messages and files are exactly the same. A wrong answer prints the
error and the menu comes back; nothing invalid is saved. Every change is saved
straight away, so quitting (7, or Ctrl-D) never loses data.

## Release 1 commands

    uv run budget add 1500 --kind income --category salary --date 2026-09-01
    uv run budget add 18.50 --category food --date 2026-09-04
    uv run budget add 9.99 --category entertainment --currency USD
    uv run budget list --category food
    uv run budget summary
    uv run budget undo

Data is saved in `data/transactions.csv` (created on the first add); use
`--file` for another file. `summary` shows totals per currency.
`uv run main.py ...` works the same as `uv run budget ...`.

Invalid rows are never deleted: when `add` or `undo` saves the file, the rows
that were left out are written back unchanged, after the valid rows, so they can
be fixed by hand later. A new transaction never gets the id of a left-out row.

## Tests

    uv run pytest -v

62 tests with explicit expected results:
- `tests/test_analysis.py` (Release 2): normal summaries (`test_overview_normal_case`,
  `test_monthly_summary_keeps_currencies_apart`), a filter
  (`test_filter_by_month_and_category`), boundary cases
  (`test_share_is_na_when_a_currency_has_no_expenses`, a month with only
  expenses), invalid data (`test_invalid_sample_is_reported_and_left_out`,
  `test_missing_column_is_named`, `test_missing_file_and_empty_file_give_clear_errors`)
  and the exports (`test_export_can_be_read_back`,
  `test_export_never_overwrites_the_transaction_file`).
- `tests/test_budget.py` (Release 1): every validation rule and its boundaries,
  save and load, invalid rows kept after a save, duplicate ids, broken files.
- `tests/test_menu.py`: the menu refuses a bad amount and keeps going, saves a
  good one to the file, gives the same analysis as the command, and exports.

## Interpretation (data/sample_valid.csv)
- **Rent dominates spending.** Housing is 1440.00 of the 1806.13 EUR spent, 79.7%.
  Food comes next with 11.5%. Cutting the small categories would change little.
- **Money is saved in both months.** The EUR balance is +290.46 in October and
  +303.41 in November: 593.87 in total, about 24.7% of the 2400.00 EUR income.
  In USD only 89.38 of the 550.00 income was spent (16.3%).
- **Limitation:** this is two months of example data for one person, so it shows
  no trend or season; and EUR and USD are kept apart without an exchange rate, so
  there is no single total of all money.

## Known limitations
- No currency conversion: every total is per currency, and there is no combined total.
- Only EUR, USD and GBP are accepted.
- Amounts are floats rounded to 2 decimals; a real money app would use Decimal.
- Undo removes only the last transaction; there is no redo and no editing.
- When `add` or `undo` saves the file, left-out rows move to the end of the file
  (their values do not change).
- The menu reloads the file for every choice, so the warnings about left-out rows
  are shown again each time.

## AI use
See [AI_DISCLOSURE.md](AI_DISCLOSURE.md).
