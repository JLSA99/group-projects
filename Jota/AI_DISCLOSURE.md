# AI Disclosure

I used Grok (xAI) to guide me on the code I have to write and help me understand each row thats why I added comments so that I could complete Practice 2 accordingly.

## What the tool generated or modified
- `analysis.py` (load + validation + overview + monthly summary + ranking + percentages + filter)
- `cli.py` (analyse, filter and export commands)
- `storage.py` (JSON loader with revalidation)
- `tests/test_budget.py` (the five new tests)
- The sample CSV files and the three documentation files

## What I personally designed / changed
- I decided the overall structure (keep the existing `models.py` and `validation.py`, add a separate analysis module).
- I chose the sample data categories and the exact numbers.
- I verified every function by running the commands and the tests myself.
- I corrected the rounding-to-zero issue in `validation.py` after the Practice 1 feedback.

## Two concrete checks I performed

1. **Monthly summary**  
   Input: `data/sample_transactions.csv`  
   Expected: two rows (2026-09 and 2026-10) with income/expenses/balance.  
   Actual: exactly those two rows appeared and the numbers matched a manual calculation.  
   No correction needed.

2. **Invalid-row handling**  
   Input: `data/sample_invalid.csv`  
   Expected: several rows marked invalid + a duplicate-ID warning.  
   Actual: the function returned the invalid rows with clear reasons and reported the duplicate ID.  
   No correction needed.

## How the key parts work (in my own words)

- **Monthly grouping**: I create a `year_month` column by taking the first 7 characters of the date (`YYYY-MM`), then use `groupby` on currency + year_month to sum income and expenses separately.
- **Category percentage**: I first get the total expenses per currency, then for each category I compute `100 * category_total / currency_total`. If the currency total is zero I return “N/A”.
- **Invalid-row handling**: Every row is passed to the existing `validate_transaction` function. If it raises `ValueError` I keep the original row and store the error message in a `reason` column. The original file is never modified.