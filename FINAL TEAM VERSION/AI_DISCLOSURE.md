# AI disclosure

I have used claude code to help guide me through the assignment. I started off by having Claude make a step-by-step explanation allowing me to understand what each step is for. I've also used claude to help with writing the code when i came across errors, and asked claude questions. This was the first time i built an actual project like this so claude helped me understand how things fit together and how to work along side with my cli and making commits to github through the cli. 


What I checked and can explain:

All my validation is in validation.py, in one function called make_transaction. At first I had separate checks for the terminal and the CSV, and a bad row in the file still got through. Now the terminal input and the CSV rows both go through make_transaction. If I type -5 it gets refused, and if -5 is in the file it's refused too. If I want to change a rule, I only change it there.

services.py doesn't ask for input, doesn't print and doesn't open files. It just takes the transactions and returns a result. I did it like this so I could test it with pytest without typing anything.

The budget-manager uses transactions[:-1], which makes a new list with everything except the last transaction. There's no pop() or del, so the original list doesn't change. Then I save the new list to the CSV right away, and that save is what actually removes the transaction. Without the save, it would come back the next time the program loads the file.


## Fixes after the grade (branches feedback-fixes and practice-2)

After the feedback I asked Claude Code to look for other problems and to fix them on a separate branch. These changes were written by Claude Code:

- invalid rows are kept when the file is saved: add and undo write them back unchanged after the valid rows (this replaced an earlier fix where add and undo refused to save)
- duplicate ids follow one rule: an exact copy of a row is counted once, and rows with the same id but different values are all left out
- a new transaction never gets the id of a left-out row
- checks for missing or extra values in a row (an empty cell counts as missing), the id format, duplicate ids, inf/nan amounts, amounts that are not plain numbers like 18.50 (for example " 18.50", 1_000 or 1e3), and dates not written as YYYY-MM-DD
- a clear error for a wrong header line or a file that is not UTF-8, and row numbers that match the lines in the file
- list refuses an unknown --kind or --category
- the new tests in tests/test_budget.py and the new invalid rows in the sample data


## Release 2 (Practice II)

I asked Claude Code to help guide me through the task by making a Claude artifact, a step-by-step guide that let me follow along, understand every step and part, and check each one off. Then I had Claude generate the example transactions for the sample files, which I typed in myself. I worked alongside Claude: I typed the first parts of the code, the functions filter_transactions and overview, by hand from Claude's step-by-step explanation, so I would practise writing pandas code myself for the final exam. The rest was completed by Claude Code.

What Claude Code generated or changed:

- src/budget_manager/analysis.py, except filter_transactions and overview
- cli.py: the analyse and export commands, the --currency option for add, the summary per currency, and the interactive menu (run_menu)
- tests/test_menu.py
- models.py (the currencies EUR, USD and GBP), validation.py (check_month), storage.py (naming missing columns) and services.py (summary per currency)
- tests/test_analysis.py, including the two tests for my functions, and the updated tests in tests/test_budget.py
- the new Release 2 sections of README.md and DESIGN.md, and the interpretation (my Release 1 text is kept)
- the rows of data/sample_valid.csv and data/sample_invalid.csv, which I typed in

What I did myself:

- typed these by hand (the content came from Claude, the typing, running and debugging were mine):
  - data/sample_valid.csv (24 transactions) and data/sample_invalid.csv (the invalid cases)
  - in src/budget_manager/analysis.py: the function filter_transactions (filter by month and/or category) and the function overview (count, income, expenses and balance per currency)
- ran and debugged them until the tests passed
- chose the duplicate-id rule from the options Claude gave me: an exact copy is counted once, and rows that share an id with different values are all left out
- ran the analyse command and checked the results against my own sample data

What I checked and can explain:

Monthly grouping is in analysis.py. to_frame adds a month column by keeping the first 7 characters of the date, so "2026-10-03" becomes "2026-10". Then monthly_summary uses pivot_table to group by currency and month and add up income and expenses. If a month has no income or no expenses, that column gets a 0, and the balance is income minus expenses. EUR and USD are never mixed, they each get their own rows.

For the category percentages, category_percentages takes the expense total of each category and divides it by all expenses in that currency, then rounds to 1 decimal. If I filter by month, it's a share of that month only. Income doesn't count, and a currency with no expenses shows N/A so nothing gets divided by 0. In sample_valid.csv housing is 79.7% of the EUR expenses.

Invalid rows are handled in load in storage.py. Every row needs an id like T001, a real date, expense or income as the kind, an amount above 0, a known category and currency, and no empty fields. If a row is wrong I get a warning like Row 11: ... got '2026-11-31', and it's left out of the analysis. It isn't deleted though, save writes it back to the file unchanged. An exact copy of a row counts once, but if rows share an id and have different values, they're all left out. So pandas only ever gets the valid rows. On sample_invalid.csv that's 3 valid and 9 left out.

Two AI outputs I checked:

| Input | Expected | Actual | Correction |
| --- | --- | --- | --- |
| filter_transactions on data/sample_valid.csv, month 2026-10, category food | my three October food rows | T003, T005, T007 | none needed |
| overview on data/sample_valid.csv | EUR balance 593.87 (2400.00 income - 1806.13 expenses) | NaN at first, from a wrong column name in my code | renamed the column, then 593.87 |

How it works, in my own words:

**Monthly grouping.** Monthly grouping is in analysis.py. to_frame adds a month column by keeping the first 7 characters of the date, so "2026-10-03" becomes "2026-10". Then monthly_summary uses pivot_table to group by currency and month and add up income and expenses. If a month has no income or no expenses, that column gets a 0, and the balance is income minus expenses. EUR and USD are never mixed; they each get their own rows.

**Category percentage.** category_percentages takes the expense total of each category and divides it by all expenses in that currency, then rounds to 1 decimal. If I filter by month, it's a share of that month only. Income doesn't count, and a currency with no expenses shows N/A so nothing gets divided by 0. In sample_valid.csv housing is 79.7% of the EUR expenses.

**Invalid rows.** Invalid rows are handled in load in storage.py. Every row needs a real date, an amount above 0, a known category and currency, and no empty fields. If a row is wrong I get a warning like Row 11: ... got '2026-11-31', and the row is left out of the analysis. It isn't deleted, though: save writes it back to the file unchanged. An exact copy of a row counts once, but if rows share an id and have different values, they're all left out. So pandas only ever gets the valid rows. On sample_invalid.csv that's 3 valid and 9 left out.
