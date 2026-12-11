# Personal Budget Manager (Practice 2 – pandas)

Extends the Practice 1 Budget Manager with pandas-based analysis of income and expenses.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Commands

All commands are run from the project root with `PYTHONPATH=src`.

```bash
# Full analysis
PYTHONPATH=src python -m budget_manager.cli data/sample_transactions.csv analyse

# Filter by year-month and/or category
PYTHONPATH=src python -m budget_manager.cli data/sample_transactions.csv filter --year-month 2026-09
PYTHONPATH=src python -m budget_manager.cli data/sample_transactions.csv filter --category food

# Export monthly summary and expense ranking as CSV
PYTHONPATH=src python -m budget_manager.cli data/sample_transactions.csv export
```

Exported files go into a `reports/` folder (`reports/monthly_summary.csv` and `reports/category_ranking.csv`) and never overwrite the original CSV.

If the same id appears more than once, the first valid row is kept and later rows with that id are reported as invalid.

## Tests

```bash
PYTHONPATH=src python -m unittest tests/test_budget.py -v
```

## Sample data

- `data/sample_transactions.csv` – 22 rows (20 valid after validation)
- `data/sample_invalid.csv` – contains duplicate ID, invalid date and invalid amount

## Known limitations

- Only EUR is supported.
- Categories are limited to the list defined in `models.py`.
- Tiny positive amounts that round to zero are rejected.

## Interpretation

### Two numerical findings

1. Rent is the dominant expense: it accounts for 79.22 % of all spending in the sample.
2. The balance is positive in both months (1 606.05 EUR in September and 1 624.35 EUR in October).

### One limitation

The dataset contains only one currency (EUR) and a small number of categories. Results cannot be generalised to multi-currency budgets or to categories that were rejected during validation (e.g. "health").

## Commit

Commit used for assessment: `b6db2f7350c8912af28cbff758d653c54d7b8be9`

## Monthly Grouping 

In analysis.py I create a new column called `year_month` by taking the first 7 characters of the date (ex. “2026-09”). Then I use pandas `groupby` and currency + year_month. For each group being sum the income amounts and the expense amounts separately and calculate the balance as income minus expenses. str.slice takes a piece of the string 0 to 7 the characters this to select the entire date. 

## Category Percentage 

In analysis.py I first calculate the total expenses for each currency. Then for every category inside that currency, I do:  
`percentage = 100 * category_total / currency_total`.  
If the total expenses of a currency is zero, I return “N/A” instead of dividing by zero. The denominator is always the sum of expenses of that same currency.

## Invalid Row 

Every row is passed to the existing `validate_transaction` function from Practice 1. If the function raises a `ValueError`, I keep the original row and store the error message in a new column called `reason`. The valid rows go into one DataFrame and the invalid rows go into another. The original CSV file is never modified or overwritten. The important part here is the function: "for index, row in df.iterrows():"
