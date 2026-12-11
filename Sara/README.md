<div align="center">

# 💶 Personal Budget Manager

**Release 2 · Practice 2 · Python I**

![Python](https://img.shields.io/badge/Python-3.12%2B-004481?style=for-the-badge&logo=python&logoColor=white)
![uv](https://img.shields.io/badge/run_with-uv-1464A5?style=for-the-badge)
![Tests](https://img.shields.io/badge/tests-136_passing-2DCCCD?style=for-the-badge)
![Dependencies](https://img.shields.io/badge/dependencies-pandas-072146?style=for-the-badge)

Practice 2: the personal budget manager, now analyzing a CSV file of
transactions with pandas.

</div>

> [!TIP]
> **Try it in one minute:** `uv sync` → `uv run budget analyze data/sample_valid.csv`
> Tests: `uv run pytest`

## Setup

Requirements: Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/ferreirasara-cpu/Practice-2-Personal-Budget-Manager-pandas
cd Practice-2-Personal-Budget-Manager-pandas
uv sync
```

`uv sync` installs pandas and pytest from `pyproject.toml`.

## The data

The input is a CSV file whose first line has these six columns, separated by
commas:

```
id,date,kind,category,amount,currency
```

All six are required; if any is missing the file is refused with one message
that lists every missing column. A `subcategory` column is optional and
ignored by the analysis, so Practice 1 files still load.

The header must also give every column its own name. A name written twice
(two `amount` columns) is refused: pandas would silently rename the second to
`amount.1` and read only the first, dropping a value without saying so, and
which one was meant is ambiguous. The names `row_number` and `reason` are
reserved, because the program adds them itself when it reports a bad row.

Every line must also have exactly as many values as the header has names. A
line with more or fewer values is refused by naming the line, because pandas
cannot know which value belongs to which column: with one value too many it
reads the `id` as the row label and shifts every other value one column to
the left. A comma that belongs inside a value must be quoted (`"Rent, July"`).

Every value is read as text, then checked row by row with the same rules as
`validation.py` in Practice 1. Spaces around a value are removed, and `kind`
and `category` are written in lower case, `id` and `currency` in upper case,
because those changes have only one possible meaning. Anything else that is
wrong is never fixed: the row is excluded and reported with its row number
and the reason.

| Column | Rule | Example |
|---|---|---|
| id | `T` and 3 digits (0 to 9); a repeated id keeps the first valid row | `T001` |
| date | `YYYY-MM-DD`, and the date must exist (`2026-02-30` is rejected) | `2026-09-04` |
| kind | `expense` or `income` | `expense` |
| category | one of the categories of that kind: expense `food`, `transport`, `home`, `leisure`, `health`, `shopping`; income `salary`, `other_income` | `food` |
| amount | a plain number with a dot for decimals, greater than 0, at most 1,000,000, at most 2 decimals | `18.50` |
| currency | `EUR`, `USD` or `GBP` | `EUR` |

## Commands

```bash
uv run budget analyze FILE
uv run budget filter FILE [--month YYYY-MM] [--category NAME] [--currency CODE]
uv run budget export FILE [--out-dir DIR]
uv run budget
```

`uv run budget` with no command opens the Practice 1 menu, as before
(`uv run budget menu` does the same).

Exit codes, so a script can check whether a command worked:

| Code | Meaning |
|---|---|
| 0 | it worked |
| 1 | a problem with the data or the arguments' values: a missing file, missing columns, a ragged line, a month like `2026-13`, an output folder that is a file. One line on stderr starting with `error:`, never a Python traceback |
| 2 | the command line itself is wrong: an unknown command, or a missing or extra argument. This comes from `argparse`, and 2 is the usual Unix code for a usage error |

**Analyze:** an overview per currency, a monthly summary and the ranking of
expense categories.

```
$ uv run budget analyze data/sample_valid.csv

  Overview per currency
  ─────────────────────
currency  transactions  income  expenses  balance
     EUR            20 3720.00   1894.29  1825.71
     USD             2  700.00      0.00   700.00

  Monthly summary
  ───────────────
currency year_month  income  expenses  balance
     EUR    2026-09 1800.00    913.90   886.10
     EUR    2026-10 1920.00    980.39   939.61
     USD    2026-09  200.00      0.00   200.00
     USD    2026-10  500.00      0.00   500.00

  Category ranking
  ────────────────
Share of total expenses in the same currency
currency  category  total_expenses  share_of_currency_expenses_pct
     EUR      home         1300.00                           68.63
     EUR      food          327.50                           17.29
     EUR  shopping           89.99                            4.75
     EUR   leisure           77.00                            4.06
     EUR transport           55.50                            2.93
     EUR    health           44.30                            2.34
USD: no expenses, shares N/A
```

**Filter:** the transactions that match every filter given, then their
overview. The filters can be combined; a wrong value (for example month
`2026-5` or category `pets`) is an error, while a correct filter with no
matches just says so.

```
$ uv run budget filter data/sample_valid.csv --month 2026-09 --category food

  Matching transactions (4)
  ─────────────────────────
  id       date    kind category  amount currency
T003 2026-09-04 expense     food   45.50      EUR
T005 2026-09-10 expense     food   62.30      EUR
T008 2026-09-22 expense     food   54.20      EUR
T009 2026-09-30 expense     food   28.00      EUR

  Overview per currency
  ─────────────────────
currency  transactions  income  expenses  balance
     EUR             4    0.00    190.00  -190.00
```

```
$ uv run budget filter data/sample_valid.csv --currency usd

  Matching transactions (2)
  ─────────────────────────
  id       date   kind     category  amount currency
T020 2026-09-15 income other_income  200.00      USD
T021 2026-10-15 income       salary  500.00      USD

  Overview per currency
  ─────────────────────
currency  transactions  income  expenses  balance
     USD             2  700.00      0.00   700.00
```

**Export:** writes the two reports as CSV files (the folder is `exports` unless
`--out-dir` says otherwise).

```
$ uv run budget export data/sample_valid.csv
  ✔ Monthly summary written to exports/monthly_summary.csv
  ✔ Category ranking written to exports/category_ranking.csv
```

**Invalid rows** are listed first, and the analysis continues with the valid
ones:

```
$ uv run budget analyze data/sample_invalid.csv
7 rows were invalid and excluded:
  row 4: duplicate id T001 (first seen on row 2)
  row 5: date must be a real date as YYYY-MM-DD, got '2026-02-30'
  row 6: amount must be > 0, got -20.00
  row 7: amount must be a number like 18.50, got 'abc'
  row 8: category 'pets' is not valid for expense
  row 9: currency must be one of EUR, GBP, USD, got 'JPY'
  row 10: category is required
```

## Exports

| File | Columns | One row per |
|---|---|---|
| `monthly_summary.csv` | currency, year_month, income, expenses, balance | currency and month |
| `category_ranking.csv` | currency, category, total_expenses, share_of_currency_expenses_pct | currency and expense category, biggest first |

Money and shares are written with 2 decimals (`1800.00`, not `1800.0`). A
currency with no expenses gets one ranking row with category
`(no expenses)`, total `0.00` and share `N/A`: nothing is divided by zero,
and inside the program the shares stay numbers, so `N/A` is only written in
the file a person reads.

The input is never overwritten: if an output file is the input file, the
export stops with an error before writing anything. Each file is written to a
temporary file first and then swapped in, so a crash halfway never leaves a
broken report.

[`examples/exports/`](examples/exports/) has the two reports made from
`data/sample_valid.csv`, so they can be read without running anything.

## How it works

Each file has one job. `loading.py`, `analysis.py` and `exporting.py` never
print and never ask for input: they return DataFrames or raise errors. Only
`cli.py` talks to the user, so every function can be tested with an assert.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "arial", "lineColor": "#1464A5", "primaryTextColor": "#072146"}}}%%
flowchart LR
    CSV[("input CSV<br/>data/sample_valid.csv")] -->|read as text| LOAD["loading.py<br/>load_raw, validate_rows"]
    LOAD -->|valid rows| ANA["analysis.py<br/>overview, monthly_summary,<br/>category_ranking, filter"]
    ANA -->|summary tables| EXP["exporting.py<br/>export_reports"]
    EXP -->|writes| OUT[("exports/<br/>monthly_summary.csv<br/>category_ranking.csv")]
    U([User]) -->|analyze, filter, export| CLI["cli.py<br/>the only file that prints"]
    CLI -.->|calls| LOAD
    CLI -.->|calls| ANA
    CLI -.->|calls| EXP
    CLI -->|tables, invalid rows, errors| U

    classDef user fill:#2DCCCD,stroke:#072146,color:#072146
    classDef cli fill:#072146,stroke:#072146,color:#FFFFFF
    classDef logic fill:#004481,stroke:#072146,color:#FFFFFF
    classDef storage fill:#1973B8,stroke:#072146,color:#FFFFFF
    classDef data fill:#D4EDFC,stroke:#1464A5,color:#072146
    class U user
    class CLI cli
    class LOAD,ANA logic
    class EXP storage
    class CSV,OUT data
```

The reasons behind these choices are in [DESIGN.md](DESIGN.md).

## Tests

```bash
uv run pytest
```

Run it from the project folder: the tests open the sample files by relative
path (`data/sample_valid.csv`) and write their temporary files into `tests/`,
which `.gitignore` keeps out of Git.

| File | What it checks |
|---|---|
| `tests/test_core.py` | the 27 Practice 1 tests: validation, saving, import, reports, limits, undo |
| `tests/test_loading.py` | 65 tests: missing, empty, header only, folder, non-UTF-8, ragged and Windows-line-ending files, missing, repeated and reserved column names, every invalid row with its reason, cleaning, real types, the amount boundary, and 45 that check the two rule sets agree |
| `tests/test_analysis.py` | 28 tests: overview, monthly summary, ranking and shares, ties, filters, month boundaries, three currencies kept apart |
| `tests/test_exporting.py` | 8 tests: both reports read back, N/A row, input never overwritten, nested and invalid output folders, no temporary files left |
| `tests/test_cli.py` | 8 tests: the commands called like a user would, exit codes, error messages, and that no broken input prints a traceback |

The expected values come from [tests/EXPECTED.md](tests/EXPECTED.md),
calculated by hand from the sample rows, not with the program under test.

## Sample files

| File | What it contains | Why |
|---|---|---|
| `data/sample_valid.csv` | 22 valid rows over September and October 2026: 20 in EUR, 2 in USD | the boundary rows T009 (2026-09-30) and T010 (2026-10-01) test the month split; USD has income only, so its shares must be N/A without dividing by zero |
| `data/sample_invalid.csv` | 2 valid rows and 7 invalid ones | one row per problem: a repeated id, a date that does not exist, a negative amount, a text amount, an unknown category, an unknown currency and an empty category |
| `data/sample_transactions.csv` | the Practice 1 sample, 7 valid and 11 invalid rows | still used by `tests/test_core.py` and by the menu's import option |

## How the three key parts work

### Monthly grouping

A month on its own is not enough: September 2026 and September 2027 are
different months and must never be added together. So `monthly_summary`
first builds one text key that holds both the year and the month, on a copy
of the data so the caller's DataFrame is never changed:

```python
df["year_month"] = df["date"].dt.strftime("%Y-%m")   # 2026-09-04 -> "2026-09"
```

The grouping key is then `["currency", "year_month"]`, currency first,
because euros and dollars are never added together either. Grouping that by
`kind` as well gives the sum of `amount` for every (currency, month, kind)
combination, and `unstack` moves `kind` up into columns, so each row becomes
one currency-month with an `income` and an `expense` column:

```python
sums = df.groupby(["currency", "year_month", "kind"])["amount"].sum()
totals = sums.unstack(fill_value=0)
```

The two steps after it are the ones that are easy to miss. `unstack` only
creates the columns it has actually seen, so a month with income and no
expenses has no `expense` column at all and `totals["expense"]` would raise
a `KeyError` — in the sample that is USD, which has no expenses in either
month. `reindex(columns=["income", "expense"], fill_value=0)` makes both
columns exist always. `balance` is then simply `income - expenses`, and the
money is rounded to 2 decimals only at the end, so no rounding error is
carried into the subtraction. `test_income_only_does_not_crash` is the test
that guards this.

Dates are real `datetime` values by this point, not text, which is why
`.dt.strftime` works: `validate_rows` converts them, but only for the rows
it has already accepted.

### Category percentage

In `category_ranking`, the share of each category is its total divided by
the total expenses of its own currency:

```python
currency_total = ranking.groupby("currency")["total_expenses"].transform("sum")
```

`.sum()` would give one row per currency (EUR 1894.29). `.transform("sum")`
gives the same currency total back on every row instead, so it lines up with
`total_expenses` and the two columns can be divided row by row. For the sample:

```
currency  category  total_expenses  currency_total
     EUR      food          327.50         1894.29
     EUR    health           44.30         1894.29
     EUR      home         1300.00         1894.29
     EUR   leisure           77.00         1894.29
     EUR  shopping           89.99         1894.29
     EUR transport           55.50         1894.29
```

So home is 1300.00 / 1894.29 × 100 = 68.63. **The denominator is the total
expenses of that one currency** (1894.29 for EUR), not of the whole file, so
the shares of one currency add up to 100. Grouping by currency is what keeps
EUR and USD apart: a single total of every expense would add euros and
dollars together.

A currency with no expenses at all would mean dividing by zero. It never
happens, because the ranking only contains rows built from expenses, so such
a currency simply has no rows: there is nothing to divide. The currency is
not forgotten either — `currencies_without_expenses` finds it by comparing
the set of all currencies with the set of currencies that have an expense,
and `N/A` is written for it at the moment of printing or exporting. Inside
the program the shares stay numbers, so they can still be sorted and
compared. `test_currency_without_expenses` checks both halves of this.

### Invalid-row handling

Nothing is ever corrected or deleted: an invalid row is excluded from the
analysis, reported with its line number and reason, and left untouched in
the original file (`test_input_file_is_not_changed` reads the file's bytes
before and after to prove it).

`validate_rows` checks the whole column at once instead of looping over
rows. Each rule produces a boolean mask — one `True` or `False` per row —
and the messages are collected in a `problems` Series that starts empty for
every row:

```python
bad_currency = ~is_empty["currency"] & ~clean["currency"].isin(CURRENCIES)
add_problem(problems, bad_currency, "currency must be one of ...")
```

Three details make the output readable. A row with two faults lists both,
because `add_problem` appends with `"; "` instead of overwriting. An empty
value gets one message (`kind is required`) and is skipped by the other
rules of its column, so it is not also told that `''` is not a valid kind.
And the amount rules run in order on a shrinking `amount_pending` mask, so
`-20.00` is reported once as "must be > 0" rather than four times.

Duplicate ids are handled last, and only among the rows that have no other
problem. `duplicated(keep="first")` keeps the first copy valid and rejects
the later ones, with `groupby("id")["row_number"].transform("first")`
supplying the "first seen on row 2" part of the message. `keep=False` was
rejected as an alternative: it marks the first copy too, which would throw
away a correct transaction just because a later row repeats its id. Rows
that are already invalid are excluded from the duplicate check, because
they will not be loaded, so they cannot take an id away from a good row
further down.

The split at the end is what keeps the original data safe:

```python
valid   = clean.loc[problems == ""].copy()   # cleaned, converted to real types
invalid = raw.loc[problems != ""].copy()     # the ORIGINAL text, plus a reason
```

`valid` holds the cleaned rows, converted only now to real dates and floats
— safe, because every value in them is already known to convert. `invalid`
is taken from `raw`, so what is reported back is exactly the text that is in
the file, not a cleaned version of it (`test_invalid_row_keeps_original_text`).

## One test explained

`test_ranking_currencies_are_separate` in `tests/test_analysis.py` writes a
small file with two expenses:

```
T001,2026-09-01,expense,food,30.00,EUR
T002,2026-09-02,expense,food,10.00,USD
```

It expects the share column to be `[100.0, 100.0]`: each expense is all of
its own currency's spending. If the program divided by the total of every
expense (40), the result would be 75 and 25, which would mean euros and
dollars were mixed. Replacing the `transform` line with that single total
makes this test fail, which shows the test really guards the rule.

## Known limitations

- Amounts are floats, so sums can carry tiny errors; every result is rounded
  to 2 decimals.
- Only EUR, USD and GBP are accepted.
- Currencies are never converted, so EUR and USD totals and shares cannot be
  compared with each other.
- Categories are fixed in `validation.py`; adding one means editing the code.
- One user and one CSV file; there is no database and no sharing between
  users.
- In the Practice 1 menu, the row numbers in the quarantine file
  (`transactions.rejected.csv`) refer to the file as it was when it was
  loaded; after the file is saved again, the rows move.

## More documents

- [DESIGN.md](DESIGN.md): the design decisions and the alternatives I rejected.
- [INTERPRETATION.md](INTERPRETATION.md): two findings from the reports and one limitation.
- [AI_DISCLOSURE.md](AI_DISCLOSURE.md): how AI was used.

## Reviewed version
**Commit identifier:** `baf11cc55bcc42044c4f9877492f2abb3bae4722`
(tag `practice-2-submission`). The commit after it only adds this line to the README; the code, tests and data are identical.

The version to assess is the commit tagged **`practice-2-submission`** on
`main`. To check out exactly that version:

```bash
git clone https://github.com/ferreirasara-cpu/Practice-2-Personal-Budget-Manager-pandas
cd Practice-2-Personal-Budget-Manager-pandas
git checkout practice-2-submission
```

The tag is the commit identifier: it points at one specific commit on `main`
and does not move. To print that commit's hash and see exactly what is in it:

```bash
git rev-parse --short practice-2-submission
git show --stat practice-2-submission
```

### Where each stage starts and ends

The history is tagged, so each stage can be checked out and compared:

| Tag | What it marks |
|---|---|
| `practice-1-baseline` | Practice 1 as submitted |
| `feedback-and-setup` | after the Practice 1 feedback, with pandas and pytest added |
| `my-own-work-assisted-by-ai` | the end of my own work on Practice 2 |
| `ai-adversarial-review` | the final review, which is AI work, not mine |

```bash
# exactly what the AI changed in the final review, and nothing else
git log  my-own-work-assisted-by-ai..ai-adversarial-review --oneline --no-merges
git diff my-own-work-assisted-by-ai..ai-adversarial-review
```

[AI_DISCLOSURE.md](AI_DISCLOSURE.md) explains both uses of AI and lists that
review commit by commit.
