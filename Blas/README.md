# Budget Manager - Release 2 (pandas)

A command-line tool to record income and expenses (Release 1, Practice 1)
and to **analyse a transactions CSV file with pandas** (Release 2,
*Programming with Python - Practice 2: Personal Budget Manager with pandas*).

Release 2 reads a CSV file, checks its quality (columns, invalid rows,
duplicate ids), calculates an overview, a monthly summary and a category
ranking with percentages **separately for each currency**, lets you filter
by year-month and/or category, and exports the reports as CSV files.

**Reviewed commit:** `9ebae2b` (Release 2 code, tests, data, exports and final AI disclosure; the next commit only records this id)
(see "Submission" at the end).

## 1. Setup

1. Install Python 3.10 or newer.
2. Open a terminal **inside the `budget-manager` folder** (the one that
   contains `budget.py`).
3. Install pandas (the only dependency; Release 1 commands do not need it):

```
python -m venv .venv
.venv\Scripts\activate            # Windows   (Linux/macOS: source .venv/bin/activate)
python -m pip install -r requirements.txt
```

Tested with Python 3.10 + pandas 2.3 and Python 3.13 + pandas 3.0.
(Windows: use `python`; if it does not work, try `py`.)

## 2. Data format and validation rules

Every file uses the Practice 1 schema, one transaction per row:

```
id,date,kind,category,amount,currency
T001,2026-10-01,income,salary,2500.00,EUR
```

Practice 1 already stored its data in CSV, so Release 2 reads the same files
directly (no JSON adapter needed). The rules are the same ones the `add`
command uses (`validation.py`), so both releases agree on what is valid:

| Column | Rule | Example of an invalid value |
|---|---|---|
| (all) | The six columns must exist; missing ones are named in the error | header `id,date,amount` |
| (all) | No empty values | `T012,2026-10-13,expense,food,,EUR` |
| `id` | `T` + at least 3 digits, **unique** in the file | `X17`, a second `T003` |
| `date` | `YYYY-MM-DD` and a real calendar day | `2026-02-30`, `10/16/2026` |
| `kind` | `income` or `expense` | `refund` |
| `category` | one of `food, housing, transport, utilities, entertainment, health, salary, other` (lower case) | `gambling`, `Food` |
| `amount` | a finite number > 0 with at most 2 decimals | `abc`, `-15.00`, `0`, `inf`, `18.505` |
| `currency` | `EUR`, `USD` or `GBP` | `JPY`, `eur` |

What the program does with bad data:

- **Invalid rows are excluded from the analysis and listed with their row
  number and every reason** (row 1 is the header). Nothing is corrected
  automatically: `Food` is not turned into `food`, `10/16/2026` is not
  guessed as a date.
- **Duplicate ids:** *all* rows that share an id are excluded and reported
  (`duplicate id T003 (rows 4, 5); all copies excluded`). The program cannot
  know which copy is the right one, so it does not silently keep the first.
- **The original file is only read, never modified.** The invalid rows are
  also exported to `invalid_rows.csv` so you can fix them.
- Missing file, empty file, header without rows, missing columns, a row
  with too many fields, or no valid rows at all: clear message and exit
  code 1, no analysis.

## 3. Release 2 commands (pandas)

All the analysis commands accept the global `--file` option (before the
command) and the filters `--month YYYY-MM` and `--category NAME`.

| Command | What it does |
|---|---|
| `analyse` | Data-quality report + overview + monthly summary + expense ranking with percentages |
| `filter` | The transactions of a year-month and/or category, with their totals and ranking (at least one filter is required) |
| `export` | Writes `monthly_summary.csv`, `category_ranking.csv` and `invalid_rows.csv` to `--out` (default `reports/`) |

### Analysing a supplied file

```
python budget.py --file data/sample_p2_transactions.csv analyse
```

```
File: data/sample_p2_transactions.csv
Rows read: 24 | valid: 24 | invalid (excluded): 0
Selection: all valid transactions (24 transaction(s))

== Overview (per currency) ==
currency  transactions total_income total_expenses balance
     EUR            19      7650.00        3405.85 4244.15
     USD             5       300.00         146.00  154.00

== Monthly summary ==
year_month currency  transactions  income expenses balance
   2026-10      EUR             7 2500.00  1164.10 1335.90
   2026-11      EUR             8 2650.00  1184.00 1466.00
   2026-11      USD             3  300.00    67.80  232.20
   2026-12      EUR             4 2500.00  1057.75 1442.25
   2026-12      USD             2    0.00    78.20  -78.20

== Expense ranking by category (share = category expenses / total expenses of the same currency) ==
currency  rank      category total_expenses currency_total_expenses share_of_expenses_pct
     EUR     1       housing        2550.00                 3405.85                 74.87
     EUR     2          food         355.70                 3405.85                 10.44
     EUR     3 entertainment         216.50                 3405.85                  6.36
     EUR     4     utilities         160.05                 3405.85                  4.70
     EUR     5     transport          83.60                 3405.85                  2.45
     EUR     6        health          40.00                 3405.85                  1.17
     USD     1          food          61.00                  146.00                 41.78
     USD     2 entertainment          60.00                  146.00                 41.10
     USD     3     transport          25.00                  146.00                 17.12
```

**Percentage denominator:** the total expenses *of the same currency* in
the analysed rows (after the filters), shown in the column
`currency_total_expenses`. Income is not part of the denominator. If that
total is 0 (for example `--category salary`), the share is shown as `N/A`
instead of dividing by zero.

**Currencies are never added together.** Every total, balance and
percentage has one row per currency.

The file with mistakes (results on stdout, problems on stderr):

```
python budget.py --file data/sample_p2_invalid.csv analyse
```

```
Rows read: 18 | valid: 3 | invalid (excluded): 15
error: 15 invalid row(s) were excluded from the analysis. The original file was NOT changed:
error: Row 4: duplicate id T003 (rows 4, 5); all copies excluded
error: Row 5: duplicate id T003 (rows 4, 5); all copies excluded
error: Row 6: date '2026-02-30' is not a real calendar day
error: Row 7: date must be YYYY-MM-DD (got '10/16/2026')
error: Row 8: amount must be a number (got 'abc')
...
error: Row 17: currency must be one of EUR, USD, GBP (got 'JPY')
error: Row 18: id must look like T001 (got 'X17')
```

### Filtering transactions

```
python budget.py --file data/sample_p2_transactions.csv filter --month 2026-11 --category food
python budget.py --file data/sample_p2_transactions.csv filter --category entertainment
python budget.py --file data/sample_p2_transactions.csv analyse --month 2026-12
```

```
Selection: month 2026-11 and category food (2 transaction(s))

== Transactions ==
 row   id       date    kind category amount currency
  11 T010 2026-11-05 expense     food 110.25      EUR
  15 T014 2026-11-16 expense     food  42.80      USD

== Totals of the selection (per currency) ==
currency  transactions total_income total_expenses balance
     EUR             1         0.00         110.25 -110.25
     USD             1         0.00          42.80  -42.80
...
```

### Exporting the reports

```
python budget.py --file data/sample_p2_transactions.csv export --out reports
python budget.py --file data/sample_p2_transactions.csv export --month 2026-11 --out reports/2026-11
python budget.py --file data/sample_p2_invalid.csv export --out reports/invalid_sample
```

```
Exported: reports/monthly_summary.csv
Exported: reports/category_ranking.csv
Exported: reports/invalid_rows.csv
```

Exported columns:

- `monthly_summary.csv`: `year_month, currency, transactions, income, expenses, balance`
- `category_ranking.csv`: `currency, rank, category, total_expenses, currency_total_expenses, share_of_expenses_pct`
- `invalid_rows.csv`: `row, id, date, kind, category, amount, currency, reason`

The export refuses to write a report over the original transaction file
(exit code 2). The example exports of both sample files are in `reports/`.

## 4. Release 1 commands (still available)

```
python budget.py add 18.50 --category food
python budget.py add 42.80 --category food --currency USD
python budget.py list --month 2026-10
python budget.py summary
python budget.py undo
python budget.py backup
python budget.py validate
```

| Command | What it does | Useful options |
|---|---|---|
| `add AMOUNT` | Adds a transaction | `--category` (required), `--kind expense\|income`, `--date YYYY-MM-DD`, `--currency EUR\|USD\|GBP` |
| `list` | Shows transactions | `--month`, `--category`, `--kind`, `--format text\|json` |
| `summary` | Income, expenses, balance and expenses per category, **one block per currency** | `--month`, `--format text\|json` |
| `undo` | Removes the last transaction and rewrites the file | |
| `backup` | Timestamped, verified copy of the data file | `--folder`, `--keep N`, `--format json` |
| `validate` | Strict check: lists every bad row (Release 1 rules) | |

The default data file is `data/transactions.csv`. Release 1 commands that
write (`add`, `undo`) refuse to touch a file with any invalid row. Changes
in Release 2: `USD` and `GBP` are accepted, and `summary` (and its JSON
output, now `{currency: summary}`) is calculated per currency.

Exit codes: `0` success, `1` data/file problem, `2` invalid input.

## 5. Tests

```
python -m unittest discover -s tests -v
```

64 tests: 38 in `tests/test_budget_manager.py` (Release 1) and 26 in
`tests/test_analysis.py` (Release 2). The expected numbers were
calculated by hand from the sample file and are written in the tests:

| Required test | Test (in `tests/test_analysis.py`) | Expected result |
|---|---|---|
| Normal summary | `TestNormalSummary.test_overview_per_currency` | EUR income 7650.00, expenses 3405.85, balance 4244.15; USD expenses 146.00 |
| Filter | `TestFilter.test_month_and_category_filter` | 2026-11 + food -> T010 (110.25 EUR) and T014 (42.80 USD) |
| Boundary | `TestBoundaries.test_zero_expenses_gives_na_not_division_by_zero` | `--category salary` -> denominator 0.00, share `N/A` |
| Invalid data | `TestInvalidData.test_invalid_sample_reasons` | 3 valid, 15 invalid; both T003 rows excluded with the duplicate message |
| Export/read-back | `TestExport.test_export_then_read_back` | 5 monthly rows, first expenses 1164.10; first ranking row housing 74.87 |

Other tests: currencies never added, cents exact (0.10 + 0.20 = 0.30),
month edges (31 Oct / 1 Nov), missing file, empty file, header only,
missing columns, too many fields, the original file unchanged after
`analyse` and `export`, and export refusing to overwrite the source.
The result of the last run is in `tests/test_results.txt`.

## 6. Interpretation of the sample data

Based on `data/sample_p2_transactions.csv` (`analyse` output above):

1. **Housing dominates spending:** 2550.00 of 3405.85 EUR of expenses,
   **74.87 %** of all EUR spending. Food is a distant second (355.70 EUR,
   10.44 %). Reducing any other category would change the budget much less
   than the rent.
2. **The EUR budget saves more than half of its income:** the balance is
   positive every month (1335.90, 1466.00 and 1442.25 EUR), 4244.15 EUR in
   total, i.e. 4244.15 / 7650.00 = **55.5 %** of the EUR income.
   By contrast, USD in December has only expenses (balance **-78.20 USD**):
   the trip money from November is being spent.

**Limitation:** the data is a small, hand-made sample of 24 transactions
over less than three months (December only goes to the 8th, so December
looks cheaper than it will be). There is also no exchange rate, so the
program cannot give one overall balance for EUR and USD together.

## 7. Project layout

```
budget-manager/
├── README.md, DESIGN.md, AI_DISCLOSURE.md, EXIT_TICKET.md, requirements.txt
├── budget.py                    # launcher: python budget.py ...
├── data/
│   ├── sample_p2_transactions.csv    # Release 2: 24 valid rows, 3 months, EUR + USD
│   ├── sample_p2_invalid.csv         # Release 2: 18 rows, 15 invalid cases
│   ├── sample_valid_transactions.csv # Release 1 samples
│   └── sample_transactions.csv
├── reports/                     # example exports (sample + invalid_sample)
├── src/budget_manager/
│   ├── models.py                # schema and allowed values
│   ├── validation.py            # one rule per column (used by add AND analysis)
│   ├── services.py              # Release 1 rules: add, undo, filter, summarize
│   ├── storage.py               # Release 1 files: load/save CSV, lock, backup
│   ├── analysis.py              # Release 2: pandas load, checks, reports, export
│   └── cli.py                   # argparse, printing, exit codes
└── tests/                       # test_budget_manager.py, test_analysis.py
```

## 8. Scheduling the backup (cron / Task Scheduler)

These instructions did not change from Release 1.


Schedulers do not use your terminal's folder or PATH, so always use
**absolute paths** (replace the examples with your own).

Linux / macOS (cron, every day at 02:00):

```
0 2 * * * /home/blas/budget-manager/.venv/bin/python /home/blas/budget-manager/budget.py --file /home/blas/budget-manager/data/transactions.csv backup >> /home/blas/budget-manager/backup.log 2>&1
```

Windows (Task Scheduler, action "Start a program"):

```
Program:   C:\Users\blas-\AppData\Local\Programs\Python\Python314\python.exe
Arguments: C:\Users\blas-\budget-manager\budget.py --file C:\Users\blas-\budget-manager\data\transactions.csv backup
```

(Without a virtual environment, use the full path of your `python`.)
Test the exact command by hand once before scheduling it.

### Backup failure checklist

| Question | Answer in this tool |
|---|---|
| What does the exit code mean? | 0 = backup made and verified; 1 = problem (lock held, bad data file, no file); 2 = bad usage |
| Retry? | No automatic retry. A backup is safe to run again (it never overwrites), so the scheduler may retry **once** later. |
| Two runs at once? | Prevented by `transactions.csv.lock`; the second run exits with code 1. |
| Timeout? | None in Release 1. The scheduler should kill a job that runs more than a few minutes (the file is tiny). |
| Who is alerted? | Nobody automatically. Errors are written to stderr, and the cron example saves them in `backup.log`: check it. |
| Old backups? | Only the newest 5 are kept (`--keep`). |

## 9. Known limitations

- Exchange rates are not supported: totals are given per currency and
  there is no combined balance. Only EUR, USD and GBP are accepted.
- Validation is strict and never guesses: `Food`, ` food` (with a space) or
  `10/16/2026` are reported as invalid even if a human understands them.
- All copies of a duplicated id are excluded, even if one of them is
  correct. The user must fix the id in the file and run again.
- A row with more fields than the header (e.g. an unquoted comma inside a
  value) stops the analysis: the program cannot know which field is extra.
- The reports are recalculated from the whole file every time (fine for a
  personal budget; a very large file would need chunked reading).
- `export` overwrites previous reports in the same `--out` folder (never the
  transaction file itself).
- Release 1 limits still apply: amounts are stored as text/float in the
  file (Release 2 sums them as whole cents), ids are `max id + 1`, a crash
  can leave a stale `.lock` file, and `undo` has no redo.

## 10. Submission

Before submitting:

```
python -m unittest discover -s tests -v
python budget.py --file data/sample_p2_transactions.csv export --out reports
python budget.py --file data/sample_p2_invalid.csv export --out reports/invalid_sample
git add -A
git commit -m "Budget Manager - Release 2 (pandas analysis)"
git rev-parse --short HEAD        # write this id at the top of this README
git commit -am "Record reviewed commit id"
git push
```
