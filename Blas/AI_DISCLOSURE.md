# AI disclosure

## 1. How I worked and what the AI produced

I developed Release 2 in continuous collaboration with **Claude
(Anthropic)**, an AI assistant I also used in Release 1. I directed the
work: I gave it the Practice 2 brief and my Release 1 code, decided how the
program should behave, and reviewed, ran and verified every step. Claude
wrote the code drafts, which I then checked and asked to correct.

Files written with the assistant:

- **New:** `src/budget_manager/analysis.py` (loading with pandas, column and
  row checks, duplicate ids, overview, monthly summary, category ranking,
  filters, export), `tests/test_analysis.py` (26 tests),
  `data/sample_p2_transactions.csv`, `data/sample_p2_invalid.csv`,
  `requirements.txt` and the example exports in `reports/`.
- **Modified:** `cli.py` (commands `analyse`, `filter`, `export`; `summary`
  per currency), `services.py` (`currency` filter, `currencies_in`),
  `models.py` (EUR, USD, GBP), two Release 1 tests whose expected result
  changed because USD is now valid, one new Release 1 test, and the
  documents (README, DESIGN, this file).

## 2. Why I used it and what I decided

I used it to extend Release 1 faster and to get a complete set of tests,
so that I could spend my time on the decisions, on checking the numbers and
on understanding the pandas operations. My decisions:

- keep CSV (no JSON adapter) because Release 1 already used CSV;
- exclude **all** copies of a duplicated id instead of keeping the first;
- never correct values (`Food`, `10/16/2026` stay invalid);
- percentage denominator = total expenses of the same currency, `N/A`
  when it is 0;
- sum money in whole cents (the refactor from my Release 1 exit ticket).

How I verified it: I ran the commands in the README and the 64 tests, and
checked the sample totals by hand (see the comments in
`tests/test_analysis.py`).

## 3. Two AI outputs that were checked and corrected

**Example 1 - a row with too many fields.**
- *Input:* a CSV with the six-column header and the row
  `T001,2026-10-01,expense,food,5.00,EUR,extra` (7 fields).
- *Expected:* the program says the row is broken and does not analyse it.
- *Actual (plain `pd.read_csv`, checked while writing `load_csv`):* no error. pandas used the
  first field as the index and shifted every value one column to the left
  (`T001` disappeared and `id` became `2026-10-01`). With `index_col=False`
  it only printed a warning and dropped the extra field.
- *Correction:* `find_long_rows()` reads the file first with the `csv`
  module and stops with `row(s) 2 have more fields than the header` (exit
  code 1). The check runs *before* `read_csv`, because running it after
  still showed the pandas warning. Test:
  `test_row_with_too_many_fields_is_refused`.

**Example 2 - the category ranking and the exported percentage.**
- *Input:* `analyse` and `export` on `data/sample_p2_transactions.csv`.
- *Expected:* a ranking of spending (housing 2550.00, 74.87 %; food 355.70,
  10.44 %; ...; utilities 160.05 / 3405.85 = 4.70 %) and percentages with
  2 decimals in the CSV.
- *Actual (first version):* the ranking also listed `salary` and `other`
  with 0.00 spending and 0.00 %, because every category was grouped, not
  only expenses; and `category_ranking.csv` contained `4.7` and `41.1`
  instead of `4.70` and `41.10` (the column mixes numbers and `N/A`, so
  `float_format` was not applied).
- *Correction:* only categories with spending are ranked (zero rows are
  kept only when the whole currency has no expenses, so the `N/A` is still
  visible), and the share is written as text with 2 decimals before
  export. Tests: `test_category_ranking_and_percentage`,
  `test_export_then_read_back`, `test_export_writes_na_as_text`.

## 4. How it works, in my own words

- **Monthly grouping:** after validation the date text is converted and a column months is made.
  Then I group by month and currency and sum the columns "incomes" and "expenses" (each
  amount is put in one of them depending on kind). The balance is income
  minus expenses, still in cents, and everything is divided by 100 at the
  end. Grouping by "currency" too is what keeps EUR and USD apart.
- **Category percentage:** I take only the expense amounts, group by
  currency and category, and with groupby ("currency").transform("sum")
  each row gets the total expenses of its currency. The share is
  category total / currency total * 100, (rounded to 2 decimals). If the
  currency total is 0 the share is N/A, so there is no division by zero.
- **Invalid rows:** every column is checked with the Release 1 function for
  that column "map"), and the ids with "duplicated(keep=False)". All the
  messages of a row are joined in a "reason" column. Rows with an empty
  reason are valid; the others are printed on stderr with their row number,
  exported to "invalid_rows.csv" and left out of the totals. The file
  itself is never changed.
