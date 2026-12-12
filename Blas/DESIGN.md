# Design rationale

## Release 2 (pandas)

**Cleaning decision: duplicate ids exclude every copy, and nothing is
"fixed".** When two rows share an id (`T003` in rows 4 and 5 of
`data/sample_p2_invalid.csv`), both rows are excluded and reported with
the rows involved. The easy pandas option, `drop_duplicates(keep="first")`,
would keep row 4 just because it comes first, but the file gives no reason
to trust it more than row 5 (they have different dates, categories and
amounts). Keeping one would silently put a possibly wrong amount in the
totals. The same idea applies to every column: the file is read with
`dtype=str, keep_default_na=False`, so pandas does not convert `abc`,
`Food` or an empty cell into something else, and each bad value is reported
with its row number instead of being corrected. Invalid rows are left out
of the analysis, written to `invalid_rows.csv`, and the original file is
never written.

**Architectural choice: a separate `analysis.py` that reuses the Release 1
rules.** The pandas code lives in its own module, which only reads and
calculates (no printing, no argparse), like `services.py` in Release 1. The
CLI adds three commands (`analyse`, `filter`, `export`) that call it. The
validation is not rewritten for pandas: each column is checked with
`Series.map` using the same functions in `validation.py` that the `add`
command uses, so a row that `add` would refuse is also invalid in the
analysis. Only the checks that need the whole table are new and vectorised
(duplicate ids with `duplicated(keep=False)`, missing columns, sums and
groupings). The trade-off is that `map` runs a Python function per value,
which is slower than pure pandas operations, but for a personal budget the
file is small and having **one** definition of "valid" is worth more.

**Money in cents.** After validation, amounts are converted to whole cents
(`int64`) and every sum is done in cents, then divided by 100. This was the
refactor proposed in the Release 1 exit ticket: `0.10 + 0.20` gives exactly
`0.30`.

## Release 1

I split the program into three layers - `cli.py` (what the user types and
sees), `services.py` (the budget rules) and `storage.py` (files) - and put
all the validation in one place, `validation.py`, which is used when a
transaction is created and when a file is loaded. Because `services.py`
never reads files or prints, I can test the rules with plain lists and no
temporary files. The main trade-off is that a file with even one invalid
row is refused as a whole by the commands that write (`add`, `undo`):
skipping bad rows there would let the next save silently delete them from
the user's file. The Release 2 analysis can skip them safely because it
never writes the file.
